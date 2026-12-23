"""iOS (XCUITest) 驱动构建模块：负责 WDA 端口联动探活、运行时提速配置与元素 rect 缓存拦截。"""
import copy
import os
import time
import urllib.request
from typing import Any
from urllib.parse import urlparse
from appium import webdriver
from appium.options.ios import XCUITestOptions
from appium.webdriver.client_config import AppiumClientConfig
from core.logger_utils import logger, LogIcon


def create_ios_driver(
    device_key: str,
    actual_key: str,
    device_config: dict[str, Any],
    common_caps: dict[str, Any],
    current_env: str,
) -> webdriver.Remote:
    """构建 iOS XCUITest 驱动实例（含 WDA 端口联动探活、运行时提速 Settings 下发与 rect 缓存拦截）。"""
    desired_caps = copy.deepcopy(common_caps)
    desired_caps.update(device_config)

    # 1. W3C Appium 2.x 标准 Capability 前缀规范化（先归一化再应用动态覆盖，消除带/不带 appium: 双键顺序覆写隐患）
    standard_w3c_keys = {"platformName", "browserName", "acceptInsecureCerts"}
    normalized_caps: dict[str, Any] = {}
    for k, v in desired_caps.items():
        if k == "appium:platformName":
            continue
        if k in standard_w3c_keys or k.startswith("appium:"):
            normalized_caps[k] = v
        else:
            normalized_caps[f"appium:{k}"] = v
    normalized_caps["platformName"] = "iOS"
    normalized_caps["appium:automationName"] = "XCUITest"

    # 2. 支持环境变量动态覆盖（控制台优先，留空自动回退 devices.yaml，支持三设备独立配置）
    env_udid = os.environ.get("REMOTE_UDID")
    env_udid2 = os.environ.get("REMOTE_UDID2")
    env_udid3 = os.environ.get("REMOTE_UDID3")
    env_appium = os.environ.get("REMOTE_APPIUM_URL") or os.environ.get("REMOTE_APPIUM")
    env_appium2 = os.environ.get("REMOTE_APPIUM_URL2") or os.environ.get("REMOTE_APPIUM2")
    env_appium3 = os.environ.get("REMOTE_APPIUM_URL3") or os.environ.get("REMOTE_APPIUM3")

    key_lower = device_key.lower()
    if "sender" in key_lower:
        if env_udid and env_udid.strip():
            normalized_caps["appium:udid"] = env_udid.strip()
    elif "receiver" in key_lower:
        if env_udid2 and env_udid2.strip():
            normalized_caps["appium:udid"] = env_udid2.strip()
    elif "device3" in key_lower:
        if env_udid3 and env_udid3.strip():
            normalized_caps["appium:udid"] = env_udid3.strip()

    # 3. 端口与 WDA 地址自适应联动 (多机并发隔离核心：支持 ios_sender=8100, ios_receiver=8101)
    wda_port = int(normalized_caps.get("appium:wdaLocalPort") or 8100)
    normalized_caps["appium:wdaLocalPort"] = wda_port

    # 若配置了 webDriverAgentUrl，自动保持与当前设备 wdaLocalPort 严格同源
    if "appium:webDriverAgentUrl" in normalized_caps:
        normalized_caps["appium:webDriverAgentUrl"] = f"http://127.0.0.1:{wda_port}"

    # 3. 本地 WDA 守护服务轻量前置探活 (Fail-Fast 友好自诊断)
    try:
        probe_req = urllib.request.Request(f"http://127.0.0.1:{wda_port}/status", method="GET")
        with urllib.request.urlopen(probe_req, timeout=1.5) as probe_resp:
            if probe_resp.status == 200:
                logger.info(f"{LogIcon.SUCCESS} [DriverFactory] iOS WDA 服务在线探活成功 (端口: {wda_port})")
    except Exception as probe_err:
        logger.warning(
            f"{LogIcon.WARN} [DriverFactory] 检测到本地 iOS WDA 服务未在 127.0.0.1:{wda_port} 响应: {probe_err}。"
            f" 若启动失败，请检查是否已在宿主机运行 scripts/start_ios_wda.bat 开启 WDA 守护与端口转发。"
        )

    options = XCUITestOptions().load_capabilities(normalized_caps)
    appium_url = device_config.get("appiumServerUrl", "http://127.0.0.1:4725")
    target_appium = (
        env_appium
        if "sender" in key_lower
        else (env_appium2 if "receiver" in key_lower else (env_appium3 if "device3" in key_lower else None))
    )
    if target_appium and target_appium.strip():
        if not target_appium.startswith("http"):
            target_appium = f"http://{target_appium}"
        appium_url = target_appium
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 环境变量覆盖 iOS {device_key} Appium 地址为: {appium_url}")

    # 4. Appium Server 快速连接探测（3 秒超时），避免服务未启动时挂起 95 秒
    try:
        parsed_url = urlparse(appium_url)
        probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/status"
        if "/wd/hub" in parsed_url.path:
            probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/wd/hub/status"
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 正在对 iOS Appium 进行连接探测: {probe_url}")
        with urllib.request.urlopen(urllib.request.Request(probe_url), timeout=3.0):
            pass
    except Exception as e:
        raise ConnectionError(
            f"\n🔴 [DriverFactory] 无法连接到 iOS 指定的 Appium 服务器: {appium_url}\n"
            f"请检查该端口的 Appium 服务是否已启动并启用 xcuitest 驱动。\n"
            f"探测失败原因: {e}\n"
        )

    logger.info(f"{LogIcon.SETUP} [DriverFactory] 识别到 iOS 平台设备 ({actual_key})，构建 XCUITest 驱动实例")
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

    # 核心提速：显式下发 WDA 16.x 真实生效的运行时 Settings（与 devices.yaml 双重保障）
    try:
        driver.update_settings({
            "waitForIdleTimeout": 0,
            "animationCoolOffTimeout": 0,
            "useFirstMatch": True,
            "snapshotMaxDepth": 30,
            "snapshotMaxChildren": 60,
            "boundElementsByIndex": True,
            "shouldUseCompactResponses": False,
            "elementResponseAttributes": "rect,text",
        })
    except Exception as settings_err:
        logger.warning(f"{LogIcon.WARN} [DriverFactory] 下发 iOS WDA 运行时提速设置失败: {settings_err}")

    # 拦截 iOS findElement 响应中的附带 rect/text 并缓存到 WebElement，供点击免二次快照与文本 0ms 读取
    _orig_unwrap = driver._unwrap_value

    def _unwrap_with_ios_rect(value: Any) -> Any:
        """Selenium execute() 自动回调钩子：截留 WDA 随元素返回的 rect/text 并挂到 WebElement 缓存属性。"""
        if isinstance(value, dict) and "element-6066-11e4-a52e-4f735466cecf" in value:
            rect = value.get("rect")
            text_val = value.get("text")
            el = driver.create_web_element(value["element-6066-11e4-a52e-4f735466cecf"])
            now_ts = time.monotonic()
            if isinstance(rect, dict):
                el._ios_cached_rect = rect
                el._ios_cached_rect_ts = now_ts
            if "text" in value:
                # 区分 None(未缓存/写后已失效) 与 ""(WDA 实时确认 value/label 均为空)，避免非字符串值(如 1/0)被误存为空串
                el._ios_cached_text = "" if text_val is None else str(text_val)
                el._ios_cached_text_ts = now_ts
            return el
        return _orig_unwrap(value)

    driver._unwrap_value = _unwrap_with_ios_rect
    driver._factory_device_key = device_key
    driver._factory_appium_url = appium_url
    driver._factory_udid = normalized_caps.get("appium:udid")
    driver._factory_env = current_env
    driver._factory_app_package = str(normalized_caps.get("appium:bundleId") or "")
    driver._platform_name = "ios"
    return driver
