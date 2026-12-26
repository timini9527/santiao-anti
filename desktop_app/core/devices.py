# -*- coding: utf-8 -*-
"""桌面端跨平台设备探测与 Appium 服务管理模块。"""
import asyncio
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import urllib.request
from typing import Any, Dict, List, Tuple

logger = logging.getLogger("desktop_app")


def get_local_ip() -> str:
    """动态获取本机当前局域网有效 IP（自适应 192.168.*、10.*、172.* 等网段）。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass

    # 备用方案：通过 socket 获取本机 IP 列表进行过滤
    try:
        hostname = socket.gethostname()
        ip_list = socket.gethostbyname_ex(hostname)[2]
        for ip in ip_list:
            if not ip.startswith("127.") and not ip.startswith("169.254.") and not ip.endswith(".1"):
                return ip
    except Exception:
        pass

    return "127.0.0.1"


def detect_appium_status(port: int = 4723) -> str:
    """探测本地 Appium 服务是否可用，成功返回 `{local_ip}:{port}`，失败返回空字符串。"""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/status")
        with urllib.request.urlopen(req, timeout=1) as response:
            if response.status == 200:
                local_ip = get_local_ip()
                return f"{local_ip}:{port}"
    except Exception:
        pass
    return ""


def detect_raw_connected_devices() -> List[Tuple[str, str, bool]]:
    """探测当前连接的移动设备（Android ADB / HarmonyOS HDC / iOS），返回 [(udid, platform, is_real)]。"""
    raw_devices: List[Tuple[str, str, bool]] = []
    no_window = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

    # 动态感知系统或 SDK 安装目录中的 adb / hdc / ios 工具链
    toolchain: Dict[str, Any] = {}
    try:
        from desktop_app.core.path_resolver import SmartPathResolver

        toolchain = SmartPathResolver.discover_mobile_toolchain()
    except Exception:
        pass
    adb_bin = toolchain.get("adb") or shutil.which("adb") or "adb"
    hdc_bin = toolchain.get("hdc") or shutil.which("hdc") or "hdc"

    # 1. 使用 adb 探测安卓设备（若 5037 守护进程未启动则先静默预热 start-server）
    try:
        adb_ready = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.03)
                adb_ready = s.connect_ex(("127.0.0.1", 5037)) == 0
        except Exception:
            pass
        if not adb_ready and (os.path.isfile(adb_bin) or shutil.which(adb_bin)):
            try:
                subprocess.run(
                    [adb_bin, "start-server"],
                    capture_output=True,
                    timeout=8,
                    creationflags=no_window,
                )
            except Exception as e:
                logger.debug(f"ADB start-server 预热异常: {e}")

        out = subprocess.check_output([adb_bin, "devices"], timeout=4, creationflags=no_window).decode(
            "utf-8", errors="ignore"
        )
        for line in out.strip().split("\n")[1:]:
            if "\tdevice" in line:
                udid = line.split("\t")[0].strip()
                if udid:
                    is_real = not (udid.startswith("emulator-") or "127.0.0.1" in udid or "localhost" in udid)
                    raw_devices.append((udid, "Android", is_real))
    except Exception as e:
        logger.warning(f"ADB 设备探测异常: {e}")

    # 2. 使用 hdc 探测鸿蒙设备
    try:
        out = subprocess.check_output([hdc_bin, "list", "targets"], timeout=5, creationflags=no_window).decode(
            "utf-8", errors="ignore"
        )
        for line in out.strip().split("\n"):
            line_str = line.strip()
            if (
                line_str
                and "Empty" not in line_str
                and "Error" not in line_str
                and "not found" not in line_str
                and "fail" not in line_str.lower()
            ):
                raw_devices.append((line_str, "HarmonyOS", True))
    except Exception as e:
        logger.warning(f"HDC 设备探测异常: {e}")

    # 3. 探测 iOS 设备（内嵌 tidevice -> 内嵌 pymobiledevice3 -> 外部 CLI -> macOS 原生 USB 总线 -> xcrun）
    ios_udids_seen = set()

    # 3.1 首选：内嵌 tidevice._usbmux 直连 usbmuxd 探测（仅保留 USB 直连，过滤局域网 Wi-Fi 广播设备）
    try:
        from tidevice._usbmux import Usbmux

        for dev in Usbmux().device_list():
            conn_type = str(getattr(dev, "conn_type", "") or "").lower()
            if conn_type and conn_type != "usb":
                continue
            udid = getattr(dev, "udid", "").strip()
            if udid and udid not in ios_udids_seen:
                ios_udids_seen.add(udid)
                raw_devices.append((udid, "iOS", True))
    except Exception as e:
        logger.warning(f"内嵌 tidevice.Usbmux iOS 设备探测异常: {e}")

    # 3.2 次选：内嵌 pymobiledevice3.usbmux 探测（兼容新版 async list_devices 协程，仅保留 USB 直连）
    if not ios_udids_seen:
        try:
            from pymobiledevice3 import usbmux as pmd_usbmux

            raw_res = pmd_usbmux.list_devices()
            pmd_devs = asyncio.run(raw_res) if asyncio.iscoroutine(raw_res) else raw_res
            for dev in pmd_devs or []:
                if str(getattr(dev, "connection_type", "") or "").upper() != "USB":
                    continue
                udid = getattr(dev, "serial", "").strip()
                if udid and udid not in ios_udids_seen:
                    ios_udids_seen.add(udid)
                    raw_devices.append((udid, "iOS", True))
        except Exception as e:
            logger.warning(f"内嵌 pymobiledevice3 iOS 设备探测异常: {e}")

    # 3.3 备选：内置 --internal-tidevice / 外部 tidevice / idevice_id CLI 探测（仅 USB）
    if not ios_udids_seen:
        td_cmd = None
        if getattr(sys, "frozen", False):
            td_cmd = [sys.executable, "--internal-tidevice", "list", "--usb"]
        else:
            tidevice_bin = toolchain.get("tidevice") or shutil.which("tidevice")
            if tidevice_bin:
                td_cmd = [tidevice_bin, "list", "--usb"]
        if td_cmd:
            try:
                out = subprocess.check_output(td_cmd, timeout=4, creationflags=no_window).decode(
                    "utf-8", errors="ignore"
                )
                for line in out.strip().split("\n"):
                    parts = line.split()
                    if parts and "udid" not in parts[0].lower():
                        if parts[-1].lower() in ("network", "wifi"):
                            continue
                        udid = parts[0].strip()
                        if (
                            len(udid) >= 20
                            and all(c in "0123456789abcdefABCDEF-" for c in udid)
                            and udid not in ios_udids_seen
                        ):
                            ios_udids_seen.add(udid)
                            raw_devices.append((udid, "iOS", True))
            except Exception as e:
                logger.warning(f"tidevice CLI iOS 设备探测异常: {e}")

    # 3.3.5 Windows 原生 USB PnP 注册表兜底（VID_05AC&PID_12A8，强校验 DN_STARTED 仅保留在线节点）
    if not ios_udids_seen and sys.platform == "win32":
        try:
            import ctypes
            import winreg
            from ctypes import wintypes

            cfgmgr32 = ctypes.windll.cfgmgr32
            dn_started = 0x00000008
            base_key = r"SYSTEM\CurrentControlSet\Enum\USB\VID_05AC" + "&PID_12A8"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key) as k:
                idx = 0
                while True:
                    try:
                        sub = winreg.EnumKey(k, idx)
                        idx += 1
                    except OSError:
                        break
                    raw_id = sub.strip()
                    devnode = wintypes.DWORD()
                    status = wintypes.DWORD()
                    problem = wintypes.DWORD()
                    instance_id = f"USB\\VID_05AC&PID_12A8\\{raw_id}"
                    if cfgmgr32.CM_Locate_DevNodeW(ctypes.byref(devnode), instance_id, 0) != 0:
                        continue
                    if (
                        cfgmgr32.CM_Get_DevNode_Status(ctypes.byref(status), ctypes.byref(problem), devnode, 0) != 0
                        or not (status.value & dn_started)
                        or problem.value != 0
                    ):
                        continue
                    udid = f"{raw_id[:8]}-{raw_id[8:]}" if len(raw_id) == 24 and "-" not in raw_id else raw_id
                    if len(udid) >= 20 and udid not in ios_udids_seen:
                        ios_udids_seen.add(udid)
                        raw_devices.append((udid, "iOS", True))
        except Exception as e:
            logger.warning(f"Win32 PnP iOS 设备探测异常: {e}")

    if not ios_udids_seen:
        idevice_bin = toolchain.get("idevice_id") or shutil.which("idevice_id")
        if idevice_bin:
            try:
                out = subprocess.check_output([idevice_bin, "-l"], timeout=4, creationflags=no_window).decode(
                    "utf-8", errors="ignore"
                )
                for line in out.strip().splitlines():
                    udid = line.strip()
                    if (
                        len(udid) >= 24
                        and all(c in "0123456789abcdefABCDEF-" for c in udid)
                        and udid not in ios_udids_seen
                    ):
                        ios_udids_seen.add(udid)
                        raw_devices.append((udid, "iOS", True))
            except Exception as e:
                logger.warning(f"idevice_id iOS 设备探测异常: {e}")

    # 3.4 macOS 原生兜底：system_profiler SPUSBDataType
    if not ios_udids_seen and sys.platform == "darwin":
        try:
            out = subprocess.check_output(["system_profiler", "SPUSBDataType"], timeout=5).decode(
                "utf-8", errors="ignore"
            )
            current_is_ios = False
            for line in out.splitlines():
                stripped = line.strip()
                if stripped.startswith(("iPhone:", "iPad:")):
                    current_is_ios = True
                elif stripped.endswith(":") and not stripped.startswith(
                    ("Serial Number:", "Vendor ID:", "Product ID:")
                ):
                    if "Apple" not in stripped:
                        current_is_ios = False
                elif current_is_ios and stripped.startswith("Serial Number:"):
                    serial = stripped.split(":", 1)[1].strip()
                    if len(serial) == 24 and all(c in "0123456789abcdefABCDEF" for c in serial):
                        udid = f"{serial[:8]}-{serial[8:]}"
                    elif len(serial) >= 24 and all(c in "0123456789abcdefABCDEF-" for c in serial):
                        udid = serial
                    else:
                        udid = ""
                    if udid and udid not in ios_udids_seen:
                        ios_udids_seen.add(udid)
                        raw_devices.append((udid, "iOS", True))
                    current_is_ios = False
        except Exception as e:
            logger.warning(f"system_profiler iOS 设备探测异常: {e}")

    # 3.5 macOS 最终兜底：xcrun xctrace list devices
    if not ios_udids_seen and sys.platform == "darwin":
        xcrun_bin = toolchain.get("xcrun") or shutil.which("xcrun")
        if xcrun_bin:
            try:
                out = subprocess.check_output([xcrun_bin, "xctrace", "list", "devices"], timeout=12).decode(
                    "utf-8", errors="ignore"
                )
                in_devices_section = False
                for line in out.splitlines():
                    if "== Devices ==" in line:
                        in_devices_section = True
                        continue
                    if "== Simulators ==" in line:
                        break
                    if in_devices_section and "(" in line and ")" in line:
                        match = re.search(r"\(([0-9a-fA-F\-]{24,})\)", line)
                        if match:
                            udid = match.group(1).strip()
                            if udid not in ios_udids_seen:
                                ios_udids_seen.add(udid)
                                raw_devices.append((udid, "iOS", True))
            except Exception as e:
                logger.warning(f"xcrun iOS 设备探测异常: {e}")

    return raw_devices


def detect_device_details() -> Dict[str, Any]:
    """获取详细的设备列表及 USB 物理真机/模拟器分类信息。"""
    raw_devices = detect_raw_connected_devices()

    real_devices: List[str] = []
    emulator_devices: List[str] = []
    all_devices: List[str] = []
    device_items: List[Dict[str, Any]] = []

    for udid, platform, is_real in raw_devices:
        all_devices.append(udid)
        if is_real:
            real_devices.append(udid)
            desc = f"USB真机 ({platform})"
        else:
            emulator_devices.append(udid)
            desc = f"模拟器 ({platform})"

        device_items.append(
            {
                "udid": udid,
                "desc": desc,
                "is_real": is_real,
                "platform": platform,
            }
        )

    return {
        "real_devices": real_devices,
        "emulator_devices": emulator_devices,
        "all_devices": all_devices,
        "device_items": device_items,
    }
