"""
================================================================================
Santiao iOS WDA 8100 自动化服务统一启动器 (工业级守护版)
================================================================================
职责：
1. 自动检测 iPhone 设备连接状态与 WDA 安装签名；
2. 工业级双重看门狗守护 (Watchdog)：
   - 自动拉起并守护 8100 端口透传 (usbmux forward)，断线自愈；
   - 自动拉起并守护真机 WDA 守护进程 (iOS 17+ userspace 模式)，崩溃自愈；
3. 环形日志缓存与关键生命周期智能过滤；
4. 实时轮询健康状态，就绪后输出标准直连凭证与 Appium 引导；
5. 进程安全联动：Ctrl+C 退出时全自动回收全部子进程，杜绝端口僵尸占用。
================================================================================
"""
import collections
import functools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from typing import Deque, Optional

# 全局 unbuffered 打印
print = functools.partial(print, flush=True)

# 强制终端以 UTF-8 输出，消除 Windows 控制台乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


DEFAULT_WDA_BUNDLE_ID = "com.facebook.WebDriverAgentRunner.xctrunner.VX43WKZ6A5"
WDA_STATUS_URL = "http://127.0.0.1:8100/status"


def _build_pmd3_cmd(*args: str) -> list[str]:
    """构建跨态 pymobiledevice3 命令 (自动兼容打包内置自举模式与源码模式)"""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--internal-pmd3", *args]
    return [sys.executable, "-u", "-m", "pymobiledevice3", *args]


def _build_tidevice_cmd(*args: str, udid: str = "") -> list[str]:
    """构建跨态 tidevice 命令 (自动兼容打包内置自举模式与源码模式，支持指定 UDID)"""
    udid_args = ["-u", udid] if udid else []
    if getattr(sys, "frozen", False):
        return [sys.executable, "--internal-tidevice", *udid_args, *args]
    return ["tidevice", *udid_args, *args]


def _resolve_requested_udid() -> str:
    """读取外部指定的目标设备 UDID（优先 SANTIAO_WDA_UDID，其次 PYMOBILEDEVICE3_UDID）"""
    for env_key in ("SANTIAO_WDA_UDID", "PYMOBILEDEVICE3_UDID"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    return ""


def get_connected_device(target_udid: str = "") -> tuple[Optional[str], str]:
    """
    检查当前是否连接了 iPhone 真机，并返回 (设备描述行, 最终解析出的 UDID)。
    - 指定 target_udid 时严格匹配目标设备（优先 USB 连接），绝不误连其他 Wi-Fi 设备；
    - 未指定 target_udid 时优先选择 ConnectionType.USB 设备，再兜底其他在线 iPhone。
    """
    target_udid = (target_udid or "").strip()

    try:
        res = subprocess.run(
            _build_tidevice_cmd("list"),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5,
        )
        candidates: list[tuple[str, str, bool]] = []
        for raw_line in res.stdout.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            parts = line.split()
            if not parts or parts[0].lower() == "udid" or len(parts[0]) < 20:
                continue
            udid = parts[0]
            is_usb = "ConnectionType.USB" in line
            if is_usb or "iPhone" in line or "iPad" in line or udid == target_udid:
                candidates.append((line, udid, is_usb))

        if target_udid:
            for line, udid, is_usb in candidates:
                if udid == target_udid and is_usb:
                    return line, udid
            for line, udid, _ in candidates:
                if udid == target_udid:
                    return line, udid
        else:
            for line, udid, is_usb in candidates:
                if is_usb:
                    return line, udid
            if candidates:
                return candidates[0][0], candidates[0][1]
    except Exception:
        pass

    try:
        res = subprocess.run(
            _build_pmd3_cmd("usbmux", "list"),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=6,
        )
        raw_out = res.stdout.strip()
        if raw_out.startswith("["):
            items = json.loads(raw_out)
            if isinstance(items, list):
                parsed: list[tuple[str, str, bool]] = []
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    udid = str(item.get("Identifier") or item.get("UniqueDeviceID") or "").strip()
                    if not udid:
                        continue
                    conn = str(item.get("ConnectionType") or "")
                    name = str(item.get("DeviceName") or item.get("ProductType") or "iPhone")
                    ver = str(item.get("ProductVersion") or "")
                    is_usb = conn.upper() == "USB"
                    desc = f"{udid}  {name}  {ver}  ConnectionType.{conn.upper() or 'USB'}".strip()
                    parsed.append((desc, udid, is_usb))

                if target_udid:
                    for desc, udid, is_usb in parsed:
                        if udid == target_udid and is_usb:
                            return desc, udid
                    for desc, udid, _ in parsed:
                        if udid == target_udid:
                            return desc, udid
                else:
                    for desc, udid, is_usb in parsed:
                        if is_usb:
                            return desc, udid
                    if parsed:
                        return parsed[0][0], parsed[0][1]
        elif not target_udid and ("Identifier" in raw_out or "DeviceName" in raw_out):
            return "iPhone (USB Connected)", ""
    except Exception:
        pass
    return None, ""


def ensure_developer_disk_mounted(target_udid: str = "", force: bool = False) -> bool:
    """
    检查并自动挂载 iOS DeveloperDiskImage (PersonalizedImage)。
    当 iPhone 重启或重连后，iOS 会卸载开发者镜像，导致 developer dvt xcuitest 立即以
    'ERROR Failed to start service' 退出；必须在拉起 xcuitest 前确保镜像已挂载。
    """
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    udid_args = ("--udid", target_udid) if target_udid else ()
    if not force:
        try:
            chk = subprocess.run(
                _build_pmd3_cmd("mounter", "lookup", *udid_args, "Personalized"),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=6,
                creationflags=creationflags,
            )
            combined_out = f"{chk.stdout}\n{chk.stderr}".lower()
            if chk.returncode == 0 and "not mounted" not in combined_out and "error" not in combined_out:
                print("    ✔ 开发者镜像 (PersonalizedImage) 已处于挂载状态")
                return True
        except Exception:
            pass

    print("    ➜ 检测到开发者镜像未挂载，正在自动挂载 DeveloperDiskImage (auto-mount)...")
    try:
        mnt = subprocess.run(
            _build_pmd3_cmd("mounter", "auto-mount", *udid_args),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=creationflags,
        )
        combined_mnt = f"{mnt.stdout}\n{mnt.stderr}"
        if "mounted successfully" in combined_mnt.lower() or "already mounted" in combined_mnt.lower() or mnt.returncode == 0:
            print("    ✔ 开发者镜像 (DeveloperDiskImage) 挂载成功")
            return True
        print(f"    ⚠️ 自动挂载返回提示: {combined_mnt.strip()[-200:]}")
    except Exception as e:
        print(f"    ⚠️ 自动挂载执行异常: {e}")
    return False


def get_wda_bundle_id(target_udid: str = "") -> str:
    """自动获取真机已安装的 WDA Bundle ID（优先 tidevice，兜底 pymobiledevice3 apps list，最后回退默认值）"""
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    udid_args = ("--udid", target_udid) if target_udid else ()
    try:
        res = subprocess.run(
            _build_tidevice_cmd("applist", udid=target_udid),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=6,
            creationflags=creationflags,
        )
        for line in res.stdout.splitlines():
            if "WebDriverAgentRunner.xctrunner" in line:
                parts = line.strip().split()
                if parts:
                    return parts[0]
    except Exception:
        pass

    # 兜底：通过 pymobiledevice3 apps list 检索真实已安装的 WDA Bundle ID（兼容无 tidevice 的 macOS 环境）
    try:
        res = subprocess.run(
            _build_pmd3_cmd("apps", "list", *udid_args),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            creationflags=creationflags,
        )
        combined = f"{res.stdout}\n{res.stderr}"
        m = re.search(r'["\']([A-Za-z0-9_.\-]*WebDriverAgentRunner\.xctrunner[A-Za-z0-9_.\-]*)["\']', combined, re.IGNORECASE)
        if m:
            return m.group(1)
        for line in combined.splitlines():
            if "webdriveragentrunner.xctrunner" in line.lower():
                tokens = re.findall(r"[A-Za-z0-9_.\-]*WebDriverAgentRunner\.xctrunner[A-Za-z0-9_.\-]*", line, re.IGNORECASE)
                if tokens:
                    return tokens[0]
    except Exception:
        pass

    return DEFAULT_WDA_BUNDLE_ID


def check_wda_ready() -> bool:
    """检测 8100 端口上的 WDA HTTP 服务是否返回就绪状态"""
    try:
        req = urllib.request.Request(WDA_STATUS_URL, method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                value = data.get("value", {})
                if value.get("ready") is True or value.get("state") == "success":
                    return True
    except Exception:
        return False
    return False


def cleanup_stale_iphone_wda(
    bundle_id: str,
    target_udid: str = "",
    wait_release_timeout: float = 3.0,
) -> None:
    """
    清理真机上尚未退出的残留 WebDriverAgentRunner 进程，防止重拉 xcuitest 时
    出现新旧 Runner 同时抢占 testmanagerd 与 8100 端口导致的 9 秒互踢死循环。
    """
    if not check_wda_ready():
        return

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    udid_args = ("--udid", target_udid) if target_udid else ()
    print("  🧹 [防互踢] 检测到真机 8100 仍有残留 WDA Runner 在线，先清理旧进程再重启...")

    # 1. 优先尝试 tidevice kill（轻量、不额外抢占 userspace 隧道）
    try:
        subprocess.run(
            _build_tidevice_cmd("kill", bundle_id, udid=target_udid),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=4,
            creationflags=creationflags,
        )
    except Exception:
        pass

    # 等待短暂释放窗口，若旧 8100 已下线则无需再走 DVT pkill
    deadline_short = time.monotonic() + 1.2
    while time.monotonic() < deadline_short:
        if not check_wda_ready():
            print("    ✔ 残留 WDA Runner 已释放")
            return
        time.sleep(0.3)

    # 2. iOS 17+ 兜底：通过 pymobiledevice3 DVT pkill 精准结束残留 Runner
    pkill_cmd = (
        _build_pmd3_cmd("developer", "dvt", "pkill", *udid_args, "--userspace", "WebDriverAgentRunner")
        if sys.platform == "win32"
        else _build_pmd3_cmd("developer", "dvt", "pkill", *udid_args, "WebDriverAgentRunner")
    )
    try:
        subprocess.run(
            pkill_cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=6,
            creationflags=creationflags,
        )
    except Exception:
        pass

    deadline = time.monotonic() + max(0.5, wait_release_timeout)
    while time.monotonic() < deadline:
        if not check_wda_ready():
            print("    ✔ 残留 WDA Runner 已彻底清理")
            return
        time.sleep(0.3)
    print("    ⚠️ 旧 8100 尚未完全释放，将延迟后再尝试拉起新 Runner")


def main() -> None:
    print("=" * 70)
    print("  🚀 Santiao iOS WDA 8100 自动化服务启动器 (Windows 11 守护版)")
    print("=" * 70)
    print()

    # 1. 检查真机连接（支持外部指定 UDID，未指定时自动优先 USB 真机）
    requested_udid = _resolve_requested_udid()
    if requested_udid:
        print(f"[1/5] 正在检测目标 iPhone 真机 ({requested_udid})...")
    else:
        print("[1/5] 正在检测已连接的 iPhone 真机...")
    device_info, target_udid = get_connected_device(requested_udid)
    if not device_info:
        if requested_udid:
            print(f"\n❌ [错误] 未检测到目标 iPhone 真机 ({requested_udid})！")
        else:
            print("\n❌ [错误] 未检测到 USB 连接的 iPhone！")
        print("    请排查：")
        print("    1. 数据线是否牢固连接电脑；")
        print("    2. 手机是否处于解锁亮屏状态；")
        print("    3. 手机是否在'要信任此电脑吗'弹窗中点击了【信任】。\n")
        sys.exit(1)
    if target_udid:
        os.environ["PYMOBILEDEVICE3_UDID"] = target_udid
    print(f"    ✔ 已识别设备: {device_info}")

    # 2. 匹配 Bundle ID
    print("[2/5] 正在检索已安装的 WDA Bundle ID...")
    bundle_id = get_wda_bundle_id(target_udid)
    print(f"    ✔ 目标 Bundle ID: {bundle_id}")

    # 全局退出标记与子进程句柄
    is_terminating = False
    forwarder_proc: Optional[subprocess.Popen] = None
    wda_proc: Optional[subprocess.Popen] = None

    def _cleanup_all(*_args) -> None:
        """安全回收所有子进程"""
        nonlocal is_terminating
        if is_terminating:
            return
        is_terminating = True
        print("\n[STOP] 正在停止 WDA 守护进程与 8100 端口转发...")
        for proc in (wda_proc, forwarder_proc):
            if proc and proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=2)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        print("[STOP] 8100 自动化服务已安全退出。")
        sys.exit(0)

    signal.signal(signal.SIGINT, _cleanup_all)
    signal.signal(signal.SIGTERM, _cleanup_all)

    # 3. 启动电脑端 8100 端口透传子进程（带自动守护重试）
    print("[3/5] 正在开辟电脑 8100 端口透传隧道 (127.0.0.1:8100 -> iPhone:8100)...")
    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

    has_tidevice = bool(getattr(sys, "frozen", False) or shutil.which("tidevice"))
    use_tidevice_relay = has_tidevice and sys.platform == "win32"
    forwarder_start_time = 0.0
    fwd_err_lines: Deque[str] = collections.deque(maxlen=15)

    def _drain_forwarder_stderr(proc_obj: subprocess.Popen) -> None:
        """持续排空端口转发子进程 stderr，彻底杜绝 4KB 管道写满导致 tidevice relay 死锁"""
        if proc_obj.stderr is None:
            return
        try:
            for raw_l in proc_obj.stderr:
                cleaned_l = raw_l.strip()
                if cleaned_l:
                    fwd_err_lines.append(cleaned_l)
        except Exception:
            pass

    def _is_port_8100_accepting() -> bool:
        """极速检测 127.0.0.1:8100 是否能瞬间完成 TCP 握手 (防僵尸进程假监听)"""
        import socket as _sock
        try:
            with _sock.create_connection(("127.0.0.1", 8100), timeout=0.6):
                return True
        except Exception:
            return False

    def _ensure_forwarder() -> None:
        nonlocal forwarder_proc, use_tidevice_relay, forwarder_start_time
        need_restart = False
        if forwarder_proc is None or forwarder_proc.poll() is not None:
            need_restart = True
        elif (time.time() - forwarder_start_time) > 5.0 and not _is_port_8100_accepting():
            print("    ⚠️ 检测到 8100 端口转发通道假死阻塞，正在自动强制重启转发...")
            try:
                forwarder_proc.kill()
                forwarder_proc.wait(timeout=2)
            except Exception:
                pass
            need_restart = True

        if need_restart:
            if forwarder_proc is not None and forwarder_proc.poll() is not None:
                # 转发器异常退出时输出原因并切换备用通道（若当前环境未安装 tidevice 则固定走 pymobiledevice3）
                err_out = " | ".join(list(fwd_err_lines)[-3:])
                print(f"    ⚠️ 8100 端口转发进程已退出 (code={forwarder_proc.returncode}) {err_out}，正在切换通道重启...")
                if has_tidevice:
                    use_tidevice_relay = not use_tidevice_relay
                else:
                    use_tidevice_relay = False

            fwd_err_lines.clear()
            pmd3_udid_args = ("--udid", target_udid) if target_udid else ()
            fwd_cmd = (
                _build_tidevice_cmd("relay", "8100", "8100", udid=target_udid)
                if use_tidevice_relay
                else _build_pmd3_cmd("usbmux", "forward", *pmd3_udid_args, "8100", "8100")
            )
            print(f"    ➜ 启动 8100 端口转发通道: {' '.join(fwd_cmd)}")
            try:
                forwarder_proc = subprocess.Popen(
                    fwd_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=creationflags,
                )
            except FileNotFoundError:
                use_tidevice_relay = False
                fwd_cmd = _build_pmd3_cmd("usbmux", "forward", *pmd3_udid_args, "8100", "8100")
                print(f"    ⚠️ 未找到 tidevice，自动切换至 pymobiledevice3: {' '.join(fwd_cmd)}")
                forwarder_proc = subprocess.Popen(
                    fwd_cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=creationflags,
                )
            forwarder_start_time = time.time()
            threading.Thread(target=_drain_forwarder_stderr, args=(forwarder_proc,), daemon=True).start()

    _ensure_forwarder()

    # 4. 检查并自动挂载 DeveloperDiskImage (PersonalizedImage)，防止手机重启后 xcuitest 立即崩溃
    print("[4/5] 正在校验并挂载真机开发者镜像 (DeveloperDiskImage / PersonalizedImage)...")
    ensure_developer_disk_mounted(target_udid=target_udid, force=False)

    # 5. 看门狗主循环：拉起并守护真机 WDA 进程
    print("[5/5] 正在拉起真机 WDA 自动化守护服务 (iOS 17+ userspace 模式)...")
    print("  💡 重要提示: 请保持 iPhone 屏幕处于解锁亮屏状态 (建议设置中关闭自动锁定)")

    recent_logs: Deque[str] = collections.deque(maxlen=20)
    has_shown_ready = False
    consecutive_fast_exits = 0
    backoff_schedule = (2.0, 5.0, 8.0, 12.0, 15.0)

    def _interruptible_sleep(seconds: float) -> None:
        """可中断睡眠，避免退避等待期间阻塞停止信号"""
        deadline = time.monotonic() + max(0.0, seconds)
        while not is_terminating and time.monotonic() < deadline:
            time.sleep(min(0.2, max(0.0, deadline - time.monotonic())))

    while not is_terminating:
        _ensure_forwarder()
        # 重拉前清理真机上未退出的旧 Runner，避免新旧实例互相顶死 8100 / testmanagerd
        cleanup_stale_iphone_wda(bundle_id, target_udid=target_udid)
        if is_terminating:
            break

        # macOS 不强锁 --userspace，允许 pymobiledevice3 自动在 userspace 与 native_tunnel (免 root) 间容灾切换
        pmd3_udid_args = ("--udid", target_udid) if target_udid else ()
        xcuitest_cmd = (
            _build_pmd3_cmd("developer", "dvt", "xcuitest", *pmd3_udid_args, "--userspace", bundle_id)
            if sys.platform == "win32"
            else _build_pmd3_cmd("developer", "dvt", "xcuitest", *pmd3_udid_args, bundle_id)
        )
        launch_ts = time.monotonic()
        wda_proc = subprocess.Popen(
            xcuitest_cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=creationflags,
        )

        ready_event = threading.Event()
        runner_started_event = threading.Event()
        current_proc = wda_proc

        def _poll_status(target_proc: subprocess.Popen, started_evt: threading.Event, ready_evt: threading.Event) -> None:
            """后台轮询 8100 服务就绪状态（等待新 Runner 挂载后再判就绪，避免误命中旧残留进程）"""
            nonlocal has_shown_ready
            # 先等待新测试计划挂载（最多 4 秒），杜绝旧 Runner 残留引发的假就绪日志
            started_evt.wait(timeout=4.0)
            for _ in range(60):
                if is_terminating or target_proc.poll() is not None:
                    break
                if check_wda_ready():
                    ready_evt.set()
                    if not has_shown_ready:
                        has_shown_ready = True
                        print()
                        print("=" * 70)
                        print("  🎉 [SUCCESS] WebDriverAgent 8100 自动化服务已成功就绪！")
                        print("=" * 70)
                        print("  🌐 验证地址: http://127.0.0.1:8100/status")
                        print("  📱 设备地址: http://127.0.0.1:8100")
                        print("  ⚙️ Appium 配置: appium:webDriverAgentUrl = \"http://127.0.0.1:8100\"")
                        print("=" * 70)
                        print("  💡 提示: 自动化测试期间请保持当前窗口常开 (按 Ctrl+C 可安全退出)")
                        print("=" * 70)
                        print()
                    else:
                        print("  ➜ [Watchdog] WDA 会话已恢复并就绪。")
                    return
                time.sleep(1.0)

        threading.Thread(
            target=_poll_status,
            args=(current_proc, runner_started_event, ready_event),
            daemon=True,
        ).start()

        try:
            while not is_terminating:
                if wda_proc.stdout is None:
                    break
                line = wda_proc.stdout.readline()
                if not line:
                    if wda_proc.poll() is not None:
                        break
                    time.sleep(0.1)
                    continue

                cleaned = line.strip()
                if not cleaned:
                    continue

                # 记录环形最新日志以供异常诊断
                recent_logs.append(cleaned)

                # 过滤 RemoteXPC 底层杂音
                if "WARNING No channel registered for code -1" in cleaned:
                    continue
                if "Creating future for 'requesting test configuration'" in cleaned:
                    continue

                # 关键生命周期输出
                if "didBeginExecutingTestPlan" in cleaned:
                    print("  ➜ 测试计划已挂载，正在启动真机 Runner...")
                elif "testCaseDidStart: UITestingUITests/testRunner" in cleaned:
                    runner_started_event.set()
                    print("  ➜ 真机 Runner 已进入就绪监听循环 (Listening)...")
                elif not ready_event.is_set():
                    if "ERROR" in cleaned or "Exception" in cleaned or "failed" in cleaned:
                        print(f"  [WDA 日志] {cleaned}")

        except KeyboardInterrupt:
            _cleanup_all()
            break

        if is_terminating:
            break

        exit_code = wda_proc.poll()
        uptime = time.monotonic() - launch_ts
        if uptime >= 30.0:
            consecutive_fast_exits = 0
        else:
            consecutive_fast_exits += 1

        if exit_code not in (0, None):
            joined_recent = "\n".join(recent_logs)
            if "Failed to start service" in joined_recent or "mounter auto-mount" in joined_recent:
                print("\n⚠️  [自愈] 检测到真机 DeveloperDiskImage 未挂载导致服务启动失败，正在执行自动挂载修复...")
                ensure_developer_disk_mounted(target_udid=target_udid, force=True)
            elif "DTXNsError" in joined_recent or "Failed to launch process" in joined_recent:
                print("\n❌ [签名/信任异常] iOS 拒绝启动 WebDriverAgentRunner (code 2 / Security)：")
                print("    1. 个人免费 Apple ID 签名的 WDA 证书已满 7 天过期，请重新签名安装 WDA IPA；")
                print("    2. 或前往 iPhone【设置 -> 通用 -> VPN 与设备管理】点击开发者证书并【信任/验证应用】；")
                print("    3. 请确认 iPhone 屏幕处于解锁亮屏状态。")
            else:
                print(f"\n⚠️  [警告] WDA 守护进程退出 (退出码: {exit_code}, 存活: {uptime:.1f}s)，可能原因：")
                print("    1. 手机屏幕自动锁定/休眠（导致 iOS 系统挂起或终止调试 Runner）；")
                print("    2. 其他工具（如 Appium Inspector / 投屏）并发抢占了 iOS 17+ 独占 userspace 隧道；")
                print("    3. USB 数据线连接出现瞬时断开或供电不足。")
                if consecutive_fast_exits >= 3 and "disconnected before the test plan finished" in joined_recent:
                    print(
                        f"    💡 [高频断连提醒] 已连续 {consecutive_fast_exits} 次短时断连："
                        "请检查 iPhone【自动锁定】是否设为【永不】，并关闭空闲的 Appium Inspector / 重复投屏窗口。"
                    )
                if recent_logs:
                    print("    --- 诊断详情 (最后几行日志) ---")
                    for err_line in list(recent_logs)[-3:]:
                        print(f"    | {err_line}")
                    print("    -----------------------------")
            recent_logs.clear()

        backoff_idx = min(max(0, consecutive_fast_exits - 1), len(backoff_schedule) - 1) if consecutive_fast_exits > 0 else 0
        retry_delay = backoff_schedule[backoff_idx]
        print(f"  🔄 [Watchdog] 看门狗正在 {retry_delay:.0f} 秒后自动重新拉起 WDA 守护进程...\n")
        _interruptible_sleep(retry_delay)


if __name__ == "__main__":
    main()

