# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 压测与造数工作台
=======================================================
高扩展左中右三栏专业布局（视觉、背景、间距与图标 100% 对齐全站 App UI）：
1. 顶部纯净 Header + 单行高密度指标条 (Status Strip)；
2. 左栏 · 可搜索分组工具目录（Lucide SVG 图标、紧致层次、底部当前工具简介卡、可一键收起）；
3. 中栏 · 当前工具配置与执行舱（仅运行期内存 JSON 传参，绝不改写仓库 YAML）；
4. 右栏 · 监控与战报舱（支持收起右栏 / 全屏战报 / 曲线显隐，内置原生实时吞吐走势图、
   实时日志过滤、结构化验收明细表、HTML/CSV/Markdown 导出与历史战报基线对比）；
5. 三栏之间采用全站一致的隐形 6px QSplitter（无突兀拖动条色块，悬停显示 ↔ 拖拽调整）。
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import QProcess, QProcessEnvironment, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QColor, QDesktopServices, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_CURRENT_DIR))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from desktop_app.core.path_resolver import SmartPathResolver

try:
    from desktop_app.config import desktop_config as _DESKTOP_CONFIG
except Exception:
    _DESKTOP_CONFIG = None

try:
    from desktop_app.core.paths import REPORTS_DIR as _DEFAULT_REPORTS_DIR
    from desktop_app.core.paths import WRITABLE_ROOT as _WRITABLE_ROOT
except Exception:
    _DEFAULT_REPORTS_DIR = os.path.join(_PROJECT_ROOT, "reports")
    _WRITABLE_ROOT = _PROJECT_ROOT

from desktop_app.ui.stress.panels import (
    STRESS_TOOL_PANELS,
    BaseStressToolPanel,
)
from desktop_app.ui.stress.report_builder import (
    build_html_report,
    build_markdown_summary,
    compare_records,
    delete_stress_record,
    export_csv_report,
    list_stress_records,
    save_stress_record,
)
from desktop_app.ui.stress.tps_chart import TpsTrendChart

try:
    from .widgets import (
        ConsoleLogHighlighter,
        LucideButtonSpinner,
        apply_compact_scrollbars,
        apply_lucide_icon,
        apply_monospace_font,
        classify_log_level,
        create_console_header,
        create_lucide_label,
        get_lucide_icon,
        get_lucide_pixmap,
        show_app_message,
    )
except (ImportError, ValueError):
    from desktop_app.ui.widgets import (
        ConsoleLogHighlighter,
        LucideButtonSpinner,
        apply_compact_scrollbars,
        apply_lucide_icon,
        apply_monospace_font,
        classify_log_level,
        create_console_header,
        create_lucide_label,
        get_lucide_icon,
        get_lucide_pixmap,
        show_app_message,
    )

_METRICS_LINE_PREFIX = "__IM_METRICS__"
_DISCOVER_LINE_PREFIX = "__IM_DISCOVER__"
_SUMMARY_LINE_PREFIX = "__IM_SUMMARY__"
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

_GHOST_BTN_QSS = (
    "QPushButton { background-color: #ffffff; color: #475569; border: 1px solid #e2e8f0; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 9px; min-height: 28px; } "
    "QPushButton:hover { background-color: #eff6ff; color: #2563eb; border-color: #bfdbfe; } "
    "QPushButton:checked { background-color: #eff6ff; color: #2563eb; border-color: #bfdbfe; font-weight: 700; }"
)

_ICON_ONLY_BTN_QSS = (
    "QPushButton { background-color: #ffffff; border: 1px solid #e2e8f0; "
    "border-radius: 6px; padding: 0px; } "
    "QPushButton:hover { background-color: #eff6ff; border-color: #93c5fd; } "
    "QPushButton:pressed { background-color: #dbeafe; border-color: #3b82f6; }"
)


def _segmented_btn_qss(active: bool) -> str:
    """全站统一纯白底分段切换按钮样式（选中态淡蓝高亮 + 科技蓝字）。"""
    if active:
        return (
            "QPushButton { background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 10px; min-height: 28px; }"
        )
    return (
        "QPushButton { background-color: transparent; color: #64748b; border: 1px solid transparent; "
        "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; min-height: 28px; } "
        "QPushButton:hover { color: #1e293b; background-color: #f8fafc; }"
    )


class CompactMetricCell(QWidget):
    """高密度单行指标条中的单个 KPI 单元。"""

    def __init__(
        self,
        label: str,
        value: str,
        sub: str,
        val_color: str = "#2563eb",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setStyleSheet("background: transparent; border: none;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 5, 10, 5)
        lay.setSpacing(2)

        self.lbl_top = QLabel(label)
        self.lbl_top.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 700;")
        lay.addWidget(self.lbl_top)

        val_row = QHBoxLayout()
        val_row.setContentsMargins(0, 0, 0, 0)
        val_row.setSpacing(6)
        self.lbl_val = QLabel(value)
        self.lbl_val.setStyleSheet(f"color: {val_color}; font-size: 15px; font-weight: 800;")
        self.lbl_sub = QLabel(sub)
        self.lbl_sub.setStyleSheet("color: #94a3b8; font-size: 11px;")
        self.lbl_sub.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        val_row.addWidget(self.lbl_val)
        val_row.addWidget(self.lbl_sub, stretch=1)
        lay.addLayout(val_row)

    def set_label(self, label: str) -> None:
        self.lbl_top.setText(label)

    def set_metric(self, value: str, sub: Optional[str] = None, color: Optional[str] = None) -> None:
        self.lbl_val.setText(value)
        if color:
            self.lbl_val.setStyleSheet(f"color: {color}; font-size: 15px; font-weight: 800;")
        if sub is not None:
            self.lbl_sub.setText(sub)


def _build_empty_state_card(icon_svg: str, title: str, desc: str) -> QFrame:
    """构造与全站纯白风格一致的居中空态引导卡。"""
    card = QFrame()
    card.setStyleSheet("QFrame { background-color: #ffffff; border: 1px dashed #cbd5e1; border-radius: 8px; }")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(24, 28, 24, 28)
    lay.setSpacing(8)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

    icon_badge = QFrame()
    icon_badge.setFixedSize(40, 40)
    icon_badge.setStyleSheet("QFrame { background-color: #eff6ff; border: 1px solid #dbeafe; border-radius: 20px; }")
    ib_lay = QVBoxLayout(icon_badge)
    ib_lay.setContentsMargins(0, 0, 0, 0)
    ib_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    ib_lay.addWidget(create_lucide_label(icon_svg, "#2563eb", size=18, parent=icon_badge))
    lay.addWidget(icon_badge, alignment=Qt.AlignmentFlag.AlignCenter)

    lbl_t = QLabel(title)
    lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_t.setStyleSheet("color: #1e293b; font-size: 13px; font-weight: 800; border: none; background: transparent;")
    lay.addWidget(lbl_t)

    lbl_d = QLabel(desc)
    lbl_d.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_d.setWordWrap(True)
    lbl_d.setMaximumWidth(360)
    lbl_d.setStyleSheet("color: #64748b; font-size: 12px; border: none; background: transparent;")
    lay.addWidget(lbl_d)
    return card


class StressHistoryCard(QFrame):
    """对齐全站报告中心风格的现代圆角历史战报卡片。"""

    replay_requested = pyqtSignal(dict)
    delete_requested = pyqtSignal(str)
    check_changed = pyqtSignal()

    _TOOL_BADGE_COLORS: Dict[str, Tuple[str, str, str]] = {
        "im_send": ("#1d4ed8", "#eff6ff", "#bfdbfe"),
        "im_group": ("#6d28d9", "#f5f3ff", "#ddd6fe"),
        "im_db_export": ("#0369a1", "#f0f9ff", "#bae6fd"),
        "apk_gadget": ("#047857", "#ecfdf5", "#a7f3d0"),
    }

    _STATUS_STYLE: Dict[str, Tuple[str, str, str, str]] = {
        "passed": ("#047857", "#ecfdf5", "#a7f3d0", "验收通过"),
        "partial": ("#b45309", "#fffbeb", "#fde68a", "部分失败"),
        "failed": ("#b91c1c", "#fef2f2", "#fecaca", "执行失败"),
    }

    def __init__(self, record: Dict[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.record = record
        self._active = False
        self.setObjectName("stressHistCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_card_style(False)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 9, 10, 9)
        lay.setSpacing(6)

        # 第 1 行：勾选框 + 工具徽章 + 状态药丸 + 时间 + 耗时 + 单条删除
        row1 = QHBoxLayout()
        row1.setSpacing(7)

        self.chk_select = QCheckBox()
        self.chk_select.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_select.setToolTip("勾选此条参与基线对比")
        self.chk_select.stateChanged.connect(lambda _s: self.check_changed.emit())
        row1.addWidget(self.chk_select)

        tool_id = str(record.get("tool_id") or "")
        tool_name = str(record.get("tool_name") or tool_id or "压测任务")
        t_fg, t_bg, t_bd = self._TOOL_BADGE_COLORS.get(tool_id, ("#334155", "#f8fafc", "#cbd5e1"))
        lbl_tool = QLabel(tool_name)
        lbl_tool.setStyleSheet(
            f"background-color: {t_bg}; color: {t_fg}; border: 1px solid {t_bd}; "
            "border-radius: 5px; padding: 1px 7px; font-size: 11px; font-weight: 700;"
        )
        row1.addWidget(lbl_tool)

        status = str(record.get("status") or "passed").lower()
        s_fg, s_bg, s_bd, s_txt = self._STATUS_STYLE.get(status, self._STATUS_STYLE["passed"])
        lbl_status = QLabel(s_txt)
        lbl_status.setStyleSheet(
            f"background-color: {s_bg}; color: {s_fg}; border: 1px solid {s_bd}; "
            "border-radius: 9px; padding: 1px 7px; font-size: 11px; font-weight: 700;"
        )
        row1.addWidget(lbl_status)

        lbl_time = QLabel(str(record.get("finished_at") or "-"))
        lbl_time.setStyleSheet(
            "color: #64748b; font-size: 11px; font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "background: transparent; border: none;"
        )
        row1.addWidget(lbl_time)
        row1.addStretch()

        dur = float(record.get("duration_seconds") or 0.0)
        lbl_dur = QLabel(f"{dur:.1f}s")
        lbl_dur.setStyleSheet(
            "background-color: #f8fafc; color: #475569; border: 1px solid #e2e8f0; "
            "border-radius: 5px; padding: 1px 6px; font-size: 11px; font-weight: 700;"
        )
        row1.addWidget(lbl_dur)

        btn_del = QPushButton("")
        btn_del.setFixedSize(22, 22)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setToolTip("删除此条历史战报")
        apply_lucide_icon(btn_del, "trash_2.svg", "#94a3b8", 12)
        btn_del.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 5px; } "
            "QPushButton:hover { background-color: #fef2f2; }"
        )
        rec_id = str(record.get("record_id") or "")
        btn_del.clicked.connect(lambda _c=False, rid=rec_id: self.delete_requested.emit(rid))
        row1.addWidget(btn_del)
        lay.addLayout(row1)

        # 第 2 行：验收结论摘要（左缩进与工具徽章对齐）
        lbl_hl = QLabel(str(record.get("headline") or "-"))
        lbl_hl.setWordWrap(True)
        lbl_hl.setStyleSheet(
            "color: #1e293b; font-size: 12px; font-weight: 600; padding-left: 24px; "
            "background: transparent; border: none;"
        )
        lay.addWidget(lbl_hl)

    def is_checked(self) -> bool:
        return self.chk_select.isChecked()

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self._apply_card_style(active)

    def _apply_card_style(self, active: bool) -> None:
        if active:
            self.setStyleSheet(
                "QFrame#stressHistCard { background-color: #ffffff; border: 1.5px solid #2563eb; border-radius: 8px; }"
            )
        else:
            self.setStyleSheet(
                "QFrame#stressHistCard { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; } "
                "QFrame#stressHistCard:hover { background-color: #f8fafc; border-color: #93c5fd; }"
            )

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            if child is not self.chk_select:
                self.replay_requested.emit(self.record)
        super().mousePressEvent(event)


class ApiPage(QWidget):
    """压测与造数可扩展工作台（左工具目录 + 中配置执行 + 右可收起/全屏监控战报）。"""

    _RIGHT_TAB_META: Tuple[Tuple[str, str], ...] = (
        ("实时日志", "terminal.svg"),
        ("结果明细", "bar_chart_3.svg"),
        ("历史战报", "file_bar_chart.svg"),
    )

    def __init__(
        self,
        reports_dir: Optional[str] = None,
        state_file: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("apiWorkspacePage")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("QWidget#apiWorkspacePage { background-color: #ffffff; }")

        self._reports_dir = reports_dir or _DEFAULT_REPORTS_DIR
        self._state_file = state_file
        self._restoring_state: bool = False
        self._persist_timer = QTimer(self)
        self._persist_timer.setSingleShot(True)
        self._persist_timer.setInterval(400)
        self._persist_timer.timeout.connect(self._save_persisted_state)
        self._task_process: Optional[QProcess] = None
        self._discover_process: Optional[QProcess] = None
        self._stdout_buf: str = ""
        self._discover_buf: str = ""
        self._temp_task_file: Optional[str] = None
        self._temp_discover_file: Optional[str] = None
        self._discover_launch_label: str = ""
        self._active_tool_index: int = 0
        self._running_tool_index: Optional[int] = None
        self._discover_tool_index: Optional[int] = None

        self._nav_collapsed: bool = False
        self._right_collapsed: bool = False
        self._right_maximized: bool = False
        self._pre_max_state: Tuple[bool, bool, List[int]] = (False, False, [186, 412, 412])
        self._saved_splitter_sizes: List[int] = [186, 412, 412]

        self._tool_panels: List[BaseStressToolPanel] = []
        self._tool_tree_items: Dict[int, QTreeWidgetItem] = {}
        self._right_tab_buttons: List[QPushButton] = []
        self._raw_log_lines: List[str] = []
        self._current_summary: Optional[Dict[str, Any]] = None
        self._pending_archive_summary: Optional[Dict[str, Any]] = None
        self._history_records: List[Dict[str, Any]] = []
        self._history_cards: List[StressHistoryCard] = []
        self._summary_metric_cards: List[Tuple[QLabel, QLabel]] = []
        self._discover_spinner: Optional[LucideButtonSpinner] = None

        self._init_ui()
        self._restore_persisted_state()
        self._switch_right_tab(0)
        self._refresh_history_table()

    # ------------------------------------------------------------------
    # UI 搭建：纯净 Header + 单行指标条 + 隐形 6px QSplitter 三栏
    # ------------------------------------------------------------------
    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(14, 12, 14, 12)
        main_layout.setSpacing(8)

        # 1. 顶部纯净 Header（与全站各控制台完全统一）
        header_card, self.top_status_pill = create_console_header(
            "zap.svg",
            "压测与造数 控制台",
            "可扩展协议压测 · 批量造数 · 战报分析工作台",
            on_refresh=self._discover_active_tool,
        )
        main_layout.addWidget(header_card)

        # 2. 单行高密度指标条 (Status Strip)
        main_layout.addWidget(self._build_status_strip())

        # 3. 左中右三栏（完全隐形无拖动条色块，保留 6px 可拖拽热区与 ↔ 光标）
        self.main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setHandleWidth(6)
        self.main_splitter.setStyleSheet(
            "QSplitter { background-color: #ffffff; } "
            "QSplitter::handle:horizontal, "
            "QSplitter::handle:horizontal:hover, "
            "QSplitter::handle:horizontal:pressed { "
            "background-color: transparent; border: none; }"
        )

        self.nav_cabin = self._build_left_tool_nav()
        self.center_cabin = self._build_center_config_cabin()
        self.right_cabin = self._build_right_monitor_cabin()

        self.main_splitter.addWidget(self.nav_cabin)
        self.main_splitter.addWidget(self.center_cabin)
        self.main_splitter.addWidget(self.right_cabin)
        self.main_splitter.setStretchFactor(0, 0)
        self.main_splitter.setStretchFactor(1, 48)
        self.main_splitter.setStretchFactor(2, 52)
        self.main_splitter.setSizes([182, 415, 413])

        for h_idx in (1, 2):
            handle = self.main_splitter.handle(h_idx)
            if handle is not None:
                handle.setCursor(Qt.CursorShape.SplitHCursor)

        main_layout.addWidget(self.main_splitter, stretch=1)

    def _build_status_strip(self) -> QFrame:
        strip = QFrame()
        strip.setObjectName("stressStatusStrip")
        strip.setStyleSheet(
            "QFrame#stressStatusStrip { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        row = QHBoxLayout(strip)
        row.setContentsMargins(4, 2, 4, 2)
        row.setSpacing(0)

        self.kpi_devices = CompactMetricCell("在线通道设备", "未探测", "点击探测", "#0f172a")
        self.kpi_tps = CompactMetricCell("实时吞吐 (TPS)", "0.0 msg/s", "待启动", "#2563eb")
        self.kpi_progress = CompactMetricCell("发送进度 (成功/总量)", "0 / 0", "失败 0 · 重试 0", "#059669")
        self.kpi_inflight = CompactMetricCell("在途水位 / 耗时", "0 / 0.0s", "第 0 轮", "#d97706")

        cells = (self.kpi_devices, self.kpi_tps, self.kpi_progress, self.kpi_inflight)
        for idx, cell in enumerate(cells):
            row.addWidget(cell, stretch=1)
            if idx < len(cells) - 1:
                sep = QFrame()
                sep.setFixedWidth(1)
                sep.setStyleSheet("background-color: #e2e8f0; margin: 7px 0;")
                row.addWidget(sep)
        return strip

    # ------------------------------------------------------------------
    # 左栏：精致紧致的工具目录（Lucide SVG 图标 + 搜索 + 分组树 + 当前工具简介卡）
    # ------------------------------------------------------------------
    def _build_left_tool_nav(self) -> QFrame:
        nav_card = QFrame()
        nav_card.setObjectName("stressToolNav")
        nav_card.setMinimumWidth(164)
        nav_card.setMaximumWidth(270)
        nav_card.setStyleSheet(
            "QFrame#stressToolNav { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        lay = QVBoxLayout(nav_card)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        # 顶栏：Lucide 图标 + 标题 + 数量小胶囊 + 纯 SVG 收起按钮
        head = QHBoxLayout()
        head.setSpacing(6)
        head.addWidget(create_lucide_label("category.svg", "#2563eb", size=14, parent=nav_card))
        lbl_nav = QLabel("工具目录")
        lbl_nav.setStyleSheet(
            "color: #0f172a; font-size: 13px; font-weight: 800; background: transparent; border: none;"
        )
        head.addWidget(lbl_nav)

        lbl_cnt = QLabel(str(len(STRESS_TOOL_PANELS)))
        lbl_cnt.setStyleSheet(
            "background-color: #eff6ff; color: #2563eb; border: 1px solid #dbeafe; "
            "border-radius: 8px; padding: 0 6px; font-size: 11px; font-weight: 700;"
        )
        head.addWidget(lbl_cnt)
        head.addStretch()

        self.btn_collapse_nav = QPushButton("")
        self.btn_collapse_nav.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse_nav.setFixedSize(28, 28)
        self.btn_collapse_nav.setToolTip("收起工具目录")
        self.btn_collapse_nav.setStyleSheet(_ICON_ONLY_BTN_QSS)
        apply_lucide_icon(self.btn_collapse_nav, "collapse.svg", "#475569", 13)
        self.btn_collapse_nav.clicked.connect(self._toggle_nav_cabin)
        head.addWidget(self.btn_collapse_nav)
        lay.addLayout(head)

        # 与 mobile_page 同款的圆角白底搜索框（search.svg + 输入 + x.svg）
        search_wrap = QFrame()
        search_wrap.setObjectName("stressSearchWrap")
        search_wrap.setFixedHeight(30)
        search_wrap.setStyleSheet(
            "QFrame#stressSearchWrap { background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; } "
            "QFrame#stressSearchWrap:focus-within { border-color: #2563eb; }"
        )
        sw_lay = QHBoxLayout(search_wrap)
        sw_lay.setContentsMargins(7, 0, 4, 0)
        sw_lay.setSpacing(5)
        sw_lay.addWidget(create_lucide_label("search.svg", "#94a3b8", size=13, parent=search_wrap))

        self.edit_tool_search = QLineEdit()
        self.edit_tool_search.setPlaceholderText("搜索工具 / 分组...")
        self.edit_tool_search.setStyleSheet(
            "QLineEdit { background: transparent; border: none; color: #0f172a; font-size: 12px; padding: 0; }"
        )
        sw_lay.addWidget(self.edit_tool_search, stretch=1)

        btn_clear_search = QPushButton("")
        btn_clear_search.setFixedSize(20, 20)
        btn_clear_search.setVisible(False)
        btn_clear_search.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear_search.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 4px; } "
            "QPushButton:hover { background-color: #f1f5f9; }"
        )
        apply_lucide_icon(btn_clear_search, "x.svg", "#94a3b8", 11)
        btn_clear_search.clicked.connect(self.edit_tool_search.clear)
        sw_lay.addWidget(btn_clear_search)

        def _on_search_changed(txt: str) -> None:
            btn_clear_search.setVisible(bool(txt))
            self._filter_tool_tree(txt)

        self.edit_tool_search.textChanged.connect(_on_search_changed)
        lay.addWidget(search_wrap)

        # 分组工具树（关闭多余左侧空白 branch 槽，紧贴左对齐，单击分组即可展开/收起）
        self.tool_tree = QTreeWidget()
        self.tool_tree.setObjectName("stressToolTree")
        self.tool_tree.setHeaderHidden(True)
        self.tool_tree.setRootIsDecorated(False)
        self.tool_tree.setIndentation(12)
        self.tool_tree.setExpandsOnDoubleClick(False)
        self.tool_tree.setIconSize(QSize(14, 14))
        self.tool_tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tool_tree.setCursor(Qt.CursorShape.PointingHandCursor)

        self.tool_tree.setStyleSheet(
            "QTreeWidget#stressToolTree { background-color: #ffffff; border: none; outline: none; font-size: 12px; show-decoration-selected: 1; } "
            "QTreeWidget#stressToolTree::branch { background: transparent; border: none; } "
            "QTreeWidget#stressToolTree::item { padding: 3px 4px; margin: 1px 0; border-radius: 6px; color: #334155; } "
            "QTreeWidget#stressToolTree::item:hover { background-color: #f8fafc; color: #0f172a; } "
            "QTreeWidget#stressToolTree::item:selected { background-color: #eff6ff; color: #1d4ed8; font-weight: 700; border-left: 3px solid #2563eb; }"
        )
        apply_compact_scrollbars(self.tool_tree)
        self._populate_tool_tree()
        self.tool_tree.itemClicked.connect(self._on_tool_tree_clicked)
        self.tool_tree.currentItemChanged.connect(self._on_tool_tree_selected)
        lay.addWidget(self.tool_tree, stretch=1)
        return nav_card

    def _populate_tool_tree(self) -> None:
        self.tool_tree.clear()
        self._tool_tree_items.clear()
        cat_nodes: Dict[str, QTreeWidgetItem] = {}
        cat_font = QFont(self.font())
        cat_font.setPixelSize(11)
        cat_font.setBold(True)
        cat_open_icon = get_lucide_icon("chevron_down.svg", "#64748b", size=13)

        for idx, panel_cls in enumerate(STRESS_TOOL_PANELS):
            cat_name = getattr(panel_cls, "tool_category", "通用工具") or "通用工具"
            if cat_name not in cat_nodes:
                cat_item = QTreeWidgetItem([cat_name])
                cat_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                cat_item.setFont(0, cat_font)
                cat_item.setForeground(0, QColor("#64748b"))
                cat_item.setIcon(0, cat_open_icon)
                cat_item.setSizeHint(0, QSize(0, 26))
                self.tool_tree.addTopLevelItem(cat_item)
                cat_item.setExpanded(True)
                cat_nodes[cat_name] = cat_item

            leaf_label = panel_cls.tool_short_label or panel_cls.tool_name
            leaf = QTreeWidgetItem([leaf_label])
            leaf.setData(0, Qt.ItemDataRole.UserRole, idx)
            leaf.setSizeHint(0, QSize(0, 29))
            svg_name = getattr(panel_cls, "tool_icon", "zap.svg") or "zap.svg"
            leaf.setIcon(0, get_lucide_icon(svg_name, "#475569", size=14))
            desc = getattr(panel_cls, "tool_desc", "") or panel_cls.tool_name
            leaf.setToolTip(0, f"{panel_cls.tool_name}\n{desc}")
            cat_nodes[cat_name].addChild(leaf)
            self._tool_tree_items[idx] = leaf

    def _on_tool_tree_clicked(self, item: Optional[QTreeWidgetItem], _col: int) -> None:
        """单击分组目录直接切换展开/收起，单击叶子工具直接切换面板。"""
        if item is None:
            return
        idx = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(idx, int):
            self._switch_tool(idx)
            return
        if item.childCount() > 0:
            new_expanded = not item.isExpanded()
            item.setExpanded(new_expanded)
            svg = "chevron_down.svg" if new_expanded else "chevron_right.svg"
            item.setIcon(0, get_lucide_icon(svg, "#64748b", size=13))

    def _refresh_tool_tree_icons(self, active_idx: int) -> None:
        for idx, item in self._tool_tree_items.items():
            svg_name = getattr(STRESS_TOOL_PANELS[idx], "tool_icon", "zap.svg") or "zap.svg"
            color = "#2563eb" if idx == active_idx else "#475569"
            item.setIcon(0, get_lucide_icon(svg_name, color, size=14))

    def _filter_tool_tree(self, keyword: str) -> None:
        kw = keyword.strip().lower()
        for top_idx in range(self.tool_tree.topLevelItemCount()):
            cat_item = self.tool_tree.topLevelItem(top_idx)
            if cat_item is None:
                continue
            cat_text = cat_item.text(0).lower()
            visible_children = 0
            for c_idx in range(cat_item.childCount()):
                child = cat_item.child(c_idx)
                if child is None:
                    continue
                p_idx = child.data(0, Qt.ItemDataRole.UserRole)
                panel_cls = STRESS_TOOL_PANELS[p_idx] if isinstance(p_idx, int) else None
                haystack = " ".join(
                    [
                        cat_text,
                        child.text(0).lower(),
                        (panel_cls.tool_name.lower() if panel_cls else ""),
                        (getattr(panel_cls, "tool_desc", "").lower() if panel_cls else ""),
                    ]
                )
                matched = (not kw) or (kw in haystack)
                child.setHidden(not matched)
                if matched:
                    visible_children += 1
            cat_item.setHidden(visible_children == 0)
            if kw and visible_children > 0:
                cat_item.setExpanded(True)
                cat_item.setIcon(0, get_lucide_icon("chevron_down.svg", "#64748b", size=13))

    def _on_tool_tree_selected(self, current: Optional[QTreeWidgetItem], _prev: Optional[QTreeWidgetItem]) -> None:
        if current is None:
            return
        idx = current.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(idx, int):
            self._switch_tool(idx)

    # ------------------------------------------------------------------
    # 中栏：当前选中工具的配置与执行舱
    # ------------------------------------------------------------------
    def _build_center_config_cabin(self) -> QFrame:
        center_card = QFrame()
        center_card.setObjectName("apiLeftCard")
        center_card.setMinimumWidth(340)
        center_card.setStyleSheet(
            "QFrame#apiLeftCard { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        layout = QVBoxLayout(center_card)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        # 顶栏：[展开目录(隐藏态显现)] + 当前工具 SVG 图标与标题 + 探测按钮 + [展开右栏(隐藏态显现)]
        head_row = QHBoxLayout()
        head_row.setSpacing(6)

        self.btn_expand_nav = QPushButton("目录")
        self.btn_expand_nav.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_expand_nav.setToolTip("展开左侧工具目录")
        self.btn_expand_nav.setStyleSheet(_GHOST_BTN_QSS)
        apply_lucide_icon(self.btn_expand_nav, "expand.svg", "#475569", 13)
        self.btn_expand_nav.setVisible(False)
        self.btn_expand_nav.clicked.connect(self._toggle_nav_cabin)
        head_row.addWidget(self.btn_expand_nav)

        self.lbl_center_icon = create_lucide_label("send.svg", "#2563eb", size=15, parent=center_card)
        self.lbl_left_title = QLabel("协议发消息压测")
        self.lbl_left_title.setStyleSheet(
            "font-weight: 800; color: #0f172a; font-size: 13px; background: transparent; border: none;"
        )
        head_row.addWidget(self.lbl_center_icon)
        head_row.addWidget(self.lbl_left_title)
        head_row.addStretch()

        self.btn_save_params = QPushButton("保存配置")
        self.btn_save_params.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_save_params.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_params.setFixedHeight(28)
        self.btn_save_params.setToolTip("立即将当前所有工具的参数配置持久化保存到本地，下次启动自动恢复")
        apply_lucide_icon(self.btn_save_params, "save.svg", "#047857", 13)
        self.btn_save_params.setStyleSheet(
            "QPushButton { background-color: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 10px; } "
            "QPushButton:hover { background-color: #d1fae5; }"
        )
        self.btn_save_params.clicked.connect(self._on_save_params_clicked)
        head_row.addWidget(self.btn_save_params)

        self.btn_discover = QPushButton("探测设备与会话")
        self.btn_discover.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_discover.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_discover.setFixedHeight(28)
        apply_lucide_icon(self.btn_discover, "scan_search.svg", "#1d4ed8", 13)
        self.btn_discover.setStyleSheet(
            "QPushButton { background-color: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 10px; } "
            "QPushButton:hover { background-color: #dbeafe; } "
            "QPushButton:disabled { background-color: #f1f5f9; color: #94a3b8; border-color: #e2e8f0; }"
        )
        self.btn_discover.clicked.connect(self._discover_active_tool)
        self._discover_spinner = LucideButtonSpinner(
            self.btn_discover,
            orig_svg="scan_search.svg",
            orig_color="#1d4ed8",
            icon_size=13,
            loading_svg="loader.svg",
            loading_color="#2563eb",
        )
        head_row.addWidget(self.btn_discover)

        self.btn_expand_right = QPushButton("监控战报")
        self.btn_expand_right.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_expand_right.setToolTip("展开右侧实时监控与战报窗口")
        self.btn_expand_right.setStyleSheet(_GHOST_BTN_QSS)
        apply_lucide_icon(self.btn_expand_right, "expand.svg", "#2563eb", 13)
        self.btn_expand_right.setVisible(False)
        self.btn_expand_right.clicked.connect(self._toggle_right_cabin)
        head_row.addWidget(self.btn_expand_right)
        layout.addLayout(head_row)

        # 中部：滚动容器承载全部注册插件面板（隐藏纵向滚动条视觉占位，保持鼠标滚轮顺滑滚动）
        self.config_scroll = QScrollArea()
        self.config_scroll.setWidgetResizable(True)
        self.config_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.config_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.config_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.config_scroll.setStyleSheet("QScrollArea { background-color: #ffffff; border: none; }")

        # 使用 QVBoxLayout + setVisible 切换当前插件（Qt 会自动忽略隐藏页高度，杜绝短表单底部出现虚假滚动空间）
        self.panel_stack = QWidget()
        self.panel_stack.setStyleSheet("background-color: #ffffff;")
        stack_lay = QVBoxLayout(self.panel_stack)
        stack_lay.setContentsMargins(0, 0, 0, 0)
        stack_lay.setSpacing(0)
        stack_lay.setAlignment(Qt.AlignmentFlag.AlignTop)

        for panel_cls in STRESS_TOOL_PANELS:
            panel = panel_cls(
                workspace_root_getter=self._get_workspace_root,
                log_callback=self._append_log,
                parent=self.panel_stack,
            )
            panel.setVisible(False)
            panel.state_changed.connect(self._schedule_persist_state)
            self._tool_panels.append(panel)
            stack_lay.addWidget(panel)

        self.config_scroll.setWidget(self.panel_stack)
        layout.addWidget(self.config_scroll, stretch=1)

        # 底部：统一执行控制条
        action_bar = QHBoxLayout()
        action_bar.setSpacing(8)

        self.btn_start = QPushButton("开始发送消息")
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.setFixedHeight(34)
        apply_lucide_icon(self.btn_start, "play.svg", "#ffffff", 14)
        self.btn_start.setStyleSheet(
            "QPushButton { background-color: #2563eb; color: #ffffff; border: none; "
            "border-radius: 7px; font-size: 12px; font-weight: 700; padding: 0 16px; } "
            "QPushButton:hover { background-color: #1d4ed8; } "
            "QPushButton:disabled { background-color: #93c5fd; }"
        )
        self.btn_start.clicked.connect(self._start_task)

        self.btn_stop = QPushButton("停止")
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setFixedHeight(34)
        self.btn_stop.setEnabled(False)
        apply_lucide_icon(self.btn_stop, "stop.svg", "#dc2626", 13)
        self.btn_stop.setStyleSheet(
            "QPushButton { background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; "
            "border-radius: 7px; font-size: 12px; font-weight: 700; padding: 0 12px; } "
            "QPushButton:hover { background-color: #fee2e2; } "
            "QPushButton:disabled { background-color: #f8fafc; color: #cbd5e1; border-color: #e2e8f0; }"
        )
        self.btn_stop.clicked.connect(self._stop_task)

        self.btn_reset_params = QPushButton("重置参数")
        self.btn_reset_params.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_params.setFixedHeight(34)
        self.btn_reset_params.setToolTip("重新读取当前配置文件，将本页全部参数重置为配置文件中的值")
        apply_lucide_icon(self.btn_reset_params, "refresh.svg", "#475569", 13)
        self.btn_reset_params.setStyleSheet(
            "QPushButton { background-color: #ffffff; color: #475569; border: 1px solid #cbd5e1; "
            "border-radius: 7px; font-size: 12px; font-weight: 700; padding: 0 12px; } "
            "QPushButton:hover { background-color: #f8fafc; color: #0f172a; border-color: #94a3b8; } "
            "QPushButton:disabled { background-color: #f8fafc; color: #cbd5e1; border-color: #e2e8f0; }"
        )
        self.btn_reset_params.clicked.connect(self._reset_active_panel_params)

        self.lbl_run_state = QLabel("就绪")
        self.lbl_run_state.setStyleSheet(
            "color: #64748b; font-size: 11px; font-weight: 600; background: transparent; border: none;"
        )

        action_bar.addWidget(self.btn_start)
        action_bar.addWidget(self.btn_stop)
        action_bar.addWidget(self.btn_reset_params)
        action_bar.addStretch()
        action_bar.addWidget(self.lbl_run_state)
        layout.addLayout(action_bar)
        return center_card

    # ------------------------------------------------------------------
    # 右栏：实时监控与战报舱（全套 Lucide SVG 图标 + 曲线/全屏/收起）
    # ------------------------------------------------------------------
    def _build_right_monitor_cabin(self) -> QFrame:
        right_card = QFrame()
        right_card.setObjectName("apiRightCard")
        right_card.setMinimumWidth(340)
        right_card.setStyleSheet(
            "QFrame#apiRightCard { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(12, 10, 12, 10)
        right_layout.setSpacing(8)

        # 顶栏：带 Lucide SVG 图标的分段胶囊页签 + 曲线/全屏/收起右栏按钮
        top_bar = QHBoxLayout()
        top_bar.setSpacing(6)

        seg_box = QFrame()
        seg_box.setObjectName("rightTabSeg")
        seg_box.setStyleSheet(
            "QFrame#rightTabSeg { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 7px; }"
        )
        seg_lay = QHBoxLayout(seg_box)
        seg_lay.setContentsMargins(3, 3, 3, 3)
        seg_lay.setSpacing(3)

        self._right_tab_buttons.clear()
        for idx, (title, svg_name) in enumerate(self._RIGHT_TAB_META):
            btn = QPushButton(title)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            apply_lucide_icon(btn, svg_name, "#64748b", 13)
            btn.clicked.connect(lambda _checked=False, i=idx: self._switch_right_tab(i))
            self._right_tab_buttons.append(btn)
            seg_lay.addWidget(btn)
        top_bar.addWidget(seg_box)

        top_bar.addStretch()

        self.btn_toggle_chart = QPushButton("曲线")
        self.btn_toggle_chart.setCheckable(True)
        self.btn_toggle_chart.setChecked(True)
        self.btn_toggle_chart.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_chart.setToolTip("显示或隐藏实时吞吐折线图")
        self.btn_toggle_chart.setStyleSheet(_GHOST_BTN_QSS)
        apply_lucide_icon(self.btn_toggle_chart, "gauge.svg", "#2563eb", 13)
        self.btn_toggle_chart.clicked.connect(self._toggle_chart_visibility)
        top_bar.addWidget(self.btn_toggle_chart)

        self.btn_max_right = QPushButton("全屏")
        self.btn_max_right.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_max_right.setToolTip("全屏展开右侧监控与战报，或还原三栏布局")
        self.btn_max_right.setStyleSheet(_GHOST_BTN_QSS)
        apply_lucide_icon(self.btn_max_right, "expand_all.svg", "#475569", 13)
        self.btn_max_right.clicked.connect(self._toggle_right_maximize)
        top_bar.addWidget(self.btn_max_right)

        self.btn_collapse_right = QPushButton("收起")
        self.btn_collapse_right.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_collapse_right.setToolTip("收起右侧监控窗口，专注配置参数")
        self.btn_collapse_right.setStyleSheet(_GHOST_BTN_QSS)
        apply_lucide_icon(self.btn_collapse_right, "collapse.svg", "#475569", 13)
        self.btn_collapse_right.clicked.connect(self._toggle_right_cabin)
        top_bar.addWidget(self.btn_collapse_right)
        right_layout.addLayout(top_bar)

        # 内嵌原生 QPainter 实时吞吐折线图（纯白底板对齐全站）
        self.tps_chart = TpsTrendChart()
        right_layout.addWidget(self.tps_chart)

        # 三合一内容栈
        self.right_stack = QStackedWidget()
        self.right_stack.setStyleSheet("QStackedWidget { background-color: #ffffff; }")
        self.right_stack.addWidget(self._build_log_tab())
        self.right_stack.addWidget(self._build_result_tab())
        self.right_stack.addWidget(self._build_history_tab())
        right_layout.addWidget(self.right_stack, stretch=1)
        return right_card

    def _build_log_tab(self) -> QWidget:
        tab = QWidget()
        tab.setStyleSheet("background-color: #ffffff;")
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.chk_only_warn = QCheckBox("仅看警告/错误")
        self.chk_only_warn.setStyleSheet("color: #334155; font-size: 12px; font-weight: 600;")
        self.chk_only_warn.toggled.connect(self._rerender_log_view)
        bar.addWidget(self.chk_only_warn)

        self.chk_auto_scroll = QCheckBox("自动滚屏")
        self.chk_auto_scroll.setChecked(True)
        self.chk_auto_scroll.setStyleSheet("color: #475569; font-size: 12px; font-weight: 600;")
        bar.addWidget(self.chk_auto_scroll)

        # 紧凑 4 色日志语义图例（与 ConsoleLogHighlighter 配色严格同步）
        legend_sep = QLabel("|")
        legend_sep.setStyleSheet("color: #cbd5e1; font-size: 11px; background: transparent; border: none;")
        bar.addWidget(legend_sep)
        for text_lbl, col_hex in (
            ("● 成功", "#059669"),
            ("● 信息", "#0284c7"),
            ("● 警告", "#d97706"),
            ("● 错误", "#dc2626"),
        ):
            lbl_leg = QLabel(text_lbl)
            lbl_leg.setStyleSheet(
                f"color: {col_hex}; font-size: 11px; font-weight: 600; background: transparent; border: none;"
            )
            bar.addWidget(lbl_leg)
        bar.addStretch()

        tool_btn_qss = (
            "QPushButton { background-color: #ffffff; color: #475569; border: 1px solid #e2e8f0; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #f8fafc; color: #0f172a; border-color: #cbd5e1; }"
        )
        btn_copy = QPushButton("复制日志")
        btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy.setStyleSheet(tool_btn_qss)
        apply_lucide_icon(btn_copy, "copy.svg", "#475569", 12)
        btn_copy.clicked.connect(self._copy_logs)

        btn_clear = QPushButton("清空")
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.setStyleSheet(tool_btn_qss)
        apply_lucide_icon(btn_clear, "clear.svg", "#475569", 12)
        btn_clear.clicked.connect(self._clear_logs)

        bar.addWidget(btn_copy)
        bar.addWidget(btn_clear)
        lay.addLayout(bar)

        self.log_viewer = QPlainTextEdit()
        self.log_viewer.setProperty("class", "console-log")
        self.log_viewer.setReadOnly(True)
        self.log_viewer.setMaximumBlockCount(4000)
        self.log_viewer.setPlaceholderText(
            "选择左侧工具并点击【探测】或【开始执行】后，将在此实时输出协议底层执行日志..."
        )
        self.log_viewer.setStyleSheet(
            "QPlainTextEdit { background-color: #ffffff; color: #1e293b; border: 1px solid #e2e8f0; "
            "border-radius: 8px; padding: 10px; selection-background-color: #dbeafe; selection-color: #1e3a8a; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "font-size: 12px; line-height: 1.45; }"
        )
        self._log_highlighter = ConsoleLogHighlighter(self.log_viewer.document())
        apply_monospace_font(self.log_viewer, 12)
        apply_compact_scrollbars(self.log_viewer)
        lay.addWidget(self.log_viewer, stretch=1)
        return tab

    def _build_result_tab(self) -> QWidget:
        tab = QWidget()
        tab.setStyleSheet("background-color: #ffffff;")
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(0, 2, 0, 0)
        outer.setSpacing(0)

        self.result_state_stack = QStackedWidget()
        self.result_state_stack.addWidget(
            _build_empty_state_card(
                "bar_chart_3.svg",
                "尚未生成结构化战报",
                "在中间配置好参数并点击执行；完成后将在此自动展示验收结论、逐会话送达/建群明细，并支持导出 HTML / CSV / Markdown。",
            )
        )

        detail_page = QWidget()
        detail_page.setStyleSheet("background-color: #ffffff;")
        lay = QVBoxLayout(detail_page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self.result_banner = QFrame()
        self.result_banner.setObjectName("resultBanner")
        self.result_banner.setStyleSheet(
            "QFrame#resultBanner { background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        b_lay = QHBoxLayout(self.result_banner)
        b_lay.setContentsMargins(10, 7, 10, 7)
        b_lay.setSpacing(8)

        self.lbl_res_badge = QLabel("待执行")
        self.lbl_res_badge.setStyleSheet(
            "background-color: #e2e8f0; color: #475569; border-radius: 10px; "
            "padding: 2px 10px; font-size: 11px; font-weight: 800;"
        )
        self.lbl_res_headline = QLabel("-")
        self.lbl_res_headline.setWordWrap(True)
        self.lbl_res_headline.setStyleSheet("color: #475569; font-size: 12px; font-weight: 700;")
        b_lay.addWidget(self.lbl_res_badge)
        b_lay.addWidget(self.lbl_res_headline, stretch=1)
        lay.addWidget(self.result_banner)

        mini_row = QHBoxLayout()
        mini_row.setSpacing(8)
        self._summary_metric_cards.clear()
        for idx in range(4):
            box = QFrame()
            box.setStyleSheet("QFrame { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; }")
            ml = QVBoxLayout(box)
            ml.setContentsMargins(8, 5, 8, 5)
            ml.setSpacing(1)
            l_name = QLabel(f"指标 {idx + 1}")
            l_name.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600; border: none;")
            l_val = QLabel("-")
            l_val.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 800; border: none;")
            ml.addWidget(l_name)
            ml.addWidget(l_val)
            self._summary_metric_cards.append((l_name, l_val))
            mini_row.addWidget(box, stretch=1)
        lay.addLayout(mini_row)

        self.result_table = QTableWidget(0, 0)
        self.result_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.result_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.result_table.setAlternatingRowColors(False)
        self.result_table.setShowGrid(False)
        self.result_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.result_table.setSortingEnabled(True)
        self.result_table.verticalHeader().setVisible(False)
        self.result_table.verticalHeader().setDefaultSectionSize(34)
        hdr = self.result_table.horizontalHeader()
        hdr.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hdr.setHighlightSections(False)
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.result_table.setStyleSheet(
            "QTableWidget { background-color: #ffffff; border: 1px solid #e2e8f0; "
            "border-radius: 8px; font-size: 12px; color: #1e293b; outline: none; } "
            "QTableWidget::item { padding: 4px 10px; border-bottom: 1px solid #f1f5f9; } "
            "QTableWidget::item:hover { background-color: #f8fafc; } "
            "QTableWidget::item:selected { background-color: #eff6ff; color: #1d4ed8; } "
            "QHeaderView::section { background-color: #ffffff; color: #64748b; font-size: 11px; "
            "font-weight: 700; padding: 7px 10px; border: none; border-bottom: 2px solid #f1f5f9; }"
        )
        apply_compact_scrollbars(self.result_table)
        lay.addWidget(self.result_table, stretch=1)

        exp_row = QHBoxLayout()
        exp_row.setSpacing(8)
        exp_btn_qss = (
            "QPushButton { background-color: #ffffff; color: #1e293b; border: 1px solid #cbd5e1; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #eff6ff; color: #1d4ed8; border-color: #93c5fd; } "
            "QPushButton:disabled { color: #cbd5e1; border-color: #e2e8f0; background-color: #f8fafc; }"
        )
        self.btn_export_html = QPushButton("导出 HTML")
        self.btn_export_csv = QPushButton("导出 CSV")
        self.btn_copy_md = QPushButton("复制 Markdown")
        self.btn_copy_yaml = QPushButton("复制 YAML 配置")
        self.btn_copy_yaml.setVisible(False)
        self.btn_copy_yaml.setStyleSheet(
            "QPushButton { background-color: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #d1fae5; }"
        )
        self.btn_open_out_dir = QPushButton("打开导出目录")
        self.btn_open_out_dir.setVisible(False)
        self.btn_open_out_dir.setStyleSheet(
            "QPushButton { background-color: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #dbeafe; }"
        )
        apply_lucide_icon(self.btn_export_html, "external_link.svg", "#475569", 13)
        apply_lucide_icon(self.btn_export_csv, "save.svg", "#475569", 13)
        apply_lucide_icon(self.btn_copy_md, "copy.svg", "#475569", 13)
        apply_lucide_icon(self.btn_copy_yaml, "copy.svg", "#047857", 13)
        apply_lucide_icon(self.btn_open_out_dir, "external_link.svg", "#1d4ed8", 13)

        for b in (self.btn_export_html, self.btn_export_csv, self.btn_copy_md):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(exp_btn_qss)
            b.setEnabled(False)
        self.btn_copy_yaml.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open_out_dir.setCursor(Qt.CursorShape.PointingHandCursor)

        self.btn_export_html.clicked.connect(self._export_html_report)
        self.btn_export_csv.clicked.connect(self._export_csv_report)
        self.btn_copy_md.clicked.connect(self._copy_markdown_report)
        self.btn_copy_yaml.clicked.connect(self._copy_yaml_snippet)
        self.btn_open_out_dir.clicked.connect(self._open_output_dir)

        exp_row.addWidget(self.btn_export_html)
        exp_row.addWidget(self.btn_export_csv)
        exp_row.addWidget(self.btn_copy_md)
        exp_row.addStretch()
        exp_row.addWidget(self.btn_open_out_dir)
        exp_row.addWidget(self.btn_copy_yaml)
        lay.addLayout(exp_row)

        self.result_state_stack.addWidget(detail_page)
        self.result_state_stack.setCurrentIndex(0)
        outer.addWidget(self.result_state_stack, stretch=1)
        return tab

    def _build_history_tab(self) -> QWidget:
        tab = QWidget()
        tab.setStyleSheet("background-color: #ffffff;")
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 2, 0, 0)
        lay.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        self._hist_btn_default_qss = (
            "QPushButton { background-color: #ffffff; color: #475569; border: 1px solid #e2e8f0; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #eff6ff; color: #2563eb; border-color: #bfdbfe; } "
            "QPushButton:disabled { background-color: #f8fafc; color: #cbd5e1; border-color: #f1f5f9; }"
        )
        self._hist_btn_primary_qss = (
            "QPushButton { background-color: #2563eb; color: #ffffff; border: 1px solid #2563eb; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #1d4ed8; }"
        )
        self.btn_hist_refresh = QPushButton("刷新")
        self.btn_hist_compare = QPushButton("基线对比 (0/2)")
        self.btn_hist_delete = QPushButton("全部删除")
        self.btn_hist_delete.setToolTip("一键清空全部历史战报记录")
        apply_lucide_icon(self.btn_hist_refresh, "refresh.svg", "#475569", 12)
        apply_lucide_icon(self.btn_hist_compare, "list_checks.svg", "#2563eb", 13)
        apply_lucide_icon(self.btn_hist_delete, "trash_2.svg", "#dc2626", 12)

        for b in (self.btn_hist_refresh, self.btn_hist_compare, self.btn_hist_delete):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(self._hist_btn_default_qss)

        self.btn_hist_refresh.clicked.connect(self._refresh_history_table)
        self.btn_hist_compare.clicked.connect(self._compare_selected_history)
        self.btn_hist_delete.clicked.connect(self._delete_all_history)

        self.lbl_hist_count = QLabel("共 0 条 · 点击卡片回放详情")
        self.lbl_hist_count.setStyleSheet("color: #94a3b8; font-size: 11px;")

        bar.addWidget(self.btn_hist_refresh)
        bar.addWidget(self.btn_hist_compare)
        bar.addWidget(self.btn_hist_delete)
        bar.addStretch()
        bar.addWidget(self.lbl_hist_count)
        lay.addLayout(bar)

        self.history_state_stack = QStackedWidget()
        self.history_state_stack.addWidget(
            _build_empty_state_card(
                "file_bar_chart.svg",
                "暂无历史战报记录",
                "每次压测、批量建群或数据库导出完成后，系统会自动归档结构化战报，支持点击卡片一键回放与双记录基线对比。",
            )
        )

        # 现代圆角卡片流列表（隐藏纵向滚动条占位，支持鼠标滚轮顺滑滚动）
        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        self.history_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.history_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history_scroll.setStyleSheet("QScrollArea { background-color: #ffffff; border: none; }")

        self.history_list_container = QWidget()
        self.history_list_container.setStyleSheet("background-color: #ffffff;")
        self.history_cards_layout = QVBoxLayout(self.history_list_container)
        self.history_cards_layout.setContentsMargins(0, 2, 0, 2)
        self.history_cards_layout.setSpacing(8)
        self.history_cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.history_scroll.setWidget(self.history_list_container)
        self.history_state_stack.addWidget(self.history_scroll)
        lay.addWidget(self.history_state_stack, stretch=1)
        return tab

    # ------------------------------------------------------------------
    # 三栏折叠 / 展开 / 全屏 与 插件切换
    # ------------------------------------------------------------------
    def _active_panel(self) -> BaseStressToolPanel:
        return self._tool_panels[self._active_tool_index]

    def _switch_tool(self, index: int) -> None:
        if index < 0 or index >= len(self._tool_panels):
            return
        if self._task_process is not None and self._task_process.state() != QProcess.ProcessState.NotRunning:
            self._sync_tree_selection(self._active_tool_index)
            return
        self._active_tool_index = index
        for idx, p in enumerate(self._tool_panels):
            p.setVisible(idx == index)
        self.panel_stack.adjustSize()
        self.panel_stack.updateGeometry()
        self.config_scroll.verticalScrollBar().setValue(0)
        self._sync_tree_selection(index)
        self._refresh_tool_tree_icons(index)

        panel = self._active_panel()
        svg_name = getattr(panel, "tool_icon", "zap.svg") or "zap.svg"
        self.lbl_center_icon.setPixmap(get_lucide_pixmap(svg_name, "#2563eb", size=15))
        self.lbl_left_title.setText(panel.tool_name)
        self.btn_discover.setText(panel.discover_button_text)
        self.btn_start.setText(panel.start_button_text)

        titles = panel.kpi_titles
        self.kpi_devices.set_label(titles[0])
        self.kpi_tps.set_label(titles[1])
        self.kpi_progress.set_label(titles[2])
        self.kpi_inflight.set_label(titles[3])
        self._schedule_persist_state()

    def _sync_tree_selection(self, index: int) -> None:
        item = self._tool_tree_items.get(index)
        if item is not None and self.tool_tree.currentItem() is not item:
            self.tool_tree.blockSignals(True)
            self.tool_tree.setCurrentItem(item)
            self.tool_tree.blockSignals(False)

    def _switch_right_tab(self, index: int) -> None:
        if index < 0 or index >= self.right_stack.count():
            return
        self.right_stack.setCurrentIndex(index)
        for i, btn in enumerate(self._right_tab_buttons):
            active = i == index
            btn.setStyleSheet(_segmented_btn_qss(active))
            svg_name = self._RIGHT_TAB_META[i][1]
            apply_lucide_icon(btn, svg_name, "#2563eb" if active else "#64748b", 13)

    def _toggle_nav_cabin(self) -> None:
        """收起或展开左侧工具目录栏。"""
        if self._right_maximized:
            self._toggle_right_maximize()
        self._nav_collapsed = not self._nav_collapsed
        self.nav_cabin.setVisible(not self._nav_collapsed)
        self.btn_expand_nav.setVisible(self._nav_collapsed)

    def _toggle_right_cabin(self) -> None:
        """收起或展开右侧监控与战报窗口（专注填参时一键隐藏右栏）。"""
        if self._right_maximized:
            self._toggle_right_maximize()
        self._right_collapsed = not self._right_collapsed
        if self._right_collapsed:
            sizes = self.main_splitter.sizes()
            if sizes and sizes[2] > 0:
                self._saved_splitter_sizes = sizes
            self.right_cabin.setVisible(False)
            self.btn_expand_right.setVisible(True)
        else:
            self.right_cabin.setVisible(True)
            self.btn_expand_right.setVisible(False)
            self.main_splitter.setSizes(self._saved_splitter_sizes)

    def _toggle_right_maximize(self) -> None:
        """一键全屏展开右侧监控与战报，再点还原三栏状态。"""
        self._right_maximized = not self._right_maximized
        if self._right_maximized:
            self._pre_max_state = (self._nav_collapsed, self._right_collapsed, self.main_splitter.sizes())
            self.nav_cabin.setVisible(False)
            self.center_cabin.setVisible(False)
            self.right_cabin.setVisible(True)
            self.btn_max_right.setText("还原")
            apply_lucide_icon(self.btn_max_right, "minimize_2.svg", "#2563eb", 13)
            self.btn_collapse_right.setVisible(False)
        else:
            prev_nav, prev_right, prev_sizes = self._pre_max_state
            self._nav_collapsed = prev_nav
            self._right_collapsed = prev_right
            self.nav_cabin.setVisible(not prev_nav)
            self.btn_expand_nav.setVisible(prev_nav)
            self.center_cabin.setVisible(True)
            self.right_cabin.setVisible(not prev_right)
            self.btn_expand_right.setVisible(prev_right)
            self.btn_max_right.setText("全屏")
            apply_lucide_icon(self.btn_max_right, "expand_all.svg", "#475569", 13)
            self.btn_collapse_right.setVisible(True)
            if prev_sizes:
                self.main_splitter.setSizes(prev_sizes)

    def _reset_active_panel_params(self) -> None:
        """将当前工具面板全部参数重置为对应 YAML 配置文件中的最新值，并同步更新本地记忆。"""
        if self._task_process is not None and self._task_process.state() != QProcess.ProcessState.NotRunning:
            return
        self._restoring_state = True
        try:
            msg = self._active_panel().reset_to_config()
        finally:
            self._restoring_state = False
        self._save_persisted_state()
        self.lbl_run_state.setText("已重置")
        self._append_log(f"🔄 {msg}")

    # ------------------------------------------------------------------
    # 本地参数持久化记忆（写入 desktop_settings.json，绝不改写仓库 YAML）
    # ------------------------------------------------------------------
    def _schedule_persist_state(self) -> None:
        if not self._restoring_state:
            self._persist_timer.start()

    def _load_persisted_blob(self) -> Dict[str, Any]:
        if self._state_file:
            if os.path.isfile(self._state_file):
                try:
                    with open(self._state_file, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    return data if isinstance(data, dict) else {}
                except Exception:
                    return {}
            return {}
        if _DESKTOP_CONFIG is not None:
            saved = _DESKTOP_CONFIG.get("api", "stress_workbench", {})
            return saved if isinstance(saved, dict) else {}
        return {}

    def _on_save_params_clicked(self) -> None:
        """用户点击顶部【保存配置】按钮：立即持久化当前配置并给予绿色已保存反馈。"""
        ok = self._save_persisted_state()
        panel_name = self._active_panel().tool_short_label or self._active_panel().tool_name
        if ok:
            self.lbl_run_state.setText("已保存")
            self._append_log(f"💾 已持久化保存【{panel_name}】及全工作台本地记忆配置。")
            self.btn_save_params.setText("已保存")
            apply_lucide_icon(self.btn_save_params, "check.svg", "#047857", 13)
            QTimer.singleShot(1600, self._restore_save_button_label)
        else:
            show_app_message(self, "warning", "保存失败", "本地配置文件写入失败，请查看右侧日志定位原因。")

    def _restore_save_button_label(self) -> None:
        self.btn_save_params.setText("保存配置")
        apply_lucide_icon(self.btn_save_params, "save.svg", "#047857", 13)

    def _save_persisted_state(self) -> bool:
        if self._restoring_state:
            return False
        self._persist_timer.stop()
        panels_state: Dict[str, Any] = {}
        for panel in self._tool_panels:
            try:
                panels_state[panel.tool_id] = panel.export_state()
            except Exception as exc:
                self._append_log(f"⚠️ 导出面板 {panel.tool_id} 配置状态失败: {exc}")
                continue
        blob = {
            "active_tool_id": self._active_panel().tool_id if self._tool_panels else "",
            "panels": panels_state,
        }
        if self._state_file:
            try:
                os.makedirs(os.path.dirname(self._state_file) or ".", exist_ok=True)
                with open(self._state_file, "w", encoding="utf-8") as fh:
                    json.dump(blob, fh, ensure_ascii=False, indent=2)
                return True
            except Exception as exc:
                self._append_log(f"⚠️ 写入本地记忆文件失败: {exc}")
                return False
        if _DESKTOP_CONFIG is not None:
            try:
                _DESKTOP_CONFIG.set("api", "stress_workbench", blob)
                return True
            except Exception as exc:
                self._append_log(f"⚠️ 写入 desktop_settings.json 失败: {exc}")
                return False
        return False

    def _restore_persisted_state(self) -> None:
        blob = self._load_persisted_blob()
        panels_map = blob.get("panels") if isinstance(blob.get("panels"), dict) else {}
        saved_tool_id = str(blob.get("active_tool_id") or "").strip()
        target_idx = 0

        self._restoring_state = True
        try:
            for idx, panel in enumerate(self._tool_panels):
                if panel.tool_id == saved_tool_id:
                    target_idx = idx
                p_state = panels_map.get(panel.tool_id)
                if isinstance(p_state, dict) and p_state:
                    try:
                        panel.import_state(p_state)
                    except Exception:
                        pass
            self._switch_tool(target_idx)
        finally:
            self._restoring_state = False

    def _toggle_chart_visibility(self) -> None:
        visible = self.btn_toggle_chart.isChecked()
        self.tps_chart.setVisible(visible)
        apply_lucide_icon(self.btn_toggle_chart, "gauge.svg", "#2563eb" if visible else "#64748b", 13)

    def _get_workspace_root(self) -> str:
        root = SmartPathResolver.get_project_root()
        return root if root and os.path.isdir(root) else _PROJECT_ROOT

    @staticmethod
    def _prefer_console_python(py_exe: str) -> str:
        """Windows 下若定位到无控制台 pythonw.exe，优先替换为同级 python.exe 保障子进程管道输出完整。"""
        if sys.platform == "win32" and os.path.basename(py_exe).lower() == "pythonw.exe":
            console_py = os.path.join(os.path.dirname(py_exe), "python.exe")
            if os.path.isfile(console_py):
                return console_py
        return py_exe

    def _resolve_python_executable(self) -> Optional[str]:
        """定位可用 Python 解释器（严格调用 SmartPathResolver.discover_python_runtime）。"""
        if not getattr(sys, "frozen", False) and sys.executable and os.path.isfile(sys.executable):
            return self._prefer_console_python(sys.executable)
        try:
            rt = SmartPathResolver.discover_python_runtime()
            py_exe = rt.get("executable") if isinstance(rt, dict) else None
            if py_exe and os.path.isfile(py_exe):
                return self._prefer_console_python(py_exe)
        except Exception:
            pass
        for cmd in ("python", "python3"):
            found = shutil.which(cmd)
            if found and os.path.isfile(found) and "windowsapps" not in found.lower():
                return self._prefer_console_python(found)
        return None

    def _resolve_script_path(self, rel_path: str) -> str:
        return os.path.join(self._get_workspace_root(), rel_path)

    def _build_tool_launch_cmd(self, script_path: str, script_args: List[str]) -> Optional[Tuple[str, List[str]]]:
        """组装工具子进程启动命令：仅当冻结主程序内置 --internal-tool 时走自举，旧打包 exe 热加载源码时自动回退本机 Python。"""
        if getattr(sys, "frozen", False):
            if getattr(sys, "_SANTIAO_SUPPORTS_INTERNAL_TOOL", False):
                return sys.executable, ["--internal-tool", script_path, *script_args]
            py_exe = self._resolve_python_executable()
            if py_exe:
                return py_exe, ["-u", script_path, *script_args]
            return sys.executable, ["--internal-tool", script_path, *script_args]
        py_exe = self._resolve_python_executable()
        if not py_exe:
            return None
        return py_exe, ["-u", script_path, *script_args]

    def _build_process_env(self) -> QProcessEnvironment:
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf-8")
        env.insert("PYTHONUTF8", "1")
        env.insert("PYTHONUNBUFFERED", "1")
        ws_root = self._get_workspace_root()
        old_pp = env.value("PYTHONPATH", "")
        env.insert("PYTHONPATH", f"{ws_root}{os.pathsep}{old_pp}" if old_pp else ws_root)

        # 冻结态（macOS .app / Windows .exe）将内置 bin/ (adb) 前置注入 PATH；
        # 源码态仅追加至 PATH 末尾兜底，避免与本机正在运行的 Android SDK adb 版本互杀重启守护进程
        extra_path_dirs: List[str] = []
        ws_bin = os.path.join(ws_root, "bin")
        if os.path.isdir(ws_bin):
            extra_path_dirs.append(ws_bin)
        try:
            toolchain = SmartPathResolver.discover_mobile_toolchain()
            adb_bin = toolchain.get("adb") if isinstance(toolchain, dict) else None
            if adb_bin and os.path.isfile(adb_bin):
                adb_dir = os.path.dirname(os.path.abspath(adb_bin))
                if adb_dir not in extra_path_dirs:
                    extra_path_dirs.append(adb_dir)
        except Exception:
            pass
        if sys.platform != "win32":
            for posix_bin in ("/opt/homebrew/bin", "/usr/local/bin"):
                if os.path.isdir(posix_bin) and posix_bin not in extra_path_dirs:
                    extra_path_dirs.append(posix_bin)
        if extra_path_dirs:
            old_path = env.value("PATH", "")
            extra_str = os.pathsep.join(extra_path_dirs)
            if getattr(sys, "frozen", False):
                env.insert("PATH", f"{extra_str}{os.pathsep}{old_path}" if old_path else extra_str)
            else:
                env.insert("PATH", f"{old_path}{os.pathsep}{extra_str}" if old_path else extra_str)
        return env

    # ------------------------------------------------------------------
    # 设备与目标探测
    # ------------------------------------------------------------------
    def _cleanup_temp_discover_file(self) -> None:
        if self._temp_discover_file:
            try:
                if os.path.isfile(self._temp_discover_file):
                    os.remove(self._temp_discover_file)
            except Exception:
                pass
            self._temp_discover_file = None

    def _discover_active_tool(self) -> None:
        if self._discover_process is not None and self._discover_process.state() != QProcess.ProcessState.NotRunning:
            return
        panel = self._active_panel()
        script_path = self._resolve_script_path(panel.script_rel_path)
        if not os.path.isfile(script_path):
            show_app_message(self, "error", "缺少执行脚本", f"未找到 {script_path}")
            return

        self._cleanup_temp_discover_file()
        discover_args = list(panel.build_discover_args())
        try:
            fd, tmp_discover_path = tempfile.mkstemp(prefix=f"st_discover_{panel.tool_id}_", suffix=".json")
            os.close(fd)
            self._temp_discover_file = tmp_discover_path
            discover_args.extend(["--discover-out", tmp_discover_path])
        except Exception:
            self._temp_discover_file = None

        launch_cmd = self._build_tool_launch_cmd(script_path, discover_args)
        if not launch_cmd:
            self._cleanup_temp_discover_file()
            show_app_message(self, "warning", "未找到 Python 解释器", "无法定位可用的 Python 环境，请先在【环境诊断】页面检查。")
            return

        self._discover_tool_index = self._active_tool_index
        if self._discover_spinner is not None:
            self._discover_spinner.start(loading_text="探测中...")
        else:
            self.btn_discover.setEnabled(False)
            self.btn_discover.setText("探测中...")
        self.kpi_devices.set_metric("探测中...", f"{panel.tool_short_label} 探测中", "#2563eb")
        self._discover_buf = ""

        proc = QProcess(self)
        proc.setProcessEnvironment(self._build_process_env())
        proc.setWorkingDirectory(self._get_workspace_root())
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(self._on_discover_output)
        proc.finished.connect(self._on_discover_finished)
        self._discover_process = proc

        prog, args = launch_cmd
        self._discover_launch_label = os.path.basename(prog)
        proc.start(prog, args)

    def _on_discover_output(self) -> None:
        if not self._discover_process:
            return
        chunk = bytes(self._discover_process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._discover_buf += chunk

    def _on_discover_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        # 进程结束时强制排空管道中可能尚未触发 readyRead 的尾部字节，避免单行快退出丢快照
        self._on_discover_output()
        proc_err = self._discover_process.errorString() if self._discover_process is not None else ""

        panel_idx = self._discover_tool_index if self._discover_tool_index is not None else self._active_tool_index
        panel = self._tool_panels[panel_idx]
        if self._discover_spinner is not None:
            self._discover_spinner.stop(restore_text=False, min_duration_ms=200)
        self.btn_discover.setEnabled(True)
        self.btn_discover.setText(self._active_panel().discover_button_text)

        snap: Optional[Dict[str, Any]] = None
        # 优先读取原子落盘的快照文件（免疫 Windows GUI 子系统无控制台 stdout 吞输出），再兜底解析 stdout 协议行
        if self._temp_discover_file and os.path.isfile(self._temp_discover_file):
            try:
                with open(self._temp_discover_file, "r", encoding="utf-8") as fh:
                    raw_file = fh.read().strip()
                if raw_file:
                    parsed = json.loads(raw_file)
                    if isinstance(parsed, dict):
                        snap = parsed
            except Exception:
                snap = None
        self._cleanup_temp_discover_file()

        if snap is None:
            for line in self._discover_buf.splitlines():
                s = line.strip()
                if s.startswith(_DISCOVER_LINE_PREFIX):
                    try:
                        parsed = json.loads(s[len(_DISCOVER_LINE_PREFIX):])
                        if isinstance(parsed, dict):
                            snap = parsed
                    except Exception:
                        snap = None

        if snap is None:
            self.kpi_devices.set_metric("探测失败", "未获取设备快照", "#dc2626")
            runner_tag = f", runner={self._discover_launch_label}" if self._discover_launch_label else ""
            err_detail = (
                f" (exit_code={exit_code}, status={exit_status.name}{runner_tag}"
                + (f", err={proc_err}" if proc_err and proc_err != "Unknown error" else "")
                + ")"
            )
            self._append_log(f"⚠️ 设备与目标探测未返回有效快照{err_detail}，请确认 ADB 正常连接。")
            if self._discover_buf.strip():
                self._append_log(self._discover_buf.strip()[-600:])
        else:
            val, sub, color = panel.on_discover_result(snap)
            self.kpi_devices.set_metric(val, sub, color)
            # 一次探测作用于整个压测与造数板块，自动同步在线设备至其余全部工具面板
            for idx, other_panel in enumerate(self._tool_panels):
                if idx != panel_idx:
                    try:
                        other_panel.sync_shared_devices(snap)
                    except Exception:
                        pass

        if self._discover_process is not None:
            self._discover_process.deleteLater()
            self._discover_process = None
        self._discover_tool_index = None

    # ------------------------------------------------------------------
    # 启动与停止任务
    # ------------------------------------------------------------------
    def _start_task(self) -> None:
        if self._task_process is not None and self._task_process.state() != QProcess.ProcessState.NotRunning:
            return

        panel = self._active_panel()
        script_path = self._resolve_script_path(panel.script_rel_path)
        if not os.path.isfile(script_path):
            show_app_message(self, "error", "缺少执行脚本", f"未找到 {script_path}")
            return

        task_cfg = panel.build_task_config()
        if task_cfg is None:
            return
        # macOS 只读卷/无权限应用目录下自动将默认导库/注包输出指向可写工作区
        if (
            panel.tool_id in ("im_db_export", "apk_gadget")
            and not str(task_cfg.get("output_dir") or "").strip()
            and os.path.abspath(_WRITABLE_ROOT) != os.path.abspath(self._get_workspace_root())
        ):
            sub_dir = "local_databases" if panel.tool_id == "im_db_export" else os.path.join("outputs", "gadget_apks")
            task_cfg["output_dir"] = os.path.join(_WRITABLE_ROOT, sub_dir)
        self._save_persisted_state()

        self._cleanup_temp_task_file()
        try:
            fd, tmp_path = tempfile.mkstemp(prefix=f"st_{panel.tool_id}_", suffix=".json")
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(task_cfg, fh, ensure_ascii=False, indent=2)
            self._temp_task_file = tmp_path
        except Exception as exc:
            show_app_message(self, "error", "写入临时配置失败", str(exc))
            return

        launch_cmd = self._build_tool_launch_cmd(script_path, ["--task-json", tmp_path])
        if not launch_cmd:
            self._cleanup_temp_task_file()
            show_app_message(self, "warning", "未找到 Python 解释器", "无法定位可用的 Python 环境，请先在【环境诊断】页面检查。")
            return

        if self._right_collapsed:
            self._toggle_right_cabin()

        self._running_tool_index = self._active_tool_index
        self._pending_archive_summary = None
        self._stdout_buf = ""
        self._clear_logs()
        self._set_running_ui(True)
        self._switch_right_tab(0)

        unit_map = {"im_group": "群/秒", "im_db_export": "MB/s", "apk_gadget": "项/秒"}
        unit = unit_map.get(panel.tool_id, "msg/s")
        self.tps_chart.reset(unit=unit, title=f"{panel.tool_short_label} · 实时吞吐走势")

        self.kpi_tps.set_metric(f"0.0 {unit}", "通道挂接中", "#2563eb")
        self.kpi_progress.set_metric("0 / 0", "准备中...", "#059669")
        self.kpi_inflight.set_metric("0 / 0.0s", "第 1 轮", "#d97706")
        self._append_log(panel.format_start_banner(task_cfg).lstrip("\n"))

        proc = QProcess(self)
        proc.setProcessEnvironment(self._build_process_env())
        proc.setWorkingDirectory(self._get_workspace_root())
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(self._on_process_output)
        proc.finished.connect(self._on_process_finished)
        self._task_process = proc

        prog, args = launch_cmd
        proc.start(prog, args)

    def _stop_task(self) -> None:
        if not self._task_process or self._task_process.state() == QProcess.ProcessState.NotRunning:
            return
        self._append_log("\n🛑 正在中止压测/造数子进程，释放协议连接...")
        self.lbl_run_state.setText("正在停止...")
        self.btn_stop.setEnabled(False)
        proc = self._task_process
        proc.terminate()
        QTimer.singleShot(
            2000,
            lambda p=proc: p.kill() if p and p.state() != QProcess.ProcessState.NotRunning else None,
        )

    def _set_running_ui(self, running: bool) -> None:
        self.btn_start.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self.btn_reset_params.setEnabled(not running)
        self.btn_discover.setEnabled(not running)
        self.tool_tree.setEnabled(not running)
        self.edit_tool_search.setEnabled(not running)
        self.lbl_run_state.setText("运行中..." if running else "就绪")
        self.lbl_run_state.setStyleSheet(
            f"color: {'#2563eb' if running else '#64748b'}; font-size: 11px; "
            "font-weight: 700; background: transparent; border: none;"
        )

    # ------------------------------------------------------------------
    # 实时流解析（__IM_METRICS__ / __IM_SUMMARY__ / 普通日志）
    # ------------------------------------------------------------------
    def _on_process_output(self) -> None:
        if not self._task_process:
            return
        chunk = bytes(self._task_process.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._stdout_buf += chunk
        while "\n" in self._stdout_buf:
            line, self._stdout_buf = self._stdout_buf.split("\n", 1)
            self._handle_output_line(line.rstrip("\r"))

    def _handle_output_line(self, line: str) -> None:
        if line.startswith(_METRICS_LINE_PREFIX):
            try:
                data = json.loads(line[len(_METRICS_LINE_PREFIX):])
                self._apply_live_metrics(data)
            except Exception:
                pass
            return

        if line.startswith(_SUMMARY_LINE_PREFIX):
            try:
                summary = json.loads(line[len(_SUMMARY_LINE_PREFIX):])
                if isinstance(summary, dict):
                    self._pending_archive_summary = summary
                    self._render_summary_tab(summary)
            except Exception:
                pass
            return

        if line.strip():
            self._append_log(line)

    def _apply_live_metrics(self, data: Dict[str, Any]) -> None:
        ready = int(data.get("ready_devices", 0))
        total_dev = max(1, int(data.get("total_devices", 1)))
        tps = float(data.get("tps", 0.0))
        success = int(data.get("success", 0))
        total = int(data.get("total", 0))
        fail = int(data.get("fail", 0))
        retried = int(data.get("retried", 0))
        inflight = int(data.get("inflight", 0))
        rnd = int(data.get("round", 1))
        elapsed = float(data.get("elapsed", 0.0))

        tool_idx = self._running_tool_index if self._running_tool_index is not None else self._active_tool_index
        cur_tid = self._tool_panels[tool_idx].tool_id
        rate_unit = {"im_group": "群/秒", "im_db_export": "MB/s", "apk_gadget": "项/秒"}.get(cur_tid, "msg/s")

        self.kpi_devices.set_metric(
            f"{ready}/{total_dev} 就绪",
            "通道在线" if ready > 0 else "等待就绪",
            "#059669" if ready > 0 else "#d97706",
        )
        self.kpi_tps.set_metric(f"{tps:,.1f} {rate_unit}", f"第 {rnd} 轮", "#2563eb")
        pct = (success / total * 100.0) if total > 0 else 0.0
        self.kpi_progress.set_metric(
            f"{success:,}/{total:,}",
            f"{pct:.0f}% · 失败{fail} · 重试{retried}",
            "#059669" if fail == 0 else "#dc2626",
        )
        self.kpi_inflight.set_metric(
            f"{inflight} / {elapsed:.1f}s",
            f"第 {rnd} 轮",
            "#d97706" if inflight > 30 else "#0f172a",
        )
        if tps > 0 or elapsed > 0:
            self.tps_chart.push_point(tps)

    def _on_process_finished(self, exit_code: int, exit_status: QProcess.ExitStatus) -> None:
        self._on_process_output()
        if self._stdout_buf.strip():
            for remain in self._stdout_buf.splitlines():
                self._handle_output_line(remain.rstrip("\r"))
            self._stdout_buf = ""

        self._set_running_ui(False)
        self._cleanup_temp_task_file()

        if exit_status == QProcess.ExitStatus.CrashExit:
            self._append_log("🛑 任务已被强制中止。")
            self.lbl_run_state.setText("已中止")
        elif exit_code == 0:
            self._append_log("✅ 任务执行完成，底层协议通道已安全释放。")
            self.lbl_run_state.setText("已完成")
        else:
            self._append_log(f"❌ 任务异常退出 (exit_code={exit_code})，请查看上方日志定位原因。")
            self.lbl_run_state.setText(f"异常 ({exit_code})")

        if self._pending_archive_summary is not None:
            try:
                rec_id, _ = save_stress_record(self._reports_dir, self._pending_archive_summary)
                self._append_log(f"📦 已自动归档结构化战报至历史记录 ({rec_id})")
                self._refresh_history_table()
                self._switch_right_tab(1)
            except Exception as exc:
                self._append_log(f"⚠️ 归档历史战报失败: {exc}")
            self._pending_archive_summary = None

        if self._task_process is not None:
            self._task_process.deleteLater()
            self._task_process = None
        self._running_tool_index = None

    # ------------------------------------------------------------------
    # 结果明细渲染与导出
    # ------------------------------------------------------------------
    def _render_summary_tab(self, summary: Dict[str, Any]) -> None:
        self._current_summary = summary
        self.result_state_stack.setCurrentIndex(1)

        status = str(summary.get("status") or "passed").lower()
        headline = str(summary.get("headline") or "任务已完成")
        style_map = {
            "passed": ("#059669", "#ecfdf5", "#a7f3d0", "验收通过"),
            "partial": ("#d97706", "#fffbeb", "#fde68a", "部分失败"),
            "failed": ("#dc2626", "#fef2f2", "#fecaca", "执行失败"),
        }
        fg, bg, bd, badge_txt = style_map.get(status, style_map["passed"])
        self.result_banner.setStyleSheet(
            f"QFrame#resultBanner {{ background-color: {bg}; border: 1px solid {bd}; border-radius: 8px; }}"
        )
        self.lbl_res_badge.setText(badge_txt)
        self.lbl_res_badge.setStyleSheet(
            f"background-color: {fg}; color: #ffffff; border-radius: 10px; "
            "padding: 2px 10px; font-size: 11px; font-weight: 800;"
        )
        self.lbl_res_headline.setText(headline)
        self.lbl_res_headline.setStyleSheet(f"color: {fg}; font-size: 12px; font-weight: 700;")

        metrics = summary.get("metrics") or []
        for idx, (lbl_n, lbl_v) in enumerate(self._summary_metric_cards):
            if idx < len(metrics):
                lbl_n.setText(str(metrics[idx].get("label", "-")))
                lbl_v.setText(str(metrics[idx].get("value", "-")))
            else:
                lbl_n.setText("-")
                lbl_v.setText("-")

        tool_id = str(summary.get("tool_id") or "")
        unit = {"im_group": "群/秒", "im_db_export": "MB/s", "apk_gadget": "项/秒"}.get(tool_id, "msg/s")
        tps_series = summary.get("tps_series") or []
        if tps_series:
            self.tps_chart.set_series(
                tps_series,
                unit=unit,
                title=f"{summary.get('tool_name', '压测')} · 吞吐走势 ({summary.get('finished_at', '')})",
            )

        columns = [str(c) for c in (summary.get("columns") or [])]
        rows = summary.get("rows") or []
        self.result_table.setSortingEnabled(False)
        self.result_table.clear()
        self.result_table.setColumnCount(len(columns))
        self.result_table.setHorizontalHeaderLabels(columns)
        self.result_table.setRowCount(len(rows))
        for r_idx, row in enumerate(rows):
            for c_idx, cell in enumerate(row):
                text = str(cell)
                item = QTableWidgetItem(text)
                if text in ("通过", "成功"):
                    item.setForeground(QColor("#059669"))
                elif "失败" in text or "缺" in text:
                    item.setForeground(QColor("#dc2626"))
                self.result_table.setItem(r_idx, c_idx, item)
        self.result_table.setSortingEnabled(True)

        has_data = bool(summary)
        self.btn_export_html.setEnabled(has_data)
        self.btn_export_csv.setEnabled(has_data and bool(columns))
        self.btn_copy_md.setEnabled(has_data)
        self.btn_copy_yaml.setVisible(bool(str(summary.get("yaml_snippet") or "").strip()))
        out_dir = str(summary.get("output_dir") or "").strip()
        self.btn_open_out_dir.setVisible(bool(out_dir and os.path.isdir(out_dir)))

    def _export_html_report(self) -> None:
        if not self._current_summary:
            return
        ts = time.strftime("%Y%m%d_%H%M%S")
        tool_id = str(self._current_summary.get("tool_id") or "stress")
        default_path = os.path.join(self._reports_dir, f"stress_report_{tool_id}_{ts}.html")
        fp, _ = QFileDialog.getSaveFileName(self, "导出独立 HTML 战报", default_path, "HTML 文件 (*.html)")
        if not fp:
            return
        try:
            os.makedirs(os.path.dirname(fp) or self._reports_dir, exist_ok=True)
            with open(fp, "w", encoding="utf-8") as fh:
                fh.write(build_html_report(self._current_summary))
            show_app_message(self, "info", "导出成功", f"HTML 战报已保存至：\n{fp}")
        except Exception as exc:
            show_app_message(self, "error", "导出失败", str(exc))

    def _export_csv_report(self) -> None:
        if not self._current_summary:
            return
        ts = time.strftime("%Y%m%d_%H%M%S")
        tool_id = str(self._current_summary.get("tool_id") or "stress")
        default_path = os.path.join(self._reports_dir, f"stress_detail_{tool_id}_{ts}.csv")
        fp, _ = QFileDialog.getSaveFileName(self, "导出 CSV 明细表", default_path, "CSV 文件 (*.csv)")
        if not fp:
            return
        try:
            os.makedirs(os.path.dirname(fp) or self._reports_dir, exist_ok=True)
            export_csv_report(self._current_summary, fp)
            show_app_message(self, "info", "导出成功", f"CSV 明细已保存至：\n{fp}")
        except Exception as exc:
            show_app_message(self, "error", "导出失败", str(exc))

    def _copy_markdown_report(self) -> None:
        if not self._current_summary:
            return
        md = build_markdown_summary(self._current_summary)
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(md)
        show_app_message(self, "info", "已复制 Markdown 战报", "可直接粘贴至群聊 / 飞书 / 钉钉进行汇报。")

    def _copy_yaml_snippet(self) -> None:
        if not self._current_summary:
            return
        snippet = str(self._current_summary.get("yaml_snippet") or "").strip()
        if not snippet:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(snippet)
        show_app_message(self, "info", "已复制 YAML 配置", "可直接粘贴至 config/im_targets.yaml 的 static_targets 或专属群配置中。")

    def _open_output_dir(self) -> None:
        if not self._current_summary:
            return
        out_dir = str(self._current_summary.get("output_dir") or "").strip()
        if out_dir and os.path.isdir(out_dir):
            QDesktopServices.openUrl(QUrl.fromLocalFile(out_dir))
        else:
            show_app_message(self, "warning", "目录不存在", f"未找到导出目录：{out_dir or '未知'}")

    # ------------------------------------------------------------------
    # 历史战报卡片流管理与基线对比
    # ------------------------------------------------------------------
    def _refresh_history_table(self) -> None:
        self._history_records = list_stress_records(self._reports_dir, limit=60)
        count = len(self._history_records)
        self.history_state_stack.setCurrentIndex(1 if count > 0 else 0)
        if len(self._right_tab_buttons) >= 3:
            self._right_tab_buttons[2].setText(f"历史战报 ({count})" if count > 0 else "历史战报")

        # 清理旧卡片
        for old_card in self._history_cards:
            self.history_cards_layout.removeWidget(old_card)
            old_card.deleteLater()
        self._history_cards.clear()

        cur_rid = str(self._current_summary.get("record_id") or "") if self._current_summary else ""
        for rec in self._history_records:
            card = StressHistoryCard(rec, parent=self.history_list_container)
            if cur_rid and str(rec.get("record_id") or "") == cur_rid:
                card.set_active(True)
            card.replay_requested.connect(self._on_history_card_replayed)
            card.delete_requested.connect(self._delete_single_history)
            card.check_changed.connect(self._sync_history_selection_state)
            self.history_cards_layout.addWidget(card)
            self._history_cards.append(card)

        self._sync_history_selection_state()
        self.btn_hist_delete.setEnabled(count > 0)
        self.lbl_hist_count.setText(f"共 {count} 条 · 点击卡片回放详情")

    def _on_history_card_replayed(self, record: Dict[str, Any]) -> None:
        target_rid = str(record.get("record_id") or "")
        for card in self._history_cards:
            card.set_active(bool(target_rid and str(card.record.get("record_id") or "") == target_rid))
        self._render_summary_tab(record)
        self._switch_right_tab(1)

    def _delete_single_history(self, record_id: str) -> None:
        if record_id and delete_stress_record(self._reports_dir, record_id):
            self._refresh_history_table()
            self._append_log(f"🗑️ 已删除历史战报 ({record_id})。")

    def _get_checked_history_indices(self) -> List[int]:
        return [idx for idx, card in enumerate(self._history_cards) if card.is_checked()]

    def _sync_history_selection_state(self) -> None:
        cnt = len(self._get_checked_history_indices())
        self.btn_hist_compare.setText(f"基线对比 ({cnt}/2)")
        if cnt == 2:
            self.btn_hist_compare.setStyleSheet(self._hist_btn_primary_qss)
            apply_lucide_icon(self.btn_hist_compare, "list_checks.svg", "#ffffff", 13)
        else:
            self.btn_hist_compare.setStyleSheet(self._hist_btn_default_qss)
            apply_lucide_icon(self.btn_hist_compare, "list_checks.svg", "#2563eb", 13)

    def _compare_selected_history(self) -> None:
        checked = self._get_checked_history_indices()
        if len(checked) != 2:
            show_app_message(self, "warning", "请勾选 2 条战报", "请勾选 2 张历史战报卡片后再执行基线对比。")
            return
        older_rec = self._history_records[max(checked)]
        newer_rec = self._history_records[min(checked)]
        diff_text = compare_records(older_rec, newer_rec)
        show_app_message(self, "info", "历史战报基线对比", diff_text)

    def _delete_all_history(self) -> None:
        all_records = list_stress_records(self._reports_dir, limit=10000)
        if not all_records:
            show_app_message(self, "info", "暂无记录", "当前没有可清空的历史战报记录。")
            return
        total = len(all_records)
        if not show_app_message(
            self,
            "warning_confirm",
            "确认全部删除",
            f"确定要一键清空全部 {total} 条历史战报记录吗？此操作不可恢复。",
            ["确认清空", "取消"],
        ):
            return
        deleted = 0
        for rec in all_records:
            rec_id = str(rec.get("record_id") or "")
            if rec_id and delete_stress_record(self._reports_dir, rec_id):
                deleted += 1
        self._refresh_history_table()
        self._append_log(f"🗑️ 已一键清空全部 {deleted} 条历史战报。")

    # ------------------------------------------------------------------
    # 日志操作与资源清理
    # ------------------------------------------------------------------
    def _is_warn_or_error(self, text: str) -> bool:
        return classify_log_level(text) in ("error", "warning")

    def _append_log(self, text: str) -> None:
        clean_text = _ANSI_ESCAPE_RE.sub("", text)
        self._raw_log_lines.append(clean_text)
        if len(self._raw_log_lines) > 4000:
            self._raw_log_lines = self._raw_log_lines[-3000:]
        if self.chk_only_warn.isChecked() and not self._is_warn_or_error(clean_text):
            return
        self.log_viewer.appendPlainText(clean_text)
        if self.chk_auto_scroll.isChecked():
            sb = self.log_viewer.verticalScrollBar()
            if sb is not None:
                sb.setValue(sb.maximum())

    def _rerender_log_view(self) -> None:
        only_warn = self.chk_only_warn.isChecked()
        lines = (
            [ln for ln in self._raw_log_lines if self._is_warn_or_error(ln)]
            if only_warn
            else self._raw_log_lines
        )
        self.log_viewer.setPlainText("\n".join(lines))
        if self.chk_auto_scroll.isChecked():
            sb = self.log_viewer.verticalScrollBar()
            if sb is not None:
                sb.setValue(sb.maximum())

    def _copy_logs(self) -> None:
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.log_viewer.toPlainText())

    def _clear_logs(self) -> None:
        self._raw_log_lines.clear()
        self.log_viewer.clear()

    def _cleanup_temp_task_file(self) -> None:
        if self._temp_task_file and os.path.exists(self._temp_task_file):
            try:
                os.remove(self._temp_task_file)
            except OSError:
                pass
        self._temp_task_file = None

    def shutdown(self) -> None:
        """主窗口关闭时保存本地记忆参数并清理所有子进程与临时任务文件。"""
        self._save_persisted_state()
        if self._discover_spinner is not None and self._discover_spinner.is_spinning:
            self._discover_spinner.stop(restore_text=False, min_duration_ms=0)
        for proc_attr in ("_task_process", "_discover_process"):
            proc: Optional[QProcess] = getattr(self, proc_attr, None)
            if proc is not None and proc.state() != QProcess.ProcessState.NotRunning:
                proc.terminate()
                if not proc.waitForFinished(1200):
                    proc.kill()
                    proc.waitForFinished(800)
            setattr(self, proc_attr, None)
        self._cleanup_temp_task_file()
        self._cleanup_temp_discover_file()
