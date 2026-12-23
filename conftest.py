# 防御性自愈：规避 Windows 下 pyreadline3 在精简环境缺失 __version__ 导致的崩溃
try:
    import pyreadline3
    if not hasattr(pyreadline3, '__version__'):
        pyreadline3.__version__ = '3.5.4'
except Exception:
    pass

import os
import pytest
import yaml
import allure
from core.driver_factory import DriverFactory
from core.locator_manager import resolve_driver_platform
from pages.main.main_page import MainPage
from core.logger_utils import logger, LogIcon

# socket.setdefaulttimeout(15)

def _load_devices_yaml_globals() -> dict[str, str]:
    """从 config/devices.yaml 一次性读取全局环境与三端槽位平台配置。"""
    defaults = {
        "current_env": "dev",
        "current_platform": "android",
        "receiver_platform": "",
        "device3_platform": "",
    }
    try:
        config_path = os.path.join(os.path.dirname(__file__), "config", "devices.yaml")
        with open(config_path, "r", encoding="utf-8") as f:
            raw_data = yaml.safe_load(f) or {}
        if not isinstance(raw_data, dict):
            return defaults
        return {
            "current_env": str(raw_data.get("current_env") or "dev").strip().lower(),
            "current_platform": str(raw_data.get("current_platform") or "android").strip().lower(),
            "receiver_platform": str(raw_data.get("receiver_platform") or "").strip().lower(),
            "device3_platform": str(raw_data.get("device3_platform") or "").strip().lower(),
        }
    except Exception:
        return defaults


def _get_default_env() -> str:
    """从 config/devices.yaml 中读取默认的运行环境，保持配置的一致性"""
    return _load_devices_yaml_globals()["current_env"]


def _get_default_platform() -> str:
    """从 config/devices.yaml 中读取默认的目标测试平台 (如 android, harmonyos, ios)"""
    return _load_devices_yaml_globals()["current_platform"]


def pytest_addoption(parser):
    """注册命令行参数 --env 与 --platform，允许动态指定执行环境与目标设备平台（优先级：CLI > 控制台环境变量 > devices.yaml）"""
    parser.addoption(
        "--env",
        action="store",
        default=None,
        help="运行环境可选值: dev, test (默认优先读取环境变量 ENV，其次读取 devices.yaml 中的 current_env)"
    )
    parser.addoption(
        "--platform",
        action="store",
        default=None,
        help="目标设备平台可选值: android, harmonyos, ios (默认优先读取环境变量 PLATFORM，其次读取 devices.yaml 中的 current_platform)"
    )


def pytest_configure(config):
    """在测试启动时，按 CLI > 控制台环境变量 > devices.yaml 优先级同步全局运行环境与目标平台"""
    yaml_globals = _load_devices_yaml_globals()
    env = config.getoption("--env")
    if env:
        env = env.strip().lower()
        os.environ["ENV"] = env
        os.environ["TEST_ENV"] = env
        logger.info(f"{LogIcon.SETUP} 命令行参数已动态覆盖全局测试环境为: {env}")
    else:
        resolved_env = (
            os.environ.get("ENV")
            or os.environ.get("TEST_ENV")
            or yaml_globals["current_env"]
        ).strip().lower()
        os.environ["ENV"] = resolved_env
        os.environ["TEST_ENV"] = resolved_env
        logger.info(f"{LogIcon.SETUP} 全局测试环境已初始化为: {resolved_env}")

    platform = config.getoption("--platform")
    if platform:
        cli_plat = platform.strip().lower()
        os.environ["PLATFORM"] = cli_plat
        # 命令行显式指定 --platform 时，同步覆盖未单独指定环境变量的槽位，避免仍落回 devices.yaml 异构配置
        for slot_env in ("SENDER_PLATFORM", "RECEIVER_PLATFORM", "DEVICE3_PLATFORM"):
            os.environ.setdefault(slot_env, cli_plat)
        logger.info(f"{LogIcon.SETUP} 命令行参数已动态覆盖目标测试平台为: {cli_plat}")
    else:
        os.environ.setdefault("PLATFORM", yaml_globals["current_platform"])

    eff_sender = (os.environ.get("SENDER_PLATFORM") or os.environ.get("PLATFORM") or yaml_globals["current_platform"]).strip().lower()
    eff_receiver = (os.environ.get("RECEIVER_PLATFORM") or yaml_globals["receiver_platform"] or eff_sender).strip().lower()
    eff_device3 = (os.environ.get("DEVICE3_PLATFORM") or yaml_globals["device3_platform"] or eff_sender).strip().lower()
    logger.info(
        f"{LogIcon.SETUP} 三端设备槽位目标平台: "
        f"设备1(sender)={eff_sender} | 设备2(receiver)={eff_receiver} | 设备3(device3)={eff_device3}"
    )

    # 注：不再在 pytest 启动期自动改写 locators/ 源码（避免污染 Git 工作区与并发竞态）；
    # 如需切换 IDE 静态跳转基类，请手动运行 scripts/sync_ide_platform.py。


def pytest_sessionstart(session):
    """测试会话启动时自动清理超过 3 天的历史日志、截屏与测试报告（xdist 下仅主进程执行）。"""
    if hasattr(session.config, "workerinput"):
        return
    allure_dir = getattr(session.config.option, "allure_report_dir", None)
    try:
        from utils.artifact_cleanup import cleanup_expired_artifacts

        stats = cleanup_expired_artifacts(
            retention_days=3,
            protected_dirs=(allure_dir,) if allure_dir else (),
        )
        total_removed = sum(stats.values())
        if total_removed > 0:
            logger.info(
                f"{LogIcon.SETUP} 已自动清理超过 3 天的历史产物: "
                f"logs={stats['logs']}, screenshots={stats['screenshots']}, reports={stats['reports']}"
            )
    except Exception as e:
        logger.warning(f"{LogIcon.WARN} 自动清理历史产物跳过: {e}")
    finally:
        if allure_dir:
            os.makedirs(allure_dir, exist_ok=True)



# ============================================================
# 全局重跑控制器
# 说明：基于 config/rerun.yaml 提供 Session 级重跑上限熔断、
#       逐次重跑日志追踪、Allure Flaky 标签自动标记。
# ============================================================

# 加载重跑配置
_RERUN_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config", "rerun.yaml")


def _load_rerun_config() -> dict:
    """加载 config/rerun.yaml 中的重跑策略配置"""
    try:
        with open(_RERUN_CONFIG_PATH, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
            return config.get("rerun", {})
    except FileNotFoundError:
        logger.warning(f"{LogIcon.WARN} 重跑配置文件不存在: {_RERUN_CONFIG_PATH}，使用默认值")
        return {}
    except Exception as e:
        logger.error(f"{LogIcon.FAIL} 加载重跑配置失败: {e}，使用默认值")
        return {}


_rerun_cfg = _load_rerun_config()

# 从配置文件读取参数，提供合理的默认值
SESSION_MAX_RERUNS = _rerun_cfg.get("session_max_reruns", 20)
LOG_RERUN = _rerun_cfg.get("log_rerun", True)
ALLURE_LABEL = _rerun_cfg.get("allure_label", True)

# Session 级重跑计数器
_session_rerun_count = 0

def _get_item_unified_title(item) -> str:
    """提取用例优先级并统一构建与左侧用例树 100% 保持一致的规范用例标题"""
    import re
    priority = "P2"
    for marker in item.iter_markers():
        m_name = marker.name.lower()
        if m_name in ("p0", "p1", "p2", "p3", "p4"):
            priority = m_name.upper()
            break
    if priority == "P2":
        for marker in item.iter_markers(name="allure_label"):
            if marker.kwargs.get("label_type") == "severity":
                sev = str(marker.args[0]).upper() if marker.args else ""
                sev_map = {'BLOCKER': 'P0', 'CRITICAL': 'P1', 'NORMAL': 'P2', 'MINOR': 'P3', 'TRIVIAL': 'P4'}
                for k, v in sev_map.items():
                    if k in sev:
                        priority = v
                        break

    if hasattr(item, "callspec") and item.callspec.id:
        param_id = str(item.callspec.id)
        return f"[{priority}] [{param_id}]"

    base_title = ""
    for marker in item.iter_markers(name="allure_title"):
        if marker.args:
            base_title = str(marker.args[0])
            break
    if not base_title and getattr(item, "function", None) and item.function.__doc__:
        base_title = item.function.__doc__.strip().split("\n")[0].strip()
    if not base_title:
        base_title = item.name

    base_title = re.sub(r"^\[P[0-4]\]\s*", "", base_title).strip()
    return f"[{priority}] {base_title}"


def _apply_allure_unified_title(item):
    """
    用例全生命周期核心保障：
    统一确保当前用例在 Allure 报告中的标题与左侧用例树展示标题 100% 保持完全一致：
    - 参数化子用例：[优先级] [参数项名] (例: [P2] [私聊模式-逐条转发-0-上限100与超限101-全量消息类型])
    - 普通测试用例：[优先级] 用例显示名称 (例: [P0] 验证App启动状态与基础会话流转-状态：已完成)
    直接注入 AllureListener 底层 test_result.name，免疫任何静态装饰器覆盖与执行阶段跳过。
    """
    try:
        title = _get_item_unified_title(item)
        allure.dynamic.title(title)
        listener = item.config.pluginmanager.get_plugin("allure_listener")
        if listener and hasattr(listener, "allure_logger"):
            test_result = listener.allure_logger.get_test(None)
            if test_result:
                test_result.name = title
    except Exception:
        pass


def pytest_runtest_setup(item):
    """用例执行前统一同步 Allure 标题与左侧用例树保持一致"""
    _apply_allure_unified_title(item)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    """用例执行后立即重新锁定标题，杜绝用例内部或装饰器篡改标题"""
    yield
    _apply_allure_unified_title(item)


#TODO：失败自动重跑截图功能待验证
@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    全局 Hook：在每条用例执行完毕后检测是否触发了重跑，
    并进行日志记录、Allure 标记、Session 级熔断控制。
    """
    global _session_rerun_count
    outcome = yield
    report = outcome.get_result()

    # 无论处于 setup / call / teardown 哪一阶段，均统一确保最终 Allure 报告标题与左侧用例树标题 100% 严格一致
    _apply_allure_unified_title(item)

    # 失败时自动采集现场取证并保存到 Allure 报告（覆盖 setup 前置与 call 执行阶段、三端与多设备夹具）
    # 鸿蒙端调用 snapshot_display/screenCap 会触发系统截屏广播导致 IM 聊天页弹出“您在聊天中进行了截屏”，
    # 因此鸿蒙默认改为采集无副作用的页面 XML 控件树；如需强行截图可设环境变量 HARMONY_FAILURE_SCREENSHOT=1
    if report.when in ("setup", "call") and report.failed:
        seen_drivers: set[int] = set()
        stage_label = "前置阶段" if report.when == "setup" else "执行阶段"
        allow_hos_screenshot = os.environ.get("HARMONY_FAILURE_SCREENSHOT", "").strip().lower() in ("1", "true", "yes")
        for driver_name in (*_DRIVER_FIXTURE_NAMES, "driver"):
            if driver_name not in item.funcargs:
                continue
            driver = item.funcargs[driver_name]
            if driver is None or id(driver) in seen_drivers:
                continue
            seen_drivers.add(id(driver))
            try:
                if resolve_driver_platform(driver) == "harmonyos" and not allow_hos_screenshot:
                    page_xml = driver.page_source or ""
                    allure.attach(
                        page_xml,
                        name=f"失败现场控件树-{stage_label} ({driver_name})",
                        attachment_type=allure.attachment_type.XML,
                    )
                    logger.info(
                        f"{LogIcon.FIND} [harmonyos] 已捕获{stage_label}失败控件树(XML，不触发系统截屏通知): {driver_name}"
                    )
                else:
                    allure.attach(
                        driver.get_screenshot_as_png(),
                        name=f"失败现场截图-{stage_label} ({driver_name})",
                        attachment_type=allure.attachment_type.PNG,
                    )
                    logger.info(f"{LogIcon.CAMERA} 自动捕获{stage_label}失败截图: {driver_name}")
            except Exception as e:
                logger.warning(f"{LogIcon.WARN} 捕获{stage_label}失败现场取证 {driver_name} 失败: {e}")

    # 重跑统计仅处理 "call" 阶段的结果（跳过 setup / teardown）
    if report.when != "call":
        return

    # ---- 重跑检测 ----
    # pytest-rerunfailures 首次执行时 execution_count == 1，真正重跑从 > 1 开始（第 exec_count - 1 次重跑）
    exec_count = getattr(item, "execution_count", 0)
    rerun_num = exec_count - 1

    if report.failed and exec_count > 1:
        # 本次是重跑后的结果
        _session_rerun_count += 1

        if LOG_RERUN:
            logger.warning(
                f"{LogIcon.WARN} 用例 [{item.nodeid}] 第 {rerun_num} 次重跑仍失败 "
                f"{LogIcon.WARN} | Session 已重跑: {_session_rerun_count}/{SESSION_MAX_RERUNS}"
            )

        # Allure 标记 Flaky（严禁篡改用例原始 severity 缺陷等级）
        if ALLURE_LABEL:
            allure.dynamic.tag("flaky")

        # Session 级熔断：当整个会话的重跑总次数超过上限时，跳过后续所有用例的重跑
        if _session_rerun_count >= SESSION_MAX_RERUNS:
            logger.error(
                f"{LogIcon.FAIL} Session 重跑总次数已达上限 ({SESSION_MAX_RERUNS})！"
                f"{LogIcon.FAIL} 后续失败用例将不再重跑，请检查测试环境稳定性。"
            )
            # 通过移除 reruns marker 来阻止后续用例重跑
            item.config.option.reruns = 0

    elif report.passed and exec_count > 1:
        # 重跑后通过了
        _session_rerun_count += 1

        if LOG_RERUN:
            logger.info(
                f"{LogIcon.SUCCESS} 用例 [{item.nodeid}] 第 {rerun_num} 次重跑后通过 "
                f"{LogIcon.ACTION} | Session 已重跑: {_session_rerun_count}/{SESSION_MAX_RERUNS}"
            )

        if ALLURE_LABEL:
            allure.dynamic.tag("flaky-passed")


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """在测试结束后输出重跑统计摘要"""
    if _session_rerun_count > 0:
        terminalreporter.write_sep("=", "重跑统计摘要 (Rerun Summary)")
        terminalreporter.write_line(
            f"  📊 本次 Session 共触发 {_session_rerun_count} 次重跑 "
            f"(上限: {SESSION_MAX_RERUNS})"
        )
        if _session_rerun_count >= SESSION_MAX_RERUNS:
            terminalreporter.write_line(
                "  🚨 已触发 Session 级熔断！建议检查测试环境稳定性。"
            )
        terminalreporter.write_sep("=", "")



# --- API 准备 (保持你原有的逻辑) ---
# @pytest.fixture(scope="session", autouse=True)
def prepare_api_token():
    logger.info(f"{LogIcon.SETUP} 正在进行 API 辅助账号登录...")
    # auth = AuthApi()
    # success = auth.login()
    # assert success, "API 账号登录失败"
    pass


_DRIVER_FIXTURE_NAMES = (
    "driver_sender",
    "driver_receiver",
    "driver_android_sender",
    "driver_android_receiver",
    "driver_harmony_sender",
    "driver_harmony_receiver",
    "driver_ios_sender",
    "driver_ios_receiver",
    "driver_harmony",
    "driver_device3",
    "driver_device4",
    "driver_device5",
    "driver_device6",
    "driver_device7",
    "driver_device8",
    "driver_device9",
)


@pytest.fixture(autouse=True)
def ensure_driver_session_health(request):
    """每条用例执行前检查其 Driver；最近有成功命令时只做内存判断。"""
    for fixture_name in _DRIVER_FIXTURE_NAMES:
        if fixture_name not in request.fixturenames:
            continue

        driver = request.getfixturevalue(fixture_name)
        health_check = getattr(driver, "ensure_healthy", None)
        if health_check:
            health_check(timeout=2.0)


def _is_login_module_request(request: pytest.FixtureRequest) -> bool:
    """判断当前触发 Driver 初始化的用例是否属于 login 登录模块（登录模块无需执行 MainPage 首页判断与归位）"""
    target_item = getattr(request, "_pyfuncitem", None)
    if target_item is None:
        session_items = getattr(getattr(request, "session", None), "items", None)
        if session_items:
            target_item = session_items[0]
    if target_item is None:
        target_item = getattr(request, "node", None)

    nodeid = getattr(target_item, "nodeid", "").replace("\\", "/").lower()
    file_part = nodeid.split("::")[0]
    if "/login/" in f"/{file_part}" or "login" in os.path.basename(file_part):
        return True

    cls_obj = getattr(target_item, "cls", None)
    if cls_obj and "login" in cls_obj.__name__.lower():
        return True

    return False


def _managed_driver_lifecycle(
    device_key: str,
    request: pytest.FixtureRequest | None = None,
    *,
    go_main: bool = False,
    main_timeout: float = 0.3,
    label: str = "",
):
    """
    三端设备驱动统一生命周期管理器（收敛全部 14 个设备 Fixture 样板逻辑）：
    1. 拉起对应角色驱动并按需执行非登录模块的首页归位自愈；
    2. 严格在 finally 中按 DEBUG_MODE 决定保留或释放 Session，防止端口残留。
    """
    display_label = label or device_key
    driver = DriverFactory.get_driver(device_key)
    if go_main:
        if request is not None and _is_login_module_request(request):
            logger.info(f"{LogIcon.SETUP} 检测到 login 模块用例，跳过 {display_label} MainPage 首页检查")
        else:
            MainPage(driver).go_to_main_page(timeout=main_timeout, max_retries=3)
    try:
        yield driver
    finally:
        logger.info(f"{LogIcon.SETUP} 关闭设备驱动 ({display_label})")
        if os.environ.get("DEBUG_MODE") == "1":
            logger.info(f"{LogIcon.FIND} [DEBUG 模式] 已保留 {display_label} 会话存活，未主动退出。")
        else:
            try:
                driver.quit()
            except Exception as err:
                logger.warning(f"{LogIcon.WARN} 关闭设备驱动 ({display_label}) 时会话已失效或断连，已安全跳过: {err}")


# --- Driver Fixtures (支持 Android / HarmonyOS / iOS 三端独立或协同交互) ---
@pytest.fixture(scope="session")
def driver_harmony_sender(request: pytest.FixtureRequest):
    """启动鸿蒙主测/发送方设备 (Session 级别，热启动模式下保持存活)"""
    yield from _managed_driver_lifecycle(
        "harmony_sender", request=request, go_main=True, main_timeout=1.0, label="鸿蒙发送方(harmony_sender)"
    )


@pytest.fixture(scope="session")
def driver_harmony_receiver(request: pytest.FixtureRequest):
    """启动鸿蒙接收方设备 (Session 级别，热启动模式下保持存活)"""
    yield from _managed_driver_lifecycle(
        "harmony_receiver", request=request, go_main=True, main_timeout=1.0, label="鸿蒙接收方(harmony_receiver)"
    )


@pytest.fixture(scope="session")
def driver_ios_sender(request: pytest.FixtureRequest):
    """启动 iOS 主测/发送方设备 (Session 级别，热启动模式下保持存活)"""
    yield from _managed_driver_lifecycle(
        "ios_sender", request=request, go_main=True, main_timeout=0.8, label="iOS发送方(ios_sender)"
    )


@pytest.fixture(scope="session")
def driver_ios_receiver(request: pytest.FixtureRequest):
    """启动 iOS 接收方设备 (Session 级别，热启动模式下保持存活)"""
    yield from _managed_driver_lifecycle(
        "ios_receiver", request=request, go_main=True, main_timeout=0.8, label="iOS接收方(ios_receiver)"
    )


@pytest.fixture(scope="session")
def driver_sender(request: pytest.FixtureRequest):
    """启动发送方设备 (Session 级别，热启动模式下保持存活)"""
    yield from _managed_driver_lifecycle(
        "sender", request=request, go_main=True, main_timeout=0.3, label="发送方(sender)"
    )


@pytest.fixture(scope="session")
def driver_receiver(request: pytest.FixtureRequest):
    """启动接收方设备 (Session 级别，热启动模式下保持存活)"""
    yield from _managed_driver_lifecycle(
        "receiver", request=request, go_main=True, main_timeout=0.3, label="接收方(receiver)"
    )


@pytest.fixture(scope="session")
def driver_android_sender(request: pytest.FixtureRequest):
    """启动安卓主测/发送方设备 (显式锁定安卓，不受 current_platform 异构开关劫持)"""
    yield from _managed_driver_lifecycle(
        "android_sender", request=request, go_main=True, main_timeout=0.3, label="安卓发送方(android_sender)"
    )


@pytest.fixture(scope="session")
def driver_android_receiver(request: pytest.FixtureRequest):
    """启动安卓接收方设备 (显式锁定安卓，不受 receiver_platform 异构开关劫持)"""
    yield from _managed_driver_lifecycle(
        "android_receiver", request=request, go_main=True, main_timeout=0.3, label="安卓接收方(android_receiver)"
    )


@pytest.fixture(scope="session")
def driver_device3():
    """启动第 3 台设备"""
    yield from _managed_driver_lifecycle("device3", label="第3台设备(device3)")


@pytest.fixture(scope="session")
def driver_device4():
    """启动第 4 台设备"""
    yield from _managed_driver_lifecycle("device4", label="第4台设备(device4)")


@pytest.fixture(scope="session")
def driver_device5():
    """启动第 5 台设备"""
    yield from _managed_driver_lifecycle("device5", label="第5台设备(device5)")


@pytest.fixture(scope="session")
def driver_device6():
    """启动第 6 台设备"""
    yield from _managed_driver_lifecycle("device6", label="第6台设备(device6)")


@pytest.fixture(scope="session")
def driver_device7():
    """启动第 7 台设备"""
    yield from _managed_driver_lifecycle("device7", label="第7台设备(device7)")


@pytest.fixture(scope="session")
def driver_device8():
    """启动第 8 台设备"""
    yield from _managed_driver_lifecycle("device8", label="第8台设备(device8)")


@pytest.fixture(scope="session")
def driver_device9():
    """启动第 9 台设备"""
    yield from _managed_driver_lifecycle("device9", label="第9台设备(device9)")
