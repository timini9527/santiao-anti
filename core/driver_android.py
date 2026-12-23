"""Android (UiAutomator2) 驱动构建模块：负责并发安全 systemPort 分配、ADB 残留清理与会话建连。"""
import copy
import json
import os
import socket
import subprocess
import threading
import urllib.request
from typing import Any
from urllib.parse import urlparse
from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.client_config import AppiumClientConfig
from core.logger_utils import logger, LogIcon

# 多设备并发拉起时的 systemPort 分配互斥锁与设备预占表，防止并发抢占同一端口
_PORT_LOCK: threading.Lock = threading.Lock()
_DEVICE_RESERVED_PORT: dict[str, int] = {}


def allocate_free_system_port(preferred_port: int, device_slot: str) -> int:
    """
    并发安全分配空闲的 Android UiAutomator2 systemPort：
    1. 优先复用设备自身在 devices.yaml 中配置的 preferred_port；
    2. 排除已被其他设备并发预占的端口及系统正占用的端口（含 TIME_WAIT）；
    3. 若首选端口不可用，则在 [preferred_port, 8260) 与 [8200, preferred_port) 内顺次探活并登记预占。
    """
    with _PORT_LOCK:
        # 同一设备重建会话时先释放其旧预占记录
        _DEVICE_RESERVED_PORT.pop(device_slot, None)
        reserved_by_others = set(_DEVICE_RESERVED_PORT.values())

        in_use_ports: set[int] = set()
        use_psutil = False
        try:
            import psutil

            for conn in psutil.net_connections(kind="inet"):
                if conn.laddr:
                    in_use_ports.add(conn.laddr.port)
            use_psutil = True
        except (ImportError, Exception):
            use_psutil = False

        def _is_port_free(port: int) -> bool:
            """校验端口未被其他设备预占且本机未监听/占用。"""
            if port in reserved_by_others:
                return False
            if use_psutil:
                return port not in in_use_ports
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                try:
                    s.bind(("127.0.0.1", port))
                    return True
                except OSError:
                    return False

        candidates = [preferred_port]
        candidates.extend(
            p for p in range(preferred_port + 1, max(preferred_port + 40, 8260)) if p != preferred_port
        )
        candidates.extend(p for p in range(8200, preferred_port) if p not in candidates)

        for port in candidates:
            if _is_port_free(port):
                _DEVICE_RESERVED_PORT[device_slot] = port
                return port

        _DEVICE_RESERVED_PORT[device_slot] = preferred_port
        return preferred_port


def create_android_driver(
    device_key: str,
    actual_key: str,
    device_config: dict[str, Any],
    common_caps: dict[str, Any],
    current_env: str,
) -> webdriver.Remote:
    """构建 Android UiAutomator2 驱动实例（含动态端口分配、ADB 残留清理、环境变量覆盖与服务探活）。"""
    desired_caps = copy.deepcopy(common_caps)
    desired_caps.update(device_config)

    # 先应用环境变量与 Web 回执动态覆盖（控制台优先，留空自动回退 devices.yaml），确保后续清理与端口分配作用于最终真机
    env_udid = os.environ.get("REMOTE_UDID")
    env_udid2 = os.environ.get("REMOTE_UDID2")
    env_udid3 = os.environ.get("REMOTE_UDID3")
    env_appium = os.environ.get("REMOTE_APPIUM_URL") or os.environ.get("REMOTE_APPIUM")
    env_appium2 = os.environ.get("REMOTE_APPIUM_URL2") or os.environ.get("REMOTE_APPIUM2")
    env_appium3 = os.environ.get("REMOTE_APPIUM_URL3") or os.environ.get("REMOTE_APPIUM3")
    logger.info(
        f"{LogIcon.SETUP} [DriverFactory] 环境变量动态覆盖："
        f"UDID1={env_udid}, UDID2={env_udid2}, UDID3={env_udid3}, "
        f"Appium1={env_appium}, Appium2={env_appium2}, Appium3={env_appium3}"
    )

    # 1. 覆盖 UDID（同时清理可能存在的 appium:udid，防止 W3C 合并时旧键反覆写）
    key_lower = device_key.lower()
    if "sender" in key_lower:
        if env_udid and env_udid.strip():
            desired_caps.pop("appium:udid", None)
            desired_caps["udid"] = env_udid.strip()
    elif "receiver" in key_lower:
        if env_udid2 and env_udid2.strip():
            desired_caps.pop("appium:udid", None)
            desired_caps["udid"] = env_udid2.strip()
            logger.info(f"{LogIcon.SETUP} [DriverFactory] 使用 REMOTE_UDID2 覆盖 receiver 设备的 UDID: {env_udid2.strip()}")
        else:
            receipt_str = os.environ.get("WEB_RECEIPT_DATA")
            if receipt_str:
                try:
                    web_receipt = json.loads(receipt_str)
                    receipt_udid = web_receipt.get("设备1")
                    if receipt_udid and receipt_udid.strip():
                        desired_caps.pop("appium:udid", None)
                        desired_caps["udid"] = receipt_udid.strip()
                        logger.info(
                            f"{LogIcon.SETUP} [DriverFactory] 从 Web 回执中成功提取 '设备1' "
                            f"覆盖 receiver 设备的 UDID: {receipt_udid.strip()}"
                        )
                except Exception as e:
                    logger.warning(f"{LogIcon.WARN} [DriverFactory] 解析 WEB_RECEIPT_DATA 动态覆盖设备异常: {e}")
    elif "device3" in key_lower:
        if env_udid3 and env_udid3.strip():
            desired_caps.pop("appium:udid", None)
            desired_caps["udid"] = env_udid3.strip()

    # 2. 动态分配 free systemPort（线程互斥 + 优先尊重设备配置端口，解决并发抢占与 TIME_WAIT）
    system_port = desired_caps.get("systemPort") or desired_caps.get("appium:systemPort")
    if system_port:
        preferred_port = int(system_port)

        # 先清理最终目标真机的原始配置端口与设备端残留，避免异常退出后老 forward 与 uiautomator2 server 占位
        target_udid = desired_caps.get("udid") or desired_caps.get("appium:udid")
        try:
            forward_command = ["adb"]
            if target_udid:
                forward_command.extend(["-s", target_udid])
            forward_command.extend(["forward", "--remove", f"tcp:{preferred_port}"])
            subprocess.run(forward_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            logger.info(f"{LogIcon.SETUP} [DriverFactory] 已清理原始配置端口的 adb 转发规则: tcp:{preferred_port}")
            if target_udid:
                subprocess.run(
                    ["adb", "-s", target_udid, "shell", "am", "force-stop", "io.appium.uiautomator2.server"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
                subprocess.run(
                    ["adb", "-s", target_udid, "shell", "am", "force-stop", "io.appium.uiautomator2.server.test"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
                # 同步清理真机元素检视器/uiautomator2 残留的 u2.jar 守护进程，防止独占系统唯一 UiAutomation 句柄
                subprocess.run(
                    ["adb", "-s", target_udid, "shell", "pkill", "-f", "com.wetest.uia2.Main"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
                logger.info(
                    f"{LogIcon.SETUP} [DriverFactory] 已强杀手机端残留的 UiAutomator2 / uia2 进程 (设备: {target_udid})"
                )
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} [DriverFactory] 清理原始端口残留异常: {e}")

        free_port = allocate_free_system_port(preferred_port, actual_key)
        desired_caps.pop("appium:systemPort", None)
        desired_caps["systemPort"] = free_port
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 动态分配 systemPort: {free_port} (原始配置: {preferred_port})")

    # 3. 覆盖 Appium Server 物理连接地址
    appium_url = device_config.get("appiumServerUrl", "http://localhost:4723/wd/hub")
    target_appium = None
    if "sender" in key_lower:
        target_appium = env_appium
    elif "receiver" in key_lower:
        target_appium = env_appium2
    elif "device3" in key_lower:
        target_appium = env_appium3

    if target_appium and target_appium.strip():
        if not target_appium.startswith("http"):
            target_appium = f"http://{target_appium}"
        appium_url = target_appium
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 覆盖 {device_key} Appium 地址为: {appium_url}")

    options = UiAutomator2Options().load_capabilities(desired_caps)

    logger.debug(
        f"{LogIcon.FIND} \n{LogIcon.SETUP} [DriverFactory] 启动设备: {device_key} | \n"
        f"{LogIcon.FIND} UDID: {desired_caps.get('udid')} | \n"
        f"{LogIcon.FIND} Port: {desired_caps.get('systemPort')} | \n"
        f"{LogIcon.FIND} Appium Server URL: {appium_url}"
    )

    # 兜底清理新分配端口可能残留的 adb forward 规则
    system_port = desired_caps.get("systemPort") or desired_caps.get("appium:systemPort")
    if system_port:
        try:
            selected_udid = desired_caps.get("udid") or desired_caps.get("appium:udid")
            forward_command = ["adb"]
            if selected_udid:
                forward_command.extend(["-s", selected_udid])
            forward_command.extend(["forward", "--remove", f"tcp:{system_port}"])
            subprocess.run(forward_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            logger.info(f"{LogIcon.SETUP} [DriverFactory] 已清理新分配端口的 adb 转发规则: tcp:{system_port}")
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} [DriverFactory] 清理新分配端口 adb 转发异常: {e}")

    # 快速网络探测（3 秒超时），防止 Appium 未启动时连接挂起
    try:
        parsed_url = urlparse(appium_url)
        probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/status"
        if "/wd/hub" in parsed_url.path:
            probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/wd/hub/status"

        logger.info(f"{LogIcon.SETUP} [DriverFactory] 正在对 Appium 进行连接探测: {probe_url}")
        req = urllib.request.Request(probe_url)
        with urllib.request.urlopen(req, timeout=3.0):
            pass
    except Exception as e:
        raise ConnectionError(
            f"\n🔴 [DriverFactory] 无法连接到指定的 Appium 服务器: {appium_url}\n"
            f"请检查:\n"
            f"1. 该 IP 和端口的 Appium 服务是否已启动？\n"
            f"2. 如果是远程 Appium，请确认 Appium 启动参数是否包含了 `-a 0.0.0.0` (允许局域网访问) ?\n"
            f"3. 局域网防火墙是否开放了该端口？\n"
            f"探测失败原因: {e}\n"
        )

    appium_http_timeout = 95
    client_config = AppiumClientConfig(
        remote_server_addr=appium_url,
        timeout=appium_http_timeout,
    )

    logger.info(
        f"{LogIcon.WAIT} [DriverFactory] Appium客户端HTTP超时: "
        f"{LogIcon.WAIT} {appium_http_timeout}s"
    )
    driver = webdriver.Remote(
        command_executor=appium_url,
        options=options,
        client_config=client_config,
    )

    driver.implicitly_wait(0)
    driver._factory_device_key = device_key
    driver._factory_system_port = system_port
    driver._factory_appium_url = appium_url
    driver._factory_udid = desired_caps.get("udid") or desired_caps.get("appium:udid")
    driver._factory_env = current_env
    driver._factory_app_package = str(
        desired_caps.get("appium:appPackage") or desired_caps.get("appPackage") or ""
    )
    driver._factory_app_activity = str(
        desired_caps.get("appium:appActivity") or desired_caps.get("appActivity") or ""
    )
    driver._platform_name = "android"
    return driver
