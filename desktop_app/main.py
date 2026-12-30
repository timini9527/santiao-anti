# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面独立端) - 主入口
=======================================================
纯原生 Windows 桌面应用程序，不依赖任何 WebView 壳子，
原生 C++ 渲染管线，极速响应，零卡顿，状态永久记忆。
"""
import os
import sys
import multiprocessing
import ctypes
from typing import Optional

_QT_DLL_HANDLES = []

# 必须在最开头调用，防止 Windows 打包时多进程/子进程递归拉起产生进程炸弹
multiprocessing.freeze_support()

# 冻结打包环境兼容性补丁：
# 1. 开启 OpenCV 官方加载器开关，避免 macOS .app 下 Contents/Frameworks 位于 sys.path[0]
#    导致 cv2 二次导入 symlinked __init__.py 触发 recursion is detected 报错；
# 2. 兜底拦截 importlib.metadata.version，防止 pymobiledevice3 及其传递依赖因缺失 .dist-info 报错崩溃。
if getattr(sys, "frozen", False):
    setattr(sys, "OpenCV_REPLACE_SYS_PATH_0", True)
    try:
        import importlib.metadata as _ilm
        _orig_ilm_version = _ilm.version

        def _safe_ilm_version(distribution_name: str) -> str:
            """安全读取包版本号，冻结环境下缺失元数据时返回默认占位版本"""
            try:
                return _orig_ilm_version(distribution_name)
            except _ilm.PackageNotFoundError:
                return "0.0.0"

        _ilm.version = _safe_ilm_version
    except Exception:
        pass

# 内置独立测试执行引擎模式：供打包版免外部 Python 依赖直接拉起 pytest 子进程
if "--internal-pytest" in sys.argv:
    import pytest
    _idx = sys.argv.index("--internal-pytest")
    _pytest_args = sys.argv[_idx + 1:]
    try:
        import importlib.machinery
        import importlib.util
        from desktop_app.core.path_resolver import SmartPathResolver

        _root = SmartPathResolver.get_project_root()
        if _root:
            if _root not in sys.path:
                sys.path.insert(0, _root)
            os.chdir(_root)

            # 冻结态下严禁将全局 PathFinder 置于 PyiFrozenImporter 之前（否则 --collect-all 第三方库在 _MEIPASS 下
            # 仅含数据文件的目录会被 PEP 420 误判为空命名空间包，导致 rapidocr_onnxruntime 等无法从 PYZ 加载）。
            # 改用项目白名单 Finder：仅拦截项目根目录业务模块，第三方库一律返回 None 交由 PyiFrozenImporter 原生加载。
            if getattr(sys, "frozen", False):
                _project_top_mods = frozenset({
                    "config", "core", "pages", "locators", "common",
                    "business_helpers", "utils", "tests", "apis",
                    "strategy", "data", "performance", "conftest",
                })

                class _ProjectRootPriorityFinder:
                    @classmethod
                    def find_spec(cls, fullname, path=None, target=None):
                        if fullname.split(".", 1)[0] not in _project_top_mods:
                            return None
                        search_paths = list(path) if path is not None else [_root]
                        return importlib.machinery.PathFinder.find_spec(fullname, search_paths, target)

                sys.meta_path.insert(0, _ProjectRootPriorityFinder)

            # 清理可能被预缓存的顶层 config / core 模块（保留 desktop_app.config / desktop_app.core）
            for _mod_k in list(sys.modules.keys()):
                if _mod_k == "config" or _mod_k == "core" or _mod_k.startswith("core."):
                    sys.modules.pop(_mod_k, None)

            # 显式按绝对路径加载项目根目录 config.py 注入 sys.modules["config"]，彻底杜绝加载到 desktop_app/config.py
            _cfg_candidates = [os.path.join(_root, "config.py")]
            _meipass = getattr(sys, "_MEIPASS", "")
            if _meipass:
                _cfg_candidates.append(os.path.join(_meipass, "config.py"))
            for _root_cfg_py in _cfg_candidates:
                if os.path.isfile(_root_cfg_py):
                    _spec = importlib.util.spec_from_file_location("config", _root_cfg_py)
                    if _spec and _spec.loader:
                        _cfg_mod = importlib.util.module_from_spec(_spec)
                        _spec.loader.exec_module(_cfg_mod)
                        if hasattr(_cfg_mod, "CONFIG_DIR"):
                            sys.modules["config"] = _cfg_mod
                            break
        # 若调用方未显式传入 --alluredir，覆盖 pytest.ini 中的相对路径 ./reports/allure-results，
        # 防止冻结态在 _internal 或 macOS 只读 .app 内写入 reports 目录
        if not any(a == "--alluredir" or a.startswith("--alluredir=") for a in _pytest_args):
            from desktop_app.core.paths import REPORTS_DIR as _INTERNAL_REPORTS_DIR
            _pytest_args = [f"--alluredir={os.path.join(_INTERNAL_REPORTS_DIR, 'allure-results')}", *_pytest_args]
    except Exception:
        pass
    sys.exit(pytest.main(_pytest_args))

# 内置 pymobiledevice3 命令行自举模式：供 WDA 守护与端口转发免外部 Python 调用
if "--internal-pmd3" in sys.argv:
    _idx = sys.argv.index("--internal-pmd3")
    sys.argv = ["pymobiledevice3"] + sys.argv[_idx + 1:]
    try:
        from pymobiledevice3.__main__ import main as _pmd3_main
        sys.exit(_pmd3_main())
    except SystemExit:
        raise
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.exit(1)

# 内置 tidevice 命令行自举模式：供设备枚举免外部 CLI 调用
if "--internal-tidevice" in sys.argv:
    _idx = sys.argv.index("--internal-tidevice")
    sys.argv = ["tidevice"] + sys.argv[_idx + 1:]
    try:
        from tidevice.__main__ import main as _tidevice_main
        sys.exit(_tidevice_main())
    except SystemExit:
        raise
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.exit(1)

# 标记当前主程序二进制已内置 --internal-tool 自举入口，供冻结态工具面板按能力路由
setattr(sys, "_SANTIAO_SUPPORTS_INTERNAL_TOOL", True)

# 内置独立工具脚本自举模式：供 macOS .app / Windows .exe 冻结态免外部 Python 直接运行 tools/*.py
if "--internal-tool" in sys.argv:
    _idx = sys.argv.index("--internal-tool")
    _tool_argv = sys.argv[_idx + 1:]
    if not _tool_argv:
        print("❌ [内置工具引擎] 缺少目标脚本路径参数")
        sys.exit(2)
    try:
        import importlib.machinery
        import importlib.util
        import runpy
        from desktop_app.core.path_resolver import SmartPathResolver

        _root = SmartPathResolver.get_project_root()
        if _root:
            if _root not in sys.path:
                sys.path.insert(0, _root)
            os.chdir(_root)

            if getattr(sys, "frozen", False):
                _tool_top_mods = frozenset({
                    "config", "core", "pages", "locators", "common",
                    "business_helpers", "utils", "tests", "apis",
                    "strategy", "data", "performance", "tools", "scripts",
                })

                class _ToolProjectRootPriorityFinder:
                    @classmethod
                    def find_spec(cls, fullname, path=None, target=None):
                        if fullname.split(".", 1)[0] not in _tool_top_mods:
                            return None
                        search_paths = list(path) if path is not None else [_root]
                        return importlib.machinery.PathFinder.find_spec(fullname, search_paths, target)

                sys.meta_path.insert(0, _ToolProjectRootPriorityFinder)

            for _mod_k in list(sys.modules.keys()):
                if _mod_k == "config" or _mod_k == "core" or _mod_k.startswith("core."):
                    sys.modules.pop(_mod_k, None)

            _cfg_candidates = [os.path.join(_root, "config.py")]
            _meipass = getattr(sys, "_MEIPASS", "")
            if _meipass:
                _cfg_candidates.append(os.path.join(_meipass, "config.py"))
            for _root_cfg_py in _cfg_candidates:
                if os.path.isfile(_root_cfg_py):
                    _spec = importlib.util.spec_from_file_location("config", _root_cfg_py)
                    if _spec and _spec.loader:
                        _cfg_mod = importlib.util.module_from_spec(_spec)
                        _spec.loader.exec_module(_cfg_mod)
                        if hasattr(_cfg_mod, "CONFIG_DIR"):
                            sys.modules["config"] = _cfg_mod
                            break

        _raw_script = _tool_argv[0]
        _resolved_script = (
            _raw_script if os.path.isabs(_raw_script) else os.path.join(_root or os.getcwd(), _raw_script)
        )
        sys.argv = [_resolved_script] + _tool_argv[1:]
        runpy.run_path(_resolved_script, run_name="__main__")
    except SystemExit:
        raise
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        for _stream in (sys.stdout, sys.stderr):
            try:
                if _stream is not None:
                    _stream.flush()
            except Exception:
                pass
    sys.exit(0)

# 内置 iOS WDA 守护进程自举模式：一键启动真机 WDA 与 8100 端口转发
if "--internal-wda" in sys.argv:
    try:
        from desktop_app.core.path_resolver import SmartPathResolver
        _root = SmartPathResolver.get_project_root()
        if _root:
            if _root not in sys.path:
                sys.path.insert(0, _root)
            os.chdir(_root)
            _wda_script = os.path.join(_root, "scripts", "start_ios_wda.py")
            import runpy
            runpy.run_path(_wda_script, run_name="__main__")
    except Exception as _wda_err:
        print(f"❌ [内置 WDA 引擎启动异常]: {_wda_err}")
        sys.exit(1)
    sys.exit(0)


def _prepare_qt_runtime() -> None:
    """在 PyInstaller 环境及 Windows 下注册系统目录与 Qt6 原生 DLL/插件目录，彻底避免 DLL 符号冲突。"""
    global _QT_DLL_HANDLES

    # 优先将 Windows 原生系统核心 DLL 目录加入搜寻列表，确保 Qt6Core 正确链接系统 icuuc.dll
    if sys.platform == "win32":
        sys32_dir = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
        if os.path.isdir(sys32_dir):
            try:
                _QT_DLL_HANDLES.append(os.add_dll_directory(sys32_dir))
            except Exception:
                pass

    if not getattr(sys, "frozen", False):
        return

    exe_dir = os.path.dirname(sys.executable)
    bundle_dir = getattr(sys, "_MEIPASS", exe_dir)

    # 核心自愈：检测 _internal 中是否被误打包了冲突的第三方 icuuc.dll / icudt*.dll
    # PyQt6 在 Windows 下依赖系统原生 C:\Windows\System32\icuuc.dll
    # 若被第三方不兼容的 icu 覆盖，会导致 Qt6Core.dll 抛出 [WinError 127 找不到指定的程序]
    for bad_dll in ["icuuc.dll", "icudt78.dll", "icudt77.dll", "icudt76.dll"]:
        bad_path = os.path.join(bundle_dir, bad_dll)
        if os.path.exists(bad_path):
            try:
                isolated_path = bad_path + ".conflict_isolated"
                if os.path.exists(isolated_path):
                    os.remove(isolated_path)
                os.rename(bad_path, isolated_path)
            except Exception:
                pass

    qt_bin_dir = os.path.join(bundle_dir, "PyQt6", "Qt6", "bin")
    qt_plugins_dir = os.path.join(bundle_dir, "PyQt6", "Qt6", "plugins")

    for d in [bundle_dir, qt_bin_dir]:
        if os.path.isdir(d):
            try:
                _QT_DLL_HANDLES.append(os.add_dll_directory(d))
                cur_parts = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
                norm_d = os.path.normcase(os.path.normpath(d))
                deduped = [p for p in cur_parts if os.path.normcase(os.path.normpath(p)) != norm_d]
                os.environ["PATH"] = os.pathsep.join([d] + deduped)
            except Exception:
                pass

    if os.path.isdir(qt_plugins_dir):
        os.environ["QT_PLUGIN_PATH"] = qt_plugins_dir


_prepare_qt_runtime()

# 确保项目根路径优先注入 sys.path，支持脚本直接运行与打包环境
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_CURRENT_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

# 统一从桌面应用配置中心获取标准项目根目录
from desktop_app.config import PROJECT_ROOT

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
os.chdir(PROJECT_ROOT)

# 在本地工程源码目录下运行打包 EXE 时，优先加载本地 desktop_app 最新源码，确保 Ctrl+R 热重启实时生效
if getattr(sys, "frozen", False) and os.path.isdir(os.path.join(PROJECT_ROOT, "desktop_app", "ui")):
    try:
        import importlib.machinery
        if importlib.machinery.PathFinder in sys.meta_path:
            sys.meta_path.remove(importlib.machinery.PathFinder)
        sys.meta_path.insert(0, importlib.machinery.PathFinder)
        for _mod_name in list(sys.modules.keys()):
            if (
                _mod_name.startswith("desktop_app.ui")
                or _mod_name.startswith("desktop_app.ai")
                or _mod_name == "desktop_app.style"
            ):
                sys.modules.pop(_mod_name, None)
    except Exception:
        pass

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt, QtMsgType, qInstallMessageHandler
from PyQt6.QtGui import QFont

from desktop_app.core.paths import WRITABLE_ROOT
from desktop_app.style import LIGHT_LUXURY_QSS
from desktop_app.ui.main_window import MainWindow

_CRASH_LOG_FP = None
_CRASH_LOG_PATH: str = ""
_APP_LOG_PATH: str = ""
_PREV_QT_MSG_HANDLER = None


def _write_crash_record(title: str, body: str) -> None:
    """将致命错误或堆栈同步刷盘至 logs/desktop_crash.log，确保闪退前落盘可见。"""
    import datetime

    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
    text = f"\n==================== [{ts}] {title} ====================\n{body.rstrip()}\n"
    if _CRASH_LOG_FP is not None:
        try:
            _CRASH_LOG_FP.write(text)
            _CRASH_LOG_FP.flush()
            return
        except Exception:
            pass
    if _CRASH_LOG_PATH:
        try:
            with open(_CRASH_LOG_PATH, "a", encoding="utf-8", errors="replace") as fp:
                fp.write(text)
                fp.flush()
        except Exception:
            pass


def _setup_desktop_logging() -> None:
    """初始化桌面控制台滚动运行日志 (desktop_app.log) 与崩溃追踪日志 (desktop_crash.log)。"""
    global _CRASH_LOG_FP, _CRASH_LOG_PATH, _APP_LOG_PATH, _PREV_QT_MSG_HANDLER
    import faulthandler
    import logging
    import threading
    import traceback
    from logging.handlers import RotatingFileHandler

    log_dir = os.path.join(WRITABLE_ROOT, "logs")
    try:
        os.makedirs(log_dir, exist_ok=True)
    except Exception:
        return

    _APP_LOG_PATH = os.path.join(log_dir, "desktop_app.log")
    _CRASH_LOG_PATH = os.path.join(log_dir, "desktop_crash.log")

    # 1. 配置滚动运行日志 (单文件上限 5MB，保留 3 份)
    try:
        root_logger = logging.getLogger()
        has_app_handler = any(
            getattr(h, "baseFilename", "").lower() == os.path.abspath(_APP_LOG_PATH).lower()
            for h in root_logger.handlers
        )
        if not has_app_handler:
            fh = RotatingFileHandler(
                _APP_LOG_PATH,
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            fh.setFormatter(
                logging.Formatter("%(asctime)s [%(levelname)s] [%(name)s] [%(threadName)s] %(message)s")
            )
            root_logger.addHandler(fh)
            if root_logger.level == logging.NOTSET or root_logger.level > logging.INFO:
                root_logger.setLevel(logging.INFO)
        logging.getLogger("DesktopApp").info(
            "桌面端启动 | PID=%s | frozen=%s | Python=%s | WRITABLE_ROOT=%s",
            os.getpid(),
            getattr(sys, "frozen", False),
            sys.version.split()[0],
            WRITABLE_ROOT,
        )
    except Exception:
        pass

    # 2. 开启 faulthandler，在 C/C++ 底层崩溃 (SIGSEGV / SIGABRT / 0xc0000409) 时刷盘全线程调用栈
    try:
        _CRASH_LOG_FP = open(_CRASH_LOG_PATH, "a", encoding="utf-8", errors="replace")
        faulthandler.enable(file=_CRASH_LOG_FP, all_threads=True)
    except Exception:
        _CRASH_LOG_FP = None

    # 3. 捕获后台 Python 线程未处理异常
    def _thread_excepthook(args) -> None:
        tb_text = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
        thread_name = getattr(args.thread, "name", "unknown")
        logging.getLogger("DesktopApp").error("[后台线程未捕获异常 %s]\n%s", thread_name, tb_text)
        _write_crash_record(f"ThreadException ({thread_name})", tb_text)

    threading.excepthook = _thread_excepthook

    # 4. 捕获 Qt C++ 层 Warning / Critical / Fatal 消息（含 QThread 析构警告与 qFatal）
    def _qt_message_handler(msg_type, context, message: str) -> None:
        try:
            loc = ""
            if context and getattr(context, "file", None):
                loc = f" ({context.file}:{context.line})"
            full_msg = f"{message}{loc}"
            qt_logger = logging.getLogger("QtRuntime")
            if msg_type == QtMsgType.QtFatalMsg:
                py_stack = "".join(traceback.format_stack())
                qt_logger.critical("[QtFatal] %s", full_msg)
                _write_crash_record("QtFatalMsg", f"{full_msg}\n\nPython Stack:\n{py_stack}")
            elif msg_type == QtMsgType.QtCriticalMsg:
                qt_logger.error("[QtCritical] %s", full_msg)
                _write_crash_record("QtCriticalMsg", full_msg)
            elif msg_type == QtMsgType.QtWarningMsg:
                qt_logger.warning("[QtWarning] %s", full_msg)
        except Exception:
            pass

    _PREV_QT_MSG_HANDLER = qInstallMessageHandler(_qt_message_handler)


def handle_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    import logging
    import traceback
    err_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    try:
        logging.getLogger("DesktopApp").critical("[主线程未捕获异常]\n%s", err_msg)
    except Exception:
        pass
    _write_crash_record("UncaughtException", err_msg)
    try:
        if sys.stderr is not None:
            print(err_msg, file=sys.stderr)
    except Exception:
        pass
    try:
        from PyQt6.QtWidgets import QMessageBox, QSplashScreen
        from PyQt6.QtCore import Qt

        # 1. 彻底关闭并销毁任何遗留的闪屏/Splash窗口，杜绝闪屏死在屏幕上
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, QSplashScreen) or widget.inherits("QSplashScreen"):
                try:
                    widget.close()
                    widget.deleteLater()
                except Exception:
                    pass

        # 2. 异常提示窗口强制设置最上层置顶展示
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle("程序运行异常")
        log_hint = f"\n\n完整崩溃日志已保存至:\n{_CRASH_LOG_PATH}" if _CRASH_LOG_PATH else ""
        msg_box.setText(f"检测到运行错误:\n\n{err_msg}{log_hint}")
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)

        # 强制设置置顶标志
        msg_box.setWindowFlags(msg_box.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        msg_box.show()
        msg_box.raise_()
        msg_box.activateWindow()

        # Windows 原生 Win32 API 强制置顶 (HWND_TOPMOST = -1, SWP_NOMOVE | SWP_NOSIZE)
        if sys.platform == "win32":
            try:
                ctypes.windll.user32.SetWindowPos(
                    int(msg_box.winId()), -1, 0, 0, 0, 0, 0x0001 | 0x0002
                )
            except Exception:
                pass

        msg_box.exec()
    except Exception:
        pass

MAIN_WINDOW_TITLE = "三条 IM 自动化测试控制台"
_MUTEX_HANDLE = None


def _activate_existing_window() -> bool:
    """
    定位正在运行的应用主窗口，将其从最小化或后台状态中恢复并强制激活置顶到最前台。
    """
    if sys.platform != "win32":
        return False

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    target_hwnds = []

    # 1. 优先通过精确窗口标题寻找
    hwnd = user32.FindWindowW(None, MAIN_WINDOW_TITLE)
    if hwnd and user32.IsWindow(hwnd):
        target_hwnds.append(hwnd)
    else:
        # 2. 若标题动态附加了版本或状态，通过枚举窗口标题匹配
        WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def _enum_cb(h, _):
            if user32.IsWindow(h) and user32.IsWindowVisible(h):
                length = user32.GetWindowTextLengthW(h)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(h, buff, length + 1)
                    title = buff.value
                    if "三条" in title and "控制台" in title:
                        target_hwnds.append(h)
            return True

        user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)

    if not target_hwnds:
        return False

    h_target = target_hwnds[0]

    # 若窗口处于最小化，调用 SW_RESTORE (9) 恢复正常窗口；否则调用 SW_SHOW (5)
    SW_RESTORE = 9
    SW_SHOW = 5
    if user32.IsIconic(h_target):
        user32.ShowWindow(h_target, SW_RESTORE)
    else:
        user32.ShowWindow(h_target, SW_SHOW)

    # 突破 Windows 前台激活锁限制：通过 AttachThreadInput 临时共享输入队列实现绝对置顶
    try:
        fore_hwnd = user32.GetForegroundWindow()
        fore_thread = user32.GetWindowThreadProcessId(fore_hwnd, None)
        curr_thread = kernel32.GetCurrentThreadId()

        if fore_thread != curr_thread and fore_thread != 0:
            user32.AttachThreadInput(curr_thread, fore_thread, True)
            user32.SetForegroundWindow(h_target)
            user32.SetFocus(h_target)
            user32.AttachThreadInput(curr_thread, fore_thread, False)
        else:
            user32.SetForegroundWindow(h_target)
            user32.SetFocus(h_target)
    except Exception:
        user32.SetForegroundWindow(h_target)

    return True


def _acquire_single_instance_lock() -> bool:
    """
    单实例互斥锁：
    若当前已有实例在运行，自动唤醒前台窗口并返回 False；
    若为首个实例，成功获取系统全局命名互斥体并返回 True。
    支持 Ctrl+R 热重启平滑握手：等待旧进程彻底终结，杜绝时序竞争导致的闪退。
    """
    global _MUTEX_HANDLE
    if sys.platform != "win32":
        return True

    kernel32 = ctypes.windll.kernel32
    ERROR_ALREADY_EXISTS = 183
    mutex_name = "Local\\Santiao_IM_AutoTest_Console_SingleInstance_Mutex"

    # 1. 检测是否是由 Ctrl+R 热重启拉起的新进程
    restarting_pid = None
    for arg in sys.argv:
        if arg.startswith("--restart-from-pid="):
            try:
                restarting_pid = int(arg.split("=", 1)[1])
            except Exception:
                pass
            break

    # 若为热重启场景，新进程精准等待旧进程完全退出（毫秒级释放内核资源）
    if restarting_pid:
        PROCESS_SYNCHRONIZE = 0x00100000
        h_old_proc = kernel32.OpenProcess(PROCESS_SYNCHRONIZE, False, restarting_pid)
        if h_old_proc:
            # 最多等待 3000ms，旧进程一旦退出内核立即返回 WAIT_OBJECT_0
            kernel32.WaitForSingleObject(h_old_proc, 3000)
            kernel32.CloseHandle(h_old_proc)

    # 2. 循环重试获取互斥锁（热重启时轮询重试最多 20 次，每次 50ms）
    max_retries = 20 if restarting_pid else 1
    import time
    for _ in range(max_retries):
        if _MUTEX_HANDLE:
            kernel32.CloseHandle(_MUTEX_HANDLE)
            _MUTEX_HANDLE = None

        _MUTEX_HANDLE = kernel32.CreateMutexW(None, False, mutex_name)
        last_error = kernel32.GetLastError()
        if last_error != ERROR_ALREADY_EXISTS:
            return True
        time.sleep(0.05)

    # 3. 若多次重试后仍然冲突，且非热重启场景，则属于普通双击多开：激活已有窗口并退出
    for _ in range(5):
        if _activate_existing_window():
            break
        time.sleep(0.2)
    return False


def get_best_app_icon_path() -> Optional[str]:
    """优先获取原生 Windows 多分辨率 .ico 格式图标，其次为 png 矢量图"""
    base_res = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        os.path.join(base_res, "resources", "app_icon.ico"),
        os.path.join(base_res, "desktop_app", "resources", "app_icon.ico"),
        os.path.join(PROJECT_ROOT, "desktop_app", "resources", "app_icon.ico"),
        os.path.join(base_res, "resources", "app_icon.png"),
        os.path.join(base_res, "desktop_app", "resources", "app_icon.png"),
        os.path.join(PROJECT_ROOT, "desktop_app", "resources", "app_icon.png"),
        os.path.join(base_res, "resources", "sant_logo_hd.png"),
        os.path.join(base_res, "desktop_app", "resources", "sant_logo_hd.png"),
        os.path.join(PROJECT_ROOT, "desktop_app", "resources", "sant_logo_hd.png"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def apply_win32_window_icon(hwnd: int, ico_path: str) -> None:
    """
    通过 Windows Win32 API 强制向窗口句柄写入大/小图标句柄 (WM_SETICON)，
    彻底穿透并刷新 Windows 任务栏缓存，确保任务栏 100% 显示专属高清图标。
    """
    if sys.platform != "win32" or not ico_path or not os.path.exists(ico_path):
        return
    try:
        user32 = ctypes.windll.user32
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x00000010
        LR_DEFAULTSIZE = 0x00000040

        h_icon_big = user32.LoadImageW(
            None, ico_path, IMAGE_ICON,
            0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE
        )
        h_icon_small = user32.LoadImageW(
            None, ico_path, IMAGE_ICON,
            16, 16, LR_LOADFROMFILE
        )

        if h_icon_big:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_icon_big)
        if h_icon_small:
            user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_icon_small)
    except Exception:
        pass


def run_app():
    # 开启 Windows 4K/高分屏矢量渲染优化
    os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "1"

    # 注册 Windows 原生任务栏专属 AppId，确保任务栏独立显示专属高清图标
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SantiaoQA.AntiIM.Desktop.Platform")
        except Exception:
            pass

    app = QApplication(sys.argv)
    # 统一采用 Fusion 渲染风格，杜绝 Windows 11 原生 windows11 样式下 QToolTip 渲染为纯黑方块
    app.setStyle("Fusion")
    app.setApplicationName("三条 IM 自动化测试控制台")
    app.setOrganizationName("SantiaoQA")

    # 注入应用程序全局专属高清图标 (覆盖任务栏、主窗口与通知托盘)
    from PyQt6.QtGui import QIcon
    icon_path = get_best_app_icon_path()
    if icon_path:
        app.setWindowIcon(QIcon(icon_path))

    # 初始化桌面控制台运行日志与崩溃追踪 (desktop_app.log / desktop_crash.log)
    _setup_desktop_logging()

    # 安装全局轻量级操作日志过滤器（仅记录按钮点击、选项切换与弹窗启闭）
    try:
        from desktop_app.core.operation_logger import install_operation_audit
        install_operation_audit(app)
    except Exception:
        pass

    # 注册全局异常钩子
    sys.excepthook = handle_exception

    # 设置跨平台默认平滑字体（拉丁优先 Segoe UI，中文回退 PingFang SC / Microsoft YaHei）
    font = QFont()
    font.setFamilies(["Segoe UI", "PingFang SC", "Microsoft YaHei"])
    font.setPixelSize(12)
    font.setStyleStrategy(QFont.StyleStrategy.PreferAntialias)
    app.setFont(font)

    # 加载白金轻奢现代科技主题 (与 Web 端 1:1 对齐)
    app.setStyleSheet(LIGHT_LUXURY_QSS)

    # 毫秒级即时呈现轻奢启动画面，彻底消除 Windows 鼠标转圈盲等
    from desktop_app.ui.splash_screen import AppSplashScreen
    splash = AppSplashScreen()
    if icon_path:
        splash.setWindowIcon(QIcon(icon_path))
    splash.show()
    splash.update_progress(25, "正在初始化自动化引擎与运行时环境...")

    window = None
    try:
        splash.update_progress(65, "正在装载控制台架构与测试工作台...")
        window = MainWindow()
        if icon_path:
            window.setWindowIcon(QIcon(icon_path))

        splash.update_progress(100, "就绪，正在呈现主工作台...")
        window.show()
        window.repaint()
        app.processEvents()
        window.raise_()
        window.activateWindow()

        # 强制向 Win32 HWND 写入任务栏原生高清图标
        if sys.platform == "win32" and icon_path and icon_path.endswith(".ico"):
            apply_win32_window_icon(int(window.winId()), icon_path)
    finally:
        # 严禁使用会阻塞 waitForWindowExposed 导致闪屏卡死的 splash.finish(window)，改为确定性立即隐藏并销毁
        if splash is not None:
            try:
                splash.hide()
                splash.close()
                splash.deleteLater()
            except Exception:
                pass
        try:
            app.processEvents()
        except Exception:
            pass

    # 再次刷新以防 finish 过程覆盖任务栏图标
    if sys.platform == "win32" and icon_path and icon_path.endswith(".ico") and window:
        apply_win32_window_icon(int(window.winId()), icon_path)

    exit_code = app.exec()
    try:
        import logging
        logging.getLogger("DesktopApp").info("桌面端正常退出 | PID=%s | exit_code=%s", os.getpid(), exit_code)
        logging.shutdown()
    except Exception:
        pass
    try:
        if _CRASH_LOG_FP is not None:
            _CRASH_LOG_FP.flush()
    except Exception:
        pass
    sys.exit(exit_code)


if __name__ == '__main__':
    # 核心单实例保护：只允许启动一次，第二次启动自动激活并置顶已有窗口
    if not _acquire_single_instance_lock():
        sys.exit(0)
    run_app()
