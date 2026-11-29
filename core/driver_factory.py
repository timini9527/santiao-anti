import copy
import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
from typing import Any
from urllib.parse import urlparse
from appium import webdriver
from appium.webdriver.client_config import AppiumClientConfig
from appium.options.common.base import AppiumOptions
from appium.options.android import UiAutomator2Options
from appium.options.ios import XCUITestOptions
from selenium.common.exceptions import WebDriverException
from core.logger_utils import logger, LogIcon
from utils.file_reader.data_loader import load_yaml_data


class DriverFactory:
    # 多设备并发拉起时的 systemPort 分配互斥锁与设备预占表，防止并发抢占同一端口
    _PORT_LOCK: threading.Lock = threading.Lock()
    _DEVICE_RESERVED_PORT: dict[str, int] = {}

    @classmethod
    def _allocate_free_system_port(cls, preferred_port: int, device_slot: str) -> int:
        """
        并发安全分配空闲的 Android UiAutomator2 systemPort：
        1. 优先复用设备自身在 devices.yaml 中配置的 preferred_port；
        2. 排除已被其他设备并发预占的端口及系统正占用的端口（含 TIME_WAIT）；
        3. 若首选端口不可用，则在 [preferred_port, 8260) 与 [8200, preferred_port) 内顺次探活并登记预占。
        """
        with cls._PORT_LOCK:
            # 同一设备重建会话时先释放其旧预占记录
            cls._DEVICE_RESERVED_PORT.pop(device_slot, None)
            reserved_by_others = set(cls._DEVICE_RESERVED_PORT.values())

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
            candidates.extend(p for p in range(preferred_port + 1, max(preferred_port + 40, 8260)) if p != preferred_port)
            candidates.extend(p for p in range(8200, preferred_port) if p not in candidates)

            for port in candidates:
                if _is_port_free(port):
                    cls._DEVICE_RESERVED_PORT[device_slot] = port
                    return port

            cls._DEVICE_RESERVED_PORT[device_slot] = preferred_port
            return preferred_port

    @staticmethod
    def get_driver(device_key: str):
        return RecoverableDriver(device_key)

    @staticmethod
    def _create_driver(device_key: str):
        """
        工厂方法：根据 device_key ('sender' 或 'receiver') 创建驱动
        """
        # 1. 加载所有配置
        data = load_yaml_data("devices.yaml")

        # 2. 获取当前测试环境与设备配置集
        current_env = os.environ.get('ENV') or data.get('current_env', 'dev')
        logger.info(f"{LogIcon.ACTION} [DriverFactory] 当前测试环境: [{current_env}], 请求设备: [{device_key}]")

        env_config = data.get('devices', {}).get(current_env)
        if not env_config:
            raise ValueError(f"在 devices.yaml 的 devices 下找不到环境配置: {current_env}")

        clean_key = str(device_key).strip()
        actual_key = clean_key

        # 3. 平台智能路由与别名映射
        target_platform = (os.environ.get('PLATFORM') or data.get('current_platform') or 'android').strip().lower()

        # 规则 1：通用角色 (sender / receiver) 根据当前目标测试平台自动智能路由
        if clean_key in ('sender', 'receiver'):
            if target_platform in ('harmonyos', 'openharmony', 'hos'):
                target_key = f'harmony_{clean_key}'
                if target_key in env_config:
                    actual_key = target_key
                    logger.info(f"{LogIcon.SETUP} [DriverFactory] 当前测试平台为鸿蒙，通用角色 '{clean_key}' 智能路由至: '{actual_key}'")
            elif target_platform in ('ios', 'apple'):
                target_key = f'ios_{clean_key}'
                if target_key in env_config:
                    actual_key = target_key
                    logger.info(f"{LogIcon.SETUP} [DriverFactory] 当前测试平台为 iOS，通用角色 '{clean_key}' 智能路由至: '{actual_key}'")

        # 规则 2：显式端别名映射 (android_sender -> sender)
        elif clean_key == 'android_sender' and 'sender' in env_config:
            actual_key = 'sender'
        elif clean_key == 'android_receiver' and 'receiver' in env_config:
            actual_key = 'receiver'

        # 从当前环境中提取最终设备配置
        device_config = env_config.get(actual_key)
        if not device_config:
            raise ValueError(f"在 devices.yaml 的 '{current_env}' 环境下找不到设备配置: {clean_key} (最终路由: {actual_key})")

        # 4. 判定设备的真实所属平台（以设备自身配置的 platformName 为最高准则，支持异构三端多设备共存交互）
        raw_platform = str(device_config.get('platformName') or '').strip().lower()
        if not raw_platform:
            if 'harmony' in actual_key.lower():
                raw_platform = 'harmonyos'
            elif 'ios' in actual_key.lower():
                raw_platform = 'ios'
            else:
                raw_platform = 'android'

        from core.locator_manager import LocatorPlatformManager

        # =========================================================================
        # 🌐 平台一：鸿蒙原生环境 (基于标准 appium-harmonyos-driver)
        # =========================================================================
        if raw_platform in ('harmonyos', 'openharmony', 'hos'):
            LocatorPlatformManager.set_current_platform('harmonyos')
            harmony_common = data.get('harmony_app', {})
            desired_caps = copy.deepcopy(harmony_common)
            desired_caps.update(device_config)

            # 标准化 Appium 2.x W3C 规范 Capabilities 映射
            desired_caps['platformName'] = 'HarmonyOS'
            desired_caps['appium:automationName'] = 'harmonyos'

            # 双向兼容 bundleName / appPackage 与 abilityName / appActivity
            pkg = desired_caps.get('appPackage') or desired_caps.get('bundleName')
            act = desired_caps.get('appActivity') or desired_caps.get('abilityName')
            if pkg:
                desired_caps['appium:appPackage'] = pkg
                desired_caps['appium:bundleName'] = pkg
            if act:
                desired_caps['appium:appActivity'] = act
                desired_caps['appium:abilityName'] = act

            if 'udid' in desired_caps and desired_caps['udid']:
                desired_caps['appium:udid'] = desired_caps['udid']

            desired_caps.setdefault('appium:newCommandTimeout', 120)
            desired_caps.setdefault('appium:noReset', True)
            desired_caps.setdefault('appium:skipHilogCapture', True)
            # 覆盖 hypium-driver 默认 4000ms 单元素隐式等待，将超时轮询权交回 Python WebDriverWait
            desired_caps.setdefault('appium:implicitWaitTime', 500)

            # == 支持环境变量动态覆盖 (多设备并发支持) ==
            env_udid = os.environ.get("REMOTE_UDID")
            env_udid2 = os.environ.get("REMOTE_UDID2")
            env_appium = os.environ.get("REMOTE_APPIUM_URL")
            env_appium2 = os.environ.get("REMOTE_APPIUM_URL2")

            if 'sender' in device_key.lower():
                if env_udid and env_udid.strip():
                    desired_caps['appium:udid'] = env_udid.strip()
                    desired_caps['udid'] = env_udid.strip()
            elif 'receiver' in device_key.lower():
                if env_udid2 and env_udid2.strip():
                    desired_caps['appium:udid'] = env_udid2.strip()
                    desired_caps['udid'] = env_udid2.strip()

            # 提取 Appium Server 物理连接地址
            appium_url = device_config.get('appiumServerUrl', 'http://127.0.0.1:4723')
            target_appium = None
            if 'sender' in device_key.lower():
                target_appium = env_appium
            elif 'receiver' in device_key.lower():
                target_appium = env_appium2

            if target_appium and target_appium.strip():
                if not target_appium.startswith("http"):
                    target_appium = f"http://{target_appium}"
                appium_url = target_appium
                logger.info(f"{LogIcon.SETUP} [DriverFactory] 环境变量覆盖鸿蒙 {device_key} Appium 地址为: {appium_url}")

            # 💡 快速网络探测（3秒超时），防止 Appium 服务未启动时挂起
            try:
                parsed_url = urlparse(appium_url)
                probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/status"
                if "/wd/hub" in parsed_url.path:
                    probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/wd/hub/status"
                logger.info(f"{LogIcon.SETUP} [DriverFactory] 正在对鸿蒙 Appium 进行连接探测: {probe_url}")
                req = urllib.request.Request(probe_url)
                with urllib.request.urlopen(req, timeout=3.0) as resp:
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
            driver._factory_udid = desired_caps.get("udid")
            driver._factory_env = current_env
            driver._factory_app_package = str(pkg or "")
            driver._platform_name = "harmonyos"
            return driver

        # =========================================================================
        # 🌐 平台二：iOS 环境 (XCUITest)
        # =========================================================================
        if raw_platform in ('ios', 'apple'):
            LocatorPlatformManager.set_current_platform('ios')
            ios_common = data.get('ios_app', {})
            desired_caps = copy.deepcopy(ios_common)
            desired_caps.update(device_config)

            # 1. 端口与 WDA 地址自适应联动 (多机并发隔离核心：支持 ios_sender=8100, ios_receiver=8101)
            wda_port = int(
                desired_caps.get('wdaLocalPort')
                or desired_caps.get('appium:wdaLocalPort')
                or 8100
            )
            desired_caps['wdaLocalPort'] = wda_port
            desired_caps['appium:wdaLocalPort'] = wda_port

            # 若配置了 webDriverAgentUrl，自动保持与当前设备 wdaLocalPort 严格同源
            wda_url_key = 'appium:webDriverAgentUrl' if 'appium:webDriverAgentUrl' in desired_caps else 'webDriverAgentUrl'
            if wda_url_key in desired_caps:
                desired_caps['appium:webDriverAgentUrl'] = f"http://127.0.0.1:{wda_port}"

            # 2. W3C Appium 2.x 标准 Capability 前缀规范化
            standard_w3c_keys = {'platformName', 'browserName', 'acceptInsecureCerts'}
            normalized_caps: dict[str, Any] = {}
            for k, v in desired_caps.items():
                if k in standard_w3c_keys or k.startswith('appium:'):
                    normalized_caps[k] = v
                else:
                    normalized_caps[f'appium:{k}'] = v
            # 确保标准 platformName 为大写 iOS
            normalized_caps['platformName'] = 'iOS'
            normalized_caps['appium:automationName'] = 'XCUITest'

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
            appium_url = device_config.get('appiumServerUrl', 'http://127.0.0.1:4725')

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
                    "elementResponseAttributes": "rect",
                })
            except Exception as settings_err:
                logger.warning(f"{LogIcon.WARN} [DriverFactory] 下发 iOS WDA 运行时提速设置失败: {settings_err}")

            # 拦截 iOS findElement 响应中的附带 rect 并缓存到 WebElement，供 BasePage.click 走坐标直点免二次全树快照
            _orig_unwrap = driver._unwrap_value

            def _unwrap_with_ios_rect(value: Any) -> Any:
                if isinstance(value, dict) and "element-6066-11e4-a52e-4f735466cecf" in value:
                    rect = value.get("rect")
                    el = driver.create_web_element(value["element-6066-11e4-a52e-4f735466cecf"])
                    if isinstance(rect, dict):
                        el._ios_cached_rect = rect
                        el._ios_cached_rect_ts = time.monotonic()
                    return el
                return _orig_unwrap(value)

            driver._unwrap_value = _unwrap_with_ios_rect
            driver._factory_device_key = device_key
            driver._factory_appium_url = appium_url
            driver._factory_udid = desired_caps.get("udid")
            driver._factory_env = current_env
            driver._factory_app_package = str(normalized_caps.get("appium:bundleId") or "")
            driver._platform_name = "ios"
            return driver

        # =========================================================================
        # 🌐 平台三：Android 环境 (UiAutomator2)
        # =========================================================================
        LocatorPlatformManager.set_current_platform('android')
        common_caps = data.get('app', {})
        desired_caps = copy.deepcopy(common_caps)
        desired_caps.update(device_config)

        # 🔌 动态分配 free systemPort（线程互斥 + 优先尊重设备配置端口，解决并发抢占与 TIME_WAIT）
        system_port = desired_caps.get('systemPort')
        if system_port:
            preferred_port = int(system_port)

            # 💡 先清理「原始配置端口」与设备端残留：上次用例异常 / debug 退出时 driver 未正常 quit，
            # 老的 adb forward 规则与手机端 uiautomator2 server 仍占用「原始 systemPort」。必须在动态分配
            # 「之前」清理它——否则后面清理的是分配后的新端口，老残留依旧占位，导致第一次启动 busy、第二次才成功。
            origin_udid = desired_caps.get('udid')
            try:
                forward_command = ["adb"]
                if origin_udid:
                    forward_command.extend(["-s", origin_udid])
                forward_command.extend(["forward", "--remove", f"tcp:{preferred_port}"])
                subprocess.run(forward_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                logger.info(f"{LogIcon.SETUP} [DriverFactory] 已清理原始配置端口的 adb 转发规则: tcp:{preferred_port}")
                if origin_udid:
                    subprocess.run(
                        ["adb", "-s", origin_udid, "shell", "am", "force-stop", "io.appium.uiautomator2.server"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    subprocess.run(
                        ["adb", "-s", origin_udid, "shell", "am", "force-stop", "io.appium.uiautomator2.server.test"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    logger.info(f"{LogIcon.SETUP} [DriverFactory] 已强杀手机端残留的 UiAutomator2 Server 进程 (设备: {origin_udid})")
            except Exception as e:
                logger.debug(f"{LogIcon.WARN} [DriverFactory] 清理原始端口残留异常: {e}")

            free_port = DriverFactory._allocate_free_system_port(preferred_port, actual_key)
            desired_caps['systemPort'] = free_port
            logger.info(f"{LogIcon.SETUP} [DriverFactory] 动态分配 systemPort: {free_port} (原始配置: {preferred_port})")
        
        # == 支持环境变量与 Web 回执动态覆盖 ==
        env_udid = os.environ.get("REMOTE_UDID")
        env_udid2 = os.environ.get("REMOTE_UDID2")
        env_appium = os.environ.get("REMOTE_APPIUM_URL")
        env_appium2 = os.environ.get("REMOTE_APPIUM_URL2")
        logger.info(f"{LogIcon.SETUP} [DriverFactory] 环境变量动态覆盖：UDID1={env_udid}, UDID2={env_udid2}, Appium1={env_appium}, Appium2={env_appium2}")
        
        # 1. 覆盖 UDID
        if 'sender' in device_key.lower():
            if env_udid and env_udid.strip():
                desired_caps['udid'] = env_udid.strip()
        elif 'receiver' in device_key.lower():
            if env_udid2 and env_udid2.strip():
                desired_caps['udid'] = env_udid2.strip()
                logger.info(f"{LogIcon.SETUP} [DriverFactory] 使用 REMOTE_UDID2 覆盖 receiver 设备的 UDID: {env_udid2.strip()}")
            else:
                receipt_str = os.environ.get("WEB_RECEIPT_DATA")
                if receipt_str:
                    try:
                        import json
                        web_receipt = json.loads(receipt_str)
                        receipt_udid = web_receipt.get("设备1")
                        if receipt_udid and receipt_udid.strip():
                            desired_caps['udid'] = receipt_udid.strip()
                            logger.info(f"{LogIcon.SETUP} [DriverFactory] 从 Web 回执中成功提取 '设备1' 覆盖 receiver 设备的 UDID: {receipt_udid.strip()}")
                    except Exception as e:
                        logger.warning(f"{LogIcon.WARN} [DriverFactory] 解析 WEB_RECEIPT_DATA 动态覆盖设备异常: {e}")

        # 2. 覆盖 Appium Server 物理连接地址
        appium_url = device_config.get('appiumServerUrl', 'http://localhost:4723/wd/hub')
        target_appium = None

        if 'sender' in device_key.lower():
            target_appium = env_appium
        elif 'receiver' in device_key.lower():
            target_appium = env_appium2

        if target_appium and target_appium.strip():
            if not target_appium.startswith("http"):
                target_appium = f"http://{target_appium}"
            appium_url = target_appium
            logger.info(f"{LogIcon.SETUP} [DriverFactory] 覆盖 {device_key} Appium 地址为: {appium_url}")

        # 5. 处理 Appium 2.0 Options
        options = UiAutomator2Options().load_capabilities(desired_caps)

        logger.debug(
            f"{LogIcon.FIND} \n{LogIcon.SETUP} [DriverFactory] 启动设备: {device_key} | \n"
            f"{LogIcon.FIND} UDID: {desired_caps.get('udid')} | \n"
            f"{LogIcon.FIND} Port: {desired_caps.get('systemPort')} | \n"
            f"{LogIcon.FIND} Appium Server URL: {appium_url}"
        )

        # 💡 兜底：清理「新分配端口」可能残留的 adb forward 规则。
        # 原始端口残留与设备端 uiautomator2 server 已在动态分配前统一清理，
        # 这里只针对最终选定的新端口再移除一次 forward，避免极小概率的占位。
        system_port = desired_caps.get('systemPort')
        if system_port:
            try:
                selected_udid = desired_caps.get("udid")
                forward_command = ["adb"]
                if selected_udid:
                    forward_command.extend(["-s", selected_udid])
                forward_command.extend(["forward", "--remove", f"tcp:{system_port}"])
                subprocess.run(forward_command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                logger.info(f"{LogIcon.SETUP} [DriverFactory] 已清理新分配端口的 adb 转发规则: tcp:{system_port}")
            except Exception as e:
                logger.debug(f"{LogIcon.WARN} [DriverFactory] 清理新分配端口 adb 转发异常: {e}")

        # 💡 在尝试连接 Appium 之前，先进行一次快速网络探测 (3秒超时)，防止 Appium 服务未启动时连接无限挂起导致页面卡死
        try:
            parsed_url = urlparse(appium_url)
            # 兼容 Appium 1.x / 2.x 的状态探测地址
            probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/status"
            if "/wd/hub" in parsed_url.path:
                probe_url = f"{parsed_url.scheme}://{parsed_url.netloc}/wd/hub/status"
            
            logger.info(f"{LogIcon.SETUP} [DriverFactory] 正在对 Appium 进行连接探测: {probe_url}")
            req = urllib.request.Request(probe_url)
            with urllib.request.urlopen(req, timeout=3.0) as resp:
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

        # 显式等待是最佳实践，隐式等待设为0防止冲突
        driver.implicitly_wait(0)
        driver._factory_device_key = device_key
        driver._factory_system_port = system_port
        driver._factory_appium_url = appium_url
        driver._factory_udid = desired_caps.get("udid")
        driver._factory_env = current_env
        driver._factory_app_package = str(
            desired_caps.get("appium:appPackage") or desired_caps.get("appPackage") or ""
        )
        driver._factory_app_activity = str(
            desired_caps.get("appium:appActivity") or desired_caps.get("appActivity") or ""
        )
        driver._platform_name = "android"
        return driver


class UiAutomator2RecoveryError(WebDriverException):
    """移动端驱动会话失效且已完成一次重建，当前用例应从 setup 重跑。"""


class RecoverableDriver:
    """保持同一 Driver 引用，并在 Android、iOS 或鸿蒙通信失效时原子替换底层会话。"""

    # teardown 方法失败时不能触发重建，否则测试结束阶段可能反而创建一个新 Session。
    _NO_RECOVERY_METHODS = {"close", "quit", "stop_client"}
    # 连续执行中的用例只比较本地时间；空闲超过该阈值才访问设备做健康检查。
    _HEALTH_CHECK_IDLE_SECONDS = 30.0

    def __init__(self, device_key: str):
        driver = DriverFactory._create_driver(device_key)
        object.__setattr__(self, "_device_key", device_key)
        object.__setattr__(self, "_driver", driver)
        object.__setattr__(self, "_platform_name", getattr(driver, "_platform_name", "android"))
        object.__setattr__(self, "_generation", 0)
        object.__setattr__(self, "_recovery_lock", threading.Lock())
        object.__setattr__(self, "_last_successful_command_at", time.monotonic())

    @staticmethod
    def _is_recoverable_transport_error(error: WebDriverException) -> bool:
        """只识别通信层故障，避免把定位器或业务错误误判为会话失效。"""
        if getattr(error, "command_outcome_unknown", False):
            # 结果未知的点击、输入等动作不能触发整条用例自动重跑。
            return False
        if getattr(error, "recoverable_transport_error", False):
            return True

        message = str(error).lower()
        proxy_timeout = (
            "could not proxy command to the remote server" in message
            and any(
                marker in message
                for marker in (
                    "timeout of",
                    "timed out",
                    "socket hang up",
                    "econnrefused",
                )
            )
        )
        server_stopped = any(
            marker in message
            for marker in (
                "uiautomator2 server is not running",
                "instrumentation process is not running",
                "the instrumentation process cannot be initialized",
                "hdc 失败",
                "target not found",
                "device not found",
                "no devices",
                "hdc server",
            )
        )
        return proxy_timeout or server_stopped

    def _probe_driver_health(self, timeout: float) -> None:
        """根据当前驱动类型（Android/HarmonyOS/iOS）自适应探测健康状态"""
        driver = object.__getattribute__(self, "_driver")
        plat = getattr(driver, "_platform_name", "")

        # 1. 鸿蒙与 iOS 探活：使用轻量级窗口命令探测 WebDriver Session 连通性
        if plat in ("harmonyos", "ios"):
            if hasattr(driver, "is_healthy"):
                if not driver.is_healthy(timeout=timeout):
                    plat_name = "鸿蒙" if plat == "harmonyos" else "iOS"
                    raise ConnectionError(f"{plat_name}设备服务异常 (设备: {getattr(driver, 'udid', '')})")
                return
            driver.get_window_size()
            return

        # 2. Android UiAutomator2 探活：优先直连本地端口
        system_port = getattr(driver, "_factory_system_port", None)
        appium_url = getattr(driver, "_factory_appium_url", "")
        parsed_url = urlparse(appium_url)
        local_hosts = {"127.0.0.1", "localhost", "::1"}

        if system_port and parsed_url.hostname in local_hosts:
            status_url = f"http://127.0.0.1:{system_port}/status"
            with urllib.request.urlopen(status_url, timeout=timeout) as response:
                payload = json.load(response)
            status = payload.get("value", payload)
            if status.get("ready") is not True:
                raise ConnectionError(f"UiAutomator2 未就绪: {status_url}")
            return

        # 远程 Appium 的 systemPort 不在本机，无法直连时使用轻量 WebDriver 命令探测。
        driver.get_window_size()

    def ensure_healthy(self, timeout: float = 2.0, force: bool = False) -> bool:
        """检查当前 Session；近期已有成功命令时跳过真实设备探测。"""
        last_successful_command_at = object.__getattribute__(self, "_last_successful_command_at")
        idle_seconds = time.monotonic() - last_successful_command_at
        if not force and idle_seconds < self._HEALTH_CHECK_IDLE_SECONDS:
            return True

        generation = object.__getattribute__(self, "_generation")
        try:
            self._probe_driver_health(timeout)
            object.__setattr__(self, "_last_successful_command_at", time.monotonic())
            return True
        except Exception as error:
            driver = object.__getattribute__(self, "_driver")
            plat = getattr(driver, "_platform_name", "")
            driver_type = "HarmonyOS" if plat == "harmonyos" else ("iOS" if plat == "ios" else "UiAutomator2")
            logger.warning(
                f"{LogIcon.WARN} [DriverRecovery] {self._device_key} 的 {driver_type} 健康检查失败，"
                f"{LogIcon.WARN} 准备重建 Session: {type(error).__name__}: {error}"
            )
            self._recover(generation, error)
            return True

    def _recover(self, failed_generation: int, cause: Exception) -> None:
        """在同一代 Session 上只执行一次重建，避免并发命令重复创建 Driver。"""
        recovery_lock = object.__getattribute__(self, "_recovery_lock")
        with recovery_lock:
            current_generation = object.__getattribute__(self, "_generation")
            # 其他线程已经完成重建时，当前线程直接复用新 Session。
            if current_generation != failed_generation:
                return

            old_driver = object.__getattribute__(self, "_driver")
            plat = getattr(old_driver, "_platform_name", "")
            driver_type = "HarmonyOS" if plat == "harmonyos" else ("iOS" if plat == "ios" else "UiAutomator2")
            logger.error(
                f"{LogIcon.ACTION} [DriverRecovery] 检测到 {self._device_key} 的 "
                f"{driver_type} 通信失效，{LogIcon.FAIL} 开始单次重建 Session | "
                f"原因: {type(cause).__name__}: {cause}"
            )

            # 安全尝试释放旧驱动资源
            try:
                old_driver.quit()
            except Exception as close_error:
                logger.warning(
                    f"{LogIcon.WARN} [DriverRecovery] 关闭旧 {driver_type} 会话异常: {close_error}"
                )

            try:
                new_driver = DriverFactory._create_driver(self._device_key)
            except Exception as recovery_error:
                raise UiAutomator2RecoveryError(
                    f"{self._device_key} 的 {driver_type} Session 重建失败: "
                    f"{recovery_error}"
                ) from recovery_error

            object.__setattr__(self, "_driver", new_driver)
            object.__setattr__(self, "_platform_name", getattr(new_driver, "_platform_name", "android"))
            object.__setattr__(self, "_generation", current_generation + 1)
            object.__setattr__(self, "_last_successful_command_at", time.monotonic())
            logger.info(
                f"{LogIcon.SUCCESS} [DriverRecovery] {self._device_key} 的 "
                f"{driver_type} Session 已重建，"
                f"{LogIcon.ACTION} 新 Session ID: {new_driver.session_id}"
            )

    def _bind_recoverable_result(self, result: Any) -> Any:
        """让元素后续动作继续经过当前 RecoverableDriver 代理。"""
        result_items = result if isinstance(result, (list, tuple)) else (result,)
        for item in result_items:
            bind_driver = getattr(item, "_bind_command_driver", None)
            if callable(bind_driver):
                bind_driver(self)
        return result

    def _raise_after_recovery(
        self,
        generation: int,
        error: WebDriverException,
        failed_driver: Any,
    ) -> None:
        """按异常类型决定是否重建，并阻止当前业务步骤在新页面继续执行。"""
        if not self._is_recoverable_transport_error(error):
            raise error

        plat = getattr(failed_driver, "_platform_name", "")
        driver_type = "HarmonyOS" if plat == "harmonyos" else ("iOS" if plat == "ios" else "UiAutomator2")
        self._recover(generation, error)
        raise UiAutomator2RecoveryError(
            f"{self._device_key} 的 {driver_type} Session 已自动重建；"
            "为避免在错误页面继续执行，当前用例需要从 setup 重跑一次"
        ) from error

    def __getattr__(self, name: str) -> Any:
        """动态代理转发：将对 RecoverableDriver 的属性与方法调用透明转发给底层真实 Driver，并在通信异常时自动触发会话自愈重建。"""
        # Page Object 始终持有本代理；属性和命令在调用时再解析到当前底层 Driver。
        driver = object.__getattribute__(self, "_driver")
        generation = object.__getattribute__(self, "_generation")
        try:
            attribute = getattr(driver, name)
        except WebDriverException as error:
            self._raise_after_recovery(generation, error, driver)
        if not callable(attribute) or name in self._NO_RECOVERY_METHODS:
            return attribute

        def guarded_command(*args: Any, **kwargs: Any) -> Any:
            """包装底层 Driver 方法：执行成功后更新心跳时间戳并绑定返回元素，通信异常时触发单次重建。"""
            current_driver = object.__getattribute__(self, "_driver")
            current_generation = object.__getattribute__(self, "_generation")
            try:
                result = getattr(current_driver, name)(*args, **kwargs)
                result = self._bind_recoverable_result(result)
                object.__setattr__(self, "_last_successful_command_at", time.monotonic())
                return result
            except WebDriverException as error:
                self._raise_after_recovery(
                    current_generation,
                    error,
                    current_driver,
                )

        return guarded_command

    def quit(self):
        driver = object.__getattribute__(self, "_driver")
        return driver.quit()

    @property
    def raw_driver(self):
        return object.__getattribute__(self, "_driver")

    @property
    def app_package(self) -> str:
        """返回当前驱动会话对应的被测应用包名 / Bundle ID（唯一来源：devices.yaml / capabilities）。"""
        return resolve_driver_app_package(self)

    def is_app_in_foreground(self, package: str | None = None) -> bool:
        """检查目标被测应用是否处于前台运行状态（自适应 Android / iOS / HarmonyOS）。"""
        return is_driver_app_in_foreground(self, package=package)

    def activate_target_app(self, package: str | None = None, clear_top: bool = False) -> bool:
        """将目标被测应用唤醒至前台（Android clear_top=True 时优先清栈回主入口，失败回退 activate_app）。"""
        return activate_driver_app(self, package=package, clear_top=clear_top)


# =========================================================================
# 三端应用进程与前后台生命周期管理原语（统一归口 core 层，devices.yaml 为唯一配置源）
# =========================================================================
def _get_driver_platform(driver: Any) -> str:
    """规范化提取驱动绑定的平台标识（android / ios / harmonyos）。"""
    from core.locator_manager import normalize_platform_name

    explicit = getattr(driver, "_platform_name", None)
    if explicit:
        return normalize_platform_name(str(explicit))
    caps = getattr(driver, "capabilities", None) or getattr(driver, "caps", None) or {}
    return normalize_platform_name(str(caps.get("platformName") or "android"))


def resolve_driver_app_package(driver: Any) -> str:
    """
    解析驱动对应的目标被测应用包名 / Bundle ID：
    优先级：DriverFactory 建连时绑定的 _factory_app_package → 会话 capabilities → config/devices.yaml。
    严禁读取 driver.current_package，防止 App 退至后台或闪退时误判系统桌面为被测应用。
    """
    bound_pkg = getattr(driver, "_factory_app_package", None)
    if bound_pkg:
        return str(bound_pkg)

    platform = _get_driver_platform(driver)
    caps = getattr(driver, "capabilities", None) or getattr(driver, "caps", None) or {}

    if platform == "ios":
        pkg = caps.get("appium:bundleId") or caps.get("bundleId")
        if pkg:
            return str(pkg)
        ios_cfg = load_yaml_data("devices.yaml").get("ios_app", {})
        return str(ios_cfg.get("appium:bundleId") or ios_cfg.get("bundleId") or "")

    if platform == "harmonyos":
        pkg = (
            caps.get("appium:bundleName")
            or caps.get("bundleName")
            or caps.get("appium:appPackage")
            or caps.get("appPackage")
        )
        if pkg:
            return str(pkg)
        hos_cfg = load_yaml_data("devices.yaml").get("harmony_app", {})
        return str(
            hos_cfg.get("appium:appPackage")
            or hos_cfg.get("bundleName")
            or ""
        )

    pkg = caps.get("appium:appPackage") or caps.get("appPackage")
    if pkg:
        return str(pkg)
    android_cfg = load_yaml_data("devices.yaml").get("app", {})
    return str(android_cfg.get("appium:appPackage") or android_cfg.get("appPackage") or "")


def resolve_driver_app_activity(driver: Any) -> str:
    """解析 Android 主入口 Activity（优先级：_factory_app_activity → capabilities → config/devices.yaml）。"""
    bound_act = getattr(driver, "_factory_app_activity", None)
    if bound_act:
        return str(bound_act)

    caps = getattr(driver, "capabilities", None) or getattr(driver, "caps", None) or {}
    act = caps.get("appium:appActivity") or caps.get("appActivity")
    if act:
        return str(act)

    android_cfg = load_yaml_data("devices.yaml").get("app", {})
    return str(android_cfg.get("appium:appActivity") or android_cfg.get("appActivity") or "")


def is_driver_app_in_foreground(driver: Any, package: str | None = None) -> bool:
    """检查目标被测应用是否处于前台运行状态（自适应 Android / iOS / HarmonyOS）。"""
    platform = _get_driver_platform(driver)
    target_pkg = package or resolve_driver_app_package(driver)
    if not target_pkg:
        return False
    try:
        # Appium 标准应用状态码：4 表示 RUNNING_IN_FOREGROUND
        return driver.query_app_state(target_pkg) == 4
    except UiAutomator2RecoveryError:
        raise
    except Exception:
        if platform == "ios":
            # iOS 在 WDA 异常查询状态下保守认为处于前台，避免误判离线直接跳出退栈
            return True
        try:
            return getattr(driver, "current_package", "") == target_pkg
        except UiAutomator2RecoveryError:
            raise
        except Exception:
            return False


def activate_driver_app(driver: Any, package: str | None = None, clear_top: bool = False) -> bool:
    """
    将目标被测应用唤醒至前台（三端统一底层原语）：
    - Android 且 clear_top=True：优先使用 mobile: startActivity (FLAG_ACTIVITY_CLEAR_TOP | SINGLE_TOP) 无损清空栈顶，失败回退 activate_app；
    - iOS 且 clear_top=True：无 Activity 清栈机制，先 terminate_app 再 activate_app（noReset 保留登录态）以归位根主页；
    - HarmonyOS 及普通唤醒：统一调用 driver.activate_app(target_pkg)。
    """
    platform = _get_driver_platform(driver)
    target_pkg = package or resolve_driver_app_package(driver)
    if not target_pkg:
        logger.warning(f"{LogIcon.WARN} [AppLifecycle] 未解析到 [{platform}] 目标应用包名，跳过唤醒")
        return False

    if clear_top and platform == "android":
        activity = resolve_driver_app_activity(driver)
        if activity:
            logger.warning(f"{LogIcon.ACTION} [AppLifecycle] 触发 Android Intent 栈顶恢复：无损归位 {activity}...")
            try:
                driver.execute_script(
                    "mobile: startActivity",
                    {
                        "component": f"{target_pkg}/{activity}",
                        "flags": 0x24000000,
                    },
                )
                return True
            except UiAutomator2RecoveryError:
                raise
            except Exception as e:
                logger.debug(f"{LogIcon.WARN} [AppLifecycle] mobile: startActivity 失败，回退 activate_app: {e}")

    if clear_top and platform == "ios":
        logger.warning(f"{LogIcon.ACTION} [AppLifecycle] 触发 iOS 终极归位恢复：重启 {target_pkg} 回到根主页...")
        try:
            driver.terminate_app(target_pkg)
            time.sleep(0.3)
        except UiAutomator2RecoveryError:
            raise
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} [AppLifecycle] iOS terminate_app 异常，继续尝试 activate_app: {e}")

    try:
        driver.activate_app(target_pkg)
        return True
    except UiAutomator2RecoveryError:
        raise
    except Exception as e:
        logger.warning(f"{LogIcon.WARN} [AppLifecycle] [{platform}] activate_app({target_pkg}) 失败: {e}")
        return False
