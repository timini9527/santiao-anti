"""HarmonyOS NEXT 驱动构建模块：负责 appium-harmonyos-driver 建连、服务探活与 uitest 通道预热。"""
import copy
import os
import time
import urllib.request
from typing import Any
from urllib.parse import urlparse
from appium import webdriver
from appium.options.common.base import AppiumOptions
from appium.webdriver.client_config import AppiumClientConfig
from core.logger_utils import logger, LogIcon


def create_harmony_driver(
    device_key: str,
    device_config: dict[str, Any],
    common_caps: dict[str, Any],
    current_env: str,
) -> webdriver.Remote:
    """构建 HarmonyOS NEXT 驱动实例（基于 appium-harmonyos-driver，含连接探活与 uitest 通道预热）。"""
    desired_caps = copy.deepcopy(common_caps)
    desired_caps.update(device_config)

    # 标准化 Appium 2.x W3C 规范 Capabilities 映射
    desired_caps["platformName"] = "HarmonyOS"
    desired_caps["appium:automationName"] = "harmonyos"

    # 双向兼容 bundleName / appPackage 与 abilityName / appActivity（同时支持 appium: 前缀键）
    pkg = (
        desired_caps.get("appPackage")
        or desired_caps.get("appium:appPackage")
        or desired_caps.get("bundleName")
        or desired_caps.get("appium:bundleName")
    )
    act = (
        desired_caps.get("appActivity")
        or desired_caps.get("appium:appActivity")
        or desired_caps.get("abilityName")
        or desired_caps.get("appium:abilityName")
    )
    if pkg:
        desired_caps["appium:appPackage"] = pkg
        desired_caps["appium:bundleName"] = pkg
    if act:
        desired_caps["appium:appActivity"] = act
        desired_caps["appium:abilityName"] = act

    initial_udid = desired_caps.get("udid") or desired_caps.get("appium:udid")
    if initial_udid:
        desired_caps["appium:udid"] = initial_udid
        desired_caps["udid"] = initial_udid

    desired_caps.setdefault("appium:newCommandTimeout", 120)
    desired_caps.setdefault("appium:noReset", True)
    desired_caps.setdefault("appium:skipHilogCapture", True)
    # 覆盖 hypium-driver 默认 4000ms 单元素隐式等待，将超时轮询权交回 Python WebDriverWait
    desired_caps.setdefault("appium:implicitWaitTime", 500)

    # 支持环境变量动态覆盖（控制台优先，留空自动回退 devices.yaml，支持三设备独立配置）
    env_udid = os.environ.get("REMOTE_UDID")
    env_udid2 = os.environ.get("REMOTE_UDID2")
    env_udid3 = os.environ.get("REMOTE_UDID3")
    env_appium = os.environ.get("REMOTE_APPIUM_URL") or os.environ.get("REMOTE_APPIUM")
    env_appium2 = os.environ.get("REMOTE_APPIUM_URL2") or os.environ.get("REMOTE_APPIUM2")
    env_appium3 = os.environ.get("REMOTE_APPIUM_URL3") or os.environ.get("REMOTE_APPIUM3")

    key_lower = device_key.lower()
    if "sender" in key_lower:
        if env_udid and env_udid.strip():
            desired_caps["appium:udid"] = env_udid.strip()
            desired_caps["udid"] = env_udid.strip()
    elif "receiver" in key_lower:
        if env_udid2 and env_udid2.strip():
            desired_caps["appium:udid"] = env_udid2.strip()
            desired_caps["udid"] = env_udid2.strip()
    elif "device3" in key_lower:
        if env_udid3 and env_udid3.strip():
            desired_caps["appium:udid"] = env_udid3.strip()
            desired_caps["udid"] = env_udid3.strip()

    # 提取 Appium Server 物理连接地址
    appium_url = device_config.get("appiumServerUrl", "http://127.0.0.1:4723")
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
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 环境变量覆盖鸿蒙 {device_key} Appium 地址为: {appium_url}")

    # 快速网络探测（3 秒超时），防止 Appium 服务未启动时挂起
    try:
        parsed_url = urlparse(appium_url)
        probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/status"
        if "/wd/hub" in parsed_url.path:
            probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/wd/hub/status"
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 正在对鸿蒙 Appium 进行连接探测: {probe_url}")
        req = urllib.request.Request(probe_url)
        with urllib.request.urlopen(req, timeout=3.0):
            pass
    except Exception as e:
        raise ConnectionError(
            f"\n🔴 [DriverFactory] 无法连接到鸿蒙指定的 Appium 服务器: {appium_url}\n"
            f"请检查:\n"
            f"1. 该 IP 和端口的 Appium 服务是否已启动？\n"
            f"2. 确认已安装并启用 harmonyos 驱动: `appium driver list`\n"
            f"3. 如果是多端并发，请确保不同设备监听在不同端口 (如 4723 / 4725)\n"
            f"探测失败原因: {e}\n"
        )

    options = AppiumOptions().load_capabilities(desired_caps)

    logger.info(
        f"{LogIcon.SETUP} [DriverFactory] 构建 appium-harmonyos-driver 驱动实例: {device_key} | "
        f"UDID: {desired_caps.get('udid')} | Appium URL: {appium_url}"
    )
    appium_http_timeout = 95
    client_config = AppiumClientConfig(
        remote_server_addr=appium_url,
        timeout=appium_http_timeout,
    )
    driver = webdriver.Remote(
        command_executor=appium_url,
        options=options,
        client_config=client_config,
    )
    driver.implicitly_wait(0)

    # 预热 hypium-driver 的 initAgent() 懒加载通道（uitest 守护检查 + hdc fport），避免冷启动耗时落到首条业务定位
    warmup_start = time.monotonic()
    try:
        driver._cached_window_size = driver.get_window_size()
        logger.info(
            f"{LogIcon.SUCCESS} [DriverFactory] 鸿蒙 uitest 通道预热完成 "
            f"(耗时: {time.monotonic() - warmup_start:.2f}s)"
        )
    except Exception as warmup_err:
        logger.warning(
            f"{LogIcon.WARN} [DriverFactory] 鸿蒙 uitest 通道预热异常 (不阻断建连): {warmup_err}"
        )

    driver._factory_device_key = device_key
    driver._factory_appium_url = appium_url
    driver._factory_udid = desired_caps.get("appium:udid") or desired_caps.get("udid")
    driver._factory_env = current_env
    driver._factory_app_package = str(pkg or "")
    driver._factory_app_activity = str(act or "")
    driver._platform_name = "harmonyos"
    return driver
