# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 移动端测试页面
=======================================================
与 Web 端 (MobilePlatform.vue) 1:1 像素级复刻：
1. 顶部 Header：移动 IM 控制台 + 右侧药丸状态 Badge 组 (设备在线、用例总数、报告份数、刷新)
2. 水平主分栏 (main_h_splitter)：
   - 左侧：搜索框、四级用例树 (支持失败红点、运行各级胶囊按钮)、下方远程调试与参数配置折叠卡片
   - 右侧 (垂直分割器 right_v_splitter)：
     - 上半部：Allure 可视化测试报告看板 (状态药丸、精简视角、刷新报告、原生复刻 Allure 环形看板)
     - 下半部：终端实时执行日志 (自动滚屏、复制日志、清空终端，支持向上/向下拖拽吸底折叠/展开)
3. 零 WebView、纯原生 PyQt6 极速渲染、全量配置永久持久化
"""
import os
import sys
import re
import time
import json
import inspect
import shutil
import socket
import subprocess
import threading
from pathlib import Path
from typing import Optional, List, Dict, Any, Set, Tuple, Callable

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QComboBox, QCheckBox, QPushButton,
    QTreeWidget, QTreeWidgetItem, QSplitter,
    QPlainTextEdit, QFrame, QApplication,
    QHeaderView, QSizePolicy, QDialog, QTextBrowser, QProgressBar, QTextEdit
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QSize, QRectF, QByteArray
from PyQt6.QtGui import (
    QTextCursor, QFont, QTextCharFormat, QColor,
    QIcon, QPixmap, QPainter
)
try:
    from PyQt6.QtSvg import QSvgRenderer
except (ImportError, ModuleNotFoundError):
    QSvgRenderer = None

# 工业级运行时环境自愈：自适应注入项目根路径，同时完美兼容主程序模块化导入与独立脚本运行调试
_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_CURRENT_DIR))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from .. import config as _desktop_cfg_mod
    from ..config import desktop_config
    from ..core.device_manager import DeviceManager
    from ..core.test_collector import TestCollectorService
    from ..core.test_runner import TestExecutionWorker, clean_ansi_log
    from ..core.path_resolver import SmartPathResolver
    from ..core.paths import LOGS_DIR
    from ..core.report_scanner import get_reports_count
    from .allure_dashboard import AllureDashboardWidget
    from .receipt_dialog import WebReceiptDialog
    from .widgets import (
        create_console_header, apply_translucent_combo_popup, show_app_message,
        ConsoleLogHighlighter, scan_unified_connected_devices,
        get_lucide_icon, apply_lucide_icon, create_lucide_label, create_icon_heading,
        LucideButtonSpinner, LucideLabelSpinner, apply_compact_scrollbars, apply_monospace_font
    )
except (ImportError, ValueError):
    import desktop_app.config as _desktop_cfg_mod
    from desktop_app.config import desktop_config
    from desktop_app.core.device_manager import DeviceManager
    from desktop_app.core.test_collector import TestCollectorService
    from desktop_app.core.test_runner import TestExecutionWorker, clean_ansi_log
    from desktop_app.core.path_resolver import SmartPathResolver
    from desktop_app.core.paths import LOGS_DIR
    from desktop_app.core.report_scanner import get_reports_count
    from desktop_app.ui.allure_dashboard import AllureDashboardWidget
    from desktop_app.ui.receipt_dialog import WebReceiptDialog
    from desktop_app.ui.widgets import (
        create_console_header, apply_translucent_combo_popup, show_app_message,
        ConsoleLogHighlighter, scan_unified_connected_devices,
        get_lucide_icon, apply_lucide_icon, create_lucide_label, create_icon_heading,
        LucideButtonSpinner, LucideLabelSpinner, apply_compact_scrollbars, apply_monospace_font
    )


def _resolve_devices_yaml_path() -> str:
    root = SmartPathResolver.get_project_root() or _PROJECT_ROOT
    return os.path.join(root, "config", "devices.yaml")


def _fallback_read_devices_yaml_globals(yaml_path: Optional[str] = None) -> Dict[str, str]:
    path = yaml_path or _resolve_devices_yaml_path()
    result = {
        "current_env": "dev",
        "app_env": "prod",
        "current_platform": "android",
        "receiver_platform": "",
        "device3_platform": "",
    }
    if not os.path.isfile(path):
        return result
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        for key in ("current_env", "app_env", "current_platform", "receiver_platform", "device3_platform"):
            m = re.search(rf'^(?!\s*#)\s*{key}\s*:\s*["\']?([A-Za-z0-9_\-]+)["\']?', content, flags=re.MULTILINE)
            if m:
                result[key] = m.group(1).strip().lower()
    except Exception:
        pass
    return result


read_devices_yaml_globals = getattr(_desktop_cfg_mod, "read_devices_yaml_globals", _fallback_read_devices_yaml_globals)

def _detect_local_lan_ip() -> str:
    """获取本机真实有效局域网 IP"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class EnvInstallerThread(QThread):
    """跨平台移动端自动化环境一键静默安装工作线程"""

    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal(bool, str)

    def __init__(self, steps: List[Tuple[str, List[str], bool]], parent: Optional[QWidget] = None):
        """
        参数:
            steps: [(步骤名称, 命令参数列表, 是否允许失败跳过), ...]
        """
        super().__init__(parent)
        self.steps = steps

    @staticmethod
    def _clean_ansi(text: str) -> str:
        """移除终端 ANSI 转义控制符，保证日志台整洁可读"""
        return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", text)

    def _stream_process_output(self, proc: subprocess.Popen) -> None:
        """实时流式读取子进程输出（兼容 \\n 与 curl/npm 的 \\r 进度刷新），同步推送至日志台"""
        if not proc.stdout:
            return
        buf = ""
        last_cr_emit = 0.0
        while True:
            chunk = proc.stdout.read(256)
            if not chunk:
                break
            buf += chunk
            # 优先按标准换行符切分输出完整行
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                # 若单行内包含多段 \r 进度覆盖，仅保留最后有效段
                if "\r" in line:
                    line = line.rsplit("\r", 1)[-1]
                cleaned = self._clean_ansi(line).strip()
                if cleaned:
                    self.log_signal.emit(f"    {cleaned}")
            # 对仅含 \r 的下载进度条进行 0.6s 节流输出，避免高频刷屏同时确保进度可见
            if "\r" in buf:
                parts = buf.split("\r")
                latest = self._clean_ansi(parts[-2]).strip()
                buf = parts[-1]
                now = time.monotonic()
                if latest and (now - last_cr_emit >= 0.6):
                    last_cr_emit = now
                    self.log_signal.emit(f"    {latest}")
        if buf:
            cleaned = self._clean_ansi(buf).strip()
            if cleaned:
                self.log_signal.emit(f"    {cleaned}")

    def run(self):
        try:
            create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            env["NO_COLOR"] = "1"
            env["FORCE_COLOR"] = "0"
            for idx, (step_name, cmd_args, allow_fail) in enumerate(self.steps, 1):
                self.log_signal.emit(f"▶ [{idx}/{len(self.steps)}] {step_name} ...")
                self.log_signal.emit(f"  $ {' '.join(cmd_args)}")
                try:
                    proc = subprocess.Popen(
                        cmd_args,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        bufsize=1,
                        env=env,
                        creationflags=create_no_window if sys.platform == "win32" else 0,
                    )
                    self._stream_process_output(proc)
                    ret = proc.wait()
                    if ret == 0:
                        self.log_signal.emit(f"✅ [{step_name}] 安装完成！")
                    else:
                        if allow_fail:
                            self.log_signal.emit(f"⚠️ [{step_name}] 跳过或已存在 (退出码: {ret})")
                        else:
                            self.finished_signal.emit(False, f"步骤【{step_name}】执行失败 (退出码 {ret})，请查看日志。")
                            return
                except Exception as e:
                    if allow_fail:
                        self.log_signal.emit(f"⚠️ [{step_name}] 执行跳过: {e}")
                    else:
                        self.finished_signal.emit(False, f"步骤【{step_name}】异常: {e}")
                        return

            try:
                from desktop_app.core import path_resolver as _pr
                if hasattr(_pr, "ensure_cross_platform_path"):
                    _pr.ensure_cross_platform_path()
            except Exception:
                pass
            SmartPathResolver.discover_mobile_toolchain(force_refresh=True)
            self.finished_signal.emit(True, "所有缺失的移动端自动化运行环境及驱动安装完毕！")
        except Exception as e:
            self.finished_signal.emit(False, f"环境安装异常: {e}")


class MarkdownDocDialog(QDialog):
    """测试用例文档说明专用对话框（统一无框圆角白金卡片 + 应用内居中模态）"""

    def __init__(self, doc_path: str, title_name: str, parent: Optional[QWidget] = None):
        from desktop_app.ui.inspector.common.dialogs import _resolve_owner_window
        from desktop_app.ui.inspector.common.icons import create_modern_app_icon
        from PyQt6.QtWidgets import QGraphicsDropShadowEffect

        super().__init__(_resolve_owner_window(parent))
        self.doc_path = doc_path
        self._drag_pos = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal if self.parentWidget() else Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(f"用例文档说明 - {title_name}")
        self.setWindowIcon(create_modern_app_icon())
        self.resize(820, 620)
        self.setMinimumSize(640, 480)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(0)

        self.card = QFrame(self)
        self.card.setObjectName("MarkdownDocCard")
        self.card.setStyleSheet("""
            QFrame#MarkdownDocCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(15, 23, 42, 46))
        shadow.setOffset(0, 6)
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # 1. 统一 44px 顶部标题栏
        title_bar = QWidget(self.card)
        title_bar.setObjectName("docTitleBar")
        title_bar.setFixedHeight(44)
        title_bar.setStyleSheet("""
            QWidget#docTitleBar {
                background-color: #ffffff;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom: 1px solid #f1f5f9;
            }
        """)
        t_lay = QHBoxLayout(title_bar)
        t_lay.setContentsMargins(16, 0, 12, 0)
        t_lay.setSpacing(8)
        t_lay.addWidget(create_lucide_label("book_open.svg", "#2563EB", size=15, parent=title_bar))

        lbl_win_title = QLabel(f"用例文档说明 - {title_name}")
        lbl_win_title.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #0f172a; background: transparent; border: none;"
        )
        t_lay.addWidget(lbl_win_title, 1)

        btn_x = QPushButton("")
        btn_x.setFixedSize(24, 24)
        btn_x.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_x.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 4px; padding: 0px; }
            QPushButton:hover { background: #fee2e2; }
        """)
        apply_lucide_icon(btn_x, "x.svg", "#94a3b8", 13)
        btn_x.clicked.connect(self.reject)
        t_lay.addWidget(btn_x)
        card_layout.addWidget(title_bar)

        # 2. 中间内容区
        body = QWidget(self.card)
        body.setStyleSheet("background-color: #ffffff; border: none;")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(12)

        header_bar = QHBoxLayout()
        header_bar.setSpacing(10)

        icon_box = QFrame(body)
        icon_box.setObjectName("docIconBox")
        icon_box.setFixedSize(36, 36)
        icon_box.setStyleSheet("""
            QFrame#docIconBox {
                background-color: #eff6ff;
                border: 1px solid #dbeafe;
                border-radius: 8px;
            }
        """)
        ib_l = QVBoxLayout(icon_box)
        ib_l.setContentsMargins(0, 0, 0, 0)
        ib_l.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ib_l.addWidget(create_lucide_label("book_open.svg", "#2563EB", size=18, parent=icon_box))
        header_bar.addWidget(icon_box)

        title_info = QVBoxLayout()
        title_info.setSpacing(2)
        lbl_title = QLabel(f"用例文档: {os.path.basename(doc_path)}")
        lbl_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a; background: transparent; border: none;")
        lbl_path = QLabel(doc_path)
        lbl_path.setStyleSheet("font-size: 11px; color: #64748b; background: transparent; border: none;")
        title_info.addWidget(lbl_title)
        title_info.addWidget(lbl_path)
        header_bar.addLayout(title_info, 1)

        btn_open_external = QPushButton("在系统外部打开")
        btn_open_external.setFixedHeight(30)
        apply_lucide_icon(btn_open_external, "external_link.svg", "#475569", 13)
        btn_open_external.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open_external.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #334155;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #eff6ff;
                color: #2563eb;
                border-color: #93c5fd;
            }
        """)
        btn_open_external.clicked.connect(self._open_in_system)
        header_bar.addWidget(btn_open_external)
        layout.addLayout(header_bar)

        text_view = QTextBrowser(body)
        text_view.setStyleSheet("""
            QTextBrowser {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                padding: 14px;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
                font-size: 12px;
                line-height: 1.6;
                color: #1e293b;
            }
        """)
        apply_compact_scrollbars(text_view, min_thumb_len=28, max_thumb_len=72, thickness=5)
        try:
            with open(doc_path, "r", encoding="utf-8") as f:
                content = f.read()
            text_view.setMarkdown(content)
        except Exception as e:
            text_view.setPlainText(f"读取文档内容异常: {e}")
        layout.addWidget(text_view, stretch=1)
        card_layout.addWidget(body, stretch=1)

        # 3. 底部统一分割线按钮栏
        footer = QWidget(self.card)
        footer.setObjectName("docFooter")
        footer.setStyleSheet("""
            QWidget#docFooter {
                background-color: #ffffff;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
                border-top: 1px solid #f1f5f9;
            }
        """)
        b_box = QHBoxLayout(footer)
        b_box.setContentsMargins(20, 11, 20, 12)
        b_box.addStretch()

        btn_close = QPushButton("关闭")
        btn_close.setFixedSize(84, 32)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 0 16px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #1d4ed8; }
            QPushButton:pressed { background-color: #1e40af; }
        """)
        btn_close.clicked.connect(self.accept)
        b_box.addWidget(btn_close)
        card_layout.addWidget(footer)

        root_layout.addWidget(self.card)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        owner = self.parentWidget()
        if owner is not None and owner.isVisible():
            geo = owner.frameGeometry()
            self.move(
                geo.x() + (geo.width() - self.width()) // 2,
                geo.y() + (geo.height() - self.height()) // 2,
            )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag_pos is not None and event.buttons() == Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _open_in_system(self):
        try:
            if sys.platform == "win32":
                os.startfile(self.doc_path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", self.doc_path])
            else:
                subprocess.Popen(["xdg-open", self.doc_path])
        except Exception as e:
            show_app_message(self, "warning", "打开失败", f"调用系统程序打开文档失败:\n{e}")


class MobilePage(QWidget):
    """移动端自动化测试核心工作台 (1:1 像素级复刻 Web 端)"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.worker: Optional[TestExecutionWorker] = None
        self.catalog_data: List[Dict[str, Any]] = []
        self.last_report_dir: Optional[str] = None
        
        # 记录各节点执行状态：'failed', 'passed', '' (初始纯净就绪态，所有用例均展示默认空心球 ⚪ ⚙️)
        self.node_status_map: Dict[str, str] = {}

        self.lan_ip = _detect_local_lan_ip()
        self.total_case_count = 1383
        self._is_log_collapsed = False
        self._last_log_height = 240
        self._auto_scroll = True
        self.web_receipt_fields: List[Dict[str, str]] = []
        self._log_search_matches: List[QTextCursor] = []
        self._log_search_index: int = -1
        self._tree_all_expanded: bool = False
        self._sync_thread: Optional[QThread] = None
        self._stale_sync_threads: List[QThread] = []
        self._sync_cancel_event: Optional[threading.Event] = None
        self._sync_generation: int = 0
        self._sync_hide_timer: Optional[QTimer] = None
        self._top_refresh_dev_thread: Optional[QThread] = None
        self._search_timer_pending: bool = False
        self._appium_running: bool = False
        self._svc_action_busy: bool = False
        self._svc_action_thread: Optional[QThread] = None
        self._svc_probe_thread: Optional[QThread] = None
        self._scanned_devices: List[Tuple[str, str, bool]] = []
        self._detected_device_platforms: Dict[str, str] = {}

        self._is_loading_config = True
        self.init_ui()
        self.load_persisted_config()
        self._is_loading_config = False

        # 异步非阻塞错峰调度：优先极速呈现骨架与分割器，随后渐进加载用例、历史执行状态与设备检测
        QTimer.singleShot(40, self._restore_splitter_sizes)
        QTimer.singleShot(120, self.refresh_test_cases)
        QTimer.singleShot(260, self._restore_last_run_state)
        QTimer.singleShot(380, self.auto_detect_devices)
        QTimer.singleShot(520, self._refresh_report_pill_count)
        QTimer.singleShot(650, self._refresh_appium_svc_state_async)

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(10)

        # 1. 顶部主控制台 Header 栏 (标题 + 右侧药丸状态 Badge 组)
        top_header = self._create_top_header()
        root_layout.addWidget(top_header)

        # 2. 左右核心大水平分割器 (main_h_splitter) - 完全隐形无粗条，保留 6px 可拖拽热区与 ↔ 光标
        self.main_h_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_h_splitter.setHandleWidth(6)
        self.main_h_splitter.setStyleSheet("""
            QSplitter::handle:horizontal,
            QSplitter::handle:horizontal:hover,
            QSplitter::handle:horizontal:pressed {
                background-color: transparent;
                border: none;
            }
        """)

        # 2.1 左边栏：用例搜索、用例树与参数配置
        left_sidebar = self._create_left_sidebar()
        self.main_h_splitter.addWidget(left_sidebar)

        # 2.2 右边栏：垂直分割器 (上半部 Allure 报告展示区 + 下半部 终端实时执行日志)
        right_panel = self._create_right_panel()
        right_panel.setMinimumWidth(0)
        right_panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.main_h_splitter.addWidget(right_panel)

        # 设置左边栏与右边栏的初始宽度比例 (约 35% : 65%)，允许右侧自由压缩与贴边折叠隐藏
        self.main_h_splitter.setStretchFactor(0, 4)
        self.main_h_splitter.setStretchFactor(1, 6)
        self.main_h_splitter.setCollapsible(0, False)
        self.main_h_splitter.setCollapsible(1, True)
        self.main_h_splitter.splitterMoved.connect(self._on_h_splitter_moved)

        # 赋予水平手柄平滑左右调节光标 (↔)
        h_handle = self.main_h_splitter.handle(1)
        if h_handle:
            h_handle.setCursor(Qt.CursorShape.SplitHCursor)

        root_layout.addWidget(self.main_h_splitter, stretch=1)

    # ==================== 1. 顶部主 Header 构建 ====================
    def _create_top_header(self) -> QWidget:
        # 标题右侧紧邻：Appium 服务集群与设备检测控制区
        svc_btn_group = QFrame()
        svc_btn_group.setObjectName("svcBtnGroup")
        svc_btn_group.setStyleSheet("""
            QFrame#svcBtnGroup {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        svc_layout = QHBoxLayout(svc_btn_group)
        svc_layout.setContentsMargins(4, 3, 4, 3)
        svc_layout.setSpacing(6)

        # 按钮 1: 智能启停服务 (合并启动与关闭：待机 启动服务 / 运行中 关闭服务 / 执行中禁用防重入)
        self.btn_toggle_svc = QPushButton("启动服务")
        self.btn_toggle_svc.setFixedHeight(30)
        self.btn_toggle_svc.setToolTip("后台静默启动 Appium 服务集群 (4723 / 4724 / 4725 端口)")
        self.btn_toggle_svc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_svc.setStyleSheet(self._get_toggle_svc_stylesheet(running=False))
        self._apply_button_icon(self.btn_toggle_svc, "play.svg", "#15803D", 14)
        self.btn_toggle_svc.clicked.connect(self._toggle_appium_service)
        svc_layout.addWidget(self.btn_toggle_svc)

        # 按钮 2: 检测服务 (综合体检 Appium 端口与三端在线设备)
        self.btn_check_svc = QPushButton("检测服务")
        self.btn_check_svc.setFixedHeight(30)
        self.btn_check_svc.setToolTip("检测 Appium 4723 / 4724 / 4725 服务端口及 Android / 鸿蒙 / iOS 在线设备")
        self.btn_check_svc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_check_svc.setStyleSheet("""
            QPushButton {
                background-color: #eff6ff;
                color: #1d4ed8;
                border: 1px solid #bfdbfe;
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #dbeafe;
                border-color: #93c5fd;
                color: #1e40af;
            }
            QPushButton:pressed {
                background-color: #bfdbfe;
                border-color: #3b82f6;
            }
            QPushButton:disabled {
                background-color: #f8fafc;
                color: #94a3b8;
                border-color: #e2e8f0;
            }
        """)
        self._apply_button_icon(self.btn_check_svc, "search.svg", "#1D4ED8", 14)
        self.btn_check_svc.clicked.connect(self._check_appium_and_devices)
        svc_layout.addWidget(self.btn_check_svc)

        # 按钮 3: 一键装环境 (自动安装 Node.js / Appium / 三端驱动 / ADB / libimobiledevice)
        self.btn_install_env = QPushButton("一键装环境")
        self.btn_install_env.setFixedHeight(30)
        self.btn_install_env.setToolTip("自动检测并一键安装 Node.js、Appium 2.x、三端驱动 (XCUITest/UIAutomator2/HarmonyOS) 及调试工具链")
        self.btn_install_env.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_install_env.setStyleSheet("""
            QPushButton {
                background-color: #fffbeb;
                color: #b45309;
                border: 1px solid #fde68a;
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #fef3c7;
                border-color: #fcd34d;
                color: #92400e;
            }
            QPushButton:pressed {
                background-color: #fde68a;
                border-color: #f59e0b;
            }
            QPushButton:disabled {
                background-color: #f8fafc;
                color: #94a3b8;
                border-color: #e2e8f0;
            }
        """)
        self._apply_button_icon(self.btn_install_env, "settings.svg", "#B45309", 14)
        self.btn_install_env.clicked.connect(self._install_mobile_environment)
        svc_layout.addWidget(self.btn_install_env)

        # 按钮 4: 一键启动 iOS WDA 服务 (免 Xcode/免外部 Python 拉起真机 WDA + 8100 端口转发)
        self.btn_start_wda = QPushButton("启动 WDA")
        self.btn_start_wda.setFixedHeight(30)
        self.btn_start_wda.setToolTip("一键启动 iOS 真机 WebDriverAgent 守护服务并转发 8100 端口至本机")
        self.btn_start_wda.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start_wda.setStyleSheet("""
            QPushButton {
                background-color: #f5f3ff;
                color: #6d28d9;
                border: 1px solid #ddd6fe;
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #ede9fe;
                border-color: #c4b5fd;
                color: #5b21b6;
            }
            QPushButton:pressed {
                background-color: #ddd6fe;
                border-color: #8b5cf6;
            }
        """)
        self._apply_button_icon(self.btn_start_wda, "smartphone.svg", "#6D28D9", 14)
        self.btn_start_wda.clicked.connect(self._start_ios_wda_service)
        svc_layout.addWidget(self.btn_start_wda)

        header_card, self.top_status_pill = create_console_header(
            icon_emoji="📱",
            main_title="移动 IM 控制台",
            sub_title="Appium 移动端自动化测试",
            extra_widget=svc_btn_group,
            on_refresh=self._on_top_refresh_clicked,
        )
        self.lbl_device_pill = self.top_status_pill.lbl_device
        self.lbl_case_pill = self.top_status_pill.lbl_case
        self.lbl_report_pill = self.top_status_pill.lbl_report
        return header_card

    # ==================== 2. 左边栏构建 (上部用例树 + 下部参数配置) ====================
    def _create_left_sidebar(self) -> QWidget:
        container = QFrame()
        container.setProperty("class", "panel-card")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # 2.1 搜索输入框与等高 30px Lucide 纯图标工具按钮组 (展开 / 折叠 / 同步)
        search_box = QHBoxLayout()
        search_box.setContentsMargins(0, 0, 0, 0)
        search_box.setSpacing(6)

        search_wrap = QFrame()
        search_wrap.setObjectName("caseSearchBox")
        search_wrap.setFixedHeight(30)
        search_wrap.setStyleSheet("""
            QFrame#caseSearchBox {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
            QFrame#caseSearchBox:hover {
                border-color: #93c5fd;
            }
        """)
        sw_layout = QHBoxLayout(search_wrap)
        sw_layout.setContentsMargins(8, 0, 4, 0)
        sw_layout.setSpacing(6)
        sw_layout.addWidget(create_lucide_label("search.svg", "#94A3B8", size=14, parent=search_wrap))

        self.edit_search = QLineEdit()
        self.edit_search.setPlaceholderText("输入关键字模糊搜索用例...")
        self.edit_search.setStyleSheet("""
            QLineEdit {
                border: none;
                background: transparent;
                color: #0f172a;
                font-size: 12px;
                padding: 0px;
            }
        """)
        sw_layout.addWidget(self.edit_search, stretch=1)

        btn_clear_search = QPushButton("")
        btn_clear_search.setFixedSize(20, 20)
        btn_clear_search.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear_search.setToolTip("清空搜索关键字")
        btn_clear_search.setVisible(False)
        btn_clear_search.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                border-radius: 4px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #f1f5f9;
            }
        """)
        self._apply_button_icon(btn_clear_search, "x.svg", "#94A3B8", 12)
        btn_clear_search.clicked.connect(self.edit_search.clear)
        sw_layout.addWidget(btn_clear_search)

        def _on_case_search_changed(txt: str) -> None:
            btn_clear_search.setVisible(bool(txt))
            self._filter_test_cases(txt)

        self.edit_search.textChanged.connect(_on_case_search_changed)
        search_box.addWidget(search_wrap, stretch=1)

        tool_icon_btn_qss = """
            QPushButton {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #93c5fd;
            }
            QPushButton:pressed {
                background-color: #dbeafe;
                border-color: #3b82f6;
            }
            QPushButton:disabled {
                background-color: #f8fafc;
                border-color: #e2e8f0;
            }
        """

        self.btn_toggle_expand = QPushButton("")
        self.btn_toggle_expand.setFixedSize(30, 30)
        self.btn_toggle_expand.setToolTip("展开全部用例节点")
        self.btn_toggle_expand.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_expand.setStyleSheet(tool_icon_btn_qss)
        self._apply_button_icon(self.btn_toggle_expand, "expand_all.svg", "#475569", 14)
        self.btn_toggle_expand.clicked.connect(self._toggle_expand_collapse_all)
        search_box.addWidget(self.btn_toggle_expand)

        self.btn_sync = QPushButton("")
        self.btn_sync.setFixedSize(30, 30)
        self.btn_sync.setToolTip("全量同步本地 tests 目录用例（同步中再次点击可随时取消）")
        self.btn_sync.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sync.setStyleSheet(tool_icon_btn_qss)
        self._apply_button_icon(self.btn_sync, "refresh.svg", "#475569", 14)
        self.btn_sync.clicked.connect(self._on_sync_button_clicked)
        search_box.addWidget(self.btn_sync)

        layout.addLayout(search_box)

        # 2.1.5 极简非侵入式内联同步状态条（仅同步期间显示，不弹窗、不遮挡主界面）
        self.sync_inline_bar = QFrame()
        self.sync_inline_bar.setObjectName("syncInlineBar")
        self.sync_inline_bar.setVisible(False)
        self.sync_inline_bar.setStyleSheet("""
            QFrame#syncInlineBar {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
            }
        """)
        sib_layout = QVBoxLayout(self.sync_inline_bar)
        sib_layout.setContentsMargins(8, 5, 6, 5)
        sib_layout.setSpacing(4)

        sib_top = QHBoxLayout()
        sib_top.setContentsMargins(0, 0, 0, 0)
        sib_top.setSpacing(6)
        self.lbl_sync_inline_icon = create_lucide_label("loader.svg", "#2563EB", size=12, parent=self.sync_inline_bar)
        self._sync_inline_spinner = LucideLabelSpinner(self.lbl_sync_inline_icon, "loader.svg", "#2563EB", size=12)
        sib_top.addWidget(self.lbl_sync_inline_icon)

        self.lbl_sync_inline_text = QLabel("正在后台同步测试用例...")
        self.lbl_sync_inline_text.setStyleSheet(
            "color: #475569; font-size: 11px; font-weight: 600; background: transparent; border: none;"
        )
        sib_top.addWidget(self.lbl_sync_inline_text, stretch=1)

        self.btn_sync_inline_cancel = QPushButton("取消")
        self.btn_sync_inline_cancel.setFixedHeight(20)
        self.btn_sync_inline_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_sync_inline_cancel.setStyleSheet("""
            QPushButton {
                background: transparent;
                color: #64748b;
                border: 1px solid transparent;
                border-radius: 4px;
                padding: 0 6px;
                font-size: 11px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #fef2f2;
                color: #dc2626;
                border-color: #fecaca;
            }
        """)
        self.btn_sync_inline_cancel.clicked.connect(self._cancel_live_sync)
        sib_top.addWidget(self.btn_sync_inline_cancel)
        sib_layout.addLayout(sib_top)

        self.sync_inline_progress = QProgressBar()
        self.sync_inline_progress.setFixedHeight(3)
        self.sync_inline_progress.setTextVisible(False)
        self.sync_inline_progress.setRange(0, 0)
        self.sync_inline_progress.setStyleSheet("""
            QProgressBar {
                background-color: #e2e8f0;
                border-radius: 1px;
                border: none;
            }
            QProgressBar::chunk {
                background-color: #2563eb;
                border-radius: 1px;
            }
        """)
        sib_layout.addWidget(self.sync_inline_progress)
        layout.addWidget(self.sync_inline_bar)

        # 2.2 四级用例树 (隐藏头部，简洁纯净，极细 3px 滚动条)
        self.tree = QTreeWidget()
        self.tree.setObjectName("caseTree")
        self.tree.setHeaderHidden(True)
        self.tree.setIconSize(QSize(16, 16))
        _tree_icon_dir = self._resolve_tree_icon_dir()
        _chevron_right = (_tree_icon_dir / "chevron_right.svg").as_posix() if (_tree_icon_dir / "chevron_right.svg").is_file() else ""
        _chevron_down = (_tree_icon_dir / "chevron_down.svg").as_posix() if (_tree_icon_dir / "chevron_down.svg").is_file() else ""
        _branch_qss = ""
        if _chevron_right and _chevron_down:
            _branch_qss = f"""
            QTreeWidget#caseTree::branch:has-children:!has-siblings:closed,
            QTreeWidget#caseTree::branch:closed:has-children:has-siblings {{
                image: url("{_chevron_right}");
            }}
            QTreeWidget#caseTree::branch:open:has-children:!has-siblings,
            QTreeWidget#caseTree::branch:open:has-children:has-siblings {{
                image: url("{_chevron_down}");
            }}
            """
        self.tree.setStyleSheet(_branch_qss + """
            QTreeWidget#caseTree {
                show-decoration-selected: 1;
            }
            QTreeWidget#caseTree::branch {
                background: transparent;
                border: none;
            }
            QTreeWidget#caseTree::branch:hover {
                background-color: #f8fafc;
            }
            QTreeWidget#caseTree::branch:selected,
            QTreeWidget#caseTree::branch:selected:hover {
                background-color: #eff6ff;
            }
            QTreeWidget#caseTree::item {
                border-radius: 0px;
                border: none;
                padding-left: 4px;
                padding-right: 4px;
            }
            QTreeWidget#caseTree::item:hover {
                background-color: #f8fafc;
                color: #0f172a;
            }
            QTreeWidget#caseTree::item:selected,
            QTreeWidget#caseTree::item:selected:hover {
                background-color: #eff6ff;
                color: #2563eb;
                font-weight: 600;
            }
        """)
        apply_compact_scrollbars(self.tree, min_thumb_len=28, max_thumb_len=64, thickness=5)
        self.tree.setColumnCount(2)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.tree.setColumnWidth(1, 142)
        self.tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.tree.itemClicked.connect(self._on_tree_item_clicked)
        self.tree.itemExpanded.connect(self._on_tree_item_expanded)
        self.tree.itemCollapsed.connect(self._on_tree_item_collapsed)
        self.tree.itemDoubleClicked.connect(self._on_tree_item_double_clicked)
        layout.addWidget(self.tree, stretch=1)

        # 2.3 底部：远程测试与参数配置面板 (可折叠，支持独立滚动)
        params_wrapper = self._create_params_panel_wrapper()
        layout.addWidget(params_wrapper)

        return container

    @staticmethod
    def _normalize_platform_value(raw: str) -> str:
        """归一化平台值为标准小写标识：ios / android / harmonyos"""
        val = (raw or "").strip().lower()
        if val in ("ios", "apple", "xcuitest"):
            return "ios"
        if val in ("harmonyos", "harmony", "hos", "ohos", "openharmony"):
            return "harmonyos"
        return "android"

    @staticmethod
    def _extract_clean_udid(raw_text: str) -> str:
        """从下拉框文本中提取纯净 UDID（自动剥离尾部 [在线]/[节点名] 等状态标签）"""
        text = (raw_text or "").strip()
        if not text:
            return ""
        return text.split(" ")[0].strip()

    @classmethod
    def _extract_platform_from_udid_text(cls, raw_text: str) -> str:
        """从 'UDID [iOS]' 等下拉项文本中解析平台标识，未匹配返回空字符串"""
        m = re.search(r"\[(iOS|Android|HarmonyOS)\]", raw_text or "", flags=re.IGNORECASE)
        if not m:
            return ""
        return cls._normalize_platform_value(m.group(1))

    @staticmethod
    def _set_combo_by_data(combo: QComboBox, target_val: str) -> None:
        """按 itemData 安全定位下拉框选项"""
        norm = (target_val or "").strip().lower()
        for idx in range(combo.count()):
            if str(combo.itemData(idx) or "").strip().lower() == norm:
                combo.setCurrentIndex(idx)
                return

    @staticmethod
    def _apply_translucent_combo_popup(combo: QComboBox) -> None:
        """为下拉框应用全应用统一的圆角白色半透明浮层样式"""
        apply_translucent_combo_popup(combo)

    def _create_platform_combo(self) -> QComboBox:
        """创建标准三端平台下拉框 (iOS / Android / HarmonyOS)，固定 126px 确保全称完整显示不截断"""
        combo = QComboBox()
        combo.addItem("iOS", "ios")
        combo.addItem("Android", "android")
        combo.addItem("HarmonyOS", "harmonyos")
        combo.setFixedWidth(126)
        combo.setFixedHeight(30)
        self._apply_translucent_combo_popup(combo)
        return combo

    @staticmethod
    def _create_panel_divider() -> QFrame:
        """创建面板内极细水平分割线"""
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFixedHeight(1)
        line.setStyleSheet("background-color: #e2e8f0; border: none;")
        return line

    def _create_device_row(
        self,
        slot_idx: int,
        label_text: str,
        tooltip: str,
    ) -> Tuple[QHBoxLayout, QComboBox, QComboBox]:
        """创建单行紧凑设备配置（标签 + 三端平台下拉 + UDID 可编辑下拉）"""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        lbl = QLabel(label_text)
        lbl.setFixedWidth(44)
        lbl.setToolTip(tooltip)
        lbl.setStyleSheet("color: #334155; font-size: 12px; font-weight: 600;")

        combo_plat = self._create_platform_combo()
        combo_plat.setToolTip(f"{tooltip}目标平台 (iOS / Android / HarmonyOS)")

        combo_udid = QComboBox()
        combo_udid.setEditable(True)
        combo_udid.setFixedHeight(30)
        self._apply_translucent_combo_popup(combo_udid)
        if combo_udid.lineEdit():
            combo_udid.lineEdit().setPlaceholderText("留空回退 devices.yaml，或点刷新真机")

        combo_udid.currentTextChanged.connect(
            lambda txt, idx=slot_idx: self._on_udid_text_changed(idx, txt)
        )
        combo_plat.currentIndexChanged.connect(
            lambda _i, idx=slot_idx: self._on_slot_platform_changed(idx)
        )

        row.addWidget(lbl)
        row.addWidget(combo_plat)
        row.addWidget(combo_udid, stretch=1)
        return row, combo_plat, combo_udid

    def _create_appium_url_row(self, label_text: str, default_port: int) -> Tuple[QHBoxLayout, QComboBox]:
        """创建折叠区内的单行 Appium 服务地址配置"""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        lbl = QLabel(label_text)
        lbl.setFixedWidth(44)
        lbl.setStyleSheet("color: #475569; font-size: 12px; font-weight: 600;")

        combo = QComboBox()
        combo.setEditable(True)
        combo.setFixedHeight(30)
        self._apply_translucent_combo_popup(combo)
        combo.addItem(f"{self.lan_ip}:{default_port} (局域网本机)")
        combo.addItem(f"127.0.0.1:{default_port} (本地)")
        if combo.lineEdit():
            combo.lineEdit().setPlaceholderText(f"默认 127.0.0.1:{default_port}")
        combo.currentTextChanged.connect(self._on_config_changed)

        row.addWidget(lbl)
        row.addWidget(combo, stretch=1)
        return row, combo

    def _create_params_panel_wrapper(self) -> QWidget:
        """参数面板容器（与全站白金轻奢风 100% 统一：扁平无灰块、三端直排、控制台优先同步 devices.yaml）"""
        self.params_card = QFrame()
        self.params_card.setObjectName("paramsCard")
        self.params_card.setStyleSheet("""
            QFrame#paramsCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
            QFrame#paramsCard QWidget#paramsBody,
            QFrame#paramsCard QWidget#appiumUrlsContainer,
            QFrame#paramsCard QLabel,
            QFrame#paramsCard QCheckBox {
                background-color: transparent;
            }
            QFrame#paramsCard QComboBox {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 2px 24px 2px 8px;
                font-size: 12px;
                color: #0f172a;
                min-height: 24px;
            }
            QFrame#paramsCard QComboBox::drop-down {
                width: 22px;
                border-left: 1px solid #e2e8f0;
                border-top-right-radius: 5px;
                border-bottom-right-radius: 5px;
                background-color: #ffffff;
            }
            QFrame#paramsCard QComboBox:hover {
                border-color: #94a3b8;
            }
            QFrame#paramsCard QComboBox:focus,
            QFrame#paramsCard QComboBox:on {
                border: 1px solid #2563eb;
            }
            QFrame#paramsCard QComboBox:editable QLineEdit {
                background-color: transparent;
                border: none;
                padding: 0px 2px;
                font-size: 12px;
                color: #0f172a;
            }
            QFrame#paramsCard QLineEdit {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 4px 8px;
                font-size: 12px;
                color: #0f172a;
                min-height: 20px;
            }
            QFrame#paramsCard QLineEdit:focus {
                border: 1px solid #2563eb;
            }
            QFrame#paramsCard QCheckBox {
                color: #334155;
                font-size: 12px;
                spacing: 6px;
            }
        """)
        card_layout = QVBoxLayout(self.params_card)
        card_layout.setContentsMargins(12, 10, 12, 10)
        card_layout.setSpacing(8)

        # 标题栏：仅保留高频的【刷新真机】与【收起】
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(6)
        lbl_icon = create_lucide_label("plug.svg", "#2563EB", size=14, parent=self.params_card)
        header_row.addWidget(lbl_icon)

        lbl_params_title = QLabel("测试环境与设备配置")
        lbl_params_title.setStyleSheet("font-weight: 700; color: #0f172a; font-size: 13px;")
        header_row.addWidget(lbl_params_title)
        header_row.addStretch()

        self.btn_refresh_devs = QPushButton("刷新真机")
        self.btn_refresh_devs.setProperty("class", "btn-mini")
        self.btn_refresh_devs.setFixedHeight(28)
        self.btn_refresh_devs.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh_devs.setToolTip("一次性扫描当前连接的所有 iOS / Android / HarmonyOS 在线真机")
        self._apply_button_icon(self.btn_refresh_devs, "refresh.svg", "#2563EB", 13)
        self.btn_refresh_devs.setStyleSheet("""
            QPushButton {
                background-color: #eff6ff;
                color: #2563eb;
                border: 1px solid #bfdbfe;
                border-radius: 6px;
                padding: 0 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #dbeafe;
                border-color: #93c5fd;
                color: #1d4ed8;
            }
            QPushButton:pressed {
                background-color: #bfdbfe;
            }
            QPushButton:disabled {
                background-color: #eff6ff;
                color: #2563eb;
                border: 1px solid #93c5fd;
            }
        """)
        self._refresh_devs_spinner = LucideButtonSpinner(
            self.btn_refresh_devs,
            orig_svg="refresh.svg",
            orig_color="#2563EB",
            icon_size=13,
            loading_svg="refresh.svg",
            loading_color="#2563EB",
        )
        self.btn_refresh_devs.clicked.connect(self._refresh_all_real_devices)
        header_row.addWidget(self.btn_refresh_devs)

        self.btn_toggle_collapse = QPushButton("收起")
        self.btn_toggle_collapse.setProperty("class", "btn-mini")
        self.btn_toggle_collapse.setFixedHeight(28)
        self.btn_toggle_collapse.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_collapse.clicked.connect(self._toggle_params_collapse)
        header_row.addWidget(self.btn_toggle_collapse)

        card_layout.addLayout(header_row)

        # 表单主体 (扁平清爽分区，零嵌套套娃白框)
        self.params_body = QWidget()
        self.params_body.setObjectName("paramsBody")
        body_layout = QVBoxLayout(self.params_body)
        body_layout.setContentsMargins(0, 2, 0, 0)
        body_layout.setSpacing(7)

        # 1. 全局运行环境（两列均分：设备池 current_env + 业务环境 app_env）
        env_row = QHBoxLayout()
        env_row.setContentsMargins(0, 0, 0, 0)
        env_row.setSpacing(8)

        lbl_env = QLabel("设备池")
        lbl_env.setFixedWidth(44)
        lbl_env.setStyleSheet("color: #475569; font-size: 12px; font-weight: 600;")
        self.combo_env = QComboBox()
        self.combo_env.setFixedHeight(30)
        self._apply_translucent_combo_popup(self.combo_env)
        self.combo_env.addItem("dev", "dev")
        self.combo_env.addItem("test", "test")
        self.combo_env.setToolTip("设备池配置组（运行时通过环境变量覆盖生效，不改写 config/devices.yaml）")
        self.combo_env.currentIndexChanged.connect(self._on_config_changed)

        lbl_app_env = QLabel("业务环境")
        lbl_app_env.setStyleSheet("color: #475569; font-size: 12px; font-weight: 600;")
        self.combo_app_env = QComboBox()
        self.combo_app_env.setFixedHeight(30)
        self._apply_translucent_combo_popup(self.combo_app_env)
        self.combo_app_env.addItem("prod", "prod")
        self.combo_app_env.addItem("gray", "gray")
        self.combo_app_env.addItem("test", "test")
        self.combo_app_env.setToolTip("后端业务环境（prod/gray/test，运行时通过环境变量覆盖生效，不改写 config/devices.yaml）")
        self.combo_app_env.currentIndexChanged.connect(self._on_config_changed)

        env_row.addWidget(lbl_env)
        env_row.addWidget(self.combo_env, stretch=1)
        env_row.addSpacing(4)
        env_row.addWidget(lbl_app_env)
        env_row.addWidget(self.combo_app_env, stretch=1)
        body_layout.addLayout(env_row)

        body_layout.addWidget(self._create_panel_divider())

        # 2. 三端设备一字排开（均可独立选 iOS / Android / HarmonyOS 及对应 UDID，支持任意组合同时启动）
        dev1_row, self.combo_plat1, self.combo_udid1 = self._create_device_row(
            1, "设备 1", "设备 1（发送端 / 主控，运行时通过环境变量生效，不改写 devices.yaml）"
        )
        body_layout.addLayout(dev1_row)

        dev2_row, self.combo_plat2, self.combo_udid2 = self._create_device_row(
            2, "设备 2", "设备 2（接收端 / 协同，运行时通过环境变量生效，不改写 devices.yaml）"
        )
        body_layout.addLayout(dev2_row)

        dev3_row, self.combo_plat3, self.combo_udid3 = self._create_device_row(
            3, "设备 3", "设备 3（第三端 / 三机并发，运行时通过环境变量生效，不改写 devices.yaml）"
        )
        body_layout.addLayout(dev3_row)

        # 3. 远程 Appium 服务地址（默认收起，本机默认 4723 / 4724 / 4725，远程联调时展开修改）
        appium_toggle_row = QHBoxLayout()
        appium_toggle_row.setContentsMargins(0, 0, 0, 0)
        self.btn_toggle_appium_urls = QPushButton("▸ 远程 Appium 服务地址 (4723 / 4724 / 4725)")
        self.btn_toggle_appium_urls.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_appium_urls.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #64748b;
                border: none;
                padding: 2px 0px;
                font-size: 12px;
                font-weight: 600;
                text-align: left;
            }
            QPushButton:hover {
                color: #2563eb;
            }
        """)
        self.btn_toggle_appium_urls.clicked.connect(self._toggle_appium_urls)
        appium_toggle_row.addWidget(self.btn_toggle_appium_urls)
        appium_toggle_row.addStretch()
        body_layout.addLayout(appium_toggle_row)

        self.appium_urls_container = QWidget()
        self.appium_urls_container.setObjectName("appiumUrlsContainer")
        appium_urls_layout = QVBoxLayout(self.appium_urls_container)
        appium_urls_layout.setContentsMargins(0, 0, 0, 2)
        appium_urls_layout.setSpacing(5)

        srv1_row, self.combo_appium1 = self._create_appium_url_row("服务 1", 4723)
        srv2_row, self.combo_appium2 = self._create_appium_url_row("服务 2", 4724)
        srv3_row, self.combo_appium3 = self._create_appium_url_row("服务 3", 4725)
        appium_urls_layout.addLayout(srv1_row)
        appium_urls_layout.addLayout(srv2_row)
        appium_urls_layout.addLayout(srv3_row)
        self.appium_urls_container.setVisible(False)
        body_layout.addWidget(self.appium_urls_container)

        body_layout.addWidget(self._create_panel_divider())

        # 4. 业务调试变量 (私聊 / 群聊)
        lbl_box_chat = QHBoxLayout()
        lbl_box_chat.setContentsMargins(0, 0, 0, 0)
        lbl_box_chat.setSpacing(6)
        lbl_chat_title = QLabel("业务调试变量 (私聊 / 群聊)")
        lbl_chat_title.setStyleSheet("color: #475569; font-size: 12px; font-weight: 600;")
        lbl_box_chat.addWidget(lbl_chat_title)
        lbl_box_chat.addStretch()

        self.btn_save_chat = QPushButton("保存")
        self.btn_save_chat.setProperty("class", "btn-mini")
        self.btn_save_chat.setFixedHeight(28)
        self.btn_save_chat.setToolTip("保存当前私聊用户与群聊名称，开启持久化记忆模式")
        self.btn_save_chat.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                border: 1px solid #1d4ed8;
                border-radius: 6px;
                padding: 0 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
            QPushButton:pressed {
                background-color: #1e40af;
            }
        """)
        self.btn_save_chat.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_chat.clicked.connect(self._save_chat_vars)

        self.btn_clear_chat = QPushButton("清空")
        self.btn_clear_chat.setProperty("class", "btn-mini")
        self.btn_clear_chat.setFixedHeight(28)
        self.btn_clear_chat.setToolTip("清空输入框内容并同步重置持久化数据")
        self.btn_clear_chat.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #64748b;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 0 10px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #fef2f2;
                border-color: #fca5a5;
                color: #dc2626;
            }
            QPushButton:pressed {
                background-color: #fee2e2;
            }
        """)
        self.btn_clear_chat.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_chat.clicked.connect(self._clear_chat_vars)

        lbl_box_chat.addWidget(self.btn_save_chat)
        lbl_box_chat.addWidget(self.btn_clear_chat)
        body_layout.addLayout(lbl_box_chat)

        chat_vars_row = QHBoxLayout()
        chat_vars_row.setContentsMargins(0, 0, 0, 0)
        chat_vars_row.setSpacing(6)
        self.edit_private_chat = QLineEdit()
        self.edit_private_chat.setFixedHeight(30)
        self.edit_private_chat.setPlaceholderText("私聊用户 (如: test209-11)")
        self.edit_private_chat.textChanged.connect(self._on_config_changed)
        self.edit_private_chat.returnPressed.connect(self._save_chat_vars)

        self.edit_group_chat = QLineEdit()
        self.edit_group_chat.setFixedHeight(30)
        self.edit_group_chat.setPlaceholderText("群聊名称 (如: 测试交流群)")
        self.edit_group_chat.textChanged.connect(self._on_config_changed)
        self.edit_group_chat.returnPressed.connect(self._save_chat_vars)

        chat_vars_row.addWidget(self.edit_private_chat)
        chat_vars_row.addWidget(self.edit_group_chat)
        body_layout.addLayout(chat_vars_row)

        # 5. 调试模式
        self.chk_debug_mode = QCheckBox("调试模式 (用例失败保持现场)")
        self.chk_debug_mode.setIcon(get_lucide_icon("bug.svg", "#64748B", size=13))
        self.chk_debug_mode.setIconSize(QSize(13, 13))
        self.chk_debug_mode.toggled.connect(self._on_config_changed)
        body_layout.addWidget(self.chk_debug_mode)

        card_layout.addWidget(self.params_body)
        return self.params_card

    # ==================== 3. 右边栏构建 (垂直分割器：上方报告 + 下方终端) ====================
    def _create_right_panel(self) -> QWidget:
        # 右侧使用垂直分割器，完全隐形无灰条/粗蓝条，保留 6px 可拖拽热区与 ↕ 光标
        self.right_v_splitter = QSplitter(Qt.Orientation.Vertical)
        self.right_v_splitter.setHandleWidth(6)
        self.right_v_splitter.setStyleSheet("""
            QSplitter::handle:vertical,
            QSplitter::handle:vertical:hover,
            QSplitter::handle:vertical:pressed {
                background-color: transparent;
                border: none;
            }
        """)

        # 3.1 上半部分：Allure 测试报告展示区
        report_section = self._create_report_section()
        self.right_v_splitter.addWidget(report_section)

        # 3.2 下半部分：终端实时执行日志区
        terminal_section = self._create_terminal_section()
        self.right_v_splitter.addWidget(terminal_section)

        # 设置比例：报告区 55%，日志区 45% (保证充裕的初始视野)
        self.right_v_splitter.setStretchFactor(0, 5)
        self.right_v_splitter.setStretchFactor(1, 5)
        self.right_v_splitter.setCollapsible(0, False)
        self.right_v_splitter.setCollapsible(1, True)
        self.right_v_splitter.splitterMoved.connect(self._on_right_splitter_moved)

        # 赋予垂直把手明显的调整大小光标 (上下双向箭头 ↕)
        handle = self.right_v_splitter.handle(1)
        if handle:
            handle.setCursor(Qt.CursorShape.SplitVCursor)

        # 初始尺寸分配 (报告区 450px，终端区 230px，随时自由向上向下拖动改变大小)
        self.right_v_splitter.setSizes([450, 230])

        return self.right_v_splitter

    def _create_report_section(self) -> QWidget:
        panel = QFrame()
        panel.setProperty("class", "panel-card")
        # 允许自由压缩至 60px 高及 0px 宽，彻底解除 QSplitter 拖动死锁
        panel.setMinimumHeight(60)
        panel.setMinimumWidth(0)
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)

        # 顶部工具栏 (绝无溢出，只放核心控制项)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(2, 0, 2, 0)
        header_row.setSpacing(10)

        report_head_wrap, _ = create_icon_heading(
            "bar_chart_3.svg",
            "#2563EB",
            "测试报告展示 (Allure 可视化面板)",
            text_qss="font-weight: 700; color: #0f172a; font-size: 13px; background: transparent; border: none;",
            icon_size=15,
            spacing=6,
            parent=panel,
        )
        header_row.addWidget(report_head_wrap)

        # 状态胶囊药丸 (默认准备就绪)
        self.lbl_status_pill = QLabel("● 准备就绪")
        self.lbl_status_pill.setStyleSheet("""
            background-color: #ecfdf5;
            color: #059669;
            border: 1px solid #a7f3d0;
            border-radius: 12px;
            padding: 3px 10px;
            font-weight: 700;
            font-size: 11px;
        """)
        header_row.addWidget(self.lbl_status_pill)

        header_row.addStretch()

        # 1. 填写 Web 回执
        btn_receipt = QPushButton("填写 Web 回执")
        btn_receipt.setFixedHeight(30)
        btn_receipt.setStyleSheet("""
            QPushButton {
                background-color: #ecfdf5;
                color: #059669;
                border: 1px solid #a7f3d0;
                border-radius: 6px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #d1fae5;
                color: #047857;
                border-color: #6ee7b7;
            }
            QPushButton:pressed {
                background-color: #a7f3d0;
            }
        """)
        self._apply_button_icon(btn_receipt, "file_pen.svg", "#059669", 14)
        btn_receipt.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_receipt.clicked.connect(self._on_click_receipt)
        header_row.addWidget(btn_receipt)

        # 2. 视角切换下拉框 (精简视角 / 完整视角)
        self.combo_view_role = QComboBox()
        self.combo_view_role.addItem("精简视角", "business")
        self.combo_view_role.addItem("完整视角", "tech")
        self.combo_view_role.setFixedSize(132, 30)
        self.combo_view_role.setStyleSheet("""
            QComboBox {
                font-size: 12px;
                font-weight: 600;
                padding-left: 10px;
                padding-right: 28px;
            }
        """)
        self._apply_translucent_combo_popup(self.combo_view_role)
        self.combo_view_role.currentIndexChanged.connect(self._on_role_view_changed)
        header_row.addWidget(self.combo_view_role)

        # 3. 刷新报告 (纯白底 / 极速科技蓝文字与边框，超高对比清晰度)
        self.btn_refresh_report = QPushButton("刷新报告")
        self.btn_refresh_report.setFixedHeight(30)
        self.btn_refresh_report.setToolTip("在应用内刷新 Allure 可视化报告")
        self.btn_refresh_report.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #2563eb;
                border: 1.5px solid #2563eb;
                border-radius: 6px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #eff6ff;
                border-color: #1d4ed8;
                color: #1d4ed8;
            }
            QPushButton:pressed {
                background-color: #dbeafe;
            }
            QPushButton:disabled {
                background-color: #eff6ff;
                border-color: #93c5fd;
                color: #2563eb;
            }
        """)
        self._apply_button_icon(self.btn_refresh_report, "refresh.svg", "#2563EB", 14)
        self._refresh_report_spinner = LucideButtonSpinner(
            self.btn_refresh_report,
            orig_svg="refresh.svg",
            orig_color="#2563EB",
            icon_size=14,
            loading_svg="refresh.svg",
            loading_color="#2563EB",
        )
        self.btn_refresh_report.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh_report.clicked.connect(self.open_allure_report)
        header_row.addWidget(self.btn_refresh_report)

        # 4. 核心运行按钮 (实心科技蓝，白字高对比度)
        self.btn_run = QPushButton("运行选中")
        self.btn_run.setFixedHeight(30)
        self.btn_run.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                border: 1px solid #1d4ed8;
                border-radius: 6px;
                padding: 0 16px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
                border-color: #1e40af;
            }
            QPushButton:pressed {
                background-color: #1e40af;
            }
            QPushButton:disabled {
                background-color: #bfdbfe;
                color: #ffffff;
                border-color: #bfdbfe;
            }
        """)
        self._apply_button_icon(self.btn_run, "play.svg", "#FFFFFF", 14, disabled_color="#FFFFFF")
        self.btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run.clicked.connect(self.run_selected_tests)
        header_row.addWidget(self.btn_run)

        # 5. 终止按钮 (霓虹红，启用实心红白字，禁用柔和灰字浅边框)
        self.btn_stop = QPushButton("终止")
        self.btn_stop.setFixedHeight(30)
        self.btn_stop.setStyleSheet("""
            QPushButton {
                background-color: #e11d48;
                color: #ffffff;
                border: 1px solid #be123c;
                border-radius: 6px;
                padding: 0 14px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #be123c;
            }
            QPushButton:pressed {
                background-color: #9f1239;
            }
            QPushButton:disabled {
                background-color: #ffffff;
                color: #94a3b8;
                border: 1px solid #e2e8f0;
            }
        """)
        self._apply_button_icon(self.btn_stop, "square.svg", "#FFFFFF", 13, disabled_color="#94A3B8")
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_current_test)
        header_row.addWidget(self.btn_stop)

        layout.addLayout(header_row)

        # 嵌入 1:1 原生自绘的 Allure 看板 (默认初始就绪，不展示旧历史假数据)
        self.allure_dashboard = AllureDashboardWidget()
        layout.addWidget(self.allure_dashboard, stretch=1)

        return panel

    def _create_terminal_section(self) -> QWidget:
        panel = QFrame()
        panel.setProperty("class", "panel-card")
        panel.setMinimumHeight(35)
        panel.setMinimumWidth(0)
        panel.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        # 终端顶部工具栏 (滚屏、复制、清屏固定在此，彻底消灭顶栏拥挤)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(2, 0, 2, 0)
        header_row.setSpacing(8)

        term_head_wrap, _ = create_icon_heading(
            "terminal.svg",
            "#475569",
            "终端实时执行日志",
            text_qss="font-weight: 700; color: #0f172a; font-size: 13px; background: transparent; border: none;",
            icon_size=14,
            spacing=6,
            parent=panel,
        )
        header_row.addWidget(term_head_wrap)

        # 正在执行状态提示
        self.lbl_running_case = QLabel("等待启动测试任务")
        self.lbl_running_case.setStyleSheet("color: #64748b; font-size: 11px; margin-left: 6px;")
        header_row.addWidget(self.lbl_running_case)

        header_row.addStretch()

        # 日志检索胶囊工具框 (与右侧工具按钮严格等高 28px、6px 圆角)
        search_box = QFrame()
        search_box.setObjectName("logSearchBox")
        search_box.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        search_box.setFixedHeight(28)
        search_box.setMaximumWidth(210)
        search_box.setStyleSheet("""
            QFrame#logSearchBox {
                background: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
            QFrame#logSearchBox:hover {
                border-color: #3b82f6;
            }
        """)
        s_layout = QHBoxLayout(search_box)
        s_layout.setContentsMargins(6, 1, 4, 1)
        s_layout.setSpacing(2)

        s_layout.addWidget(create_lucide_label("search.svg", "#94A3B8", size=12, parent=search_box))

        self.edit_log_search = QLineEdit()
        self.edit_log_search.setPlaceholderText("搜索日志...")
        self.edit_log_search.setFixedWidth(115)
        self.edit_log_search.setStyleSheet("""
            QLineEdit {
                border: none;
                background: transparent;
                font-size: 12px;
                color: #0f172a;
                padding: 1px 2px;
            }
        """)
        self.edit_log_search.textChanged.connect(self._on_log_search_changed)
        self.edit_log_search.returnPressed.connect(self._search_log_next)
        s_layout.addWidget(self.edit_log_search)

        self.lbl_log_search_count = QLabel("0/0")
        self.lbl_log_search_count.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.lbl_log_search_count.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600; min-width: 24px; border: none; background: transparent;")
        self.lbl_log_search_count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s_layout.addWidget(self.lbl_log_search_count)

        btn_search_prev = QPushButton("▲")
        btn_search_prev.setToolTip("定位到上一个匹配项 (Shift+Enter)")
        btn_search_prev.setFixedSize(18, 18)
        btn_search_prev.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_search_prev.setStyleSheet("""
            QPushButton {
                border: none;
                background: transparent;
                color: #475569;
                font-size: 10px;
                font-weight: bold;
                border-radius: 2px;
            }
            QPushButton:hover {
                background: #e2e8f0;
                color: #0f172a;
            }
        """)
        btn_search_prev.clicked.connect(self._search_log_prev)
        s_layout.addWidget(btn_search_prev)

        btn_search_next = QPushButton("▼")
        btn_search_next.setToolTip("定位到下一个匹配项 (Enter)")
        btn_search_next.setFixedSize(18, 18)
        btn_search_next.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_search_next.setStyleSheet("""
            QPushButton {
                border: none;
                background: transparent;
                color: #475569;
                font-size: 10px;
                font-weight: bold;
                border-radius: 2px;
            }
            QPushButton:hover {
                background: #e2e8f0;
                color: #0f172a;
            }
        """)
        btn_search_next.clicked.connect(self._search_log_next)
        s_layout.addWidget(btn_search_next)

        header_row.addWidget(search_box)

        # 自动滚屏胶囊按钮 (与终端工具栏统一 28px 高)
        self.btn_toggle_autoscroll = QPushButton("自动滚屏")
        self.btn_toggle_autoscroll.setProperty("class", "btn-mini")
        self.btn_toggle_autoscroll.setFixedHeight(28)
        self.btn_toggle_autoscroll.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_button_icon(self.btn_toggle_autoscroll, "status_passed.svg", "#059669", 13)
        self.btn_toggle_autoscroll.clicked.connect(self._toggle_autoscroll)
        header_row.addWidget(self.btn_toggle_autoscroll)

        btn_copy = QPushButton("复制日志")
        btn_copy.setProperty("class", "btn-mini")
        btn_copy.setFixedHeight(28)
        btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_button_icon(btn_copy, "copy.svg", "#475569", 13)
        btn_copy.clicked.connect(self._copy_logs)
        header_row.addWidget(btn_copy)

        btn_clear = QPushButton("清空终端")
        btn_clear.setProperty("class", "btn-mini")
        btn_clear.setFixedHeight(28)
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.clicked.connect(self.clear_console)
        header_row.addWidget(btn_clear)

        # 终端折叠胶囊按键
        self.btn_collapse_terminal = QPushButton("▾ 收起")
        self.btn_collapse_terminal.setProperty("class", "btn-mini")
        self.btn_collapse_terminal.setFixedHeight(28)
        self.btn_collapse_terminal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse_terminal.clicked.connect(self.toggle_terminal_visibility)
        header_row.addWidget(self.btn_collapse_terminal)

        layout.addLayout(header_row)

        # 纯白语义彩色日志终端
        self.console = QPlainTextEdit()
        self.console.setProperty("class", "console-log")
        self.console.setReadOnly(True)
        self.console.setMinimumHeight(40)
        self.console.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._console_highlighter = ConsoleLogHighlighter(self.console.document())
        apply_monospace_font(self.console, 12)
        apply_compact_scrollbars(self.console, min_thumb_len=28, max_thumb_len=72, thickness=5)
        
        # 默认展示专业的引擎就绪日志提示
        default_log_text = (
            "[系统准备就绪] 三条 IM 原生移动自动化测试引擎已初始化。\n"
            "[操作说明] 1. 在左侧用例树选择用例，点击【运行目录】、【运行文件】、【运行类】或单条用例的【运行】。\n"
            "           2. 或直接点击顶部【🚀 运行选中】启动测试。\n"
            "           3. 测试执行期间控制台将实时输出日志，测试完成后右侧看板将自动实时动态解析并呈现最新测试报告。\n"
        )
        self.console.setPlainText(default_log_text)
        layout.addWidget(self.console, stretch=1)

        # 底部状态行
        self.status_bar = QLabel("就绪 - 随时可以启动测试任务")
        self.status_bar.setStyleSheet("color: #64748b; font-size: 11px;")
        layout.addWidget(self.status_bar)

        return panel

    # ==================== 4. 垂直与水平分割器拖拽折叠与记忆恢复 ====================
    def _on_h_splitter_moved(self, pos: int, index: int):
        """左右主布局分割器拖拽调整：支持自由缩放，拖至右边距（<= 40px）时自动吸附隐藏，向左拖动恢复"""
        sizes = self.main_h_splitter.sizes()
        if len(sizes) == 2 and sum(sizes) > 0:
            total = sum(sizes)
            right_w = sizes[1]
            if 0 < right_w <= 40:
                self.main_h_splitter.blockSignals(True)
                self.main_h_splitter.setSizes([total, 0])
                self.main_h_splitter.blockSignals(False)
                sizes = [total, 0]
            desktop_config.set("mobile", "splitter_h_sizes", sizes)

    def _on_right_splitter_moved(self, pos: int, index: int):
        """当下半部分高度拖动到最底部（<= 30px）时吸底折叠隐藏，向上拖动恢复"""
        sizes = self.right_v_splitter.sizes()
        if len(sizes) > 1:
            bottom_h = sizes[1]
            if bottom_h <= 30:
                self._is_log_collapsed = True
                self.btn_collapse_terminal.setText("▴ 展开")
            else:
                self._is_log_collapsed = False
                self._last_log_height = max(bottom_h, 180)
                self.btn_collapse_terminal.setText("▾ 收起")
            desktop_config.set("mobile", "splitter_v_sizes", sizes)
            desktop_config.set("mobile", "log_collapsed", self._is_log_collapsed)
            desktop_config.set("mobile", "last_log_height", self._last_log_height)

    def toggle_terminal_visibility(self):
        """一键平滑折叠或展开下半部分日志终端"""
        sizes = self.right_v_splitter.sizes()
        total = sum(sizes)
        if self._is_log_collapsed:
            target_h = getattr(self, "_last_log_height", 230)
            self.right_v_splitter.setSizes([total - target_h, target_h])
            self._is_log_collapsed = False
            self.btn_collapse_terminal.setText("▾ 收起")
        else:
            if len(sizes) > 1 and sizes[1] > 30:
                self._last_log_height = sizes[1]
            self.right_v_splitter.setSizes([total, 0])
            self._is_log_collapsed = True
            self.btn_collapse_terminal.setText("▴ 展开")
        desktop_config.set("mobile", "splitter_v_sizes", self.right_v_splitter.sizes())
        desktop_config.set("mobile", "log_collapsed", self._is_log_collapsed)
        desktop_config.set("mobile", "last_log_height", self._last_log_height)

    def _restore_splitter_sizes(self):
        """在首屏几何布局稳定后二次精确应用分割器尺寸，确保像素级还原"""
        cfg = desktop_config.get_section("mobile")
        h_sizes = cfg.get("splitter_h_sizes", None)
        if h_sizes and isinstance(h_sizes, list) and len(h_sizes) == 2 and sum(h_sizes) > 0:
            self.main_h_splitter.setSizes(h_sizes)

        v_sizes = cfg.get("splitter_v_sizes", None)
        if v_sizes and isinstance(v_sizes, list) and len(v_sizes) == 2 and sum(v_sizes) > 0:
            if not getattr(self, "_is_log_collapsed", False):
                self.right_v_splitter.setSizes(v_sizes)

    def save_layout_state(self):
        """退出应用时完整同步分割器尺寸与调试变量"""
        h_sizes = self.main_h_splitter.sizes()
        if len(h_sizes) == 2 and sum(h_sizes) > 0:
            desktop_config.set("mobile", "splitter_h_sizes", h_sizes)
        v_sizes = self.right_v_splitter.sizes()
        if len(v_sizes) == 2 and sum(v_sizes) > 0:
            desktop_config.set("mobile", "splitter_v_sizes", v_sizes)
            desktop_config.set("mobile", "log_collapsed", self._is_log_collapsed)
            desktop_config.set("mobile", "last_log_height", self._last_log_height)

        if hasattr(self, 'edit_private_chat') and hasattr(self, 'edit_group_chat'):
            desktop_config.set("mobile", "private_chat_name", self.edit_private_chat.text().strip())
            desktop_config.set("mobile", "group_chat_name", self.edit_group_chat.text().strip())

        if hasattr(self, 'params_body'):
            desktop_config.set("mobile", "params_collapsed", not self.params_body.isVisible())

        self._save_tree_state()

    def _set_autoscroll_state(self, enabled: bool):
        """设置自动滚屏（向下滚动）状态与 UI 展现 (True: 启动向下滚动, False: 停止向下滚动)"""
        self._auto_scroll = bool(enabled)
        if self._auto_scroll:
            self.btn_toggle_autoscroll.setText("自动滚屏")
            self._apply_button_icon(self.btn_toggle_autoscroll, "status_passed.svg", "#059669", 13)
            self.btn_toggle_autoscroll.setStyleSheet(
                "background-color: #ecfdf5; color: #059669; font-size: 12px; font-weight: 700; "
                "border: 1px solid #a7f3d0; border-radius: 6px; padding: 0 10px;"
            )
            self.btn_toggle_autoscroll.setToolTip("当前状态: 已开启向下自动滚屏 (新日志产生时自动向下滚动至最底部)")
            self._scroll_to_bottom()
        else:
            self.btn_toggle_autoscroll.setText("滚屏暂停")
            self._apply_button_icon(self.btn_toggle_autoscroll, "param_idle.svg", "#64748B", 13)
            self.btn_toggle_autoscroll.setStyleSheet(
                "background-color: #ffffff; color: #64748b; font-size: 12px; font-weight: 600; "
                "border: 1px solid #cbd5e1; border-radius: 6px; padding: 0 10px;"
            )
            self.btn_toggle_autoscroll.setToolTip("当前状态: 已关闭向下自动滚屏 (可随意向上翻阅排查历史日志)")

    def _scroll_to_bottom(self):
        """仅向下滚动日志终端垂直滚动条至最底部，严禁改变水平横向位置"""
        v_bar = self.console.verticalScrollBar()
        if v_bar:
            v_bar.setValue(v_bar.maximum())

    def _toggle_autoscroll(self):
        """切换自动向下滚屏状态，并持久化写入配置 (启动为 True，未启动为 False)"""
        new_state = not getattr(self, "_auto_scroll", True)
        self._set_autoscroll_state(new_state)
        desktop_config.set("mobile", "auto_scroll_log", self._auto_scroll)

    # ==================== 5. 用例树构建与状态呈现 (1:1 复刻红框与红点) ====================
    def _create_tree_action_widget(self, text: str, btn_class: str, width: int, on_click) -> QWidget:
        container = QWidget()
        container.setObjectName("treeActionWrap")
        container.setStyleSheet("QWidget#treeActionWrap { background: transparent; border: none; }")
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(0)
        layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        btn = QPushButton(text)
        btn.setProperty("class", btn_class)
        btn.setFixedSize(width, 22)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(on_click)

        layout.addWidget(btn)
        return container

    def _update_node_action_button(self, item: QTreeWidgetItem, status: str):
        """
        右侧操作按钮保持全局统一的空心透明胶囊风格，不随测试用例执行结果改变颜色；
        悬浮 (hover) 态统一在全局 QSS 中高亮为翡翠绿，不需要区分对待。
        """
        widget = self.tree.itemWidget(item, 1)
        if not widget:
            return
        buttons = widget.findChildren(QPushButton)
        for btn in buttons:
            if btn.styleSheet():
                btn.setStyleSheet("")

    def _create_file_node_actions(self, file_path: str, display_name: str) -> QWidget:
        """为二级文件节点创建【📄 文档】与【运行文件】双胶囊按钮组件"""
        container = QWidget()
        container.setObjectName("treeActionWrap")
        container.setStyleSheet("QWidget#treeActionWrap { background: transparent; border: none; }")
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 4, 0)
        layout.setSpacing(4)
        layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # 1. 文档按钮 (点击打开 test_docs 对应文档)
        btn_doc = QPushButton("文档")
        btn_doc.setProperty("class", "tree-pill-btn-doc")
        btn_doc.setToolTip(f"查看【{display_name}】对应的测试用例文档说明")
        btn_doc.setFixedSize(56, 22)
        btn_doc.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_button_icon(btn_doc, "file.svg", "#475569", 12)
        btn_doc.clicked.connect(lambda ch, f=file_path, n=display_name: self._open_test_doc(f, n))
        layout.addWidget(btn_doc)

        # 2. 运行文件按钮
        btn_run = QPushButton("运行文件")
        btn_run.setProperty("class", "tree-pill-btn-file")
        btn_run.setToolTip(f"批量执行【{display_name}】中的全部测试用例")
        btn_run.setFixedSize(66, 22)
        btn_run.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_run.clicked.connect(lambda ch, f=file_path, n=display_name: self._run_target_node(f, n))
        layout.addWidget(btn_run)

        return container

    def _find_test_doc_path(self, file_path_or_target: str, display_name: str) -> Optional[Path]:
        """
        智能解析测试文件对应的文档说明路径：
        1. 动态获取 test_docs 根目录（兼顾开发态与打包安装态，无写死路径）
        2. 基于测试文件名 stem 深度全量检索匹配
        3. 基于 display_name 中文关键词深度模糊检索匹配
        """
        project_root = Path(SmartPathResolver.get_project_root())
        candidates = [
            project_root / "test_docs",
            Path(sys.executable).parent / "test_docs",
            Path.cwd() / "test_docs"
        ]
        doc_root: Optional[Path] = None
        for c in candidates:
            if c.is_dir():
                doc_root = c
                break

        if not doc_root:
            return None

        # 提取文件基本名称，例如 test_smoke_chat.py -> test_smoke_chat
        file_stem = Path(file_path_or_target).stem.lower()

        # 优先级 1: 文档名中精确包含测试文件 stem (例如 【冒烟测试-单聊-基础与设置】test_smoke_chat.md)
        for p in doc_root.rglob("*.md"):
            p_name = p.stem.lower()
            if p_name.endswith(file_stem) or f"{file_stem}" in p_name:
                return p

        # 优先级 2: 文档名中包含中文 display_name (如 "单聊-基础与设置")
        clean_display = re.sub(r"[^\w\u4e00-\u9fa5]", "", display_name)
        if clean_display:
            for p in doc_root.rglob("*.md"):
                p_clean = re.sub(r"[^\w\u4e00-\u9fa5]", "", p.stem)
                if clean_display in p_clean or p_clean in clean_display:
                    return p

        return None

    def _open_test_doc(self, file_path: str, display_name: str):
        """点击文档按钮，弹出对应的测试用例文档说明"""
        doc_path = self._find_test_doc_path(file_path, display_name)
        if not doc_path or not doc_path.is_file():
            self.append_log(f"⚠ 未在 test_docs 目录下找到与【{display_name}】({file_path}) 对应的用例文档。")
            show_app_message(
                self, "warning", "未找到文档",
                f"未在 test_docs 目录中检索到与以下用例对应的说明文档：\n\n• 模块: {display_name}\n• 文件: {file_path}"
            )
            return

        self.append_log(f"📖 正在打开用例文档说明: {doc_path.name}")
        dialog = MarkdownDocDialog(str(doc_path), display_name, self)
        dialog.exec()

    def _on_sync_button_clicked(self) -> None:
        """同步按钮一体化点击：空闲时启动后台同步，同步中再次点击直接取消"""
        if self._sync_thread is not None and self._sync_thread.isRunning():
            self._cancel_live_sync()
        else:
            self._trigger_live_sync()

    def _reset_sync_ui(self, hide_bar: bool = True) -> None:
        """复位同步按钮与内联状态条到默认就绪态"""
        if hasattr(self, "_sync_inline_spinner"):
            self._sync_inline_spinner.stop()
        if hasattr(self, "btn_sync"):
            self._apply_button_icon(self.btn_sync, "refresh.svg", "#475569", 14)
            self.btn_sync.setToolTip("全量同步本地 tests 目录用例（同步中再次点击可随时取消）")
        if hide_bar and hasattr(self, "sync_inline_bar"):
            self.sync_inline_bar.setVisible(False)

    def _cancel_live_sync(self) -> None:
        """立即取消进行中的后台用例同步并终止底层子进程"""
        if self._sync_thread is None:
            self._reset_sync_ui(hide_bar=True)
            return

        if self._sync_hide_timer is not None:
            self._sync_hide_timer.stop()

        self._sync_generation += 1
        if self._sync_cancel_event is not None:
            self._sync_cancel_event.set()
            self._sync_cancel_event = None

        running_worker = self._sync_thread
        self._stale_sync_threads.append(running_worker)
        self._sync_thread = None

        self._reset_sync_ui(hide_bar=True)
        self.append_log("⏹ [Sync] 已取消本次测试用例同步，当前用例树保持不变。")

    def _trigger_live_sync(self):
        """后台异步同步本地测试用例（无遮挡弹窗、零 UI 卡顿、支持随时点击取消）"""
        if self._sync_thread is not None and self._sync_thread.isRunning():
            return

        if self._sync_hide_timer is not None:
            self._sync_hide_timer.stop()

        self._sync_generation += 1
        current_gen = self._sync_generation
        cancel_ev = threading.Event()
        self._sync_cancel_event = cancel_ev

        # 1. 同步按钮直接切换为珊瑚红取消图标，展开极简内联流动进度条（不弹窗遮挡）
        if hasattr(self, "btn_sync"):
            self._apply_button_icon(self.btn_sync, "x.svg", "#DC2626", 14)
            self.btn_sync.setToolTip("正在后台同步测试用例，点击立即取消")
        if hasattr(self, "sync_inline_bar"):
            if hasattr(self, "_sync_inline_spinner"):
                self._sync_inline_spinner.start()
            else:
                from .widgets import get_lucide_pixmap
                self.lbl_sync_inline_icon.setPixmap(get_lucide_pixmap("loader.svg", "#2563EB", size=12))
            self.lbl_sync_inline_text.setText("正在后台同步测试用例...")
            self.lbl_sync_inline_text.setStyleSheet(
                "color: #475569; font-size: 11px; font-weight: 600; background: transparent; border: none;"
            )
            self.btn_sync_inline_cancel.setVisible(True)
            self.sync_inline_progress.setRange(0, 0)
            self.sync_inline_bar.setVisible(True)

        self.append_log("🚀 [Sync] 正在后台同步本地测试用例...")

        supports_cancel = "cancel_event" in inspect.signature(TestCollectorService.get_test_hierarchy).parameters

        class _LiveSyncThread(QThread):
            done_sig = pyqtSignal(object, str)

            def run(self):
                try:
                    if supports_cancel:
                        data = TestCollectorService.get_test_hierarchy(
                            "mobile", force_refresh=True, cancel_event=cancel_ev
                        )
                    else:
                        data = TestCollectorService.get_test_hierarchy("mobile", force_refresh=True)
                    self.done_sig.emit(data, "")
                except Exception as exc:
                    self.done_sig.emit(None, str(exc))

        worker = _LiveSyncThread(parent=self)
        self._sync_thread = worker

        def _on_worker_done(hierarchy_data, err_msg: str):
            if self._sync_thread is worker:
                self._sync_thread = None
            if self._sync_cancel_event is cancel_ev:
                self._sync_cancel_event = None

            # 若用户已取消或已启动新一轮同步，安全丢弃旧结果，绝不覆盖当前树
            if cancel_ev.is_set() or current_gen != self._sync_generation:
                return

            if err_msg or hierarchy_data is None:
                self._reset_sync_ui(hide_bar=True)
                self.append_log(f"❌ [Sync] 用例同步异常: {err_msg or '未知错误'}")
                return

            self.refresh_test_cases(force_refresh=False, preloaded_hierarchy=hierarchy_data)
            if hasattr(self, "btn_sync"):
                self._apply_button_icon(self.btn_sync, "status_passed.svg", "#059669", 14)
                self.btn_sync.setToolTip(f"已同步 {self.total_case_count} 条测试用例")
            if hasattr(self, "_sync_inline_spinner"):
                self._sync_inline_spinner.stop()
            if hasattr(self, "sync_inline_bar"):
                from .widgets import get_lucide_pixmap
                self.lbl_sync_inline_icon.setPixmap(get_lucide_pixmap("status_passed.svg", "#059669", size=12))
                self.lbl_sync_inline_text.setText(f"已同步 {self.total_case_count} 条测试用例")
                self.lbl_sync_inline_text.setStyleSheet(
                    "color: #059669; font-size: 11px; font-weight: 700; background: transparent; border: none;"
                )
                self.btn_sync_inline_cancel.setVisible(False)
                self.sync_inline_progress.setRange(0, 100)
                self.sync_inline_progress.setValue(100)

            self.append_log(f"✨ [Sync] 用例全量同步完成！目录树已更新就绪（共收录 {self.total_case_count} 条测试用例）")

            def _auto_hide_done():
                if current_gen == self._sync_generation and self._sync_thread is None:
                    self._reset_sync_ui(hide_bar=True)

            hide_timer = QTimer(self)
            hide_timer.setSingleShot(True)
            hide_timer.timeout.connect(_auto_hide_done)
            self._sync_hide_timer = hide_timer
            hide_timer.start(1000)

        def _on_worker_finished():
            if worker in self._stale_sync_threads:
                self._stale_sync_threads.remove(worker)
            worker.deleteLater()

        worker.done_sig.connect(_on_worker_done)
        worker.finished.connect(_on_worker_finished)
        worker.start()

    def refresh_test_cases(self, force_refresh: bool = False, preloaded_hierarchy: Optional[List[Dict[str, Any]]] = None):
        if preloaded_hierarchy is not None:
            self.hierarchy_data = preloaded_hierarchy
        else:
            self.hierarchy_data = TestCollectorService.get_test_hierarchy("mobile", force_refresh=force_refresh)

        total_collected = 0
        if force_refresh:
            self.append_log("🔄 已完成 tests/ 本地用例目录实时全量扫描，用例目录树已同步至最新！")

        has_memory = bool(getattr(self, "expanded_targets", None))
        self._is_batch_expanding = True
        # 冻结树重绘与信号，避免 1200+ 节点逐一 setItemWidget 触发上千次布局重算导致界面无响应
        self.tree.setUpdatesEnabled(False)
        self.tree.blockSignals(True)
        try:
            self.tree.clear()
            for c_idx, cat in enumerate(self.hierarchy_data):
                # 1. 一级目录节点 - 线性文件夹图标，前缀纯净无状态点
                cat_item = QTreeWidgetItem(self.tree)
                cat_name = cat["display_name"]
                cat_count = cat["count"]
                total_collected += cat_count

                cat_item.setIcon(0, self._get_tree_node_icon("category", ""))
                cat_item.setText(0, self._format_node_display_text("", "category", cat_name, cat_count))
                cat_item.setToolTip(0, f"一级测试目录: {cat['target']}\n包含 {cat_count} 个测试用例")
                cat_item.setData(0, Qt.ItemDataRole.UserRole, {"type": "category", "target": cat["target"], "name": cat_name, "count": cat_count})

                action_cat = self._create_tree_action_widget(
                    "运行目录", "tree-pill-btn-dir", 66,
                    lambda ch, t=cat["target"], n=cat_name: self._run_target_node(t, n)
                )
                self.tree.setItemWidget(cat_item, 1, action_cat)

                cat_expanded = (cat["target"] in self.expanded_targets) if has_memory else (c_idx == 0)
                cat_item.setExpanded(cat_expanded)

                # 2. 二级文件节点 - 文档页图标 + 状态角标，挂载【文档】与【运行文件】双按钮
                for f_idx, file_obj in enumerate(cat.get("files", [])):
                    file_item = QTreeWidgetItem(cat_item)
                    file_name = file_obj.get('display_name', file_obj['file'])
                    file_count = file_obj.get("count", 0)

                    file_item.setIcon(0, self._get_tree_node_icon("file", ""))
                    file_item.setText(0, self._format_node_display_text("", "file", file_name, file_count))
                    file_item.setToolTip(0, f"二级测试文件: {file_obj['file']}\n包含 {file_count} 个测试用例")
                    file_item.setData(0, Qt.ItemDataRole.UserRole, {"type": "file", "target": file_obj["file"], "name": file_name, "count": file_count})

                    action_file = self._create_file_node_actions(file_obj["file"], file_name)
                    self.tree.setItemWidget(file_item, 1, action_file)

                    file_expanded = (file_obj["file"] in self.expanded_targets) if has_memory else (c_idx == 0 and f_idx == 0)
                    file_item.setExpanded(file_expanded)

                    # 3. 三级类节点 - IDE 风格 C 徽章 + 状态角标
                    for cl_idx, cls in enumerate(file_obj.get("classes", [])):
                        cls_item = QTreeWidgetItem(file_item)
                        cls_name = cls.get('display_name', cls['name'])
                        cls_nodeid = f"{file_obj['file']}::{cls['name']}"

                        cls_item.setIcon(0, self._get_tree_node_icon("class", ""))
                        cls_item.setText(0, self._format_node_display_text("", "class", cls_name))
                        cls_item.setToolTip(0, f"三级测试类: {cls_nodeid}")
                        cls_item.setData(0, Qt.ItemDataRole.UserRole, {"type": "class", "target": cls_nodeid, "name": cls_name, "count": 0})

                        action_cls = self._create_tree_action_widget(
                            "运行类", "tree-pill-btn-class", 56,
                            lambda ch, node=cls_nodeid, n=cls_name: self._run_target_node(node, n)
                        )
                        self.tree.setItemWidget(cls_item, 1, action_cls)

                        is_search_class = "检索" in cls_name
                        cls_expanded = (cls_nodeid in self.expanded_targets) if has_memory else (c_idx == 0 and f_idx == 0 and (cl_idx == 0 or is_search_class))
                        cls_item.setExpanded(cls_expanded)

                        # 4. 四级测试用例 (带失败红点 🔴 / 正常 ⚙️，与用户红框完全对齐)
                        for test in cls.get("tests", []):
                            self._add_leaf_item(cls_item, file_obj["file"], cls["name"], test)

                    for test in file_obj.get("tests", []):
                        self._add_leaf_item(file_item, file_obj["file"], "", test)
        finally:
            self._is_batch_expanding = False
            # 在恢复树绘制前完成所有状态图标初始化，仅触发一次整树重绘
            self._update_tree_node_icons()
            self.tree.blockSignals(False)
            self.tree.setUpdatesEnabled(True)

        if total_collected > 0:
            self.total_case_count = total_collected
            if hasattr(self, 'top_status_pill'):
                self.top_status_pill.update_case_count(self.total_case_count)
            else:
                self.lbl_case_pill.setText(f"用例: {self.total_case_count} 条")

    @staticmethod
    def _get_priority_desc(priority: str) -> str:
        """获取用例优先级的业务标准语义说明"""
        mapping = {
            "P0": "P0 (核心阻断 / 冒烟用例，MR/PR 门禁必跑)",
            "P1": "P1 (关键业务 / 核心功能用例)",
            "P2": "P2 (常规验证 / 基础功能用例)",
            "P3": "P3 (次要边缘 / 异常容错用例)",
            "P4": "P4 (轻微琐碎 / 辅助提示用例)",
        }
        return mapping.get(priority.upper(), f"{priority} (未定义级别)") if priority else "P2 (默认常规)"

    _TREE_ICON_CACHE: Dict[Tuple[str, str], QIcon] = {}
    _TREE_SVG_RAW_CACHE: Dict[str, str] = {}

    @staticmethod
    def _resolve_ui_icon_dir() -> Path:
        """定位按钮 Lucide SVG 图标目录（优先源码/热重载目录，兜底打包资源目录）"""
        local_dir = Path(_CURRENT_DIR).parent / "resources" / "ui_icons"
        if local_dir.is_dir():
            return local_dir
        resolved = SmartPathResolver.get_asset_path("desktop_app/resources/ui_icons")
        if resolved and os.path.isdir(resolved):
            return Path(resolved)
        return local_dir

    @classmethod
    def _get_ui_button_icon(
        cls,
        svg_name: str,
        color_hex: str,
        size: int = 14,
        disabled_color: str = "#94A3B8",
    ) -> QIcon:
        """委托全站统一 Lucide 图标中心生成 @2x Retina 按钮图标"""
        return get_lucide_icon(svg_name, color_hex, size=size, disabled_color=disabled_color)

    @classmethod
    def _apply_button_icon(
        cls,
        button: QPushButton,
        svg_name: str,
        color_hex: str,
        size: int = 14,
        disabled_color: str = "#94A3B8",
    ) -> None:
        """为按钮应用与全站 UI 一致的 Lucide 纯线性 SVG 图标"""
        apply_lucide_icon(button, svg_name, color_hex, size=size, disabled_color=disabled_color)

    @staticmethod
    def _resolve_tree_icon_dir() -> Path:
        """定位用例树 SVG 图标目录（优先源码/热重载目录，兜底打包资源目录）"""
        local_dir = Path(_CURRENT_DIR).parent / "resources" / "tree_icons"
        if local_dir.is_dir():
            return local_dir
        resolved = SmartPathResolver.get_asset_path("desktop_app/resources/tree_icons")
        if resolved and os.path.isdir(resolved):
            return Path(resolved)
        return local_dir

    @classmethod
    def _load_tree_svg_template(cls, filename: str) -> str:
        """读取并缓存本地 Lucide 纯线性 SVG 源码"""
        cached = cls._TREE_SVG_RAW_CACHE.get(filename)
        if cached is not None:
            return cached
        svg_path = cls._resolve_tree_icon_dir() / filename
        try:
            content = svg_path.read_text(encoding="utf-8")
        except OSError:
            content = ""
        cls._TREE_SVG_RAW_CACHE[filename] = content
        return content

    @classmethod
    def _normalize_tree_status(cls, status: str) -> str:
        """将细粒度运行态归一化为图标渲染状态键"""
        if status == "passed":
            return "passed"
        if status == "failed":
            return "failed"
        if status in ("broken", "error"):
            return "broken"
        if status in ("skipped", "ignored", "canceled"):
            return "skipped"
        return ""

    @classmethod
    def _get_tree_node_icon(cls, node_type: str, status: str = "") -> QIcon:
        """
        基于本地 Lucide 纯线性轮廓 SVG（与全站 assets/icons 同源），按全站色板渲染 @2x 高分屏 QIcon：
        - category: Lucide folder（品牌蓝 #2563EB）
        - file:     Lucide file-text（默认中性石板灰 #64748B，有结果时切语义色）
        - class:    Lucide box（默认中性石板灰 #64748B，有结果时切语义色）
        - test:     Lucide circle 状态标（未执行柔灰圆点，通过✓ / 失败✕ / 异常! / 跳过-）
        - param:    Lucide circle 状态标（13.6px 轻量呈现，未执行极轻浅灰环）
        """
        norm_status = cls._normalize_tree_status(status)
        cache_key = (node_type, "" if node_type == "category" else norm_status)
        cached = cls._TREE_ICON_CACHE.get(cache_key)
        if cached is not None:
            return cached

        status_palette = {
            "passed": "#10B981",
            "failed": "#EF4444",
            "broken": "#F59E0B",
            "skipped": "#94A3B8",
        }

        if node_type == "category":
            svg_name, color_hex = "category.svg", "#2563EB"
        elif node_type == "file":
            svg_name = "file.svg"
            color_hex = status_palette.get(norm_status, "#64748B")
        elif node_type == "class":
            svg_name = "class.svg"
            color_hex = status_palette.get(norm_status, "#64748B")
        elif node_type in ("test", "param"):
            if norm_status == "passed":
                svg_name, color_hex = "status_passed.svg", "#10B981"
            elif norm_status == "failed":
                svg_name, color_hex = "status_failed.svg", "#EF4444"
            elif norm_status == "broken":
                svg_name, color_hex = "status_broken.svg", "#F59E0B"
            elif norm_status == "skipped":
                svg_name, color_hex = "status_skipped.svg", "#94A3B8"
            elif node_type == "param":
                svg_name, color_hex = "param_idle.svg", "#CBD5E1"
            else:
                svg_name, color_hex = "test_idle.svg", "#94A3B8"
        else:
            svg_name, color_hex = "test_idle.svg", "#94A3B8"

        dpr = 2.0
        logical_size = 16
        pix = QPixmap(int(logical_size * dpr), int(logical_size * dpr))
        pix.setDevicePixelRatio(dpr)
        pix.fill(Qt.GlobalColor.transparent)

        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        svg_template = cls._load_tree_svg_template(svg_name)
        if QSvgRenderer is not None and svg_template:
            svg_colored = svg_template.replace("currentColor", color_hex)
            renderer = QSvgRenderer(QByteArray(svg_colored.encode("utf-8")))
            if renderer.isValid():
                if node_type == "param":
                    target_rect = QRectF(1.2, 1.2, 13.6, 13.6)
                else:
                    target_rect = QRectF(0.4, 0.4, 15.2, 15.2)
                renderer.render(p, target_rect)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(color_hex))
            pad = 4.0 if node_type == "param" else 3.0
            p.drawEllipse(QRectF(pad, pad, logical_size - 2 * pad, logical_size - 2 * pad))

        p.end()
        icon = QIcon(pix)
        cls._TREE_ICON_CACHE[cache_key] = icon
        return icon

    @staticmethod
    def _format_node_display_text(status: str, node_type: str, name: str, count: int = 0, priority: str = "") -> str:
        """
        统一格式化各级节点的纯净显示文本（图标与状态由 _get_tree_node_icon 通过 setIcon 渲染）：
        - param (参数项)：  [P0] [私聊模式]
        - test (测试函数)： [P0] 发送基础 Text 消息
        - class (测试类)：  聊天模块-文本消息收发
        - file (测试文件)： 聊天模块-文本消息收发 [13]
        - category (目录)： chat [13]
        """
        _ = status
        p_tag = f"[{priority.upper()}] " if priority else ""

        if node_type == "param":
            return f"{p_tag}[{name}]"
        elif node_type == "test":
            return f"{p_tag}{name}"
        elif node_type == "class":
            return f"{name}"
        elif node_type == "file":
            cnt_str = f" [{count}]" if count else ""
            return f"{name}{cnt_str}"
        elif node_type == "category":
            cnt_str = f" [{count}]" if count else ""
            return f"{name}{cnt_str}"
        return f"{name}"

    @staticmethod
    def _format_test_node_text(status: str, display_name: str, priority: str = "") -> str:
        """保持原有测试函数格式化方法兼容"""
        return MobilePage._format_node_display_text(status, "test", display_name, priority=priority)

    def _add_leaf_item(self, parent: QTreeWidgetItem, file_path: str, cls_name: str, test: Dict[str, Any]):
        node_id = f"{file_path}::{cls_name}::{test['name']}" if cls_name else f"{file_path}::{test['name']}"
        test_display = test.get('display_name', test['name'])
        priority = test.get("priority", "P2")
        params = test.get("params", [])

        # 状态匹配：默认空心球 ⚪ ⚙️，通过 🟢 ⚙️，失败 🔴 ⚙️，异常 🟠 ⚙️，跳过 ⚪ ⚙️
        status = self.node_status_map.get(node_id, "")

        test_item = QTreeWidgetItem(parent)
        test_item.setIcon(0, self._get_tree_node_icon("test", status))
        test_item.setText(0, self._format_test_node_text(status, test_display, priority=priority))
        p_desc = self._get_priority_desc(priority)
        status_desc = "通过" if status == "passed" else ("失败" if status == "failed" else ("异常" if status in ("broken", "error") else ("跳过" if status in ("skipped", "ignored", "canceled") else "未执行")))
        test_item.setToolTip(0, f"用例: {test_display}\n节点: {node_id}\n优先级: {p_desc}\n状态: {status_desc}")
        test_item.setData(0, Qt.ItemDataRole.UserRole, {
            "type": "test",
            "target": node_id,
            "name": test_display,
            "priority": priority
        })

        # 区分层级：若该测试节点包含参数化子项(孙子用例)，按钮文字显示为 "运行函数"
        btn_test_label = "运行函数" if params else "运行"
        btn_test_width = 58 if params else 46
        action_test = self._create_tree_action_widget(
            btn_test_label, "tree-pill-btn", btn_test_width,
            lambda ch, node=node_id, n=test_display: self._run_target_node(node, n)
        )
        self.tree.setItemWidget(test_item, 1, action_test)

        if params:
            for p in params:
                sub_item = QTreeWidgetItem(test_item)
                sub_node = f"{node_id}[{p}]"
                sub_status = self.node_status_map.get(sub_node, "")
                sub_status_desc = "通过" if sub_status == "passed" else ("失败" if sub_status == "failed" else ("异常" if sub_status in ("broken", "error") else ("跳过" if sub_status in ("skipped", "ignored", "canceled") else "未执行")))

                sub_item.setIcon(0, self._get_tree_node_icon("param", sub_status))
                sub_item.setText(0, self._format_node_display_text(sub_status, "param", str(p), priority=priority))
                sub_item.setToolTip(0, f"参数项: {p}\n父用例: {test_display}\n节点: {sub_node}\n优先级: {p_desc}\n状态: {sub_status_desc}")
                sub_item.setData(0, Qt.ItemDataRole.UserRole, {
                    "type": "param",
                    "target": sub_node,
                    "name": str(p),
                    "priority": priority
                })

                action_param = self._create_tree_action_widget(
                    "运行", "tree-pill-btn", 46,
                    lambda ch, node=sub_node, n=str(p): self._run_target_node(node, n)
                )
                self.tree.setItemWidget(sub_item, 1, action_param)
            test_expanded = (node_id in self.expanded_targets) if getattr(self, "expanded_targets", None) else False
            test_item.setExpanded(test_expanded)

    def _on_tree_item_clicked(self, item: QTreeWidgetItem, column: int):
        """点击目录或节点标题 (第0列) 时即可直接切换展开与折叠，无需瞄准小箭头"""
        if column == 0 and item.childCount() > 0:
            item.setExpanded(not item.isExpanded())

    def _on_tree_item_expanded(self, item: QTreeWidgetItem):
        """当节点展开时，记录展开记忆并在非批量时执行手风琴模式"""
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data and "target" in data:
            if not hasattr(self, "expanded_targets"):
                self.expanded_targets = set()
            self.expanded_targets.add(data["target"])

        if getattr(self, "_is_batch_expanding", False):
            return
        # 搜索过滤中不干扰全局匹配结果
        if self.edit_search.text().strip():
            return

        # 针对一级目录 (顶级节点，parent 为 None) 执行手风琴单开模式
        if item.parent() is None:
            self.tree.blockSignals(True)
            try:
                for i in range(self.tree.topLevelItemCount()):
                    top = self.tree.topLevelItem(i)
                    if top is not item and top.isExpanded():
                        top.setExpanded(False)
                        top_data = top.data(0, Qt.ItemDataRole.UserRole)
                        if top_data and "target" in top_data and top_data["target"] in self.expanded_targets:
                            self.expanded_targets.discard(top_data["target"])
            finally:
                self.tree.blockSignals(False)

    def _on_tree_item_collapsed(self, item: QTreeWidgetItem):
        """当节点折叠时，同步移除展开记忆"""
        if getattr(self, "_is_batch_expanding", False):
            return
        data = item.data(0, Qt.ItemDataRole.UserRole)
        if data and "target" in data and hasattr(self, "expanded_targets"):
            self.expanded_targets.discard(data["target"])

    def _collect_expanded_targets(self) -> List[str]:
        """递归遍历整棵测试树，收集当前所有处于展开状态的节点 target"""
        expanded_list = []
        def visit(item: QTreeWidgetItem):
            if item.isExpanded():
                data = item.data(0, Qt.ItemDataRole.UserRole)
                if data and "target" in data:
                    expanded_list.append(data["target"])
                for i in range(item.childCount()):
                    visit(item.child(i))
        for i in range(self.tree.topLevelItemCount()):
            visit(self.tree.topLevelItem(i))
        return expanded_list

    def _save_tree_state(self):
        """持久化保存用例执行状态映射与树节点展开记忆，实现全局记忆模式"""
        try:
            # 1. 持久化用例状态映射 (⚪/🟢/🔴)
            if hasattr(self, "node_status_map") and self.node_status_map:
                desktop_config.set("mobile", "node_status_map", dict(self.node_status_map))
            # 2. 持久化树节点展开状态
            expanded = self._collect_expanded_targets()
            if expanded:
                desktop_config.set("mobile", "expanded_targets", expanded)
            desktop_config.save()
        except Exception:
            pass

    def _on_tree_item_double_clicked(self, item: QTreeWidgetItem, col: int):
        """
        双击树节点仅用于展开/折叠，不直接触发运行测试用例 (防误触设计)；
        运行操作统一由右侧对应的操作按钮触发。
        """
        if item.childCount() > 0:
            item.setExpanded(not item.isExpanded())

    def _filter_test_cases(self, text: str):
        q = text.strip().lower()
        def filter_item(item: QTreeWidgetItem) -> bool:
            data = item.data(0, Qt.ItemDataRole.UserRole) or {}
            item_priority = str(data.get("priority", "")).lower()
            self_match = (q in item.text(0).lower() or (item_priority and q == item_priority)) if q else True
            child_match = False
            for i in range(item.childCount()):
                if filter_item(item.child(i)):
                    child_match = True
            is_visible = self_match or child_match
            item.setHidden(not is_visible)
            if q and child_match:
                item.setExpanded(True)
            return is_visible

        for i in range(self.tree.topLevelItemCount()):
            filter_item(self.tree.topLevelItem(i))

    def _update_expand_toggle_btn(self) -> None:
        """同步【展开/折叠全部】一体化切换按钮图标与提示文案"""
        if not hasattr(self, "btn_toggle_expand"):
            return
        if self._tree_all_expanded:
            self._apply_button_icon(self.btn_toggle_expand, "collapse_all.svg", "#475569", 14)
            self.btn_toggle_expand.setToolTip("折叠全部用例节点")
        else:
            self._apply_button_icon(self.btn_toggle_expand, "expand_all.svg", "#475569", 14)
            self.btn_toggle_expand.setToolTip("展开全部用例节点")

    def _toggle_expand_collapse_all(self) -> None:
        """一键在【展开全部】与【折叠全部】之间切换"""
        if self._tree_all_expanded:
            self._collapse_all()
        else:
            self._expand_all()

    def _expand_all(self):
        self._is_batch_expanding = True
        try:
            self.tree.expandAll()
        finally:
            self._is_batch_expanding = False
        self._tree_all_expanded = True
        self._update_expand_toggle_btn()

    def _collapse_all(self):
        self.tree.collapseAll()
        self._tree_all_expanded = False
        self._update_expand_toggle_btn()

    def _toggle_params_collapse(self):
        """一键展开/收起远程测试与参数配置面板，并持久化状态记忆"""
        is_visible = self.params_body.isVisible()
        new_visible = not is_visible
        self.params_body.setVisible(new_visible)
        self.btn_toggle_collapse.setText("收起" if new_visible else "展开")
        desktop_config.set("mobile", "params_collapsed", not new_visible)
        desktop_config.save()

    def _toggle_appium_urls(self):
        """展开/收起远程 Appium 服务地址区域（默认收起保持日常面板极简紧凑）"""
        new_vis = not self.appium_urls_container.isVisible()
        self.appium_urls_container.setVisible(new_vis)
        self.btn_toggle_appium_urls.setText(
            "▾ 远程 Appium 服务地址 (4723 / 4724 / 4725)"
            if new_vis
            else "▸ 远程 Appium 服务地址 (4723 / 4724 / 4725)"
        )
        desktop_config.set("mobile", "appium_urls_expanded", new_vis)
        desktop_config.save()

    def _get_known_device_platform(self, udid: str, raw_text: str = "") -> str:
        """推断某 UDID 的在线平台：文本标注 > 当前在线扫描结果"""
        from_txt = self._extract_platform_from_udid_text(raw_text)
        if from_txt:
            return from_txt
        clean_u = self._extract_clean_udid(udid or raw_text)
        if not clean_u:
            return ""
        return self._detected_device_platforms.get(clean_u, "")

    def _get_slot_combos(self, slot_idx: int) -> Tuple[Optional[QComboBox], Optional[QComboBox]]:
        return {
            1: (self.combo_plat1, self.combo_udid1),
            2: (self.combo_plat2, self.combo_udid2),
            3: (self.combo_plat3, self.combo_udid3),
        }.get(slot_idx, (None, None))

    def _get_other_slot_udids(self, exclude_slot: int) -> Set[str]:
        used: Set[str] = set()
        for idx, cb_u in ((1, self.combo_udid1), (2, self.combo_udid2), (3, self.combo_udid3)):
            if idx == exclude_slot:
                continue
            u = self._extract_clean_udid(cb_u.currentText())
            if u:
                used.add(u)
        return used

    def _rebuild_slot_udid_candidates(
        self,
        slot_idx: int,
        prefer_auto_pick: bool = False,
        used_udids: Optional[Set[str]] = None,
    ) -> str:
        """
        重建指定槽位的 UDID 下拉候选：
        仅展示【当前所选平台】真实在线 / 运行中的设备（不混入未运行的静态配置设备）。
        返回该槽位最终保留/选中的纯净 UDID。
        """
        cb_p, cb_u = self._get_slot_combos(slot_idx)
        if cb_p is None or cb_u is None:
            return ""

        slot_plat = self._normalize_platform_value(str(cb_p.currentData() or "android"))
        raw_cur_text = cb_u.currentText()
        cur_u = self._extract_clean_udid(raw_cur_text)

        # 仅组装当前平台真实在线/运行中的设备（物理真机优先于模拟器）
        candidates: List[Tuple[str, str]] = []  # [(udid, display_label)]
        seen_udids: Set[str] = set()
        for u, p, _is_real in self._scanned_devices:
            if p == slot_plat and u not in seen_udids:
                seen_udids.add(u)
                candidates.append((u, f"{u} [在线]"))

        label_by_udid = dict(candidates)
        other_used = used_udids if used_udids is not None else self._get_other_slot_udids(slot_idx)

        # 若当前值本身是该平台且未被前序槽位占用的在线设备则保留；否则仅自动分配未占用在线设备，避免双槽位重复绑定同一台真机
        if cur_u in label_by_udid and cur_u not in other_used:
            target_u = cur_u
        else:
            picked = next((u for u, _ in candidates if u not in other_used), None)
            target_u = picked or ""

        display_items = [lbl for _, lbl in candidates]

        prev_loading = getattr(self, "_is_loading_config", False)
        self._is_loading_config = True
        try:
            cb_u.clear()
            cb_u.addItems(display_items)
            if target_u:
                cb_u.setEditText(label_by_udid.get(target_u, target_u))
            else:
                cb_u.setEditText("")
        finally:
            self._is_loading_config = prev_loading
        return target_u

    def _on_slot_platform_changed(self, slot_idx: int) -> None:
        """某槽位切换平台下拉框时：立刻按新平台刷新该槽位在线 UDID 候选，并仅保存至桌面端本地记忆"""
        if getattr(self, "_is_loading_config", False):
            return
        self._rebuild_slot_udid_candidates(slot_idx, prefer_auto_pick=True)
        self._on_config_changed()

    def _on_udid_text_changed(self, slot_idx: int, raw_text: str):
        """UDID 变化时：若手动贴入了属于他端的在线 UDID 则联动切平台并刷新候选，随后保存至桌面端本地记忆"""
        if getattr(self, "_is_loading_config", False):
            return
        detected_plat = self._get_known_device_platform(raw_text, raw_text)
        if detected_plat:
            plat_combo, _ = self._get_slot_combos(slot_idx)
            if plat_combo is not None and str(plat_combo.currentData() or "") != detected_plat:
                plat_combo.blockSignals(True)
                self._set_combo_by_data(plat_combo, detected_plat)
                plat_combo.blockSignals(False)
                self._rebuild_slot_udid_candidates(slot_idx, prefer_auto_pick=False)
        self._on_config_changed()

    # ==================== 6. 状态持久化 ====================
    def load_persisted_config(self):
        cfg = desktop_config.get_section("mobile")
        yaml_globals = read_devices_yaml_globals()

        # 控制台优先，未配置时回退读取 config/devices.yaml（L4-L15）
        env_val = (cfg.get("env") or "").strip().lower() or yaml_globals["current_env"]
        app_env_val = (cfg.get("app_env") or "").strip().lower() or yaml_globals["app_env"]
        plat1_val = self._normalize_platform_value(
            (cfg.get("device1_platform") or "").strip() or yaml_globals["current_platform"]
        )
        plat2_val = self._normalize_platform_value(
            (cfg.get("device2_platform") or "").strip()
            or yaml_globals.get("receiver_platform")
            or ("android" if plat1_val != "android" else "ios")
        )
        plat3_val = self._normalize_platform_value(
            (cfg.get("device3_platform") or "").strip()
            or yaml_globals.get("device3_platform")
            or "harmonyos"
        )

        self._set_combo_by_data(self.combo_env, env_val)
        self._set_combo_by_data(self.combo_app_env, app_env_val)
        self._set_combo_by_data(self.combo_plat1, plat1_val)
        self._set_combo_by_data(self.combo_plat2, plat2_val)
        self._set_combo_by_data(self.combo_plat3, plat3_val)

        ap1 = cfg.get("remote_appium", f"{self.lan_ip}:4723 (局域网本机)")
        ap2 = cfg.get("remote_appium2", f"{self.lan_ip}:4724 (局域网本机)")
        ap3 = cfg.get("remote_appium3", f"{self.lan_ip}:4725 (局域网本机)")
        self.combo_appium1.setEditText(ap1)
        self.combo_appium2.setEditText(ap2)
        self.combo_appium3.setEditText(ap3)

        # 实时设备 UDID 不做本地持久化，启动保持空态，完全交由异步在线真机扫描按平台实时填入
        self.combo_udid1.setEditText("")
        self.combo_udid2.setEditText("")
        self.combo_udid3.setEditText("")

        urls_expanded = bool(cfg.get("appium_urls_expanded", False))
        self.appium_urls_container.setVisible(urls_expanded)
        self.btn_toggle_appium_urls.setText(
            "▾ 远程 Appium 服务地址 (4723 / 4724 / 4725)"
            if urls_expanded
            else "▸ 远程 Appium 服务地址 (4723 / 4724 / 4725)"
        )

        self.edit_private_chat.setText(cfg.get("private_chat_name", ""))
        self.edit_group_chat.setText(cfg.get("group_chat_name", ""))
        self.chk_debug_mode.setChecked(bool(cfg.get("debug_mode", False)))

        role = cfg.get("role", "business")
        idx = 0 if role == "business" else 1
        self.combo_view_role.setCurrentIndex(idx)
        if hasattr(self, "allure_dashboard") and self.allure_dashboard:
            self.allure_dashboard.set_role_view(role)

        # 加载持久化的 Web 回执字段列表
        self.web_receipt_fields = cfg.get("web_receipt_fields", [
            {"key": "设备1", "val": ""},
            {"key": "私聊用户1", "val": ""},
            {"key": "私聊用户2", "val": ""},
            {"key": "群聊名称1", "val": ""},
            {"key": "群聊名称2", "val": ""},
        ])

        # 恢复用例执行状态记忆与树节点展开记忆
        self.node_status_map = dict(cfg.get("node_status_map", {}))
        self.expanded_targets = set(cfg.get("expanded_targets", []))

        # 恢复左右与上下分割器布局尺寸记忆
        h_sizes = cfg.get("splitter_h_sizes", None)
        if h_sizes and isinstance(h_sizes, list) and len(h_sizes) == 2 and sum(h_sizes) > 0:
            self.main_h_splitter.setSizes(h_sizes)

        v_sizes = cfg.get("splitter_v_sizes", None)
        if v_sizes and isinstance(v_sizes, list) and len(v_sizes) == 2 and sum(v_sizes) > 0:
            self.right_v_splitter.setSizes(v_sizes)

        self._is_log_collapsed = bool(cfg.get("log_collapsed", False))
        self._last_log_height = cfg.get("last_log_height", 230)
        if self._is_log_collapsed:
            total = sum(self.right_v_splitter.sizes())
            self.right_v_splitter.setSizes([total, 0])
            self.btn_collapse_terminal.setText("▴ 展开")
        else:
            self.btn_collapse_terminal.setText("▾ 收起")

        # 恢复自动向下滚屏记忆 (启动为 True，未启动为 False，默认 True)
        saved_autoscroll = cfg.get("auto_scroll_log", True)
        self._set_autoscroll_state(saved_autoscroll)

        # 恢复远程测试与参数配置面板的折叠/展开记忆
        params_collapsed = bool(cfg.get("params_collapsed", False))
        if hasattr(self, 'params_body') and hasattr(self, 'btn_toggle_collapse'):
            self.params_body.setVisible(not params_collapsed)
            self.btn_toggle_collapse.setText("展开" if params_collapsed else "收起")

    def _on_role_view_changed(self, index: int):
        """视角切换响应槽：动态联动 Allure 看板视角过滤并在日志区提示"""
        role = self.combo_view_role.currentData() or ("business" if index == 0 else "tech")
        desktop_config.set("mobile", "role", role)
        if hasattr(self, "allure_dashboard") and self.allure_dashboard:
            self.allure_dashboard.set_role_view(role)
        role_desc = "💼 业务精简视角 (智能隐藏底层Suites，聚焦业务概览与缺陷排查)" if role == "business" else "🛠️ 开发完整视角 (全量展开4大导航与耗时节点)"
        self.append_log(f"👁️ Allure 可视化看板已切换为: {role_desc}")

    def _on_config_changed(self):
        if getattr(self, "_is_loading_config", False):
            return
        role = self.combo_view_role.currentData() or "business"
        env_val = str(self.combo_env.currentData() or "dev")
        app_env_val = str(self.combo_app_env.currentData() or "prod")
        plat1_val = str(self.combo_plat1.currentData() or "android")
        plat2_val = str(self.combo_plat2.currentData() or "android")
        plat3_val = str(self.combo_plat3.currentData() or "harmonyos")

        desktop_config.set("mobile", "env", env_val)
        desktop_config.set("mobile", "app_env", app_env_val)
        desktop_config.set("mobile", "device1_platform", plat1_val)
        desktop_config.set("mobile", "device2_platform", plat2_val)
        desktop_config.set("mobile", "device3_platform", plat3_val)
        desktop_config.set("mobile", "remote_appium", self.combo_appium1.currentText().strip())
        desktop_config.set("mobile", "remote_appium2", self.combo_appium2.currentText().strip())
        desktop_config.set("mobile", "remote_appium3", self.combo_appium3.currentText().strip())
        desktop_config.set("mobile", "private_chat_name", self.edit_private_chat.text().strip())
        desktop_config.set("mobile", "group_chat_name", self.edit_group_chat.text().strip())
        desktop_config.set("mobile", "debug_mode", self.chk_debug_mode.isChecked())
        desktop_config.set("mobile", "role", role)
        if hasattr(self, "allure_dashboard") and self.allure_dashboard:
            self.allure_dashboard.set_role_view(role)

    def _save_chat_vars(self):
        """保存私聊和群聊变量至本地配置，确保再次启动后数据完整恢复（记忆模式）"""
        pri = self.edit_private_chat.text().strip()
        grp = self.edit_group_chat.text().strip()
        desktop_config.set("mobile", "private_chat_name", pri)
        desktop_config.set("mobile", "group_chat_name", grp)
        desktop_config.save()

        pri_desc = pri if pri else "<未设置>"
        grp_desc = grp if grp else "<未设置>"
        self.append_log(f"💾 [记忆模式] 业务调试变量已保存：私聊=[{pri_desc}], 群聊=[{grp_desc}]，下次启动将自动还原！")

        # 按钮即时变绿高亮反馈 1.5 秒
        self.btn_save_chat.setText("已保存")
        self._apply_button_icon(self.btn_save_chat, "status_passed.svg", "#FFFFFF", 12, disabled_color="#FFFFFF")
        self.btn_save_chat.setStyleSheet("""
            QPushButton {
                background-color: #059669;
                color: #ffffff;
                border: 1px solid #047857;
                border-radius: 4px;
                padding: 2px 10px;
                font-size: 11px;
                font-weight: 700;
            }
        """)
        QTimer.singleShot(1500, self._restore_save_chat_btn_style)

    def _restore_save_chat_btn_style(self):
        if hasattr(self, 'btn_save_chat') and self.btn_save_chat:
            self.btn_save_chat.setIcon(QIcon())
            self.btn_save_chat.setText("保存")
            self.btn_save_chat.setStyleSheet("""
                QPushButton {
                    background-color: #2563eb;
                    color: #ffffff;
                    border: 1px solid #1d4ed8;
                    border-radius: 4px;
                    padding: 2px 10px;
                    font-size: 11px;
                    font-weight: 700;
                }
                QPushButton:hover {
                    background-color: #1d4ed8;
                }
                QPushButton:pressed {
                    background-color: #1e40af;
                }
            """)

    def _clear_chat_vars(self):
        """清空私聊和群聊输入框，并同步清空持久化存储"""
        self.edit_private_chat.blockSignals(True)
        self.edit_group_chat.blockSignals(True)
        try:
            self.edit_private_chat.clear()
            self.edit_group_chat.clear()
        finally:
            self.edit_private_chat.blockSignals(False)
            self.edit_group_chat.blockSignals(False)

        desktop_config.set("mobile", "private_chat_name", "")
        desktop_config.set("mobile", "group_chat_name", "")
        desktop_config.save()
        self.append_log("🗑️ 业务调试变量 (私聊 / 群聊) 已清空，持久化配置已同步重置！")

    # ==================== 7. 设备与报告辅助 ====================
    def _refresh_report_pill_count(self):
        """实时同步报告中心当前实际存在的有效测试报告总份数"""
        try:
            count = get_reports_count()
            if hasattr(self, 'top_status_pill'):
                self.top_status_pill.update_report_count(count)
            else:
                self.lbl_report_pill.setText(f"📑 报告: {count} 份")
        except Exception:
            pass

    def _on_top_refresh_clicked(self):
        self._trigger_live_sync()
        self._refresh_devices_async()
        self._refresh_report_pill_count()
        self.allure_dashboard.load_latest_report()
        stat = getattr(self.allure_dashboard, "current_data", {})
        cases = stat.get("cases", [])
        if cases:
            self._sync_cases_to_tree_status(cases, scope_checker=None)
            self._update_tree_node_icons()
            self._save_tree_state()
            if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                self.allure_dashboard._render_cases_detail_list()
        self.append_log("🔄 顶栏已发起全量设备、用例集与报告指标的异步实时同步！")

    def _refresh_devices_async(self, auto_assign: bool = False, log_detail: bool = False) -> None:
        """在后台线程异步扫描三端在线设备并驱动『刷新真机』按钮旋转状态，绝不阻塞主 UI 线程"""
        if self._top_refresh_dev_thread is not None and self._top_refresh_dev_thread.isRunning():
            return

        if hasattr(self, "_refresh_devs_spinner"):
            self._refresh_devs_spinner.start(
                loading_text="扫描中...",
                loading_tooltip="正在后台扫描三端在线移动设备...",
            )

        class _AsyncDeviceScanThread(QThread):
            done_sig = pyqtSignal(dict)

            def run(self):
                try:
                    self.done_sig.emit(scan_unified_connected_devices())
                except Exception:
                    self.done_sig.emit({"all_devices": [], "real_devices": [], "emulator_devices": [], "device_items": []})

        th = _AsyncDeviceScanThread(parent=self)
        self._top_refresh_dev_thread = th

        def _on_done(details: Dict[str, Any]):
            if self._top_refresh_dev_thread is th:
                self._top_refresh_dev_thread = None
            if hasattr(self, "_refresh_devs_spinner"):
                self._refresh_devs_spinner.stop(restore_text=True, min_duration_ms=420)
            self._populate_device_combos_from_scan(details, auto_assign=auto_assign)
            if log_detail:
                self._on_config_changed()
                device_items = details.get("device_items", [])
                if not device_items:
                    self.append_log("⚠️ [刷新真机] 未检测到任何在线真机或模拟器，槽位已保持为空（运行时回退 devices.yaml）。")
                    return
                for item in device_items:
                    self.append_log(f"  • [{item.get('platform')}] {item.get('udid')} ({item.get('desc')})")
                self.append_log(
                    f"✅ [刷新真机] 扫描完成，共发现 {len(device_items)} 台在线设备 | "
                    f"设备1=[{self.combo_plat1.currentText()}] {self._extract_clean_udid(self.combo_udid1.currentText()) or '未绑定'} | "
                    f"设备2=[{self.combo_plat2.currentText()}] {self._extract_clean_udid(self.combo_udid2.currentText()) or '未绑定'} | "
                    f"设备3=[{self.combo_plat3.currentText()}] {self._extract_clean_udid(self.combo_udid3.currentText()) or '未绑定'}"
                )

        th.done_sig.connect(_on_done)
        th.finished.connect(th.deleteLater)
        th.start()

    def _scan_all_connected_devices(self) -> Dict[str, Any]:
        """复用全局统一的三端在线真机探测（UI 审查器四级探测 + DeviceManager 合并去重）。"""
        return scan_unified_connected_devices()

    def _populate_device_combos_from_scan(self, details: Dict[str, Any], auto_assign: bool = False) -> None:
        """
        根据实时真机扫描结果按各槽位所选平台刷新 UDID 下拉候选：
        - 每个槽位只展示【当前所选平台】真实在线 / 运行中的设备（不混入未启动的离线/静态设备）；
        - 无论三台槽位选成同一端还是三端混选，均完整展示该端全部在线设备，绝不漏设备、不串端。
        """
        device_items: List[Dict[str, Any]] = details.get("device_items", [])
        all_devs: List[str] = details.get("all_devices", [])

        # 更新在线设备缓存（物理真机优先于模拟器）
        plat_map: Dict[str, str] = {}
        scanned_list: List[Tuple[str, str, bool]] = []
        for item in sorted(device_items, key=lambda x: (0 if x.get("is_real") else 1)):
            udid = (item.get("udid") or "").strip()
            if not udid:
                continue
            norm_plat = self._normalize_platform_value(str(item.get("platform") or "android"))
            plat_map[udid] = norm_plat
            scanned_list.append((udid, norm_plat, bool(item.get("is_real", True))))
        self._detected_device_platforms = plat_map
        self._scanned_devices = scanned_list

        # 按槽位顺序重建候选列表（已占用 UDID 自动避让，仅填充真实在线设备）
        used_udids: Set[str] = set()
        for slot_idx in (1, 2, 3):
            chosen = self._rebuild_slot_udid_candidates(
                slot_idx,
                prefer_auto_pick=auto_assign,
                used_udids=used_udids,
            )
            if chosen:
                used_udids.add(chosen)

        # 更新右上角设备在线药丸（真实反映 0 台在线，不再伪造 1 台）
        online_count = len(all_devs)
        if hasattr(self, 'top_status_pill'):
            self.top_status_pill.update_device_count(online_count)
        elif hasattr(self, 'lbl_device_pill'):
            self.lbl_device_pill.setText(f"🟢 设备: {online_count} 台在线" if online_count else "⚪ 设备: 0 台在线")

    def auto_detect_devices(self):
        details = self._scan_all_connected_devices()
        self._populate_device_combos_from_scan(details, auto_assign=False)

    def _refresh_all_real_devices(self):
        """一键异步扫描当前连接的全部 iOS / Android / HarmonyOS 物理真机并按各槽位所选平台刷新候选"""
        if self._top_refresh_dev_thread is not None and self._top_refresh_dev_thread.isRunning():
            return
        self.append_log("--------------------------------------------------")
        self.append_log("🔍 [刷新真机] 正在扫描当前连接的三端移动设备 (iOS / Android / HarmonyOS)...")
        self._refresh_devices_async(auto_assign=True, log_detail=True)

    def _on_click_receipt(self):
        """弹出 1:1 像素级复刻的 Web 回执配置模态表单，并将数据实时同步保存与传参到底层"""
        dlg = WebReceiptDialog(self.web_receipt_fields, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.web_receipt_fields = dlg.get_receipt_fields()
            desktop_config.set("mobile", "web_receipt_fields", self.web_receipt_fields)
            desktop_config.save()

            r_dict = dlg.get_receipt_dict()

            # 联动数据回显至控制台输入框（保持视觉与数据双向一致性）
            dev1 = r_dict.get("设备1", "").strip()
            if dev1 and dev1 != self.combo_udid2.currentText().strip():
                self.combo_udid2.setEditText(dev1)

            priv1 = r_dict.get("私聊用户1", "").strip()
            if priv1 and not self.edit_private_chat.text().strip():
                self.edit_private_chat.setText(priv1)

            grp1 = r_dict.get("群聊名称1", "").strip()
            if grp1 and not self.edit_group_chat.text().strip():
                self.edit_group_chat.setText(grp1)

            self.append_log(f"💾 Web 回执配置已成功保存更新！(已同步 {len(self.web_receipt_fields)} 项表单参数，执行时自动生效)")
            show_app_message(
                self, "success", "保存成功",
                f"验收测试 Web 回执配置已保存更新！\n"
                f"• 已同步 {len(self.web_receipt_fields)} 项回执字段；\n"
                f"• 执行测试时将自动注入环境变量 WEB_RECEIPT_DATA 并传参到底层驱动与策略。"
            )

    # ==================== 8. 执行控制与状态联动 ====================
    def run_selected_tests(self):
        curr = self.tree.currentItem()
        if curr:
            data = curr.data(0, Qt.ItemDataRole.UserRole)
            if data:
                self._run_target_node(data["target"], data["name"])
                return
        self._run_target_node(None, "全量测试用例")

    def _run_target_node(self, target_nodeid: Optional[str], display_name: str):
        if self.worker and self.worker.isRunning():
            show_app_message(self, "warning", "提示", "已有测试任务正在执行中，请先等待或终止！")
            return

        # 若下半部分终端处于吸底折叠隐藏状态，执行测试时自动向上展开
        if getattr(self, "_is_log_collapsed", False):
            self.toggle_terminal_visibility()

        # 启动新测试用例前，自动清空终端历史日志记录
        self.clear_console()

        ap1 = self.combo_appium1.currentText().split(" ")[0].strip()
        ap2 = self.combo_appium2.currentText().split(" ")[0].strip()
        ap3 = self.combo_appium3.currentText().split(" ")[0].strip()

        env_val = str(self.combo_env.currentData() or "dev")
        app_env_val = str(self.combo_app_env.currentData() or "prod")
        plat1_val = str(self.combo_plat1.currentData() or "android")
        plat2_val = str(self.combo_plat2.currentData() or plat1_val)
        plat3_val = str(self.combo_plat3.currentData() or "harmonyos")
        u1_clean = self._extract_clean_udid(self.combo_udid1.currentText())
        u2_clean = self._extract_clean_udid(self.combo_udid2.currentText())
        u3_clean = self._extract_clean_udid(self.combo_udid3.currentText())

        # 组装回执数据字典并序列化为 JSON 字符串，供底层 DriverFactory 与 ChatStrategy 动态读取
        receipt_dict = {
            item["key"].strip(): item["val"].strip()
            for item in getattr(self, "web_receipt_fields", [])
            if item.get("key", "").strip()
        }
        receipt_json = json.dumps(receipt_dict, ensure_ascii=False) if receipt_dict else ""

        cfg = {
            "nodeid": target_nodeid,
            "env": env_val,
            "app_env": app_env_val,
            "device1_platform": plat1_val,
            "device2_platform": plat2_val,
            "device3_platform": plat3_val,
            "remote_appium": ap1,
            "remote_appium2": ap2,
            "remote_appium3": ap3,
            "remote_udid": u1_clean,
            "remote_udid2": u2_clean,
            "remote_udid3": u3_clean,
            "private_chat_name": self.edit_private_chat.text().strip(),
            "group_chat_name": self.edit_group_chat.text().strip(),
            "debug_mode": self.chk_debug_mode.isChecked(),
            "role": self.combo_view_role.currentData() or "business",
            "web_receipt_data": receipt_json,
        }

        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.lbl_status_pill.setText("● 运行中...")
        self.lbl_status_pill.setStyleSheet("background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")
        self.lbl_running_case.setText(f"正在执行: {display_name}")
        self.status_bar.setText(f"正在运行: {display_name}")

        self.current_target_nodeid = target_nodeid
        if target_nodeid and "[" in target_nodeid and target_nodeid.endswith("]"):
            self.current_run_type = "single_param"
            self.current_parent_func_node = target_nodeid[:target_nodeid.find("[")]
        elif target_nodeid and "::" in target_nodeid:
            self.current_run_type = "run_func"
            self.current_parent_func_node = None
        elif target_nodeid and target_nodeid.endswith(".py"):
            self.current_run_type = "run_file"
            self.current_parent_func_node = None
        else:
            self.current_run_type = "run_all" if not target_nodeid else "run_other"
            self.current_parent_func_node = None

        # 看板展示动态实时运行中状态
        self.allure_dashboard.set_running_state(display_name)
        from desktop_app.core.operation_logger import log_user_op
        log_user_op("测试执行", "启动测试任务", f"type={self.current_run_type}, target={target_nodeid or 'ALL'}")

        self.worker = TestExecutionWorker(cfg)
        self.worker.log_signal.connect(self.append_log)
        self.worker.status_signal.connect(self._on_worker_status)
        self.worker.finished_signal.connect(self._on_worker_finished)
        self.worker.start()

    def stop_current_test(self):
        if self.worker and self.worker.isRunning():
            from desktop_app.core.operation_logger import log_user_op
            log_user_op("测试执行", "中止测试任务")
            self.worker.stop()
            self.append_log("\n🛑 正在向进程树发送强制终止信号...")

    def _on_worker_status(self, status: str, msg: str):
        self.status_bar.setText(f"状态: {msg}")

    @staticmethod
    def _match_single_case_status(
        target: str,
        node_type: str,
        node_name: str,
        cases: List[Dict[str, Any]],
        has_children: bool = False
    ) -> str:
        """
        工业级多维精准对齐算法：
        将测试用例树节点 (target / node_name) 与 Allure 报告中的真实执行用例进行多维特征映射，
        精准提取其独立运行状态 (passed / failed / broken / skipped)，杜绝参数化子用例相互覆盖与污染。
        """
        if not cases:
            return ""

        # 1. 拥有子项的父测试函数节点：其状态由子项在 _update_tree_node_icons 中自底向上精准聚合
        if node_type == "test" and has_children:
            return ""

        # 2. 提取 target 的函数名与核心标识
        raw_target = target.split("[")[0].strip()
        func_name = raw_target.split("::")[-1].strip()
        class_name = ""
        parts = raw_target.split("::")
        if len(parts) >= 2 and parts[-2].startswith("Test"):
            class_name = parts[-2]

        # 3. 候选 cases 过滤：必须归属于同一个测试函数
        candidates = []
        for c in cases:
            fn = c.get("fullName", "")
            c_func = fn.split("#")[-1].split("[")[0].strip()
            if c_func == func_name:
                candidates.append(c)

        if not candidates:
            # 容错降级：按函数名模糊包含过滤
            candidates = [c for c in cases if func_name in c.get("fullName", "") or func_name in c.get("name", "")]

        if not candidates:
            return ""

        # 4. 独立单测函数节点 (无参数化子项)
        if node_type == "test" and not has_children:
            for c in candidates:
                if c.get("name") == node_name:
                    return c.get("status", "")
            if len(candidates) == 1:
                return candidates[0].get("status", "")

        # 5. 参数化子节点精准映射 (node_type == 'param' 或 target 携带参数方括号)
        param_str = ""
        if "[" in target and target.endswith("]"):
            param_str = target[target.find("[") + 1 : -1].strip()
        elif node_type == "param":
            param_str = node_name.strip()

        if param_str:
            # 优先使用 TestCatalogIndex 进行高精度正交特征推断与互斥消解匹配
            try:
                from desktop_app.ui.allure_dashboard import TestCatalogIndex
                for c in candidates:
                    matched_p, _ = TestCatalogIndex.match_case_to_param(func_name, class_name, c)
                    if matched_p and (matched_p == param_str or matched_p == node_name):
                        return c.get("status", "")
            except Exception:
                pass

            # 兜底：特征加权评分匹配
            tokens = [t.strip().lower() for t in re.split(r"[-_,/ \[\]]+", param_str) if t.strip()]
            best_case = None
            best_score = -999.0

            for c in candidates:
                c_name = c.get("name", "").lower()
                c_segments = [s.strip().lower() for s in re.split(r"[|\-_/, \[\]]+", c_name) if s.strip()]
                p_items = [
                    (
                        p.get("name", "").lower(),
                        str(p.get("value", "")).strip("'\"").lower(),
                        str(p.get("value", "")).lower(),
                    )
                    for p in c.get("parameters", [])
                ]
                clean_vals = [item[1] for item in p_items]
                all_p_text = " ".join([item[2] for item in p_items])

                # 互斥特征校验：防止私聊与群聊混淆
                if ("私聊" in param_str or "private" in param_str.lower()) and "群聊" in all_p_text and "私聊" not in all_p_text:
                    continue
                if ("群聊" in param_str or "group" in param_str.lower()) and "私聊" in all_p_text and "群聊" not in all_p_text:
                    continue

                score = 0.0
                for t in tokens:
                    if t in clean_vals:
                        score += 25.0
                    elif t in c_segments:
                        score += 15.0
                    elif t in all_p_text:
                        score += 10.0
                    elif t in c_name:
                        score += 2.0

                if score > best_score:
                    best_score = score
                    best_case = c

            if best_case and best_score > 0:
                best_case["sub_name"] = node_name
                return best_case.get("status", "")

        return ""

    def _sync_cases_to_tree_status(
        self,
        cases: List[Dict[str, Any]],
        scope_checker: Optional[Callable[[str], bool]] = None
    ):
        """
        遍历整棵用例树，将 Allure 报告中的真实执行结果多维精准对齐并同步到树节点的 node_status_map 中：
        支持高精度双向映射缓存，确保 failed / broken / passed / skipped 状态 100% 精准无遗漏同步。
        """
        if not cases:
            return

        # 1. 建立基于 Allure 实际执行结果的 1:1 展示标题与状态映射字典
        title_to_status: Dict[str, str] = {}
        allure_matched_cache: Dict[str, str] = {}
        try:
            from desktop_app.ui.allure_dashboard import TestCatalogIndex
            for c in cases:
                st = c.get("status", "")
                c_title = ""
                if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                    c_title = self.allure_dashboard._format_case_full_title(c)
                if not c_title:
                    c_title = c.get("name", "")
                raw_n = c.get("name", "")
                if raw_n:
                    title_to_status[raw_n] = st
                    m_b = re.search(r"\[([^\]]+)\](?:\s*$)?", raw_n)
                    if m_b:
                        title_to_status[m_b.group(1).strip()] = st
                if c_title:
                    title_to_status[c_title] = st
                    # 同时保留无优先级前缀版本，保证双向百分百兼容
                    c_clean = re.sub(r"^\[P[0-4]\]\s*", "", c_title).strip()
                    title_to_status[c_clean] = st
                    m_b2 = re.search(r"\[([^\]]+)\](?:\s*$)?", c_clean)
                    if m_b2:
                        title_to_status[m_b2.group(1).strip()] = st

                fn = c.get("fullName", "")
                func_name = ""
                class_name = ""
                if "#" in fn:
                    left, func_name = fn.split("#", 1)
                    class_name = left.split(".")[-1]
                elif "::" in fn:
                    p = fn.split("::")
                    func_name = p[-1]
                    if len(p) >= 2:
                        class_name = p[-2]
                func_name = func_name.split("[")[0].strip()

                matched_p, _ = TestCatalogIndex.match_case_to_param(func_name, class_name, c)
                if matched_p:
                    allure_matched_cache[f"{func_name}::[{matched_p}]"] = st
                    allure_matched_cache[f"{class_name}::{func_name}::[{matched_p}]"] = st
                else:
                    allure_matched_cache[func_name] = st
                    allure_matched_cache[f"{class_name}::{func_name}"] = st
        except Exception:
            pass

        def sync_item(item: QTreeWidgetItem):
            data = item.data(0, Qt.ItemDataRole.UserRole)
            if data and data.get("type") in ("test", "param"):
                target = data.get("target", "")
                node_type = data.get("type", "")
                node_name = data.get("name", "")
                priority = data.get("priority", "P2")
                has_children = item.childCount() > 0

                if scope_checker is None or scope_checker(target):
                    matched = ""
                    # 规则 1：核心优先依据——每一个测试用例展示的标题是什么，就按一模一样的标题直接同步状态
                    node_title = f"[{priority}] [{node_name}]" if node_type == "param" else f"[{priority}] {node_name}"
                    if node_title in title_to_status:
                        matched = title_to_status[node_title]
                    elif f"[{node_name}]" in title_to_status:
                        matched = title_to_status[f"[{node_name}]"]
                    elif node_name in title_to_status:
                        matched = title_to_status[node_name]

                    # 规则 2：若标题未直接命中，通过函数名与参数标识反向缓存精准对齐
                    if not matched:
                        raw_target = target.split("[")[0].strip()
                        f_name = raw_target.split("::")[-1].strip()
                        c_name = ""
                        parts = raw_target.split("::")
                        if len(parts) >= 2 and parts[-2].startswith("Test"):
                            c_name = parts[-2]

                        if node_type == "param":
                            k1 = f"{f_name}::[{node_name}]"
                            k2 = f"{c_name}::{f_name}::[{node_name}]"
                            matched = allure_matched_cache.get(k2) or allure_matched_cache.get(k1, "")
                        elif node_type == "test" and not has_children:
                            k1 = f_name
                            k2 = f"{c_name}::{f_name}"
                            matched = allure_matched_cache.get(k2) or allure_matched_cache.get(k1, "")

                    # 规则 3：若仍未命中，调用通用匹配算法兜底
                    if not matched:
                        matched = self._match_single_case_status(
                            target, node_type, node_name, cases, has_children=has_children
                        )

                    if matched:
                        self.node_status_map[target] = matched

            for i in range(item.childCount()):
                sync_item(item.child(i))

        for i in range(self.tree.topLevelItemCount()):
            sync_item(self.tree.topLevelItem(i))

    def _on_worker_finished(self, exit_code: int, report_dir: str):
        from desktop_app.core.operation_logger import log_user_op
        log_user_op("测试执行", "测试任务结束", f"exit_code={exit_code}")
        self.btn_run.setEnabled(True)
        self.btn_stop.setEnabled(False)

        # 拦截手动终止情况 (exit_code == -9)，避免将中断用例判定为 failed 或加载空报告
        if exit_code == -9:
            self.lbl_running_case.setText("⏹️ 测试已被手动终止")
            self.status_bar.setText("状态: 就绪 (测试已终止)")
            return

        # 1. 记录当前目标节点
        curr_node = getattr(self, "current_target_nodeid", None)
        self.lbl_running_case.setText(f"执行完毕 (退出码: {exit_code})")

        # 2. 核心：全动态解析本次测试任务的真实报告与原始结果
        results_dir = getattr(self.worker, "allure_results_dir", None)
        target_report = report_dir or getattr(self.worker, "allure_report_dir", None)

        self.allure_dashboard.load_report_from_path(report_dir=target_report, results_dir=results_dir)

        # 3. 工业级多维归一化同步本次测试中实际执行完成的各用例状态
        stat = getattr(self.allure_dashboard, "current_data", {})
        cases = stat.get("cases", [])

        def is_in_scope(node_target: str) -> bool:
            """判断目标节点是否落在本次测试任务的真实执行作用域内"""
            if not curr_node:
                # 全量测试：整棵用例树均在执行作用域内
                return True
            if node_target == curr_node:
                return True
            # 参数化子用例属于函数：curr_node="...::func", node_target="...::func[p]"
            if node_target.startswith(f"{curr_node}["):
                return True
            # 类下的函数属于类：curr_node="...::Class", node_target="...::Class::func"
            if node_target.startswith(f"{curr_node}::"):
                return True
            # 文件下的类与函数属于文件：curr_node="tests/.../test_xxx.py", node_target="tests/.../test_xxx.py::..."
            if node_target.startswith(f"{curr_node}::") or node_target.startswith(f"{curr_node}/"):
                return True
            return False

        run_type = getattr(self, "current_run_type", "")
        parent_func = getattr(self, "current_parent_func_node", None)

        if run_type == "single_param" and curr_node:
            # 规则 1：运行单个测试用例时，运行结果状态只需要修改当前运行的用例是否通过的状态，运行函数按钮颜色就是运行单个测试用例颜色
            single_st = ""
            if cases:
                single_st = self._match_single_case_status(curr_node, "param", "", cases)
            if not single_st:
                single_st = "passed" if exit_code == 0 else "failed"

            self.node_status_map[curr_node] = single_st
            if parent_func:
                self.node_status_map[parent_func] = single_st

            if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                self.allure_dashboard._render_cases_detail_list()
        else:
            # 规则 2 & 规则 3：运行函数、运行文件或全量运行时，清除单跑锁定，全量对齐报告中的全部用例
            self.current_parent_func_node = None
            if cases:
                self._sync_cases_to_tree_status(cases, scope_checker=None)
                if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                    self.allure_dashboard._render_cases_detail_list()
            elif curr_node:
                self.node_status_map[curr_node] = "passed" if exit_code == 0 else "failed"

        # 4. 立即刷新树上所有用例的球形与操作按钮状态 (含自底向上精准聚合与按钮颜色联动)
        self._update_tree_node_icons()

        # 实时持久化各用例执行状态与树展开记忆，实现全局记忆模式
        self._save_tree_state()

        # 根据真实执行指标更新状态胶囊
        total = stat.get("total", 0)
        passed = stat.get("passed", 0)
        failed = stat.get("failed", 0)
        broken = stat.get("broken", 0)
        bad_count = failed + broken

        if total > 0:
            if bad_count == 0:
                self.lbl_status_pill.setText(f"● 全部通过 ({passed}/{total})")
                self.lbl_status_pill.setStyleSheet("background-color: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")
            else:
                self.lbl_status_pill.setText(f"● 测试失败 ({bad_count}/{total} 异常, 退出码:{exit_code})")
                self.lbl_status_pill.setStyleSheet("background-color: #fef2f2; color: #e11d48; border: 1px solid #fecdd3; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")
        else:
            if exit_code == 0:
                self.lbl_status_pill.setText("● 测试完成")
                self.lbl_status_pill.setStyleSheet("background-color: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")
            else:
                self.lbl_status_pill.setText(f"● 测试失败 (退出码:{exit_code})")
                self.lbl_status_pill.setStyleSheet("background-color: #fef2f2; color: #e11d48; border: 1px solid #fecdd3; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")

        self.status_bar.setText(f"测试完成 (退出码: {exit_code})")
        if report_dir and os.path.exists(report_dir):
            self.last_report_dir = report_dir

        self._refresh_report_pill_count()

    def _update_tree_node_icons(self):
        """
        递归遍历整棵测试树，自底向上全链路聚合并更新各级节点 (目录/文件/类/函数/参数) 的球形状态与操作按钮颜色：
        1. 叶子节点 (单测或具体参数) 保持其独立状态；
        2. 拥有子节点的层级 (函数/类/文件/目录) 自动自底向上聚合所有子节点状态 (Rollup)：
           - 包含任一未通过 (failed / broken / error) -> 聚合为失败 🔴 (按钮显示红色，绝非绿色)；
           - 只有全部子项已执行且全部通过 -> 聚合为通过 🟢 (按钮显示绿色)；
           - 存在未执行用例 -> 聚合为未执行 ⚪ (按钮恢复默认中立状态)。
        3. 特殊规则：运行单个测试用例时，运行函数按钮颜色直接等于运行单个测试用例颜色。
        """
        def visit(item: QTreeWidgetItem) -> str:
            # 1. 递归优先后序遍历所有子节点，收集各子节点状态
            child_statuses = []
            for i in range(item.childCount()):
                c_st = visit(item.child(i))
                if c_st:
                    child_statuses.append(c_st)

            data = item.data(0, Qt.ItemDataRole.UserRole)
            if not data:
                return ""

            node_type = data.get("type", "")
            target = data.get("target", "")
            name = data.get("name", "")
            count = data.get("count", 0)
            priority = data.get("priority", "")

            # 2. 计算当前节点状态：若有子节点，由子节点状态精准聚合
            if item.childCount() > 0:
                # 规则 1：若当前是单跑单个测试用例，且当前节点是该用例所属的父函数节点，直接采纳该单用例状态
                locked_parent = getattr(self, "current_parent_func_node", None)
                run_type = getattr(self, "current_run_type", "")
                if run_type == "single_param" and locked_parent and target == locked_parent:
                    curr_status = self.node_status_map.get(target, "")
                elif child_statuses:
                    # 规则 1：只要包含任一失败 -> 聚合为失败 🔴
                    if any(s == "failed" for s in child_statuses):
                        curr_status = "failed"
                    # 规则 2：无失败但包含任一异常中断 -> 聚合为异常 🟠
                    elif any(s in ("broken", "error") for s in child_statuses):
                        curr_status = "broken"
                    # 规则 3：全部子项已执行且全部通过 -> 聚合为通过 🟢
                    elif len(child_statuses) == item.childCount() and all(s == "passed" for s in child_statuses):
                        curr_status = "passed"
                    # 规则 4：全部子项已执行且全部跳过 -> 聚合为跳过 ⚪
                    elif len(child_statuses) == item.childCount() and all(s in ("skipped", "ignored", "canceled") for s in child_statuses):
                        curr_status = "skipped"
                    # 规则 5：包含通过且其余全部为跳过 -> 聚合为通过 🟢
                    elif child_statuses and all(s in ("passed", "skipped", "ignored", "canceled") for s in child_statuses) and any(s == "passed" for s in child_statuses):
                        curr_status = "passed"
                    else:
                        curr_status = ""
                    self.node_status_map[target] = curr_status
                else:
                    curr_status = self.node_status_map.get(target, "")
            else:
                curr_status = self.node_status_map.get(target, "")

            # 3. 统一应用各层级节点矢量图标、纯净文本与提示
            item.setIcon(0, self._get_tree_node_icon(node_type, curr_status))
            item.setText(0, self._format_node_display_text(curr_status, node_type, name, count, priority=priority))
            if node_type == "category":
                item.setToolTip(0, f"一级测试目录: {target}\n包含 {count} 个测试用例")
            elif node_type == "file":
                status_desc = "通过" if curr_status == "passed" else ("失败" if curr_status == "failed" else ("异常" if curr_status in ("broken", "error") else ("跳过" if curr_status in ("skipped", "ignored", "canceled") else "未执行")))
                item.setToolTip(0, f"二级测试文件: {target}\n名称: {name}\n包含 {count} 个测试用例\n状态: {status_desc}")
            else:
                status_desc = "通过" if curr_status == "passed" else ("失败" if curr_status == "failed" else ("异常" if curr_status in ("broken", "error") else ("跳过" if curr_status in ("skipped", "ignored", "canceled") else "未执行")))
                p_desc_str = f"\n优先级: {self._get_priority_desc(priority)}" if priority else ""
                item.setToolTip(0, f"类型: {node_type}\n名称: {name}\n节点: {target}{p_desc_str}\n状态: {status_desc}")

            # 4. 确保右侧操作按钮保持空心透明胶囊风格，悬浮统一为绿色
            self._update_node_action_button(item, curr_status)

            return curr_status

        for i in range(self.tree.topLevelItemCount()):
            visit(self.tree.topLevelItem(i))

    def _restore_last_run_state(self):
        """
        启动时自愈与状态恢复：
        1. 载入本地最新的 Allure 测试报告与指标；
        2. 若 Allure 报告中存在 cases，全树自底向上进行多维精准对齐并纠偏 node_status_map；
        3. 刷新全树节点球形状态；
        4. 同步更新状态胶囊药丸 (🎉 全部通过 / 🔴 测试失败)。
        """
        try:
            if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                self.allure_dashboard.load_latest_report()
                stat = getattr(self.allure_dashboard, "current_data", {})
                cases = stat.get("cases", [])
                total = stat.get("total", 0)
                passed = stat.get("passed", 0)
                failed = stat.get("failed", 0)
                broken = stat.get("broken", 0)
                bad_count = failed + broken

                # 启动时根据本地最新 Allure 报告对全树进行精准自愈与同步
                if cases:
                    self._sync_cases_to_tree_status(cases, scope_checker=None)
                    if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                        self.allure_dashboard._render_cases_detail_list()

                if total > 0:
                    if bad_count == 0:
                        self.lbl_status_pill.setText(f"● 全部通过 ({passed}/{total})")
                        self.lbl_status_pill.setStyleSheet("background-color: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")
                    else:
                        self.lbl_status_pill.setText(f"● 测试失败 ({bad_count}/{total} 异常)")
                        self.lbl_status_pill.setStyleSheet("background-color: #fef2f2; color: #e11d48; border: 1px solid #fecdd3; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")

            # 刷新整棵树的状态球显示 (使上次跑通过的变绿球 🟢，失败的变红球 🔴)
            self._update_tree_node_icons()
        except Exception:
            pass

    def open_allure_report(self):
        if hasattr(self, "_refresh_report_spinner"):
            self._refresh_report_spinner.start(loading_text="刷新中...", loading_tooltip="正在刷新最新 Allure 可视化报告...")
        try:
            self.allure_dashboard.load_latest_report()
            stat = getattr(self.allure_dashboard, "current_data", {})
            task_id = stat.get("task_id", "就绪")
            cases = stat.get("cases", [])
            total = stat.get("total", 0)
            passed = stat.get("passed", 0)
            failed = stat.get("failed", 0)
            broken = stat.get("broken", 0)
            bad_count = failed + broken

            if cases:
                self._sync_cases_to_tree_status(cases, scope_checker=None)
                self._update_tree_node_icons()
                self._save_tree_state()
                if hasattr(self, 'allure_dashboard') and self.allure_dashboard:
                    self.allure_dashboard._render_cases_detail_list()

            if total > 0:
                if bad_count == 0:
                    self.lbl_status_pill.setText(f"● 全部通过 ({passed}/{total})")
                    self.lbl_status_pill.setStyleSheet("background-color: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")
                else:
                    self.lbl_status_pill.setText(f"● 测试失败 ({bad_count}/{total} 异常)")
                    self.lbl_status_pill.setStyleSheet("background-color: #fef2f2; color: #e11d48; border: 1px solid #fecdd3; border-radius: 12px; padding: 3px 10px; font-weight: 700; font-size: 11px;")

            self.append_log(f"📊 已动态同步最新 Allure 测试报告: {task_id} (执行用例: {total} 条)")
            self._refresh_report_pill_count()
        finally:
            if hasattr(self, "_refresh_report_spinner"):
                self._refresh_report_spinner.stop(restore_text=True, min_duration_ms=420)

    def append_log(self, text: str):
        cleaned = clean_ansi_log(text)
        h_bar = self.console.horizontalScrollBar()
        h_val = h_bar.value() if h_bar else 0
        self.console.appendPlainText(cleaned)
        if getattr(self, "_auto_scroll", True):
            self._scroll_to_bottom()
        if h_bar:
            h_bar.setValue(h_val)
        # 若当前搜索框有内容，延迟重新搜一次以更新计数
        if hasattr(self, "edit_log_search") and self.edit_log_search.text().strip():
            if not getattr(self, "_search_timer_pending", False):
                self._search_timer_pending = True
                QTimer.singleShot(300, self._re_evaluate_log_search)

    def _re_evaluate_log_search(self):
        self._search_timer_pending = False
        if hasattr(self, "edit_log_search"):
            txt = self.edit_log_search.text().strip()
            if txt:
                self._on_log_search_changed(txt)

    def clear_console(self):
        self.console.clear()
        self._log_search_matches = []
        self._log_search_index = -1
        if hasattr(self, "lbl_log_search_count"):
            self.lbl_log_search_count.setText("0/0")
        if hasattr(self, "console"):
            self.console.setExtraSelections([])

    def _on_log_search_changed(self, text: str):
        """搜索日志内容变化响应槽"""
        text = text.strip()
        self._log_search_matches = []
        self._log_search_index = -1

        if not text:
            if hasattr(self, "lbl_log_search_count"):
                self.lbl_log_search_count.setText("0/0")
            if hasattr(self, "console"):
                self.console.setExtraSelections([])
            return

        doc = self.console.document()
        cursor = QTextCursor(doc)
        matches = []
        while True:
            cursor = doc.find(text, cursor)
            if cursor.isNull():
                break
            matches.append(QTextCursor(cursor))

        self._log_search_matches = matches
        if matches:
            self._log_search_index = 0
            self._apply_log_search_selection()
        else:
            if hasattr(self, "lbl_log_search_count"):
                self.lbl_log_search_count.setText("0/0")
            if hasattr(self, "console"):
                self.console.setExtraSelections([])

    def _apply_log_search_selection(self):
        """高亮并定位当前搜索项到日志视窗"""
        total = len(self._log_search_matches)
        if total == 0 or self._log_search_index < 0:
            if hasattr(self, "lbl_log_search_count"):
                self.lbl_log_search_count.setText("0/0")
            if hasattr(self, "console"):
                self.console.setExtraSelections([])
            return

        idx = self._log_search_index
        if hasattr(self, "lbl_log_search_count"):
            self.lbl_log_search_count.setText(f"{idx + 1}/{total}")

        # 所有匹配项浅色高亮
        fmt_all = QTextCharFormat()
        fmt_all.setBackground(QColor("#fef08a"))
        fmt_all.setForeground(QColor("#0f172a"))

        # 当前匹配项亮橙色醒目高亮
        fmt_curr = QTextCharFormat()
        fmt_curr.setBackground(QColor("#f59e0b"))
        fmt_curr.setForeground(QColor("#ffffff"))
        fmt_curr.setFontWeight(QFont.Weight.Bold)

        selections = []
        for i, cur in enumerate(self._log_search_matches):
            sel = QTextEdit.ExtraSelection()
            sel.cursor = cur
            sel.format = fmt_curr if i == idx else fmt_all
            selections.append(sel)

        self.console.setExtraSelections(selections)

        curr_cursor = self._log_search_matches[idx]
        self.console.setTextCursor(curr_cursor)
        self.console.ensureCursorVisible()

    def _search_log_next(self):
        """定位下一个匹配项"""
        if not getattr(self, "_log_search_matches", None):
            txt = self.edit_log_search.text().strip() if hasattr(self, "edit_log_search") else ""
            if txt:
                self._on_log_search_changed(txt)
            return
        self._log_search_index = (self._log_search_index + 1) % len(self._log_search_matches)
        self._apply_log_search_selection()

    def _search_log_prev(self):
        """定位上一个匹配项"""
        if not getattr(self, "_log_search_matches", None):
            txt = self.edit_log_search.text().strip() if hasattr(self, "edit_log_search") else ""
            if txt:
                self._on_log_search_changed(txt)
            return
        self._log_search_index = (self._log_search_index - 1 + len(self._log_search_matches)) % len(self._log_search_matches)
        self._apply_log_search_selection()

    def _copy_logs(self):
        text = self.console.toPlainText()
        clipboard = QApplication.clipboard()
        if clipboard:
            clipboard.setText(text)
            self.append_log("📋 已复制终端日志到剪贴板")

    # ==================== 7. Appium 服务集群控制与设备状态深度检测 ====================
    @staticmethod
    def _get_toggle_svc_stylesheet(running: bool) -> str:
        """返回【启动/关闭服务】一体化切换按钮在不同运行态下的统一样式"""
        if running:
            return """
                QPushButton {
                    background-color: #fef2f2;
                    color: #b91c1c;
                    border: 1px solid #fecdd3;
                    border-radius: 6px;
                    padding: 0 12px;
                    font-size: 12px;
                    font-weight: 600;
                }
                QPushButton:hover {
                    background-color: #fee2e2;
                    border-color: #fda4af;
                    color: #991b1b;
                }
                QPushButton:pressed {
                    background-color: #fecdd3;
                    border-color: #f43f5e;
                }
                QPushButton:disabled {
                    background-color: #f8fafc;
                    color: #94a3b8;
                    border-color: #e2e8f0;
                }
            """
        return """
            QPushButton {
                background-color: #f0fdf4;
                color: #15803d;
                border: 1px solid #bbf7d0;
                border-radius: 6px;
                padding: 0 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #dcfce7;
                border-color: #86efac;
                color: #166534;
            }
            QPushButton:pressed {
                background-color: #bbf7d0;
                border-color: #4ade80;
            }
            QPushButton:disabled {
                background-color: #f8fafc;
                color: #94a3b8;
                border-color: #e2e8f0;
            }
        """

    def _toggle_appium_service(self) -> None:
        """按当前服务存活状态一键切换启动或关闭 Appium 服务集群"""
        if self._appium_running:
            self._stop_appium_service()
        else:
            self._start_appium_service()

    def _update_appium_svc_buttons(self, busy_action: str = "") -> None:
        """统一同步顶部【启动/关闭服务】与【检测服务】按钮的执行中与运行中视觉状态"""
        if not hasattr(self, "btn_toggle_svc"):
            return
        self._svc_action_busy = bool(busy_action)
        is_idle = not busy_action

        self.btn_toggle_svc.setEnabled(is_idle)
        self.btn_check_svc.setEnabled(is_idle)

        if busy_action == "start":
            self.btn_toggle_svc.setText("启动中...")
            self._apply_button_icon(self.btn_toggle_svc, "loader.svg", "#94A3B8", 14)
            self.btn_check_svc.setText("检测服务")
            self._apply_button_icon(self.btn_check_svc, "search.svg", "#1D4ED8", 14)
        elif busy_action == "stop":
            self.btn_toggle_svc.setText("关闭中...")
            self._apply_button_icon(self.btn_toggle_svc, "loader.svg", "#94A3B8", 14)
            self.btn_check_svc.setText("检测服务")
            self._apply_button_icon(self.btn_check_svc, "search.svg", "#1D4ED8", 14)
        elif busy_action == "check":
            self.btn_check_svc.setText("检测中...")
            self._apply_button_icon(self.btn_check_svc, "loader.svg", "#94A3B8", 14)
            if self._appium_running:
                self.btn_toggle_svc.setText("关闭服务")
                self._apply_button_icon(self.btn_toggle_svc, "square.svg", "#B91C1C", 13)
            else:
                self.btn_toggle_svc.setText("启动服务")
                self._apply_button_icon(self.btn_toggle_svc, "play.svg", "#15803D", 14)
        else:
            self.btn_check_svc.setText("检测服务")
            self._apply_button_icon(self.btn_check_svc, "search.svg", "#1D4ED8", 14)
            if self._appium_running:
                self.btn_toggle_svc.setText("关闭服务")
                self.btn_toggle_svc.setStyleSheet(self._get_toggle_svc_stylesheet(running=True))
                self._apply_button_icon(self.btn_toggle_svc, "square.svg", "#B91C1C", 13)
                self.btn_toggle_svc.setToolTip("Appium 服务正在运行 (4723/4724/4725)，点击停止全部服务并释放 4723-4731 端口")
            else:
                self.btn_toggle_svc.setText("启动服务")
                self.btn_toggle_svc.setStyleSheet(self._get_toggle_svc_stylesheet(running=False))
                self._apply_button_icon(self.btn_toggle_svc, "play.svg", "#15803D", 14)
                self.btn_toggle_svc.setToolTip("后台静默启动 Appium 服务集群 (4723 / 4724 / 4725 端口)")

    def _run_svc_background_task(
        self,
        busy_action: str,
        worker_fn: Any,
        on_done: Any,
    ) -> None:
        """在后台 QThread 执行服务启停/体检动作，保持 UI 丝滑且按钮状态严格受控"""
        if self._svc_action_busy:
            return
        if self._svc_action_thread is not None and self._svc_action_thread.isRunning():
            return

        self._update_appium_svc_buttons(busy_action=busy_action)

        class _AppiumSvcTaskThread(QThread):
            log_sig = pyqtSignal(str)
            done_sig = pyqtSignal(object)

            def __init__(self, fn: Any, parent: Optional[QWidget] = None) -> None:
                super().__init__(parent)
                self._fn = fn
                self._stop_flag = False

            def stop(self) -> None:
                self._stop_flag = True

            def run(self) -> None:
                try:
                    res = self._fn(self.log_sig.emit, lambda: self._stop_flag)
                except Exception as exc:
                    res = {"error": str(exc)}
                self.done_sig.emit(res)

        th = _AppiumSvcTaskThread(worker_fn, parent=self)
        self._svc_action_thread = th
        th.log_sig.connect(self.append_log)

        def _handle_done(payload: Any) -> None:
            if self._svc_action_thread is th:
                self._svc_action_thread = None
            try:
                on_done(payload)
            finally:
                if self._svc_action_busy:
                    self._update_appium_svc_buttons(busy_action="")

        th.done_sig.connect(_handle_done)
        th.start()

    def _refresh_appium_svc_state_async(self) -> None:
        """启动界面后静默探测一次 Appium 4723/4724/4725 端口状态，同步【启动服务】按钮初始状态"""
        if self._svc_action_busy:
            return
        if self._svc_probe_thread is not None and self._svc_probe_thread.isRunning():
            return

        class _ProbeAppiumThread(QThread):
            state_sig = pyqtSignal(bool)

            def run(self) -> None:
                alive = False
                for port in (4723, 4724, 4725):
                    try:
                        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                            s.settimeout(0.15)
                            if s.connect_ex(("127.0.0.1", port)) == 0:
                                alive = True
                                break
                    except Exception:
                        pass
                self.state_sig.emit(alive)

        th = _ProbeAppiumThread(parent=self)
        self._svc_probe_thread = th

        def _on_probed(is_alive: bool) -> None:
            if self._svc_probe_thread is th:
                self._svc_probe_thread = None
            self._appium_running = bool(is_alive)
            if not self._svc_action_busy:
                self._update_appium_svc_buttons(busy_action="")

        th.state_sig.connect(_on_probed)
        th.start()

    def _probe_appium_port(self, port: int) -> Tuple[bool, str]:
        """快速探测指定端口的 Appium 服务是否在监听并存活"""
        # 1. 尝试通过 Socket 快速探测端口是否处于监听状态 (毫秒级即时探测)
        is_listening = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.15)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    is_listening = True
        except Exception:
            pass

        if not is_listening:
            return False, "🔴 离线 (端口未开放)"

        # 2. 进一步通过 HTTP 探测 Appium status 状态
        try:
            alive, url = DeviceManager.check_appium(port)
            if alive:
                return True, f"🟢 在线 ({url})"
        except Exception:
            pass

        return True, "🟢 端口已监听 (服务就绪)"

    def _start_appium_service(self):
        """启动 Appium 服务集群 (支持 Windows / macOS 跨平台原生后台纯静默拉起，带启动中/运行中状态反馈)"""
        if self._svc_action_busy:
            return

        self.append_log("==================================================")
        self.append_log("▶ [启动服务] 正在准备拉起 Appium 集群服务 (跨平台原生模式)...")

        def _worker(emit_log: Any, is_stopped: Any) -> Dict[str, Any]:
            app_dir = Path(sys.executable).parent
            project_root = Path(SmartPathResolver.get_project_root())
            logs_dir = Path(LOGS_DIR)
            try:
                logs_dir.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass

            create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

            # 预热内置/本地 ADB 守护服务（新电脑首次启动时自动唤醒 tcp:5037，不阻断 Appium 启动）
            toolchain: Dict[str, Optional[str]] = {}
            try:
                toolchain = SmartPathResolver.discover_mobile_toolchain()
            except Exception:
                pass
            adb_bin = (
                toolchain.get("adb")
                or shutil.which("adb.exe" if sys.platform == "win32" else "adb")
                or shutil.which("adb")
            )
            if adb_bin and (os.path.isfile(adb_bin) or shutil.which(adb_bin)):
                adb_alive = False
                try:
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                        s.settimeout(0.03)
                        adb_alive = s.connect_ex(("127.0.0.1", 5037)) == 0
                except Exception:
                    pass
                if adb_alive:
                    emit_log("  • [ADB] ADB 守护服务 (tcp:5037) 已在线")
                else:
                    emit_log(f"  • [ADB] 正在启动内置/本地 ADB 守护服务 ({adb_bin})...")
                    try:
                        subprocess.run(
                            [adb_bin, "start-server"],
                            capture_output=True,
                            text=True,
                            errors="ignore",
                            timeout=8.0,
                            creationflags=create_no_window if sys.platform == "win32" else 0,
                        )
                        emit_log("  • [ADB] ADB 守护服务 (tcp:5037) 已启动就绪")
                    except Exception as e:
                        emit_log(f"  ⚠️ [ADB] 预热提示: {e}")

            # 先定位 appium 可执行文件，确保自愈重启旧进程前具备可靠重拉能力
            appium_bin = SmartPathResolver.find_appium_executable()

            # 若 4723 / 4724 / 4725 已在线，先检查运行中的 Appium 进程是否缺少 ANDROID_HOME；
            # 若缺少且本机可构造 Android SDK 并重拉 Appium，自动重启补齐环境变量
            cluster_ports = (4723, 4724, 4725)
            already_alive = [p for p in cluster_ports if self._probe_appium_port(p)[0]]
            if already_alive and appium_bin and SmartPathResolver.ensure_android_sdk_root():
                stale_pids = self._find_stale_appium_pids_without_sdk()
                if stale_pids:
                    emit_log(
                        f"⚠️ [环境自愈] 检测到运行中的 Appium 进程 (PID: {', '.join(map(str, stale_pids))}) "
                        "缺少 ANDROID_HOME，正在自动重启并注入 Android SDK 环境..."
                    )
                    for spid in stale_pids:
                        try:
                            if sys.platform == "win32":
                                self._terminate_windows_pid(spid)
                            else:
                                import psutil

                                psutil.Process(spid).kill()
                        except Exception:
                            pass
                    wait_end = time.monotonic() + 3.0
                    while time.monotonic() < wait_end:
                        already_alive = [p for p in cluster_ports if self._probe_appium_port(p)[0]]
                        if not already_alive:
                            break
                        time.sleep(0.15)
                    already_alive = [p for p in cluster_ports if self._probe_appium_port(p)[0]]

            if len(already_alive) == len(cluster_ports):
                emit_log("✅ [服务已运行] 端口 4723、4724、4725 均已在线，无需重复启动。")
                emit_log("==================================================")
                return {"status": "already_running", "ports": already_alive}

            ports_to_start = [p for p in cluster_ports if p not in already_alive]

            # 统一构造跨平台 Appium 子进程环境（自动注入 ANDROID_HOME / ANDROID_SDK_ROOT / JAVA_HOME 与完整 PATH）
            appium_env = SmartPathResolver.build_appium_env(appium_bin=appium_bin)

            dispatched = False
            mode_str = ""
            script_name = ""

            if appium_bin:
                mode_str = f"原生直启模式 ({'Windows 静默' if sys.platform == 'win32' else 'macOS 后台守护'})"
                emit_log(f"  • 执行命令: {appium_bin}")
                emit_log(f"  • 运行模式: {mode_str}")
                emit_log(f"  • 目标端口: {', '.join(map(str, ports_to_start))}")
                if appium_env.get("ANDROID_HOME"):
                    emit_log(f"  • Android SDK: {appium_env['ANDROID_HOME']}")
                emit_log(f"  • 日志目录: {logs_dir.resolve()}")

                try:
                    for port in ports_to_start:
                        log_file = logs_dir / f"appium_{port}.log"
                        if sys.platform == "win32":
                            cmd = f'"{appium_bin}" -p {port} -a 0.0.0.0 --log "{log_file}"'
                            subprocess.Popen(
                                cmd,
                                cwd=str(project_root),
                                env=appium_env,
                                shell=True,
                                creationflags=create_no_window,
                            )
                        else:
                            cmd_args = [appium_bin, "-p", str(port), "-a", "0.0.0.0", "--log", str(log_file)]
                            subprocess.Popen(
                                cmd_args,
                                cwd=str(project_root),
                                env=appium_env,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                start_new_session=True,
                            )
                        emit_log(f"  • 端口 {port}: 已拉起后台服务 -> {log_file.name}")
                    dispatched = True
                except Exception as e:
                    emit_log(f"⚠️ 原生启动出现异常 ({e})，正在回退尝试外部脚本启动...")

            # 方案 2: 回退模式，通过外部脚本拉起 (严格区分 Windows 与 macOS 脚本类型，防止 macOS 误用 .bat)
            if not dispatched:
                if sys.platform == "win32":
                    candidates = [
                        app_dir / "start_appium_batch.bat",
                        project_root / "start_appium_batch.bat",
                        Path.cwd() / "start_appium_batch.bat",
                        app_dir / "start_appium_silent.vbs",
                        project_root / "start_appium_silent.vbs",
                        Path.cwd() / "start_appium_silent.vbs",
                    ]
                else:
                    candidates = [
                        app_dir / "start_appium_batch.sh",
                        project_root / "start_appium_batch.sh",
                        Path.cwd() / "start_appium_batch.sh",
                    ]
                launch_file: Optional[Path] = None
                for p in candidates:
                    if p.is_file():
                        launch_file = p
                        break

                if not launch_file:
                    emit_log("❌ [启动失败] 未找到 Appium 运行环境及启动脚本！")
                    emit_log("==================================================")
                    return {"status": "missing_env"}

                mode_str = "脚本托管模式"
                script_name = launch_file.name
                emit_log(f"  • 启动脚本: {launch_file.name} ({launch_file.resolve()})")
                emit_log(f"  • 运行模式: {mode_str}")
                emit_log("  • 目标端口: 4723 (设备1), 4724 (设备2), 4725 (设备3)")

                try:
                    work_dir = str(launch_file.parent)
                    if sys.platform == "win32":
                        if launch_file.suffix.lower() == ".vbs":
                            sys_root = os.environ.get("SystemRoot", r"C:\Windows")
                            wscript_bin = shutil.which("wscript") or os.path.join(sys_root, "System32", "wscript.exe")
                            subprocess.Popen([wscript_bin, str(launch_file)], cwd=work_dir, env=appium_env)
                        else:
                            sys_root = os.environ.get("SystemRoot", r"C:\Windows")
                            cmd_bin = shutil.which("cmd") or os.path.join(sys_root, "System32", "cmd.exe")
                            subprocess.Popen(
                                [cmd_bin, "/c", str(launch_file)],
                                cwd=work_dir,
                                env=appium_env,
                                creationflags=create_no_window,
                            )
                    else:
                        subprocess.Popen(["bash", str(launch_file)], cwd=work_dir, env=appium_env, start_new_session=True)
                    dispatched = True
                except Exception as e:
                    emit_log(f"❌ [启动失败] 启动 Appium 服务脚本异常: {e}")
                    emit_log("==================================================")
                    return {"status": "failed", "error": str(e)}

            # 等待端口真正进入监听状态（最多 12 秒，三端口全部就绪立即提前返回）
            emit_log("  ⏳ 正在等待 Appium 端口 (4723 / 4724 / 4725) 初始化就绪...")
            deadline = time.monotonic() + 12.0
            first_ready_at: Optional[float] = None
            ready_ports: List[int] = []
            while time.monotonic() < deadline and not is_stopped():
                ready_ports = [p for p in cluster_ports if self._probe_appium_port(p)[0]]
                if len(ready_ports) == len(cluster_ports):
                    break
                if ready_ports and first_ready_at is None:
                    first_ready_at = time.monotonic()
                if first_ready_at is not None and (time.monotonic() - first_ready_at >= 2.0):
                    break
                time.sleep(0.5)

            if ready_ports:
                emit_log(f"✅ [启动成功] Appium 服务已就绪，在线端口: {', '.join(map(str, ready_ports))}！")
                emit_log("==================================================")
                return {
                    "status": "started",
                    "ports": ready_ports,
                    "mode_str": mode_str,
                    "script_name": script_name,
                    "logs_dir_name": logs_dir.name,
                }

            emit_log("⚠️ [启动超时] 12 秒内未检测到 4723/4724/4725 端口监听，请查看 logs/appium_*.log 排查。")
            emit_log("==================================================")
            return {"status": "timeout", "logs_dir_name": logs_dir.name}

        def _on_done(res: Dict[str, Any]) -> None:
            status = res.get("status", "")
            self._appium_running = status in ("already_running", "started")
            self._update_appium_svc_buttons(busy_action="")

            # 服务就绪后联动异步刷新一次在线真机，自动回填 UDID 槽位
            if status in ("already_running", "started"):
                self._refresh_devices_async(auto_assign=True, log_detail=False)

            if status == "already_running":
                self._show_styled_msg(
                    "info",
                    "服务正在运行",
                    "Appium 服务集群已在运行中！\n"
                    "• 在线端口: 4723 (设备1), 4724 (设备2), 4725 (设备3)\n"
                    "• 无需重复启动，可直接执行自动化测试。",
                )
            elif status == "started":
                ports_str = ", ".join(map(str, res.get("ports", [])))
                extra = f"• 脚本文件: {res['script_name']}\n" if res.get("script_name") else ""
                self._show_styled_msg(
                    "success",
                    "启动成功",
                    f"Appium 服务集群已成功启动并就绪！\n"
                    f"{extra}"
                    f"• 运行模式: {res.get('mode_str', '')}\n"
                    f"• 在线端口: {ports_str}\n"
                    f"• 日志目录: {res.get('logs_dir_name', 'logs')}/appium_4723.log, appium_4724.log, appium_4725.log",
                )
            elif status == "missing_env":
                if self._show_styled_msg(
                    "question",
                    "未找到 Appium 运行环境",
                    "当前系统未检测到 Appium 服务运行环境，是否立即安装？\n"
                    "将自动检测并安装 Node.js、Appium 及三端驱动 (XCUITest / UIAutomator2 / HarmonyOS)。",
                    buttons=["立即安装", "取消"],
                ):
                    self._install_mobile_environment()
            elif status == "timeout":
                self._show_styled_msg(
                    "warning",
                    "启动超时",
                    f"已派发 Appium 启动命令，但 12 秒内未检测到 4723/4724/4725 端口监听。\n"
                    f"• 请检查 {res.get('logs_dir_name', 'logs')}/appium_4723.log 排查原因，或稍后点击【检测服务】确认。",
                )
            else:
                self._show_styled_msg("critical", "启动失败", f"启动 Appium 服务时出现异常：\n{res.get('error', '未知错误')}")

        self._run_svc_background_task("start", _worker, _on_done)

    @staticmethod
    def _find_windows_listening_pids(port_min: int = 4723, port_max: int = 4731) -> Dict[int, Set[int]]:
        """
        Windows 端精准扫描指定端口区间内的 TCP LISTENING 进程 PID：
        1. 优先调用系统原生 iphlpapi.GetExtendedTcpTable（IPv4 + IPv6），零子进程、零 shell、不受 PATH 或脱离控制台句柄影响；
        2. 兜底直调绝对路径 System32\\netstat.exe -ano -p TCP（shell=False + stdin=DEVNULL），兼容中英文系统。
        """
        result: Dict[int, Set[int]] = {}
        try:
            import ctypes
            import struct
            from ctypes import wintypes

            tcp_table_owner_pid_listener = 3

            class _MibTcpRowOwnerPid(ctypes.Structure):
                _fields_ = [
                    ("dwState", wintypes.DWORD),
                    ("dwLocalAddr", wintypes.DWORD),
                    ("dwLocalPort", wintypes.DWORD),
                    ("dwRemoteAddr", wintypes.DWORD),
                    ("dwRemotePort", wintypes.DWORD),
                    ("dwOwningPid", wintypes.DWORD),
                ]

            class _MibTcp6RowOwnerPid(ctypes.Structure):
                _fields_ = [
                    ("ucLocalAddr", ctypes.c_ubyte * 16),
                    ("dwLocalScopeId", wintypes.DWORD),
                    ("dwLocalPort", wintypes.DWORD),
                    ("ucRemoteAddr", ctypes.c_ubyte * 16),
                    ("dwRemoteScopeId", wintypes.DWORD),
                    ("dwRemotePort", wintypes.DWORD),
                    ("dwState", wintypes.DWORD),
                    ("dwOwningPid", wintypes.DWORD),
                ]

            iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)
            for af_family, row_cls in ((2, _MibTcpRowOwnerPid), (23, _MibTcp6RowOwnerPid)):
                size = wintypes.DWORD(0)
                iphlpapi.GetExtendedTcpTable(None, ctypes.byref(size), False, af_family, tcp_table_owner_pid_listener, 0)
                if size.value <= 4:
                    continue
                buf = ctypes.create_string_buffer(size.value)
                ret = iphlpapi.GetExtendedTcpTable(buf, ctypes.byref(size), False, af_family, tcp_table_owner_pid_listener, 0)
                if ret != 0:
                    continue
                count = struct.unpack_from("<I", buf.raw, 0)[0]
                row_size = ctypes.sizeof(row_cls)
                for idx in range(count):
                    offset = 4 + idx * row_size
                    if offset + row_size > len(buf.raw):
                        break
                    row = row_cls.from_buffer_copy(buf.raw, offset)
                    port = socket.ntohs(int(row.dwLocalPort) & 0xFFFF)
                    pid = int(row.dwOwningPid)
                    if port_min <= port <= port_max and pid > 0:
                        result.setdefault(port, set()).add(pid)
        except Exception:
            pass

        if result:
            return result

        # 兜底：直调 System32\netstat.exe，禁止 shell=True 与 findstr 管道
        try:
            sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
            netstat_exe = os.path.join(sys32, "netstat.exe")
            if not os.path.isfile(netstat_exe):
                netstat_exe = "netstat"
            create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            proc = subprocess.run(
                [netstat_exe, "-ano", "-p", "TCP"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=5,
                creationflags=create_no_window,
            )
            raw_out = proc.stdout.decode("gbk", errors="ignore") if proc.stdout else ""
            for line in raw_out.splitlines():
                parts = line.split()
                if len(parts) < 5:
                    continue
                state = parts[3].upper()
                if state not in ("LISTENING", "侦听"):
                    continue
                local_addr = parts[1]
                pid_str = parts[-1]
                if ":" not in local_addr or not pid_str.isdigit():
                    continue
                port_part = local_addr.rsplit(":", 1)[-1]
                if not port_part.isdigit():
                    continue
                port = int(port_part)
                pid = int(pid_str)
                if port_min <= port <= port_max and pid > 0:
                    result.setdefault(port, set()).add(pid)
        except Exception:
            pass

        return result

    @staticmethod
    def _terminate_windows_pid(pid: int) -> bool:
        """
        Windows 端可靠终止指定 PID 及其子进程树：
        优先直调 System32\\taskkill.exe /F /T /PID，失败时回退 Win32 TerminateProcess。
        """
        if pid <= 0 or pid == os.getpid():
            return False
        create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
            taskkill_exe = os.path.join(sys32, "taskkill.exe")
            if not os.path.isfile(taskkill_exe):
                taskkill_exe = "taskkill"
            res = subprocess.run(
                [taskkill_exe, "/F", "/T", "/PID", str(pid)],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=5,
                creationflags=create_no_window,
            )
            if res.returncode == 0:
                return True
        except Exception:
            pass

        try:
            import ctypes

            process_terminate = 0x0001
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            handle = kernel32.OpenProcess(process_terminate, False, int(pid))
            if handle:
                try:
                    ok = bool(kernel32.TerminateProcess(handle, 1))
                    return ok
                finally:
                    kernel32.CloseHandle(handle)
        except Exception:
            pass

        return False

    @staticmethod
    def _find_stale_appium_pids_without_sdk() -> List[int]:
        """扫描当前运行中的 Appium 进程，找出环境变量缺少 ANDROID_HOME/ANDROID_SDK_ROOT 的旧进程 PID。"""
        return SmartPathResolver.find_stale_appium_pids_without_sdk()

    @staticmethod
    def _ensure_macos_zshrc_android_home() -> Optional[str]:
        """macOS 下确保 ~/.zshrc 包含 ANDROID_HOME / ANDROID_SDK_ROOT（幂等写入，便于终端手动起 Appium）。"""
        if sys.platform != "darwin":
            return None
        sdk_root = SmartPathResolver.ensure_android_sdk_root()
        if not sdk_root:
            return None
        zshrc = os.path.expanduser("~/.zshrc")
        try:
            existing = ""
            if os.path.isfile(zshrc):
                with open(zshrc, "r", encoding="utf-8", errors="ignore") as f:
                    existing = f.read()
            if "ANDROID_HOME" not in existing:
                with open(zshrc, "a", encoding="utf-8") as f:
                    f.write(
                        f'\nexport ANDROID_HOME="{sdk_root}"\n'
                        'export ANDROID_SDK_ROOT="$ANDROID_HOME"\n'
                        'export PATH="$ANDROID_HOME/platform-tools:$PATH"\n'
                    )
        except Exception:
            pass
        return sdk_root

    def _stop_appium_service(self):
        """关闭 Appium 批量服务 (后台异步执行，跨 Windows / macOS 精准释放 4723~4731 端口并校验彻底释放)"""
        if self._svc_action_busy:
            return

        self.append_log("==================================================")
        self.append_log("⏹ [关闭服务] 正在扫描并终止 Appium 服务进程 (端口 4723~4731)...")

        def _worker(emit_log: Any, _is_stopped: Any) -> Dict[str, Any]:
            killed_pids: Set[str] = set()
            ports_closed: List[int] = []

            if sys.platform == "win32":
                try:
                    # 最多执行两轮扫描清理，避免子进程短暂重绑或释放延迟
                    for round_idx in range(2):
                        port_pid_map = self._find_windows_listening_pids(4723, 4731)
                        if not port_pid_map:
                            break
                        round_killed = False
                        for port, pids in sorted(port_pid_map.items()):
                            for pid_int in sorted(pids):
                                pid_str = str(pid_int)
                                ok = self._terminate_windows_pid(pid_int)
                                if ok:
                                    killed_pids.add(pid_str)
                                    ports_closed.append(port)
                                    round_killed = True
                                    emit_log(f"  - 已终止 Windows 进程 PID: {pid_str} (占用端口: {port})")
                                else:
                                    emit_log(f"  ⚠️ 尝试终止进程 PID: {pid_str} (端口: {port}) 未返回成功，请检查权限")
                        if not round_killed or round_idx == 1:
                            break
                        time.sleep(0.35)
                except Exception as e:
                    emit_log(f"❌ [关闭失败] 释放 Appium 端口进程出现异常: {e}")
                    emit_log("==================================================")
                    return {"error": str(e)}
            else:
                try:
                    my_pid = os.getpid()
                    lsof_bin = shutil.which("lsof") or ("/usr/sbin/lsof" if os.path.isfile("/usr/sbin/lsof") else None)
                    if lsof_bin:
                        try:
                            for port in range(4723, 4732):
                                proc = subprocess.run(
                                    [lsof_bin, "-nP", f"-tiTCP:{port}", "-sTCP:LISTEN"],
                                    stdin=subprocess.DEVNULL,
                                    capture_output=True,
                                    text=True,
                                    timeout=5,
                                )
                                if proc.stdout:
                                    for pid_str in proc.stdout.strip().splitlines():
                                        pid = pid_str.strip()
                                        if pid.isdigit() and int(pid) > 0 and int(pid) != my_pid and pid not in killed_pids:
                                            killed_pids.add(pid)
                                            ports_closed.append(port)
                                            subprocess.run(["kill", "-9", pid], stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
                                            emit_log(f"  - 已终止 macOS 进程 PID: {pid} (占用端口: {port})")
                        except Exception as lsof_err:
                            emit_log(f"  ⚠️ [lsof 扫描提示] {lsof_err}，自动切换 psutil 兜底清理...")
                    # 仅兜底清理残留的 node appium 服务进程，严格排除当前桌面端自身 PID
                    try:
                        import psutil

                        for p in psutil.process_iter(["pid", "name", "cmdline"]):
                            if p.info["pid"] == my_pid:
                                continue
                            pname = (p.info.get("name") or "").lower()
                            cmdline = " ".join(p.info.get("cmdline") or []).lower()
                            if ("node" in pname or "appium" in pname) and "appium" in cmdline:
                                p.kill()
                                killed_pids.add(str(p.info["pid"]))
                    except Exception:
                        pass
                except Exception as e:
                    emit_log(f"❌ [关闭失败] 释放 Appium 端口进程出现异常: {e}")
                    emit_log("==================================================")
                    return {"error": str(e)}

            # 等待操作系统内核彻底回收 TCP 监听端口（最多等待 3 秒，全部释放立即提前返回）
            deadline = time.monotonic() + 3.0
            alive_ports: List[int] = []
            while True:
                alive_ports = [p for p in (4723, 4724, 4725) if self._probe_appium_port(p)[0]]
                if not alive_ports or time.monotonic() >= deadline:
                    break
                time.sleep(0.15)

            still_alive = bool(alive_ports)
            if still_alive:
                alive_str = ", ".join(map(str, alive_ports))
                remain_pids: List[str] = []
                if sys.platform == "win32":
                    rem_map = self._find_windows_listening_pids(4723, 4731)
                    remain_pids = sorted({str(pid) for p, ps in rem_map.items() if p in alive_ports for pid in ps})
                emit_log(f"⚠️ [关闭未完全] 仍有端口处于监听状态: {alive_str}" + (f" (PID: {', '.join(remain_pids)})" if remain_pids else ""))
                emit_log("==================================================")
                return {
                    "killed_count": len(killed_pids),
                    "pids_str": ", ".join(sorted(killed_pids)),
                    "ports_str": ", ".join(map(str, sorted(set(ports_closed)))),
                    "still_alive": True,
                    "alive_ports": alive_ports,
                    "remain_pids": remain_pids,
                }

            if killed_pids:
                ports_str = ", ".join(map(str, sorted(set(ports_closed))))
                pids_str = ", ".join(sorted(killed_pids))
                emit_log(f"✅ [关闭成功] 已成功终止 {len(killed_pids)} 个后台服务进程 (PID: {pids_str})，释放端口: {ports_str}")
                emit_log("==================================================")
                return {"killed_count": len(killed_pids), "pids_str": pids_str, "ports_str": ports_str, "still_alive": False}

            emit_log("ℹ [关闭完成] 4723~4731 端口均处于空闲状态，未检测到活跃的 Appium 服务进程。")
            emit_log("==================================================")
            return {"killed_count": 0, "still_alive": False}

        def _on_done(res: Dict[str, Any]) -> None:
            if res.get("error"):
                self._update_appium_svc_buttons(busy_action="")
                self._show_styled_msg("critical", "关闭失败", f"关闭 Appium 服务进程时发生异常：\n{res['error']}")
                return

            still_alive = bool(res.get("still_alive", False))
            self._appium_running = still_alive
            self._update_appium_svc_buttons(busy_action="")

            if still_alive:
                alive_str = ", ".join(map(str, res.get("alive_ports", [])))
                remain_pids = res.get("remain_pids", [])
                pid_tip = f"\n• 仍在监听 PID: {', '.join(remain_pids)}" if remain_pids else ""
                self._show_styled_msg(
                    "warning",
                    "部分服务未能关闭",
                    f"检测到以下 Appium 端口仍在监听，未能完全释放：{alive_str}{pid_tip}\n\n"
                    f"可能原因：该进程由更高权限（管理员）启动，或被外部终端守护。\n"
                    f"建议以管理员权限运行控制台，或在任务管理器中手动结束对应 node.exe 进程。",
                )
            elif res.get("killed_count", 0) > 0:
                self._show_styled_msg(
                    "success",
                    "关闭成功",
                    f"Appium 服务已成功关闭并释放资源！\n"
                    f"• 终止服务进程: {res['killed_count']} 个 (PID: {res['pids_str']})\n"
                    f"• 释放监听端口: {res['ports_str']}",
                )
            else:
                self._show_styled_msg(
                    "info",
                    "服务已是关闭状态",
                    "4723~4731 端口当前均处于空闲状态，无需重复关闭。\n未检测到正在运行的 Appium 服务进程。",
                )

        self._run_svc_background_task("stop", _worker, _on_done)

    def _check_appium_and_devices(self):
        """
        检测服务与设备连接状态 (后台异步执行，跨平台 + 多端 Android / HarmonyOS / iOS 统一体检)：
        1. 探测 Appium 服务监听状态 (4723 / 4724 / 4725 端口) 并同步顶部【启动服务】运行态
        2. 全面扫描移动设备连接 (Android ADB / 鸿蒙 HDC / iOS tidevice 与原生调试通道)
        3. 刷新顶部药丸计数并输出多端设备分布报告
        """
        if self._svc_action_busy:
            return

        self.append_log("==================================================")
        self.append_log("🔍 [检测服务] 开始进行 Appium 集群与多端设备综合体检 (iOS / 鸿蒙 / Android)...")

        def _worker(emit_log: Any, _is_stopped: Any) -> Dict[str, Any]:
            emit_log("  [1/2] 正在探测 Appium 核心服务端口...")
            appium_status: Dict[int, Tuple[bool, str]] = {}
            for port in (4723, 4724, 4725):
                ok, desc = self._probe_appium_port(port)
                appium_status[port] = (ok, desc)
                emit_log(f"    • 端口 {port}: {desc}")

            emit_log("  [2/2] 正在深度检测移动硬件设备 (Android + 鸿蒙 + iOS)...")
            details = self._scan_all_connected_devices()
            return {"appium_status": appium_status, "details": details}

        def _on_done(res: Dict[str, Any]) -> None:
            if res.get("error"):
                self._update_appium_svc_buttons(busy_action="")
                self.append_log(f"❌ [检测异常] {res['error']}")
                self.append_log("==================================================")
                self._show_styled_msg("critical", "检测异常", f"检测服务与设备时出现异常：\n{res['error']}")
                return

            appium_status: Dict[int, Tuple[bool, str]] = res.get("appium_status", {})
            details: Dict[str, Any] = res.get("details", {})
            appium_any_alive = any(ok for ok, _ in appium_status.values())
            self._appium_running = appium_any_alive
            self._update_appium_svc_buttons(busy_action="")

            device_items = details.get("device_items", [])
            real_devices = details.get("real_devices", [])
            all_devices = details.get("all_devices", [])

            ios_devs = [item for item in device_items if item.get("platform") == "iOS"]
            harmony_devs = [item for item in device_items if item.get("platform") == "HarmonyOS"]
            android_devs = [item for item in device_items if item.get("platform") == "Android"]

            self._populate_device_combos_from_scan(details, auto_assign=True)
            self._on_config_changed()

            total_count = len(all_devices)
            if hasattr(self, "top_status_pill"):
                self.top_status_pill.update_device_count(total_count)
            elif hasattr(self, "lbl_device_pill"):
                self.lbl_device_pill.setText(f"🟢 设备: {total_count} 台在线" if total_count else "⚪ 设备: 0 台在线")

            self.append_log(f"    - 检测到移动设备总数: {total_count} 台 (真机: {len(real_devices)} 台)")
            if ios_devs:
                self.append_log(f"      🍎 iOS 设备 ({len(ios_devs)} 台):")
                for dev in ios_devs:
                    self.append_log(f"        • {dev['udid']} ({dev['desc']})")
            if harmony_devs:
                self.append_log(f"      🔴 鸿蒙 HarmonyOS 设备 ({len(harmony_devs)} 台):")
                for dev in harmony_devs:
                    self.append_log(f"        • {dev['udid']} ({dev['desc']})")
            if android_devs:
                self.append_log(f"      🤖 Android 设备 ({len(android_devs)} 台):")
                for dev in android_devs:
                    self.append_log(f"        • {dev['udid']} ({dev['desc']})")

            from desktop_app.ui.inspector.common.dialogs import ServiceCheckResultDialog

            if appium_any_alive and all_devices:
                self.append_log("✅ [检测成功] Appium 服务与移动设备全部就绪，随时可启动自动化测试！")
                self.append_log("==================================================")
                dlg = ServiceCheckResultDialog(
                    title="检测成功",
                    headline="服务与多端设备检测全部正常！",
                    status_kind="success",
                    appium_status=appium_status,
                    device_items=device_items,
                    parent=self,
                )
                dlg.exec()
            elif not appium_any_alive and all_devices:
                self.append_log("⚠️ [检测提示] 移动设备已就绪，但 Appium 服务未启动。")
                self.append_log("==================================================")
                dlg = ServiceCheckResultDialog(
                    title="服务未启动",
                    headline="移动设备已就绪，但 Appium 服务未启动",
                    status_kind="warning",
                    appium_status=appium_status,
                    device_items=device_items,
                    suggestion="建议：点击顶部【启动服务】按钮拉起 Appium 集群 (4723 / 4724 / 4725)。",
                    parent=self,
                )
                dlg.exec()
            elif appium_any_alive and not all_devices:
                self.append_log("⚠️ [检测提示] Appium 服务已就绪，但未检测到连接的移动设备。")
                self.append_log("==================================================")
                dlg = ServiceCheckResultDialog(
                    title="未检测到移动设备",
                    headline="Appium 服务正常，但暂未检测到在线设备",
                    status_kind="warning",
                    appium_status=appium_status,
                    device_items=device_items,
                    suggestion="建议：确认手机数据线已稳定连接电脑，并开启对应平台的开发者调试权限。",
                    parent=self,
                )
                dlg.exec()
            else:
                self.append_log("❌ [检测失败] Appium 服务与移动设备均未就绪。")
                self.append_log("==================================================")
                dlg = ServiceCheckResultDialog(
                    title="服务与设备均未就绪",
                    headline="Appium 服务离线，且未检测到在线移动设备",
                    status_kind="critical",
                    appium_status=appium_status,
                    device_items=device_items,
                    suggestion="建议：先连接真机并授权调试，再点击顶部【启动服务】拉起 Appium 集群。",
                    parent=self,
                )
                dlg.exec()

        self._run_svc_background_task("check", _worker, _on_done)

    def _show_styled_msg(
        self,
        kind: str,
        title: str,
        text: str,
        buttons: Optional[List[str]] = None,
    ) -> bool:
        """统一风格弹窗封装：委托全应用公共圆角卡片弹窗 show_app_message。"""
        if kind == "question" and buttons is None:
            buttons = ["立即安装", "取消"]
        return show_app_message(self, kind, title, text, buttons=buttons)

    @staticmethod
    def _probe_installed_appium_drivers(appium_bin: str) -> Tuple[str, set]:
        """探测本机 Appium 版本及已安装驱动集合（xcuitest / uiautomator2 / harmonyos）"""
        appium_ver = ""
        installed_drivers: set = set()
        create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        kw = {"creationflags": create_no_window} if sys.platform == "win32" else {}
        try:
            ver_res = subprocess.run(
                [appium_bin, "-v"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
                **kw,
            )
            appium_ver = (ver_res.stdout or "").strip().splitlines()[0].strip() if ver_res.stdout else ""
        except Exception:
            pass

        try:
            drv_res = subprocess.run(
                [appium_bin, "driver", "list", "--installed", "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=12,
                **kw,
            )
            raw = (drv_res.stdout or "").strip()
            if raw.startswith("{"):
                data = json.loads(raw)
                for drv_name, drv_info in data.items():
                    if isinstance(drv_info, dict) and drv_info.get("installed"):
                        installed_drivers.add(drv_name.lower())
                    elif isinstance(drv_info, dict) and "installed" not in drv_info:
                        installed_drivers.add(drv_name.lower())
                return appium_ver, installed_drivers
        except Exception:
            pass

        # --json 解析失败时回退文本输出解析
        try:
            txt_res = subprocess.run(
                [appium_bin, "driver", "list", "--installed"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=12,
                **kw,
            )
            combined = f"{txt_res.stdout or ''}\n{txt_res.stderr or ''}".lower()
            for name in ("xcuitest", "uiautomator2", "harmonyos"):
                if f"- {name}" in combined or f"{name}@" in combined:
                    installed_drivers.add(name)
        except Exception:
            pass
        return appium_ver, installed_drivers

    @staticmethod
    def _probe_windows_ios_usb_driver() -> Tuple[bool, str]:
        """探测 Windows 端 iOS USB 底层通信驱动（Apple Mobile Device Service 或本地 usbmux 27015 端口）。"""
        # 1. 优先探测 127.0.0.1:27015（同时兼容官方服务、微软商店版 iTunes / Apple Devices 与爱思助手 usbmuxd）
        try:
            with socket.create_connection(("127.0.0.1", 27015), timeout=0.4):
                return True, "usbmux 通道在线 (27015)"
        except Exception:
            pass

        # 2. 回退查询 Windows 系统服务 Apple Mobile Device Service 状态
        create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            res = subprocess.run(
                ["sc", "query", "Apple Mobile Device Service"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5,
                creationflags=create_no_window,
            )
            if res.returncode == 0:
                if "RUNNING" in (res.stdout or "").upper():
                    return True, "Apple Mobile Device Service 运行中"
                return False, "stopped"
        except Exception:
            pass
        return False, "missing"

    def _install_mobile_environment(self):
        """
        跨平台一键安装移动端自动化全套运行环境：
        1. 先精准检测 Node.js / adb / Appium / 三端驱动是否已安装；
        2. 全部就绪时弹出与当前 UI 一致的提示窗，不再重复下载；
        3. 仅缺失部分环境时，弹窗明确列出缺失项并按需安装，适配 Appium 2.x/3.x 版本，
           并将实时下载/安装信息输出至控制台日志。
        """
        if getattr(self, "_env_installer_thread", None) and self._env_installer_thread.isRunning():
            show_app_message(self, "info", "正在安装", "环境安装任务正在后台运行中，请查看右侧控制台日志。")
            return

        try:
            from desktop_app.core import path_resolver as _pr
            if hasattr(_pr, "ensure_cross_platform_path"):
                _pr.ensure_cross_platform_path()
        except Exception:
            pass

        self.append_log("==================================================")
        self.append_log("⚙️ [一键装环境] 正在扫描当前系统缺少的移动端自动化依赖...")
        QApplication.processEvents()

        ready_items: List[str] = []
        missing_items: List[str] = []
        advisory_items: List[str] = []
        steps: List[Tuple[str, List[str], bool]] = []

        if sys.platform == "darwin":
            local_node_bin = os.path.expanduser("~/.local/node/bin")
            local_adb_bin = os.path.expanduser("~/Library/Android/sdk/platform-tools")
            os.environ["PATH"] = f"{local_node_bin}{os.pathsep}{local_adb_bin}{os.pathsep}{os.environ.get('PATH', '')}"

            toolchain = SmartPathResolver.discover_mobile_toolchain(force_refresh=True)
            npm_bin = shutil.which("npm") or (
                os.path.join(local_node_bin, "npm") if os.path.isfile(os.path.join(local_node_bin, "npm")) else None
            )
            adb_bin = toolchain.get("adb") or shutil.which("adb") or (
                os.path.join(local_adb_bin, "adb") if os.path.isfile(os.path.join(local_adb_bin, "adb")) else None
            )
            appium_bin = shutil.which("appium") or (
                os.path.join(local_node_bin, "appium") if os.path.isfile(os.path.join(local_node_bin, "appium")) else None
            )

            # 1. 检测 Node.js (npm) — 支持淘宝 / 腾讯 / 清华 / 官方 多镜像自动切换下载
            if npm_bin:
                ready_items.append("Node.js / npm (已安装)")
            else:
                missing_items.append("Node.js v22 LTS (npm)")
                install_node_cmd = (
                    'ARCH=$(uname -m); '
                    'if [ "$ARCH" = "arm64" ]; then NODE_ARCH="darwin-arm64"; else NODE_ARCH="darwin-x64"; fi; '
                    'NODE_VER="v22.14.0"; '
                    'TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/santiao_node.XXXXXX"); '
                    'TMP_TAR="$TMP_DIR/node_mac.tar.gz"; '
                    'trap \'rm -rf "$TMP_DIR"\' EXIT; '
                    'mkdir -p "$HOME/.local/node"; '
                    'URLS=('
                    '"https://npmmirror.com/mirrors/node/${NODE_VER}/node-${NODE_VER}-${NODE_ARCH}.tar.gz" '
                    '"https://mirrors.cloud.tencent.com/nodejs-release/${NODE_VER}/node-${NODE_VER}-${NODE_ARCH}.tar.gz" '
                    '"https://mirrors.tuna.tsinghua.edu.cn/nodejs-release/${NODE_VER}/node-${NODE_VER}-${NODE_ARCH}.tar.gz" '
                    '"https://nodejs.org/dist/${NODE_VER}/node-${NODE_VER}-${NODE_ARCH}.tar.gz"'
                    '); '
                    'DL_OK=0; '
                    'for U in "${URLS[@]}"; do '
                    'echo "尝试下载 Node.js: $U"; '
                    'if curl -fL --progress-bar --connect-timeout 10 "$U" -o "$TMP_TAR"; then DL_OK=1; break; fi; '
                    'echo "当前源不可用，自动切换下一个镜像源..."; '
                    'done; '
                    'test "$DL_OK" = "1" && '
                    'tar -xzf "$TMP_TAR" -C "$HOME/.local/node" --strip-components=1 && '
                    'echo "export PATH=\\"$HOME/.local/node/bin:\\$PATH\\"" >> "$HOME/.zshrc"'
                )
                steps.append(("下载并安装 Node.js v22 LTS (多镜像容灾)", ["bash", "-c", install_node_cmd], False))

            # 2. 检测 Android 调试工具 (adb) — 支持腾讯云镜像 / Google 官方源自动切换
            if adb_bin:
                ready_items.append("Android 调试工具 adb (已安装)")
            else:
                missing_items.append("Android 调试工具 (adb)")
                install_adb_cmd = (
                    'TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/santiao_adb.XXXXXX"); '
                    'TMP_ZIP="$TMP_DIR/adb_mac.zip"; '
                    'trap \'rm -rf "$TMP_DIR"\' EXIT; '
                    'mkdir -p "$HOME/Library/Android/sdk"; '
                    'echo "尝试从腾讯云镜像下载 Android Platform-Tools (adb)..."; '
                    '(curl -fL --progress-bar --connect-timeout 10 "https://mirrors.cloud.tencent.com/AndroidSDK/platform-tools_r35.0.2-darwin.zip" -o "$TMP_ZIP" '
                    '|| (echo "镜像下载失败，回退至 Google 官方源..." && curl -fL --progress-bar "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip" -o "$TMP_ZIP")) && '
                    'unzip -oq "$TMP_ZIP" -d "$HOME/Library/Android/sdk" && '
                    '(grep -q "ANDROID_HOME" "$HOME/.zshrc" 2>/dev/null || '
                    'printf "\\nexport ANDROID_HOME=\\"$HOME/Library/Android/sdk\\"\\nexport ANDROID_SDK_ROOT=\\"\\$ANDROID_HOME\\"\\nexport PATH=\\"\\$ANDROID_HOME/platform-tools:\\$PATH\\"\\n" >> "$HOME/.zshrc")'
                )
                steps.append(("下载并安装 Android 调试工具 (adb)", ["bash", "-c", install_adb_cmd], True))

            # 3. 检测 Appium 及三端驱动（npm/driver 支持淘宝镜像 -> 腾讯镜像 -> 官方源自动切换）
            appium_ver = ""
            installed_drivers: set = set()
            if appium_bin:
                appium_ver, installed_drivers = self._probe_installed_appium_drivers(appium_bin)
                ver_tag = f"v{appium_ver}" if appium_ver else "已安装"
                ready_items.append(f"Appium Server ({ver_tag})")
            else:
                missing_items.append("Appium Server (全局服务)")
                install_appium_cmd = (
                    'export PATH="$HOME/.local/node/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"; '
                    'for REG in "https://registry.npmmirror.com" "https://mirrors.cloud.tencent.com/npm/" "https://registry.npmjs.org"; do '
                    'echo "尝试通过镜像源安装 Appium: $REG"; '
                    'if npm install -g appium --registry="$REG" --loglevel=http; then exit 0; fi; '
                    'echo "当前镜像源安装失败，切换下一源重试..."; '
                    'done; exit 1'
                )
                steps.append(("下载并安装 Appium Server (多镜像容灾)", ["bash", "-c", install_appium_cmd], False))

            driver_base = 'export PATH="$HOME/.local/node/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"; '

            def _mac_driver_cmd(install_expr: str) -> str:
                return (
                    driver_base
                    + 'for REG in "https://registry.npmmirror.com" "https://mirrors.cloud.tencent.com/npm/" "https://registry.npmjs.org"; do '
                    + 'export NPM_CONFIG_REGISTRY="$REG"; '
                    + 'echo "尝试使用镜像源拉取驱动: $REG"; '
                    + f'if ( {install_expr} ); then exit 0; fi; '
                    + 'echo "当前镜像源拉取失败，切换下一源重试..."; '
                    + 'done; exit 1'
                )

            if "xcuitest" in installed_drivers:
                ready_items.append("iOS 驱动 (xcuitest)")
            else:
                missing_items.append("iOS 驱动 (xcuitest)")
                xcuitest_expr = (
                    'APPIUM_VER=$(appium -v 2>/dev/null || echo ""); '
                    'echo "当前 Appium 版本: ${APPIUM_VER:-未知}，匹配兼容 xcuitest..."; '
                    'case "$APPIUM_VER" in '
                    '3.*) appium driver install xcuitest@11 || appium driver install xcuitest@10 ;; '
                    '2.*) appium driver install xcuitest@7 || appium driver install xcuitest ;; '
                    '*) appium driver install xcuitest || appium driver install xcuitest@11 || appium driver install xcuitest@10 ;; '
                    'esac'
                )
                steps.append(("下载并安装 iOS 驱动 (xcuitest 兼容版)", ["bash", "-c", _mac_driver_cmd(xcuitest_expr)], True))

            # 3.2 Android UiAutomator2 驱动
            if "uiautomator2" in installed_drivers:
                ready_items.append("Android 驱动 (uiautomator2)")
            else:
                missing_items.append("Android 驱动 (uiautomator2)")
                steps.append(
                    ("下载并安装 Android 驱动 (uiautomator2)", ["bash", "-c", _mac_driver_cmd("appium driver install uiautomator2")], True)
                )

            # 3.3 鸿蒙 HarmonyOS 驱动（未上架 npm，需按 Git 源安装）
            if "harmonyos" in installed_drivers:
                ready_items.append("鸿蒙驱动 (harmonyos)")
            else:
                missing_items.append("鸿蒙驱动 (harmonyos)")
                mac_harmony_cmd = (
                    "appium driver install --source=git --package=appium-harmonyos-driver "
                    "https://github.com/zhihu/appium-harmonyos-driver"
                )
                steps.append(
                    ("下载并安装 鸿蒙驱动 (harmonyos)", ["bash", "-c", _mac_driver_cmd(mac_harmony_cmd)], True)
                )

            # 4. 自动检测并补齐 Java 17 (便携 JDK) 与 Allure CLI（免 Homebrew / 免管理员）
            java_home = SmartPathResolver.discover_java_home(force_refresh=True)
            if java_home:
                ready_items.append("Java 运行环境 JDK (已安装)")
            else:
                missing_items.append("便携 Java 17 JDK (Allure 报告 & keytool)")
                install_mac_jdk_cmd = (
                    'set -e; '
                    'ARCH=$(uname -m); '
                    'if [ "$ARCH" = "arm64" ]; then JDK_ARCH="aarch64"; else JDK_ARCH="x64"; fi; '
                    'TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/santiao_jdk.XXXXXX"); '
                    'TMP_TGZ="$TMP_DIR/temurin17.tar.gz"; '
                    'trap \'rm -rf "$TMP_DIR"\' EXIT; '
                    'DL_OK=0; '
                    'for BASE in '
                    '"https://mirrors.tuna.tsinghua.edu.cn/Adoptium/17/jdk/${JDK_ARCH}/mac/" '
                    '"https://mirrors.nju.edu.cn/adoptium/17/jdk/${JDK_ARCH}/mac/" '
                    '"https://mirrors.ustc.edu.cn/adoptium/17/jdk/${JDK_ARCH}/mac/"; do '
                    'FNAME=$(curl -fsSL --connect-timeout 8 "$BASE" 2>/dev/null | grep -oE "OpenJDK17U-jdk_${JDK_ARCH}_mac_hotspot_[^\\"<> ]+\\.tar\\.gz" | sort | tail -n 1); '
                    'if [ -n "$FNAME" ]; then '
                    'echo "尝试国内镜像下载便携 Java 17: ${BASE}${FNAME}"; '
                    'if curl -fL --progress-bar --connect-timeout 15 "${BASE}${FNAME}" -o "$TMP_TGZ"; then DL_OK=1; break; fi; '
                    'fi; '
                    'echo "当前国内镜像不可用，切换下一源重试..."; '
                    'done; '
                    'if [ "$DL_OK" != "1" ]; then '
                    'echo "回退至 Adoptium 官方源下载 Java 17..."; '
                    'curl -fL --progress-bar --connect-timeout 15 "https://api.adoptium.net/v3/binary/latest/17/ga/mac/${JDK_ARCH}/jdk/hotspot/normal/eclipse?project=jdk" -o "$TMP_TGZ" && DL_OK=1; '
                    'fi; '
                    'test "$DL_OK" = "1"; '
                    'mkdir -p "$TMP_DIR/extract"; '
                    'tar -xzf "$TMP_TGZ" -C "$TMP_DIR/extract"; '
                    'JAVA_BIN=$(find "$TMP_DIR/extract" -maxdepth 5 -type f -name java -path "*/bin/java" | head -n 1); '
                    'test -n "$JAVA_BIN"; '
                    'JDK_HOME_SRC=$(dirname "$(dirname "$JAVA_BIN")"); '
                    'rm -rf "$HOME/.local/jdk"; '
                    'mkdir -p "$HOME/.local"; '
                    'mv "$JDK_HOME_SRC" "$HOME/.local/jdk"; '
                    'test -x "$HOME/.local/jdk/bin/java"; '
                    'grep -q "\\.local/jdk/bin" "$HOME/.zshrc" 2>/dev/null || '
                    'printf "\\nexport JAVA_HOME=\\"$HOME/.local/jdk\\"\\nexport PATH=\\"$HOME/.local/jdk/bin:\\$PATH\\"\\n" >> "$HOME/.zshrc"; '
                    '"$HOME/.local/jdk/bin/java" -version'
                )
                steps.append(("下载并安装便携 Java 17 JDK (国内多镜像)", ["bash", "-c", install_mac_jdk_cmd], True))

            allure_info = SmartPathResolver.discover_allure_cli(force_refresh=True)
            if allure_info.get("executable"):
                ready_items.append("Allure 报告 CLI (已内置/就绪)")
            else:
                missing_items.append("Allure 报告 CLI (v2.27.0)")
                install_mac_allure_cmd = (
                    'set -e; '
                    'TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/santiao_allure.XXXXXX"); '
                    'TMP_ZIP="$TMP_DIR/allure.zip"; '
                    'trap \'rm -rf "$TMP_DIR"\' EXIT; '
                    'ALLURE_VER="2.27.0"; '
                    'URLS=('
                    '"https://maven.aliyun.com/repository/public/io/qameta/allure/allure-commandline/${ALLURE_VER}/allure-commandline-${ALLURE_VER}.zip" '
                    '"https://repo.maven.apache.org/maven2/io/qameta/allure/allure-commandline/${ALLURE_VER}/allure-commandline-${ALLURE_VER}.zip" '
                    '"https://github.com/allure-framework/allure2/releases/download/${ALLURE_VER}/allure-${ALLURE_VER}.zip"'
                    '); '
                    'DL_OK=0; '
                    'for U in "${URLS[@]}"; do '
                    'echo "尝试下载 Allure CLI: $U"; '
                    'if curl -fL --progress-bar --connect-timeout 15 "$U" -o "$TMP_ZIP"; then DL_OK=1; break; fi; '
                    'echo "当前源不可用，切换下一源重试..."; '
                    'done; '
                    'test "$DL_OK" = "1"; '
                    'unzip -oq "$TMP_ZIP" -d "$TMP_DIR/extract"; '
                    'ALLURE_BIN=$(find "$TMP_DIR/extract" -maxdepth 4 -type f -name allure -path "*/bin/allure" | head -n 1); '
                    'test -n "$ALLURE_BIN"; '
                    'rm -rf "$HOME/.local/allure"; '
                    'mkdir -p "$HOME/.local"; '
                    'mv "$(dirname "$(dirname "$ALLURE_BIN")")" "$HOME/.local/allure"; '
                    'chmod +x "$HOME/.local/allure/bin/allure"; '
                    'test -x "$HOME/.local/allure/bin/allure"'
                )
                steps.append(("下载并安装 Allure 报告 CLI", ["bash", "-c", install_mac_allure_cmd], True))

            if toolchain.get("hdc"):
                ready_items.append("鸿蒙调试工具 hdc (已安装)")
            else:
                advisory_items.append("未检测到鸿蒙 hdc（如需测试鸿蒙真机，请安装 DevEco Studio 或配置 HDC_HOME）")

        else:
            # Windows 端按需检测 + 多镜像容灾
            toolchain = SmartPathResolver.discover_mobile_toolchain(force_refresh=True)
            npm_bin = shutil.which("npm.cmd") or shutil.which("npm")
            adb_bin = toolchain.get("adb") or shutil.which("adb.exe") or shutil.which("adb")
            appium_bin = shutil.which("appium.cmd") or shutil.which("appium")

            if npm_bin:
                ready_items.append("Node.js / npm (已安装)")
            else:
                winget_bin = shutil.which("winget")
                if not winget_bin:
                    self._show_styled_msg(
                        "warning",
                        "缺失 Node.js 环境",
                        "检测到当前 Windows 缺失 Node.js (npm) 且无 winget 工具。\n\n请先前往 https://nodejs.org 或国内镜像站安装 Node.js LTS 后再试。",
                    )
                    return
                missing_items.append("Node.js LTS (npm)")
                steps.append(
                    ("下载并安装 Node.js LTS", [winget_bin, "install", "OpenJS.NodeJS.LTS", "--silent", "--accept-package-agreements", "--accept-source-agreements"], False)
                )

            if adb_bin:
                ready_items.append("Android 调试工具 adb (已安装)")
            else:
                missing_items.append("Android 调试工具 (adb)")
                win_adb_ps = (
                    "$ErrorActionPreference='Stop'; "
                    "$ProgressPreference='SilentlyContinue'; "
                    "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; "
                    "$dest=Join-Path $env:USERPROFILE '.local\\android-platform-tools'; "
                    "$tmp=Join-Path $env:TEMP ('st_adb_' + [guid]::NewGuid().ToString('N')); "
                    "New-Item -ItemType Directory -Force -Path $tmp | Out-Null; "
                    "$zip=Join-Path $tmp 'adb.zip'; "
                    "$urls=@('https://mirrors.cloud.tencent.com/AndroidSDK/platform-tools_r35.0.2-windows.zip',"
                    "'https://dl.google.com/android/repository/platform-tools-latest-windows.zip'); "
                    "$ok=$false; foreach($u in $urls){ try { Write-Host \"下载 adb: $u\"; Invoke-WebRequest -Uri $u -OutFile $zip -UseBasicParsing; $ok=$true; break } catch { Write-Host '切换镜像重试...' } }; "
                    "if(-not $ok){ throw 'adb 下载失败' }; "
                    "Expand-Archive -Path $zip -DestinationPath $tmp -Force; "
                    "if(Test-Path $dest){ Remove-Item -Recurse -Force $dest }; "
                    "New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null; "
                    "Move-Item -Path (Join-Path $tmp 'platform-tools') -Destination $dest; "
                    "Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue; "
                    "if(-not (Test-Path (Join-Path $dest 'adb.exe'))){ throw '未找到 adb.exe' }"
                )
                steps.append(("下载并安装 Android 调试工具 (adb)", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", win_adb_ps], True))

            appium_ver = ""
            installed_drivers = set()
            npm_exec = npm_bin or "npm.cmd"
            appium_exec = appium_bin or "appium.cmd"
            # 兼容新机刚由 winget 装完 Node.js 后当前进程 PATH 未刷新的场景
            win_path_prefix = 'set "PATH=%ProgramFiles%\\nodejs;%APPDATA%\\npm;%PATH%" && '
            if appium_bin:
                appium_ver, installed_drivers = self._probe_installed_appium_drivers(appium_bin)
                ver_tag = f"v{appium_ver}" if appium_ver else "已安装"
                ready_items.append(f"Appium Server ({ver_tag})")
            else:
                missing_items.append("Appium Server (全局服务)")
                win_appium_cmd = (
                    f'{win_path_prefix}('
                    f'"{npm_exec}" install -g appium --registry=https://registry.npmmirror.com --loglevel=http '
                    f'|| "{npm_exec}" install -g appium --registry=https://mirrors.cloud.tencent.com/npm/ --loglevel=http '
                    f'|| "{npm_exec}" install -g appium --registry=https://registry.npmjs.org --loglevel=http)'
                )
                steps.append(("下载并安装 Appium Server (多镜像容灾)", ["cmd", "/c", win_appium_cmd], False))

            def _win_driver_cmd(install_args: str) -> List[str]:
                cmd_str = (
                    f'{win_path_prefix}('
                    f'(set NPM_CONFIG_REGISTRY=https://registry.npmmirror.com&& "{appium_exec}" driver install {install_args}) '
                    f'|| (set NPM_CONFIG_REGISTRY=https://mirrors.cloud.tencent.com/npm/&& "{appium_exec}" driver install {install_args}) '
                    f'|| (set NPM_CONFIG_REGISTRY=https://registry.npmjs.org&& "{appium_exec}" driver install {install_args}))'
                )
                return ["cmd", "/c", cmd_str]

            if "xcuitest" in installed_drivers:
                ready_items.append("iOS 驱动 (xcuitest)")
            else:
                missing_items.append("iOS 驱动 (xcuitest)")
                xcuitest_spec = "xcuitest@7" if appium_ver.startswith("2.") else "xcuitest"
                steps.append(("下载并安装 iOS 驱动 (xcuitest)", _win_driver_cmd(xcuitest_spec), True))

            if "uiautomator2" in installed_drivers:
                ready_items.append("Android 驱动 (uiautomator2)")
            else:
                missing_items.append("Android 驱动 (uiautomator2)")
                steps.append(("下载并安装 Android 驱动 (uiautomator2)", _win_driver_cmd("uiautomator2"), True))

            if "harmonyos" in installed_drivers:
                ready_items.append("鸿蒙驱动 (harmonyos)")
            else:
                missing_items.append("鸿蒙驱动 (harmonyos)")
                win_harmony_args = (
                    "--source=git --package=appium-harmonyos-driver "
                    "https://github.com/zhihu/appium-harmonyos-driver"
                )
                steps.append(("下载并安装 鸿蒙驱动 (harmonyos)", _win_driver_cmd(win_harmony_args), True))

            # Windows 端 iOS USB 底层通信驱动检测与内置 MSI 静默安装（支持免 iTunes/爱思助手直连 iPhone）
            ios_drv_ok, ios_drv_detail = self._probe_windows_ios_usb_driver()
            if ios_drv_ok:
                ready_items.append(f"iOS USB 通信驱动 ({ios_drv_detail})")
            else:
                msi_path = os.path.join(
                    SmartPathResolver.get_project_root(),
                    "tools",
                    "drivers",
                    "ios",
                    "AppleMobileDeviceSupport64.msi",
                )
                if ios_drv_detail == "stopped":
                    missing_items.append("iOS USB 通信驱动 (启动 Apple Mobile Device Service)")
                    start_svc_ps = (
                        "$ErrorActionPreference='Stop'; "
                        "Write-Host '正在请求管理员权限启动 Apple Mobile Device Service 服务...'; "
                        "Start-Process -FilePath 'sc.exe' -ArgumentList @('start', '\"Apple Mobile Device Service\"') -Verb RunAs -Wait -WindowStyle Hidden; "
                        "Start-Sleep -Seconds 1; "
                        "$svc=Get-Service -Name 'Apple Mobile Device Service' -ErrorAction SilentlyContinue; "
                        "if($null -eq $svc -or $svc.Status -ne 'Running'){ throw 'Apple Mobile Device Service 未能进入运行状态' }; "
                        "Write-Host 'Apple Mobile Device Service 服务已启动。'"
                    )
                    steps.append(
                        ("启动 iOS USB 通信服务 (Apple Mobile Device Service)", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", start_svc_ps], True)
                    )
                elif os.path.isfile(msi_path):
                    missing_items.append("iOS USB 通信驱动 (内置 Apple Mobile Device Service)")
                    msi_escaped = msi_path.replace("'", "''")
                    win_ios_drv_ps = (
                        "$ErrorActionPreference='Stop'; "
                        f"$msi='{msi_escaped}'; "
                        "if(-not (Test-Path -LiteralPath $msi)){ throw \"未找到驱动安装包: $msi\" }; "
                        "$svc=Get-Service -Name 'Apple Mobile Device Service' -ErrorAction SilentlyContinue; "
                        "if($null -eq $svc){ "
                        "Write-Host '正在请求管理员权限静默安装 Apple 官方 iOS USB 驱动 (请在弹窗中点击「是」)...'; "
                        "$p=Start-Process -FilePath 'msiexec.exe' -ArgumentList @('/i', ('\"' + $msi + '\"'), '/qn', '/norestart') -Verb RunAs -Wait -PassThru; "
                        "if($p.ExitCode -ne 0 -and $p.ExitCode -ne 3010){ throw \"msiexec 安装失败，退出码: $($p.ExitCode)\" } "
                        "}; "
                        "$svc=Get-Service -Name 'Apple Mobile Device Service' -ErrorAction SilentlyContinue; "
                        "if($null -eq $svc){ throw '驱动安装完成后未检测到 Apple Mobile Device Service 服务' }; "
                        "if($svc.Status -ne 'Running'){ "
                        "Start-Process -FilePath 'sc.exe' -ArgumentList @('start', '\"Apple Mobile Device Service\"') -Verb RunAs -Wait -WindowStyle Hidden; "
                        "Start-Sleep -Seconds 1; $svc.Refresh() "
                        "}; "
                        "Write-Host \"Apple iOS USB 驱动已就绪，服务状态: $($svc.Status)\""
                    )
                    steps.append(
                        ("安装内置 iOS USB 驱动 (Apple Mobile Device Service)", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", win_ios_drv_ps], True)
                    )
                else:
                    advisory_items.append("未检测到 iOS USB 驱动（如需在 Windows 连接 iPhone，请安装 Apple Mobile Device Service 或 iTunes）")

            java_home = SmartPathResolver.discover_java_home(force_refresh=True)
            if java_home:
                ready_items.append("Java 运行环境 JDK (已安装)")
            else:
                missing_items.append("便携 Java 17 JDK (Allure 报告 & keytool)")
                win_jdk_ps = (
                    "$ErrorActionPreference='Stop'; "
                    "$ProgressPreference='SilentlyContinue'; "
                    "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; "
                    "$dest=Join-Path $env:USERPROFILE '.local\\jdk'; "
                    "$tmp=Join-Path $env:TEMP ('st_jdk_' + [guid]::NewGuid().ToString('N')); "
                    "New-Item -ItemType Directory -Force -Path $tmp | Out-Null; "
                    "$zip=Join-Path $tmp 'temurin17.zip'; "
                    "$bases=@('https://mirrors.tuna.tsinghua.edu.cn/Adoptium/17/jdk/x64/windows/',"
                    "'https://mirrors.nju.edu.cn/adoptium/17/jdk/x64/windows/',"
                    "'https://mirrors.ustc.edu.cn/adoptium/17/jdk/x64/windows/'); "
                    "$ok=$false; "
                    "foreach($b in $bases){ try { "
                    "$html=(Invoke-WebRequest -Uri $b -UseBasicParsing -TimeoutSec 10).Content; "
                    "$ms=[regex]::Matches($html,'OpenJDK17U-jdk_x64_windows_hotspot_[^\"<> ]+\\.zip'); "
                    "if($ms.Count -gt 0){ $fn=($ms | ForEach-Object { $_.Value } | Sort-Object | Select-Object -Last 1); "
                    "$u=$b + $fn; Write-Host \"国内镜像下载便携 Java 17: $u\"; "
                    "Invoke-WebRequest -Uri $u -OutFile $zip -UseBasicParsing; $ok=$true; break } "
                    "} catch { Write-Host '切换国内镜像重试...' } }; "
                    "if(-not $ok){ Write-Host '回退 Adoptium 官方源下载 Java 17...'; "
                    "Invoke-WebRequest -Uri 'https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jdk/hotspot/normal/eclipse?project=jdk' -OutFile $zip -UseBasicParsing; $ok=$true }; "
                    "if(-not $ok){ throw 'Java 17 下载失败' }; "
                    "Expand-Archive -Path $zip -DestinationPath (Join-Path $tmp 'ext') -Force; "
                    "$jexe=Get-ChildItem -Path (Join-Path $tmp 'ext') -Filter 'java.exe' -Recurse | Select-Object -First 1; "
                    "if(-not $jexe){ throw '未找到 java.exe' }; "
                    "$srcHome=Split-Path (Split-Path $jexe.FullName -Parent) -Parent; "
                    "if(Test-Path $dest){ Remove-Item -Recurse -Force $dest }; "
                    "New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null; "
                    "Move-Item -Path $srcHome -Destination $dest; "
                    "Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue"
                )
                steps.append(("下载并安装便携 Java 17 JDK (国内多镜像)", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", win_jdk_ps], True))

            allure_info = SmartPathResolver.discover_allure_cli(force_refresh=True)
            if allure_info.get("executable"):
                ready_items.append("Allure 报告 CLI (已内置/就绪)")
            else:
                missing_items.append("Allure 报告 CLI (v2.27.0)")
                win_allure_ps = (
                    "$ErrorActionPreference='Stop'; "
                    "$ProgressPreference='SilentlyContinue'; "
                    "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; "
                    "$dest=Join-Path $env:USERPROFILE '.local\\allure'; "
                    "$tmp=Join-Path $env:TEMP ('st_allure_' + [guid]::NewGuid().ToString('N')); "
                    "New-Item -ItemType Directory -Force -Path $tmp | Out-Null; "
                    "$zip=Join-Path $tmp 'allure.zip'; "
                    "$urls=@('https://maven.aliyun.com/repository/public/io/qameta/allure/allure-commandline/2.27.0/allure-commandline-2.27.0.zip',"
                    "'https://repo.maven.apache.org/maven2/io/qameta/allure/allure-commandline/2.27.0/allure-commandline-2.27.0.zip',"
                    "'https://github.com/allure-framework/allure2/releases/download/2.27.0/allure-2.27.0.zip'); "
                    "$ok=$false; foreach($u in $urls){ try { Write-Host \"下载 Allure CLI: $u\"; Invoke-WebRequest -Uri $u -OutFile $zip -UseBasicParsing; $ok=$true; break } catch { Write-Host '切换镜像重试...' } }; "
                    "if(-not $ok){ throw 'Allure CLI 下载失败' }; "
                    "Expand-Archive -Path $zip -DestinationPath (Join-Path $tmp 'ext') -Force; "
                    "$abat=Get-ChildItem -Path (Join-Path $tmp 'ext') -Filter 'allure.bat' -Recurse | Select-Object -First 1; "
                    "if(-not $abat){ throw '未找到 allure.bat' }; "
                    "$srcHome=Split-Path (Split-Path $abat.FullName -Parent) -Parent; "
                    "if(Test-Path $dest){ Remove-Item -Recurse -Force $dest }; "
                    "New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null; "
                    "Move-Item -Path $srcHome -Destination $dest; "
                    "Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue"
                )
                steps.append(("下载并安装 Allure 报告 CLI", ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", win_allure_ps], True))

            if toolchain.get("hdc"):
                ready_items.append("鸿蒙调试工具 hdc (已安装)")
            else:
                advisory_items.append("未检测到鸿蒙 hdc（如需测试鸿蒙真机，请安装 DevEco Studio 或配置 HDC_HOME）")

        # 日志输出环境检测摘要
        for ok_item in ready_items:
            self.append_log(f"  ✅ 已就绪: {ok_item}")
        for miss_item in missing_items:
            self.append_log(f"  ⚠️ 缺失项: {miss_item}")
        for adv_item in advisory_items:
            self.append_log(f"  ℹ️ 可选提示: {adv_item}")

        # 全部环境已就绪：直接弹窗告知并终止，不重复执行下载
        if not missing_items:
            if sys.platform == "darwin":
                self._ensure_macos_zshrc_android_home()
            self.append_log("🎉 [一键装环境] 当前电脑所有移动端自动化核心环境均已安装就绪，无需重复下载！")
            ready_detail = "\n".join(f"• {item}" for item in ready_items)
            adv_block = ""
            if advisory_items:
                adv_block = "\n\n【附加建议】\n" + "\n".join(f"• {item}" for item in advisory_items)
            self._show_styled_msg(
                "success",
                "环境已全部就绪",
                f"当前电脑已安装所有移动端自动化核心运行环境，无需重复下载！\n{ready_detail}{adv_block}",
            )
            return

        # 缺失部分环境：弹窗明确提示缺失项，确认后在后台下载安装并实时回显日志
        missing_detail = "\n".join(f"• {item}" for item in missing_items)
        confirmed = self._show_styled_msg(
            "question",
            "检测到缺失运行环境",
            f"检测到当前电脑缺失以下环境组件，是否立即下载安装？\n{missing_detail}\n\n"
            "注：支持国内镜像自动切换，下载进度将实时输出至右侧日志台。",
            buttons=["立即安装", "取消"],
        )
        if not confirmed:
            self.append_log("ℹ️ [一键装环境] 用户取消了环境安装。")
            return

        self.btn_install_env.setEnabled(False)
        self.btn_install_env.setText("正在安装...")
        self._apply_button_icon(self.btn_install_env, "loader.svg", "#94A3B8", 14)
        self._env_installer_thread = EnvInstallerThread(steps, parent=self)
        self._env_installer_thread.log_signal.connect(self.append_log)
        self._env_installer_thread.finished_signal.connect(self._on_env_install_finished)
        self._env_installer_thread.start()

    def _on_env_install_finished(self, ok: bool, msg: str):
        """环境安装完成回调"""
        try:
            from desktop_app.core.path_resolver import ensure_cross_platform_path

            ensure_cross_platform_path()
            SmartPathResolver.discover_mobile_toolchain(force_refresh=True)
            SmartPathResolver.discover_java_home(force_refresh=True)
            SmartPathResolver.discover_allure_cli(force_refresh=True)
            if sys.platform == "darwin":
                self._ensure_macos_zshrc_android_home()
        except Exception:
            pass
        self.btn_install_env.setEnabled(True)
        self.btn_install_env.setText("一键装环境")
        self._apply_button_icon(self.btn_install_env, "settings.svg", "#B45309", 14)
        self.append_log("==================================================")
        if ok:
            self.append_log(f"🎉 [安装成功] {msg}")
            self._show_styled_msg(
                "success",
                "环境安装成功",
                f"{msg}\n\n现在可以直接点击顶部【启动服务】与【检测服务】开始测试！",
            )
        else:
            self.append_log(f"❌ [安装失败] {msg}")
            self._show_styled_msg("warning", "环境安装提示", msg)

    def _start_ios_wda_service(self):
        """一键启动/停止 iOS 8100 端口转发服务 (自动探测运行路径，直接执行 tidevice relay 8100 8100)"""
        import urllib.request
        # 0. 若 WDA 转发线程正在运行，再次点击直接执行停止与端口清理
        if getattr(self, "_wda_thread", None) and self._wda_thread.isRunning():
            self.append_log("==================================================")
            self.append_log("⏹ [停止 WDA] 正在停止 8100 端口转发并释放资源...")
            self._wda_thread.stop()
            self._kill_port_process(8100)
            self.btn_start_wda.setText("启动 WDA")
            self._apply_button_icon(self.btn_start_wda, "smartphone.svg", "#6D28D9", 14)
            self.append_log("✅ [停止 WDA] 8100 端口转发服务已停止。")
            return

        # 1. 快速探活：若 8100 已被外部或历史进程占用并就绪，提示并支持一键停止
        try:
            with urllib.request.urlopen("http://127.0.0.1:8100/status", timeout=1.0) as resp:
                if resp.status == 200:
                    if self._show_styled_msg(
                        "question",
                        "WDA 服务已在线",
                        "检测到 127.0.0.1:8100 已处于在线响应状态！\n"
                        "点击【停止并释放】可终止现有 8100 端口转发，点击【保持运行】继续使用。",
                        buttons=["停止并释放", "保持运行"],
                    ):
                        self._kill_port_process(8100)
                        self.btn_start_wda.setText("启动 WDA")
                        self._apply_button_icon(self.btn_start_wda, "smartphone.svg", "#6D28D9", 14)
                        self.append_log("⏹ [停止 WDA] 已终止现有 8100 端口占用进程。")
                    else:
                        self.btn_start_wda.setText("WDA 已就绪 (点击停止)")
                        self._apply_button_icon(self.btn_start_wda, "status_passed.svg", "#059669", 14)
                        self.append_log("✅ [WDA 在线] http://127.0.0.1:8100/status 响应正常，可直接运行 iOS 用例！")
                    return
        except Exception:
            pass

        # 清理可能死占 8100 端口但未响应 /status 的残留转发进程，避免 WinError 10048 端口冲突
        self._kill_port_process(8100)

        self.append_log("==================================================")
        self.append_log("📱 [启动 WDA] 正在自动探测环境并拉起 8100 端口转发...")

        # 2. 动态自动探测可执行路径 (不写死安装目录，适配任意移动/安装路径与跨平台)
        project_root = SmartPathResolver.get_project_root()
        is_frozen = getattr(sys, "frozen", False)
        py_bin = SmartPathResolver.discover_python_runtime().get("executable") or sys.executable

        # 优先取控制台各槽位中选为 iOS 的第一台有效 UDID，避免多 iOS 同插时串设备
        target_ios_udid = ""
        for cb_p, cb_u in (
            (self.combo_plat1, self.combo_udid1),
            (self.combo_plat2, self.combo_udid2),
            (self.combo_plat3, self.combo_udid3),
        ):
            if str(cb_p.currentData() or "") == "ios":
                u_val = self._extract_clean_udid(cb_u.currentText())
                if u_val:
                    target_ios_udid = u_val
                    break
        u_args = ["-u", target_ios_udid] if target_ios_udid else []
        pmd3_u_args = ["--udid", target_ios_udid] if target_ios_udid else []

        if is_frozen:
            # 打包运行态：sys.executable 自动指向当前 .app / .exe 真实可执行路径
            relay_cmd = [sys.executable, "--internal-tidevice", *u_args, "relay", "8100", "8100"]
            applist_cmd = [sys.executable, "--internal-tidevice", *u_args, "applist"]
            mount_cmd = [sys.executable, "--internal-pmd3", "mounter", "auto-mount", *pmd3_u_args]
            pmd3_prefix = [sys.executable, "--internal-pmd3"]
        else:
            tools = SmartPathResolver.discover_mobile_toolchain()
            tidevice_bin = tools.get("tidevice") or shutil.which("tidevice")
            relay_cmd = (
                [tidevice_bin, *u_args, "relay", "8100", "8100"]
                if tidevice_bin
                else [py_bin, "-u", "-m", "tidevice", *u_args, "relay", "8100", "8100"]
            )
            applist_cmd = (
                [tidevice_bin, *u_args, "applist"]
                if tidevice_bin
                else [py_bin, "-u", "-m", "tidevice", *u_args, "applist"]
            )
            mount_cmd = [py_bin, "-u", "-m", "pymobiledevice3", "mounter", "auto-mount", *pmd3_u_args]
            pmd3_prefix = [py_bin, "-u", "-m", "pymobiledevice3"]

        self.btn_start_wda.setText("WDA 启动中 (点击停止)")
        self._apply_button_icon(self.btn_start_wda, "loader.svg", "#6D28D9", 14)
        self.append_log(f"▶ 执行转发命令: {' '.join(relay_cmd)}")

        class _WdaDaemonThread(QThread):
            log_sig = pyqtSignal(str)
            ready_sig = pyqtSignal()
            done_sig = pyqtSignal(int)

            def __init__(
                self,
                r_cmd: List[str],
                app_cmd: List[str],
                mnt_cmd: List[str],
                pmd3_base: List[str],
                cwd: str,
                parent: Optional[QWidget] = None,
            ):
                super().__init__(parent)
                self.r_cmd = r_cmd
                self.app_cmd = app_cmd
                self.mnt_cmd = mnt_cmd
                self.pmd3_base = pmd3_base
                self.cwd = cwd
                self.proc: Optional[subprocess.Popen] = None
                self.runner_proc: Optional[subprocess.Popen] = None
                self._stop_flag = False
                self._notified_ready = False

            def _build_clean_env(self) -> Dict[str, str]:
                env = os.environ.copy()
                env["PYTHONUNBUFFERED"] = "1"
                env["PYTHONIOENCODING"] = "utf-8"
                for var in ("PYTHONHOME", "PYTHONPATH", "_MEIPASS2", "_MEIPASS"):
                    env.pop(var, None)
                return env

            def _probe_wda_once(self) -> bool:
                import urllib.request as _req
                try:
                    with _req.urlopen("http://127.0.0.1:8100/status", timeout=1.0) as r:
                        return r.status == 200
                except Exception:
                    return False

            def _wakeup_phone_wda(self, env: Dict[str, str], no_win: int) -> None:
                """当手机端 WDA 未启动时，自动挂载开发者镜像并唤醒真机 WDA Runner"""
                import threading as _th
                self.log_sig.emit("ℹ️ [自动唤醒] 手机 8100 端口暂未响应，正在自动唤醒真机 WDA Runner...")

                # 1. 自动发现手机已安装的 WDA Bundle ID
                bundle_id = "com.facebook.WebDriverAgentRunner.xctrunner.VX43WKZ6A5"
                try:
                    app_res = subprocess.run(
                        self.app_cmd,
                        cwd=self.cwd,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=6,
                        env=env,
                        creationflags=no_win if sys.platform == "win32" else 0,
                    )
                    for line in (app_res.stdout or "").splitlines():
                        if "WebDriverAgentRunner.xctrunner" in line:
                            parts = line.strip().split()
                            if parts:
                                bundle_id = parts[0]
                                break
                except Exception:
                    pass
                self.log_sig.emit(f"  • 目标 WDA Bundle ID: {bundle_id}")

                if self._stop_flag:
                    return

                # 2. 自动挂载开发者镜像 (已挂载会自动跳过)
                try:
                    self.log_sig.emit("  • 校验真机开发者镜像 (DeveloperDiskImage)...")
                    subprocess.run(
                        self.mnt_cmd,
                        cwd=self.cwd,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=20,
                        env=env,
                        creationflags=no_win if sys.platform == "win32" else 0,
                    )
                except Exception:
                    pass

                if self._stop_flag:
                    return

                # 3. 拉起真机 WDA Runner (macOS 不强锁 --userspace，支持 userspace 与 native_tunnel 自动容灾)
                xcuitest_cmd = (
                    [*self.pmd3_base, "developer", "dvt", "xcuitest", "--userspace", bundle_id]
                    if sys.platform == "win32"
                    else [*self.pmd3_base, "developer", "dvt", "xcuitest", bundle_id]
                )
                self.log_sig.emit(f"  • 拉起真机 WDA: {' '.join(xcuitest_cmd)}")
                try:
                    self.runner_proc = subprocess.Popen(
                        xcuitest_cmd,
                        cwd=self.cwd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=env,
                        creationflags=no_win if sys.platform == "win32" else 0,
                    )

                    def _read_runner_logs():
                        if not self.runner_proc or not self.runner_proc.stdout:
                            return
                        for raw_l in self.runner_proc.stdout:
                            if self._stop_flag:
                                break
                            msg = raw_l.rstrip()
                            if not msg:
                                continue
                            if "No channel registered for code -1" in msg or "requesting test configuration" in msg:
                                continue
                            self.log_sig.emit(f"[WDA-Runner] {msg}")

                    _th.Thread(target=_read_runner_logs, daemon=True).start()
                except Exception as ex:
                    self.log_sig.emit(f"⚠️ [自动唤醒失败]: {ex}")

            def run(self):
                import threading
                import time as _time

                no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                env = self._build_clean_env()

                def _probe_and_wakeup_loop():
                    # 先等 1.2 秒让 relay 端口监听稳定
                    _time.sleep(1.2)
                    if self._stop_flag:
                        return
                    if self._probe_wda_once():
                        self._notified_ready = True
                        self.ready_sig.emit()
                        return

                    # 手机 WDA 未开启时，自动执行唤醒流程
                    self._wakeup_phone_wda(env, no_win)

                    # 唤醒后持续探活 8100 直到就绪（最多等待 40 秒，每 2 秒探测一次）
                    for attempt in range(1, 21):
                        if self._stop_flag or self._notified_ready:
                            return
                        if self.proc and self.proc.poll() is not None:
                            return
                        if self._probe_wda_once():
                            self._notified_ready = True
                            self.ready_sig.emit()
                            return
                        if self.runner_proc and self.runner_proc.poll() is not None:
                            rc = self.runner_proc.returncode
                            self.log_sig.emit(f"⚠️ [WDA-Runner 已退出] 退出码: {rc}，8100 端口未能就绪，请检查上方日志、手机是否解锁或重插数据线。")
                            self.stop()
                            return
                        if attempt % 5 == 0:
                            self.log_sig.emit(f"⏳ [等待 WDA] 正在等待手机端 WDA 响应 (已等待 {attempt * 2}s)...")
                        _time.sleep(2.0)

                    if not self._stop_flag and not self._notified_ready:
                        self.log_sig.emit("⚠️ [WDA 超时] 40 秒内未能连通 http://127.0.0.1:8100/status，已自动停止等待，请检查手机端 WDA 状态后重试。")
                        self.stop()

                try:
                    self.proc = subprocess.Popen(
                        self.r_cmd,
                        cwd=self.cwd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        env=env,
                        creationflags=no_win if sys.platform == "win32" else 0,
                    )
                    threading.Thread(target=_probe_and_wakeup_loop, daemon=True).start()
                    if self.proc.stdout:
                        for raw_line in self.proc.stdout:
                            if self._stop_flag:
                                break
                            line = raw_line.rstrip()
                            if not line:
                                continue
                            # 过滤探活期正常的 ConnectionRefused 刷屏杂音
                            if "handle stream from:" in line or "UsbmuxReplyCode.ConnectionRefused" in line:
                                continue
                            self.log_sig.emit(f"[WDA] {line}")
                    ret = self.proc.wait()
                    self.done_sig.emit(ret)
                except Exception as ex:
                    self.log_sig.emit(f"❌ [WDA 转发异常]: {ex}")
                    self.done_sig.emit(-1)

            def stop(self):
                self._stop_flag = True
                for p in (self.runner_proc, self.proc):
                    if p and p.poll() is None:
                        try:
                            p.terminate()
                            p.wait(timeout=2)
                        except Exception:
                            try:
                                p.kill()
                            except Exception:
                                pass

        self._wda_thread = _WdaDaemonThread(relay_cmd, applist_cmd, mount_cmd, pmd3_prefix, project_root, parent=self)
        self._wda_thread.log_sig.connect(self.append_log)
        self._wda_thread.ready_sig.connect(self._on_wda_ready)
        self._wda_thread.done_sig.connect(self._on_wda_daemon_stopped)
        self._wda_thread.start()

    def _on_wda_ready(self):
        """WDA 8100 端口就绪回调"""
        if hasattr(self, "btn_start_wda"):
            self.btn_start_wda.setText("WDA 已就绪 (点击停止)")
            self._apply_button_icon(self.btn_start_wda, "status_passed.svg", "#059669", 14)
        self.append_log("🎉 [WDA 就绪] http://127.0.0.1:8100/status 已成功连通，现在可以运行 iOS 用例！")

    def _on_wda_daemon_stopped(self, exit_code: int):
        """WDA 守护进程退出回调"""
        if hasattr(self, "btn_start_wda"):
            self.btn_start_wda.setText("启动 WDA")
            self._apply_button_icon(self.btn_start_wda, "smartphone.svg", "#6D28D9", 14)
        self.append_log(f"ℹ️ [WDA 守护已退出] 退出码: {exit_code}")

    def _kill_port_process(self, port: int):
        """跨平台精准释放指定端口的监听进程（排除自身 PID，防止误杀桌面端）"""
        my_pid = os.getpid()
        try:
            if sys.platform == "win32":
                create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                proc = subprocess.run(
                    f"netstat -ano | findstr :{port}",
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=5,
                    creationflags=create_no_window,
                )
                for line in (proc.stdout or "").splitlines():
                    parts = line.split()
                    if len(parts) >= 5 and "LISTENING" in parts and parts[-1].isdigit() and int(parts[-1]) != my_pid:
                        subprocess.run(
                            f"taskkill /F /T /PID {parts[-1]}",
                            shell=True,
                            capture_output=True,
                            timeout=5,
                            creationflags=create_no_window,
                        )
            else:
                proc = subprocess.run(
                    ["lsof", "-nP", f"-tiTCP:{port}", "-sTCP:LISTEN"],
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                for pid_str in (proc.stdout or "").splitlines():
                    pid = pid_str.strip()
                    if pid.isdigit() and int(pid) > 0 and int(pid) != my_pid:
                        subprocess.run(["kill", "-9", pid], stdin=subprocess.DEVNULL, capture_output=True, timeout=5)
        except Exception:
            pass


