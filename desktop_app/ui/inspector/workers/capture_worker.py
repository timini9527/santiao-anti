# -*- coding: utf-8 -*-
"""
三端异步抓取后台线程 (CaptureWorker)：
按平台协调截图采集与 DOM 树抓取，优先复用投屏活跃内存帧，具体底层实现全部委托给 platforms/{harmony,android,ios}.py。
"""
import logging
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QThread, pyqtSignal

from desktop_app.ui.inspector.platforms.android import (
    capture_android_static_screen,
    dump_android_hierarchy,
    inject_android_toast_xml,
)
from desktop_app.ui.inspector.platforms.base import create_placeholder_screenshot
from desktop_app.ui.inspector.platforms.harmony import (
    dump_harmony_layout,
    ensure_harmony_scrcpy_env,
    run_hdc,
)
from desktop_app.ui.inspector.platforms.ios import (
    capture_ios_fallback_screen,
    dump_ios_hierarchy,
    normalize_ios_screenshot_file,
)
from desktop_app.ui.inspector.platforms.ios_service import IosWdaManager
from desktop_app.ui.inspector.workers.screencast_worker import ScreenCastWorker

logger = logging.getLogger("Inspector")


class CaptureWorker(QThread):
    """后台异步抓取线程：支持 HarmonyOS / Android / iOS 三端截图与 UI 层次拉取"""

    finished = pyqtSignal(str, str, str)  # local_png, layout_file, platform
    screen_finished = pyqtSignal(str)
    dom_finished = pyqtSignal(str, str)  # layout_file, platform
    failed = pyqtSignal(str)

    def __init__(self, udid: str, platform: str, tmp_dir: str, mode: str = "full") -> None:
        super().__init__()
        self.udid = udid
        self.platform = platform
        self.tmp_dir = tmp_dir
        self.mode = mode

    @staticmethod
    def _silent_capture_harmony_screen(udid: str, local_png: str) -> bool:
        """鸿蒙静默截屏：活跃投屏内存帧复用 -> 硬件录屏单帧通道(0截屏广播) -> snapshot_display(极端兜底)"""
        norm_local_path = os.path.normpath(os.path.abspath(local_png))
        os.makedirs(os.path.dirname(norm_local_path), exist_ok=True)

        # 1. 若实时投屏活跃，0ms 复用最新内存帧（0 截屏广播）
        if ScreenCastWorker.is_active and (ScreenCastWorker.latest_udid == udid or not ScreenCastWorker.latest_udid):
            for _ in range(30):
                latest_bytes = ScreenCastWorker.get_latest_jpeg_bytes(udid)
                if latest_bytes:
                    try:
                        with open(norm_local_path, "wb") as f_out:
                            f_out.write(latest_bytes)
                        return True
                    except Exception:
                        pass
                if not ScreenCastWorker.is_active:
                    break
                time.sleep(0.05)

        # 2. 优先走 scrcpy_server.so 硬件录屏单帧通道（0 截屏广播，绝不触发 IM「您在聊天中进行了截屏」）
        try:
            frame_bytes = ScreenCastWorker.capture_single_silent_frame(udid, timeout=4.5)
            if frame_bytes and len(frame_bytes) > 100:
                with open(norm_local_path, "wb") as f_out:
                    f_out.write(frame_bytes)
                return True
        except Exception as e:
            logger.warning(f"[鸿蒙静默抓屏] 硬件录屏单帧通道异常，将降级兜底: {e}")

        # 3. 极端兜底：仅当硬件录屏通道彻底不可用时才回退 snapshot_display（会触发系统截屏事件）
        logger.warning("[鸿蒙静默抓屏] 硬件录屏单帧通道未返回有效帧，降级使用 snapshot_display")
        uid = f"{int(time.time() * 1000)}_{random.randint(1000, 9999)}"
        remote_jpeg = f"/data/local/tmp/santiao_shot_{uid}.jpeg"
        try:
            ret = run_hdc(["shell", f"snapshot_display -f {remote_jpeg}"], udid, timeout=2.5)
            if "success" in ret.lower() or "display 0" in ret.lower():
                run_hdc(["file", "recv", remote_jpeg, norm_local_path], udid, timeout=3.0)
                if os.path.exists(norm_local_path) and os.path.getsize(norm_local_path) > 100:
                    return True
        except Exception:
            pass
        finally:
            try:
                run_hdc(["shell", f"rm -f {remote_jpeg}"], udid, timeout=1.0)
            except Exception:
                pass

        return False

    @staticmethod
    def _inject_android_toast_xml(xml_text: str, toast_text: str) -> str:
        return inject_android_toast_xml(xml_text, toast_text)

    @staticmethod
    def _dump_android_hierarchy(udid: str, layout_file: str) -> bool:
        return dump_android_hierarchy(udid, layout_file)

    @staticmethod
    def _dump_ios_hierarchy(
        udid: str,
        layout_file: str,
        wda_url: str = "",
        screencast_active: bool = False,
    ) -> bool:
        return dump_ios_hierarchy(
            udid,
            layout_file,
            wda_url=wda_url,
            screencast_active=screencast_active,
        )

    def _cleanup_old_temp_files(self) -> None:
        try:
            now_t = time.time()
            for fn in os.listdir(self.tmp_dir):
                if fn.startswith(("shot_", "layout_")):
                    fp = os.path.join(self.tmp_dir, fn)
                    if os.path.isfile(fp) and (now_t - os.path.getmtime(fp) > 300):
                        try:
                            os.remove(fp)
                        except Exception:
                            pass
        except Exception:
            pass

    def _run_harmony(self, local_png: str, layout_file: str) -> None:
        if self.mode == "screen_only":
            run_hdc(["shell", "power-shell wakeup"], self.udid, timeout=0.6)
            if self._silent_capture_harmony_screen(self.udid, local_png) and os.path.exists(local_png):
                self.screen_finished.emit(local_png)
            else:
                self.failed.emit("静默截屏失败，请确认设备屏幕已点亮且处于解锁状态。")
            return

        if self.mode == "dom_only":
            if dump_harmony_layout(self.udid, layout_file, screencast_active=ScreenCastWorker.is_active, rpc_timeout=3.5):
                self.dom_finished.emit(layout_file, "harmony")
            else:
                self.failed.emit("获取组件层级树失败，请确认设备已连接且 uitest 守护进程活跃。")
            return

        # 全量同步模式：未开启实时投屏时先确保 scrcpy 守护就绪（避免与并行抓 DOM 互杀守护进程），再并行抓图与 DOM
        if not ScreenCastWorker.is_active:
            ensure_harmony_scrcpy_env(self.udid, force_restart=False)

        with ThreadPoolExecutor(max_workers=3, thread_name_prefix="HarmonySync") as pool:
            fut_wake = pool.submit(run_hdc, ["shell", "power-shell wakeup"], self.udid, 0.6)
            fut_layout = pool.submit(
                dump_harmony_layout,
                self.udid,
                layout_file,
                ScreenCastWorker.is_active,
                3.0,
            )
            fut_shot = pool.submit(self._silent_capture_harmony_screen, self.udid, local_png)
            layout_ok = bool(fut_layout.result())
            shot_ok = bool(fut_shot.result())
            try:
                fut_wake.result(timeout=0.2)
            except Exception:
                pass

        if shot_ok and layout_ok:
            self.finished.emit(local_png, layout_file, "harmony")
        elif layout_ok and not shot_ok:
            create_placeholder_screenshot(
                local_png,
                1084,
                2412,
                "真机画面获取超时 (屏幕熄灭或权限受限)",
                "DOM 组件层级树已成功载入，可在中栏与右栏正常审查",
            )
            self.finished.emit(local_png, layout_file, "harmony")
        elif shot_ok and not layout_ok:
            self.screen_finished.emit(local_png)
            self.failed.emit("组件层级树拉取超时，请稍后再次点击刷新。")
        else:
            diag_msg = "抓取鸿蒙现场数据失败，请确认屏幕已点亮且处于解锁状态。"
            try:
                target_status = run_hdc(["list", "targets", "-v"], timeout=2.0)
                if "offline" in target_status.lower():
                    diag_msg = "设备当前处于脱机(Offline)休眠状态，请点亮屏幕并重新允许 USB 调试连接。"
                elif self.udid and self.udid not in target_status:
                    diag_msg = f"未检测到设备 {self.udid}，请检查 USB 线缆或重新插拔。"
            except Exception:
                pass
            self.failed.emit(diag_msg)

    def _run_android(self, local_png: str, layout_file: str) -> None:
        if self.mode == "dom_only":
            if self._dump_android_hierarchy(self.udid, layout_file):
                self.dom_finished.emit(layout_file, "android")
            else:
                self.failed.emit("获取安卓组件层级树失败，请确认设备屏幕已解锁且已授权 USB 调试。")
            return

        def _capture_android_shot() -> bool:
            if ScreenCastWorker.is_active and (ScreenCastWorker.latest_udid == self.udid or not ScreenCastWorker.latest_udid):
                latest_bytes = ScreenCastWorker.get_latest_jpeg_bytes(self.udid)
                if latest_bytes:
                    try:
                        with open(local_png, "wb") as f_out:
                            f_out.write(latest_bytes)
                        return True
                    except Exception:
                        pass
            return capture_android_static_screen(self.udid, local_png)

        if self.mode == "screen_only":
            if _capture_android_shot():
                self.screen_finished.emit(local_png)
            else:
                self.failed.emit("获取安卓真机画面失败，请确认屏幕已点亮并解锁。")
            return

        # 全量同步模式：DOM 层级与真机截屏并行采集，单次同步耗时砍半
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="AndroidSync") as pool:
            fut_layout = pool.submit(self._dump_android_hierarchy, self.udid, layout_file)
            fut_shot = pool.submit(_capture_android_shot)
            layout_ok = bool(fut_layout.result())
            shot_ok = bool(fut_shot.result())

        if shot_ok and os.path.exists(local_png) and layout_ok and os.path.exists(layout_file):
            self.finished.emit(local_png, layout_file, "android")
        elif shot_ok and os.path.exists(local_png):
            self.screen_finished.emit(local_png)
            self.failed.emit("抓取安卓组件层级树失败，请确认设备屏幕已解锁且已授权 USB 调试。")
        else:
            self.failed.emit("抓取安卓现场数据失败，请确认设备屏幕已解锁且已授权 USB 调试。")

    def _run_ios(self, local_png: str, layout_file: str) -> None:
        if self.mode == "dom_only":
            if self._dump_ios_hierarchy(
                self.udid,
                layout_file,
                screencast_active=ScreenCastWorker.is_active,
            ):
                self.dom_finished.emit(layout_file, "ios")
            else:
                probe_url = IosWdaManager._active_wda_url or "http://127.0.0.1:8100"
                if not IosWdaManager.test_wda_status(probe_url, timeout=0.6):
                    self.failed.emit("8100 端口 WDA 服务未连通，请先点击顶部【启动服务】直至显示绿色【正在运行】。")
                else:
                    self.failed.emit("WDA 已在线但未能返回页面 DOM 树，请解锁手机并确保前台应用处于活跃状态后重试。")
            return

        shot_ok = False
        shot_from_wda = False
        wda_url = IosWdaManager._active_wda_url or ""

        # 1. 若实时投屏正活跃，直接 0ms 复用内存最新帧（非投屏态不复用历史旧缓存，确保画面为当前真机最新帧）
        if ScreenCastWorker.is_active and (ScreenCastWorker.latest_udid == self.udid or not ScreenCastWorker.latest_udid):
            for _ in range(40):
                latest_bytes = ScreenCastWorker.get_latest_jpeg_bytes(self.udid)
                if latest_bytes:
                    try:
                        with open(local_png, "wb") as f_out:
                            f_out.write(latest_bytes)
                        shot_ok = True
                        break
                    except Exception:
                        pass
                if not ScreenCastWorker.is_active:
                    break
                time.sleep(0.05)

        # 2. WDA 8100/8200 在线时仅探测一次 URL 并优先直连 WDA /screenshot (~0.2s)，复用给后续 DOM 抓取
        if not shot_ok:
            probed_url, _ = IosWdaManager.get_wda_url(self.udid, allow_spawn=False)
            if probed_url:
                wda_url = probed_url
                shot_ok = capture_ios_fallback_screen(
                    self.udid, local_png, allow_dvt_cli=False, wda_url=wda_url
                )
                if shot_ok:
                    shot_from_wda = True

        if self.mode == "screen_only" and shot_ok:
            self.screen_finished.emit(local_png)
            return

        # 3. 仅当 WDA 不在线或直连截屏失败时，才回落 CoreDevice 单帧截屏与 DVT CLI 兜底
        if not shot_ok and not ScreenCastWorker.is_active:
            single_bytes = ScreenCastWorker.capture_single_ios_frame(self.udid, timeout=4.0)
            if single_bytes:
                try:
                    with open(local_png, "wb") as f_out:
                        f_out.write(single_bytes)
                    shot_ok = True
                except Exception:
                    pass

        if not shot_ok:
            shot_ok = capture_ios_fallback_screen(
                self.udid,
                local_png,
                allow_dvt_cli=not ScreenCastWorker.is_active,
                wda_url=wda_url,
            )

        if self.mode == "screen_only":
            if shot_ok:
                if not shot_from_wda:
                    try:
                        normalize_ios_screenshot_file(local_png, "")
                    except Exception:
                        pass
                self.screen_finished.emit(local_png)
            else:
                self.failed.emit("未能从 iOS 设备获取画面：请确认 iPhone 处于【解锁点亮状态】。")
            return

        # 全量同步模式：拿到截图后立即先行上屏（~0.2s 即可见真机最新画面），再异步拉取 DOM 树
        if shot_ok:
            if not shot_from_wda:
                try:
                    normalize_ios_screenshot_file(local_png, "")
                except Exception:
                    pass
            self.screen_finished.emit(local_png)

        layout_ok = self._dump_ios_hierarchy(
            self.udid,
            layout_file,
            wda_url=wda_url,
            screencast_active=ScreenCastWorker.is_active,
        )

        if shot_ok and layout_ok and not shot_from_wda:
            try:
                normalize_ios_screenshot_file(local_png, layout_file)
            except Exception:
                pass

        if shot_ok and layout_ok:
            self.finished.emit(local_png, layout_file, "ios")
        elif layout_ok and not shot_ok:
            create_placeholder_screenshot(
                local_png,
                1170,
                2532,
                "真机画面获取超时 (屏幕熄灭或权限受限)",
                "iOS 原生 DOM 组件层级树已成功载入，可在中栏与右栏正常审查",
            )
            self.finished.emit(local_png, layout_file, "ios")
        elif shot_ok:
            # 截图已在前序通过 screen_finished 先行上屏保留，此处诚实回报 DOM 失败（与鸿蒙/安卓口径统一）
            self.failed.emit("画面已同步，但 iOS DOM 树获取失败/超时，请点击【刷新界面】重试。")
        else:
            self.failed.emit(
                "未能从 iOS 设备获取画面：请确认 iPhone 处于【解锁点亮状态】（息屏会自动休眠开发者调试通道），且未被爱思助手等外部工具独占投屏通道。"
            )

    def run(self) -> None:
        try:
            ts = int(time.time() * 1000)
            local_png = os.path.normpath(os.path.abspath(os.path.join(self.tmp_dir, f"shot_{self.platform}_{ts}.png")))
            layout_file = os.path.normpath(os.path.abspath(os.path.join(self.tmp_dir, f"layout_{self.platform}_{ts}.dat")))
            self._cleanup_old_temp_files()

            if self.platform == "harmony":
                self._run_harmony(local_png, layout_file)
            elif self.platform == "android":
                self._run_android(local_png, layout_file)
            elif self.platform == "ios":
                self._run_ios(local_png, layout_file)
            else:
                self.failed.emit(f"不支持的抓取平台: {self.platform}")
        except Exception as e:
            self.failed.emit(str(e))
