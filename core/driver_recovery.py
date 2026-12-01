"""移动端驱动运行期自愈代理与三端应用前后台生命周期控制模块。"""
import json
import threading
import time
import urllib.request
from typing import Any, Callable
from urllib.parse import urlparse
from selenium.common.exceptions import WebDriverException
from core.logger_utils import logger, LogIcon
from utils.file_reader.data_loader import load_yaml_data


class UiAutomator2RecoveryError(WebDriverException):
    """移动端驱动会话失效且已完成一次重建，当前用例应从 setup 重跑。"""


class RecoverableDriver:
    """保持同一 Driver 引用，并在 Android、iOS 或鸿蒙通信失效时原子替换底层会话。"""

    # teardown 方法失败时不能触发重建，否则测试结束阶段可能反而创建一个新 Session。
    _NO_RECOVERY_METHODS = {"close", "quit", "stop_client"}
    # 连续执行中的用例只比较本地时间；空闲超过该阈值才访问设备做健康检查。
    _HEALTH_CHECK_IDLE_SECONDS = 30.0

    def __init__(self, device_key: str, driver_creator: Callable[[str], Any] | None = None):
        """初始化可自愈驱动代理并建立首个底层会话，通过回调注入构建函数以解耦工厂模块。"""
        if driver_creator is None:
            from core.driver_factory import DriverFactory

            driver_creator = DriverFactory._create_driver

        driver = driver_creator(device_key)
        object.__setattr__(self, "_device_key", device_key)
        object.__setattr__(self, "_driver_creator", driver_creator)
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
                    "econnreset",
                    "connection reset",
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
                "webdriveragent",
                "session is either terminated or not started",
                "invalid session id",
                "cannot forward the request",
            )
        )
        return proxy_timeout or server_stopped

    def _probe_driver_health(self, timeout: float) -> None:
        """根据当前驱动类型（Android/HarmonyOS/iOS）自适应探测健康状态。"""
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

            driver_creator = object.__getattribute__(self, "_driver_creator")
            try:
                new_driver = driver_creator(self._device_key)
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

    def quit(self) -> None:
        """直接关闭当前底层真实 Driver，不触发异常重建。"""
        driver = object.__getattribute__(self, "_driver")
        return driver.quit()

    @property
    def raw_driver(self) -> Any:
        """返回当前代理持有的底层真实 WebDriver 实例。"""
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
        return str(hos_cfg.get("appium:appPackage") or hos_cfg.get("bundleName") or "")

    pkg = caps.get("appium:appPackage") or caps.get("appPackage")
    if pkg:
        return str(pkg)
    android_cfg = load_yaml_data("devices.yaml").get("app", {})
    return str(android_cfg.get("appium:appPackage") or android_cfg.get("appPackage") or "")


def resolve_driver_app_activity(driver: Any) -> str:
    """解析主入口 Activity / HarmonyOS Ability（优先级：_factory_app_activity → capabilities → config/devices.yaml）。"""
    bound_act = getattr(driver, "_factory_app_activity", None)
    if bound_act:
        return str(bound_act)

    platform = _get_driver_platform(driver)
    caps = getattr(driver, "capabilities", None) or getattr(driver, "caps", None) or {}

    if platform == "harmonyos":
        act = (
            caps.get("appium:abilityName")
            or caps.get("abilityName")
            or caps.get("appium:appActivity")
            or caps.get("appActivity")
        )
        if act:
            return str(act)
        hos_cfg = load_yaml_data("devices.yaml").get("harmony_app", {})
        return str(hos_cfg.get("appium:appActivity") or hos_cfg.get("abilityName") or "")

    act = caps.get("appium:appActivity") or caps.get("appActivity")
    if act:
        return str(act)

    android_cfg = load_yaml_data("devices.yaml").get("app", {})
    return str(android_cfg.get("appium:appActivity") or android_cfg.get("appActivity") or "")


def parse_harmony_visible_windows(wms_output: str) -> list[tuple[str, int, int, int]]:
    """
    解析鸿蒙 `hidumper -s WindowManagerService -a '-a'` 输出中的可见窗口列表。
    返回 `(window_name, pid, window_type, z_order)` 元组列表，仅保留 `z_order >= 0` 的前台可见窗口。
    """
    visible: list[tuple[str, int, int, int]] = []
    for raw_line in (wms_output or "").splitlines():
        line = raw_line.strip()
        if not line or "[" not in line:
            continue
        cols = line.split("[", 1)[0].split()
        if len(cols) < 8:
            continue
        try:
            pid = int(cols[2])
            win_type = int(cols[4])
            z_ord = int(cols[7])
        except ValueError:
            continue
        if z_ord >= 0:
            visible.append((cols[0], pid, win_type, z_ord))
    return visible


def is_driver_app_in_foreground(driver: Any, package: str | None = None) -> bool:
    """检查目标被测应用是否处于前台运行状态（自适应 Android / iOS / HarmonyOS）。"""
    platform = _get_driver_platform(driver)
    target_pkg = package or resolve_driver_app_package(driver)
    if not target_pkg:
        return False

    if platform == "harmonyos":
        # HarmonyOS NEXT 商用系统屏蔽 `aa dump -a` 输出，导致驱动内置 queryAppState/current_package 必然失真；
        # 改为单次 shell 联合校验进程 PID 与 WindowManagerService 可见窗口（ZOrd >= 0）。
        try:
            shell_out = str(
                driver.execute_script(
                    "mobile: shell",
                    {"command": f"pidof {target_pkg} && echo __WMS__ && hidumper -s WindowManagerService -a '-a'"},
                )
                or ""
            )
            if "__WMS__" not in shell_out:
                return False
            pid_part, wms_part = shell_out.split("__WMS__", 1)
            target_pids = {int(tok) for tok in pid_part.split() if tok.isdigit()}
            if not target_pids:
                return False
            visible_windows = parse_harmony_visible_windows(wms_part)
            return any(pid in target_pids for _, pid, _, _ in visible_windows)
        except UiAutomator2RecoveryError:
            raise
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} [AppLifecycle] [harmonyos] WMS 前台检测异常，回退默认判定: {e}")

    try:
        # Appium 标准应用状态码：4 表示 RUNNING_IN_FOREGROUND
        return driver.query_app_state(target_pkg) == 4
    except UiAutomator2RecoveryError:
        # 会话刚发生掉线重建，必须透传上抛触发用例重跑，禁止被下方兜底吞掉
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
    - HarmonyOS：显式传入 `abilityId` 调用 `mobile: activateApp`，避免驱动自动匹配 `bm dump` 失败报错；
    - 其他普通唤醒：统一调用 driver.activate_app(target_pkg)。
    """
    platform = _get_driver_platform(driver)
    target_pkg = package or resolve_driver_app_package(driver)
    if not target_pkg:
        logger.warning(f"{LogIcon.WARN} [AppLifecycle] 未解析到 [{platform}] 目标应用包名，跳过唤醒")
        return False

    if platform == "harmonyos":
        ability = resolve_driver_app_activity(driver)
        if ability:
            try:
                driver.execute_script(
                    "mobile: activateApp",
                    {"bundleId": target_pkg, "abilityId": ability},
                )
                return True
            except UiAutomator2RecoveryError:
                raise
            except Exception as e:
                logger.warning(
                    f"{LogIcon.WARN} [AppLifecycle] [harmonyos] mobile: activateApp({target_pkg}/{ability}) 失败: {e}"
                )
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
