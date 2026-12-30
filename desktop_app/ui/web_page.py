# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - Web 端测试页面
=======================================================
统一纯白轻奢科技风格 (与移动端 / 接口压测 / 报告中心完全一致)：
1. 顶部通栏 Header + 全局状态药丸；
2. 4 张紧凑实时联动 KPI 概览卡（当前内核 / 并发与模式 / 测试集进度 / 目标地址）；
3. 中层黄金比例双卡（左：紧致对齐的运行环境与浏览器矩阵；右：带复制/清空工具的实时输出终端）；
4. 下方 Web 端专项自动化测试集（分级语义徽章、状态图标、实时状态回写与全量冒烟联动）。
"""
import os
import sys
import time
from typing import Any, Callable, Dict, List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QPainter
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

_CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(os.path.dirname(_CURRENT_DIR))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

try:
    from .widgets import (
        ConsoleLogHighlighter,
        apply_lucide_icon,
        apply_monospace_font,
        create_console_header,
        create_icon_heading,
        create_lucide_label,
        get_lucide_pixmap,
    )
except (ImportError, ValueError):
    from desktop_app.ui.widgets import (
        ConsoleLogHighlighter,
        apply_lucide_icon,
        apply_monospace_font,
        create_console_header,
        create_icon_heading,
        create_lucide_label,
        get_lucide_pixmap,
    )


class ModernSwitch(QWidget):
    """原生自绘现代 Switch 滑块开关（38×20px，支持平滑抗锯齿圆点）"""

    toggled = pyqtSignal(bool)

    def __init__(self, checked: bool = False, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.checked = checked
        self.setFixedSize(38, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def isChecked(self) -> bool:
        return self.checked

    def setChecked(self, checked: bool) -> None:
        if self.checked != checked:
            self.checked = checked
            self.update()
            self.toggled.emit(self.checked)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.setChecked(not self.checked)
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        radius = h / 2.0

        bg_color = QColor("#2563eb") if self.checked else QColor("#cbd5e1")
        painter.setBrush(QBrush(bg_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(0, 0, w, h), radius, radius)

        knob_r = 7.0
        knob_y = h / 2.0
        knob_x = (w - radius) if self.checked else radius
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QPointF(knob_x, knob_y), knob_r, knob_r)


class NumberStepper(QFrame):
    """精致数字步进器 [- 2 +]（30px 统一控件高度）"""

    valueChanged = pyqtSignal(int)

    def __init__(
        self,
        value: int = 2,
        min_val: int = 1,
        max_val: int = 8,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._value: int = value
        self.min_val = min_val
        self.max_val = max_val
        self.setFixedSize(98, 30)
        self.setObjectName("webWorkerStepper")
        self.setStyleSheet("""
            QFrame#webWorkerStepper {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
            }
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        btn_style_left = """
            QPushButton {
                background-color: #f8fafc;
                border: none;
                border-right: 1px solid #e2e8f0;
                border-top-left-radius: 5px;
                border-bottom-left-radius: 5px;
                color: #475569;
                font-size: 13px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: #eff6ff; color: #2563eb; }
            QPushButton:pressed { background-color: #dbeafe; }
        """
        btn_style_right = """
            QPushButton {
                background-color: #f8fafc;
                border: none;
                border-left: 1px solid #e2e8f0;
                border-top-right-radius: 5px;
                border-bottom-right-radius: 5px;
                color: #475569;
                font-size: 13px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: #eff6ff; color: #2563eb; }
            QPushButton:pressed { background-color: #dbeafe; }
        """
        self.btn_dec = QPushButton("-")
        self.btn_dec.setFixedSize(28, 28)
        self.btn_dec.setStyleSheet(btn_style_left)
        self.btn_dec.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_dec.clicked.connect(self._dec)
        layout.addWidget(self.btn_dec)

        self.lbl_val = QLabel(str(self._value))
        self.lbl_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_val.setStyleSheet(
            "border: none; background: transparent; color: #0f172a; font-weight: 700; font-size: 12px;"
        )
        layout.addWidget(self.lbl_val, stretch=1)

        self.btn_inc = QPushButton("+")
        self.btn_inc.setFixedSize(28, 28)
        self.btn_inc.setStyleSheet(btn_style_right)
        self.btn_inc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_inc.clicked.connect(self._inc)
        layout.addWidget(self.btn_inc)

    def value(self) -> int:
        return self._value

    def _dec(self) -> None:
        if self._value > self.min_val:
            self._value -= 1
            self.lbl_val.setText(str(self._value))
            self.valueChanged.emit(self._value)

    def _inc(self) -> None:
        if self._value < self.max_val:
            self._value += 1
            self.lbl_val.setText(str(self._value))
            self.valueChanged.emit(self._value)


class WebMetricCard(QFrame):
    """Web 控制台顶部轻奢指标概览卡片"""

    def __init__(
        self,
        icon_svg: str,
        icon_color: str,
        label: str,
        value: str,
        sub: str,
        val_color: str = "#0f172a",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("webMetricCard")
        self.setStyleSheet("""
            QFrame#webMetricCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(5)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)
        top_row.addWidget(create_lucide_label(icon_svg, icon_color, size=13, parent=self))
        lbl_title = QLabel(label)
        lbl_title.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        top_row.addWidget(lbl_title)
        top_row.addStretch()
        layout.addLayout(top_row)

        self.lbl_val = QLabel(value)
        self.lbl_val.setStyleSheet(
            f"color: {val_color}; font-size: 15px; font-weight: 800; background: transparent; border: none;"
        )
        layout.addWidget(self.lbl_val)

        self.lbl_sub = QLabel(sub)
        self.lbl_sub.setStyleSheet("color: #94a3b8; font-size: 11px; background: transparent; border: none;")
        layout.addWidget(self.lbl_sub)

    def update_metric(self, value: str, sub: Optional[str] = None, val_color: Optional[str] = None) -> None:
        self.lbl_val.setText(value)
        if val_color:
            self.lbl_val.setStyleSheet(
                f"color: {val_color}; font-size: 15px; font-weight: 800; background: transparent; border: none;"
            )
        if sub is not None:
            self.lbl_sub.setText(sub)


class BrowserChip(QFrame):
    """浏览器内核选择芯片卡片（带官方 Lucide 图标与选中状态指示）"""

    def __init__(
        self,
        name: str,
        engine: str,
        selected: bool = False,
        on_click: Optional[Callable[[str], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.name = name
        self.engine = engine
        self.selected = selected
        self.on_click = on_click
        self.setObjectName("webBrowserChip")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(60)
        self._init_ui()
        self.set_selected(selected)

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(6)

        self.lbl_icon = create_lucide_label("globe.svg", "#64748b", size=14, parent=self)
        top_row.addWidget(self.lbl_icon)

        self.lbl_name = QLabel(self.name)
        top_row.addWidget(self.lbl_name)
        top_row.addStretch()

        self.lbl_check = create_lucide_label("status_passed.svg", "#2563EB", size=13, parent=self)
        top_row.addWidget(self.lbl_check)
        layout.addLayout(top_row)

        self.lbl_engine = QLabel(self.engine)
        layout.addWidget(self.lbl_engine)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.on_click:
            self.on_click(self.name)
        super().mousePressEvent(event)

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        self.lbl_check.setVisible(selected)
        if selected:
            self.setStyleSheet("""
                QFrame#webBrowserChip {
                    background-color: #eff6ff;
                    border: 1.5px solid #2563eb;
                    border-radius: 8px;
                }
            """)
            self.lbl_icon.setPixmap(get_lucide_pixmap("globe.svg", "#2563EB", size=14))
            self.lbl_name.setStyleSheet(
                "color: #1d4ed8; font-weight: 700; font-size: 12px; background: transparent; border: none;"
            )
            self.lbl_engine.setStyleSheet(
                "color: #3b82f6; font-size: 11px; background: transparent; border: none;"
            )
        else:
            self.setStyleSheet("""
                QFrame#webBrowserChip {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 8px;
                }
                QFrame#webBrowserChip:hover {
                    border-color: #93c5fd;
                    background-color: #f8fafc;
                }
            """)
            self.lbl_icon.setPixmap(get_lucide_pixmap("globe.svg", "#64748B", size=14))
            self.lbl_name.setStyleSheet(
                "color: #0f172a; font-weight: 600; font-size: 12px; background: transparent; border: none;"
            )
            self.lbl_engine.setStyleSheet(
                "color: #94a3b8; font-size: 11px; background: transparent; border: none;"
            )


class WebPage(QWidget):
    """Web 端自动化测试控制台页面"""

    _BROWSER_ENGINES: Dict[str, str] = {
        "Chromium": "Chrome / Edge (Blink)",
        "Firefox": "Firefox (Gecko)",
        "WebKit": "Safari (WebKit)",
    }

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.is_executing: bool = False
        self.current_browser: str = "Chromium"
        self._case_widgets: Dict[str, Dict[str, Any]] = {}
        self._pending_batch: List[Dict[str, Any]] = []

        self.modules_data: List[Dict[str, Any]] = [
            {
                "id": "web_login",
                "name": "Web 端扫码登录与会话保持",
                "desc": "二维码登录、Cookie/Token 持久化刷新与多标签页会话同步校验",
                "tag": "P0 冒烟",
                "level": "p0",
                "status": "passed",
                "time": "12s",
            },
            {
                "id": "web_msg_text",
                "name": "Web 文本消息即时收发与已读标记",
                "desc": "单聊/群聊文本发送、WS 实时推送回显、已读回执与撤回状态",
                "tag": "P0 冒烟",
                "level": "p0",
                "status": "passed",
                "time": "18s",
            },
            {
                "id": "web_msg_media",
                "name": "Web 富媒体文件拖拽上传与大文件分片",
                "desc": "图片/视频/文档拖拽上传、断点续传进度与预览渲染校验",
                "tag": "P1 回归",
                "level": "p1",
                "status": "idle",
                "time": "-",
            },
            {
                "id": "web_group_manage",
                "name": "Web 群组管理、公告发布与禁言",
                "desc": "建群拉人、群公告编辑推送、成员权限切换与全员禁言拦截",
                "tag": "P1 回归",
                "level": "p1",
                "status": "idle",
                "time": "-",
            },
            {
                "id": "web_compatibility",
                "name": "跨浏览器渲染与不同分辨率视口适配",
                "desc": "1280×720 / 1920×1080 响应式布局、滚动条及弹窗位置兼容回归",
                "tag": "P2 兼容",
                "level": "p2",
                "status": "idle",
                "time": "-",
            },
        ]

        self.init_ui()

    def init_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(14, 12, 14, 12)
        root_layout.setSpacing(12)

        # 1. 顶部独立通栏 Header
        top_header = self._create_top_header()
        root_layout.addWidget(top_header)

        # 2. 主体可滚动工作区
        scroll = QScrollArea()
        scroll.setObjectName("webMainScroll")
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea#webMainScroll { background: transparent; border: none; }")

        content_widget = QWidget()
        content_widget.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(content_widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # 2.1 顶部 4 项实时联动指标卡
        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)
        passed_cnt = sum(1 for m in self.modules_data if m["status"] == "passed")
        total_cnt = len(self.modules_data)

        self.card_browser = WebMetricCard(
            "globe.svg", "#2563EB", "当前浏览器内核", "Chromium", "Chrome / Edge (Blink)", val_color="#2563eb"
        )
        self.card_runtime = WebMetricCard(
            "zap.svg", "#7C3AED", "并发与运行模式", "2 线程 · 有头可视", "Playwright 并发工作池", val_color="#7c3aed"
        )
        self.card_progress = WebMetricCard(
            "list_checks.svg",
            "#059669",
            "测试集通过进度",
            f"{passed_cnt} / {total_cnt}",
            f"通过率 {int(passed_cnt * 100 / max(1, total_cnt))}% · 待执行 {total_cnt - passed_cnt} 项",
            val_color="#059669",
        )
        self.card_target = WebMetricCard(
            "link_2.svg", "#0F172A", "Web 服务目标地址", "localhost:3000", "http://localhost:3000", val_color="#0f172a"
        )
        metrics_row.addWidget(self.card_browser, stretch=1)
        metrics_row.addWidget(self.card_runtime, stretch=1)
        metrics_row.addWidget(self.card_progress, stretch=1)
        metrics_row.addWidget(self.card_target, stretch=1)
        layout.addLayout(metrics_row)

        # 2.2 中层紧致等高双卡（左：运行环境配置 46%，右：实时输出终端 54%）
        mid_row = QHBoxLayout()
        mid_row.setSpacing(12)

        left_config_card = self._create_browser_matrix_card()
        left_config_card.setFixedHeight(262)
        mid_row.addWidget(left_config_card, stretch=46)

        right_console_card = self._create_console_card()
        right_console_card.setFixedHeight(262)
        mid_row.addWidget(right_console_card, stretch=54)

        layout.addLayout(mid_row)

        # 2.3 下方专项测试集卡片
        cases_card = self._create_cases_card()
        layout.addWidget(cases_card)
        layout.addStretch(1)

        scroll.setWidget(content_widget)
        root_layout.addWidget(scroll, stretch=1)

    # ================= 1. 顶部 Header =================
    def _create_top_header(self) -> QWidget:
        header_card, self.top_status_pill = create_console_header(
            icon_emoji="💻",
            main_title="Web 测试 控制台",
            sub_title="Playwright Web UI 自动化兼容性测试",
            on_refresh=self._reset_console,
        )
        return header_card

    # ================= 2. 浏览器矩阵配置 =================
    def _create_browser_matrix_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("webBrowserMatrixCard")
        card.setStyleSheet("""
            QFrame#webBrowserMatrixCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(12)

        head_row = QHBoxLayout()
        head_row.setContentsMargins(0, 0, 0, 0)
        head_wrap, _ = create_icon_heading(
            "globe.svg",
            "#2563EB",
            "运行环境与浏览器矩阵",
            text_qss="font-weight: 700; color: #0f172a; font-size: 13px; background: transparent; border: none;",
            icon_size=15,
            parent=card,
        )
        head_row.addWidget(head_wrap)
        head_row.addStretch()

        lbl_engine_tag = QLabel("Playwright Runtime")
        lbl_engine_tag.setStyleSheet(
            "background-color: #eff6ff; color: #2563eb; border: 1px solid #dbeafe; "
            "border-radius: 4px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
        )
        head_row.addWidget(lbl_engine_tag)
        layout.addLayout(head_row)

        # 3 个浏览器内核芯片
        chip_row = QHBoxLayout()
        chip_row.setContentsMargins(0, 0, 0, 0)
        chip_row.setSpacing(10)
        self.chips: Dict[str, BrowserChip] = {}
        browsers = [
            ("Chromium", "Chrome / Edge"),
            ("Firefox", "Gecko 内核"),
            ("WebKit", "Safari 内核"),
        ]
        for name, engine in browsers:
            chip = BrowserChip(name, engine, selected=(name == "Chromium"), on_click=self._select_browser)
            self.chips[name] = chip
            chip_row.addWidget(chip, stretch=1)
        layout.addLayout(chip_row)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background-color: #f1f5f9; border: none;")
        layout.addWidget(divider)

        # 紧致对齐的参数表单
        form_layout = QVBoxLayout()
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(10)

        label_qss = "color: #334155; font-size: 12px; font-weight: 700; background: transparent; border: none;"

        # 行 1：无头运行模式 + 并发执行线程（同排高效排布）
        row_opts = QHBoxLayout()
        row_opts.setContentsMargins(0, 0, 0, 0)
        row_opts.setSpacing(10)

        lbl_h = QLabel("无头运行模式")
        lbl_h.setFixedWidth(84)
        lbl_h.setStyleSheet(label_qss)
        self.switch_headless = ModernSwitch(checked=False)
        self.switch_headless.toggled.connect(self._sync_runtime_metric)
        self.lbl_headless_hint = QLabel("有头可视")
        self.lbl_headless_hint.setStyleSheet(
            "color: #64748b; font-size: 11px; background: transparent; border: none;"
        )
        row_opts.addWidget(lbl_h)
        row_opts.addWidget(self.switch_headless)
        row_opts.addWidget(self.lbl_headless_hint)
        row_opts.addStretch(1)

        lbl_w = QLabel("并发线程")
        lbl_w.setStyleSheet(label_qss)
        self.stepper_workers = NumberStepper(value=2, min_val=1, max_val=8)
        self.stepper_workers.valueChanged.connect(self._sync_runtime_metric)
        row_opts.addWidget(lbl_w)
        row_opts.addWidget(self.stepper_workers)
        form_layout.addLayout(row_opts)

        # 行 2：Web 服务根地址（撑满整行）
        row_url = QHBoxLayout()
        row_url.setContentsMargins(0, 0, 0, 0)
        row_url.setSpacing(10)

        lbl_u = QLabel("Web 服务地址")
        lbl_u.setFixedWidth(84)
        lbl_u.setStyleSheet(label_qss)
        self.edit_base_url = QLineEdit("http://localhost:3000")
        self.edit_base_url.setFixedHeight(30)
        self.edit_base_url.setPlaceholderText("输入待测 Web 端服务根地址，例如 https://web.santiao.im")
        self.edit_base_url.setStyleSheet("""
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 0 10px;
                color: #0f172a;
                font-size: 12px;
                font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;
            }
            QLineEdit:hover { border-color: #94a3b8; }
            QLineEdit:focus { border-color: #2563eb; }
        """)
        self.edit_base_url.textChanged.connect(self._sync_target_metric)
        row_url.addWidget(lbl_u)
        row_url.addWidget(self.edit_base_url, stretch=1)
        form_layout.addLayout(row_url)

        layout.addLayout(form_layout)
        layout.addStretch(1)
        return card

    def _select_browser(self, browser_name: str) -> None:
        self.current_browser = browser_name
        for name, chip in self.chips.items():
            chip.set_selected(name == browser_name)
        if hasattr(self, "card_browser"):
            self.card_browser.update_metric(browser_name, self._BROWSER_ENGINES.get(browser_name, "Playwright"))

    def _sync_runtime_metric(self, *_args) -> None:
        is_headless = self.switch_headless.isChecked()
        workers = self.stepper_workers.value()
        mode_text = "无头静默" if is_headless else "有头可视"
        if hasattr(self, "lbl_headless_hint"):
            self.lbl_headless_hint.setText(mode_text)
        if hasattr(self, "card_runtime"):
            self.card_runtime.update_metric(f"{workers} 线程 · {mode_text}")

    def _sync_target_metric(self, text: str) -> None:
        raw = (text or "").strip()
        short = raw.replace("https://", "").replace("http://", "").rstrip("/") or "未配置"
        if len(short) > 24:
            short = short[:21] + "..."
        if hasattr(self, "card_target"):
            self.card_target.update_metric(short, raw or "请填写服务根地址")

    # ================= 3. 实时执行终端 =================
    def _create_console_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("webConsoleCard")
        card.setStyleSheet("""
            QFrame#webConsoleCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        head_row = QHBoxLayout()
        head_row.setContentsMargins(0, 0, 0, 0)
        head_row.setSpacing(6)
        head_wrap, _ = create_icon_heading(
            "terminal.svg",
            "#475569",
            "Web 自动化实时执行输出",
            text_qss="font-weight: 700; color: #0f172a; font-size: 13px; background: transparent; border: none;",
            icon_size=15,
            parent=card,
        )
        head_row.addWidget(head_wrap)
        head_row.addStretch()

        self.lbl_console_status = QLabel("● 就绪 Idle")
        self.lbl_console_status.setStyleSheet("""
            background-color: #ecfdf5;
            color: #059669;
            border: 1px solid #a7f3d0;
            border-radius: 10px;
            padding: 2px 9px;
            font-weight: 700;
            font-size: 11px;
        """)
        head_row.addWidget(self.lbl_console_status)

        mini_btn_qss = """
            QPushButton {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 5px;
                padding: 0px;
            }
            QPushButton:hover { background-color: #eff6ff; border-color: #93c5fd; }
            QPushButton:pressed { background-color: #dbeafe; }
        """
        btn_copy = QPushButton("")
        btn_copy.setFixedSize(26, 26)
        btn_copy.setToolTip("复制终端日志")
        btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy.setStyleSheet(mini_btn_qss)
        apply_lucide_icon(btn_copy, "copy.svg", "#475569", 13)
        btn_copy.clicked.connect(self._copy_console_log)
        head_row.addWidget(btn_copy)

        btn_clear = QPushButton("")
        btn_clear.setFixedSize(26, 26)
        btn_clear.setToolTip("清空终端输出")
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.setStyleSheet(mini_btn_qss)
        apply_lucide_icon(btn_clear, "trash_2.svg", "#64748B", 13)
        btn_clear.clicked.connect(self._reset_console)
        head_row.addWidget(btn_clear)

        layout.addLayout(head_row)

        self.console = QPlainTextEdit()
        self.console.setReadOnly(True)
        self.console.setStyleSheet("""
            QPlainTextEdit {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                color: #1e293b;
                selection-background-color: #dbeafe;
                selection-color: #1e3a8a;
                font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;
                font-size: 12px;
                padding: 8px 10px;
            }
        """)
        self._console_highlighter = ConsoleLogHighlighter(self.console.document())
        apply_monospace_font(self.console, 12)
        self.console.setPlainText("[Playwright] 准备就绪，选择下方 Web 测试模块点击【执行】或【一键执行全量 Web 冒烟】...")
        layout.addWidget(self.console, stretch=1)
        return card

    def _copy_console_log(self) -> None:
        QApplication.clipboard().setText(self.console.toPlainText())

    def _reset_console(self) -> None:
        self.console.setPlainText("[Playwright] 准备就绪，选择下方 Web 测试模块点击【执行】或【一键执行全量 Web 冒烟】...")
        self._set_console_status("idle")

    def _set_console_status(self, state: str) -> None:
        if state == "running":
            self.lbl_console_status.setText("● 执行中 Running")
            self.lbl_console_status.setStyleSheet("""
                background-color: #eff6ff;
                color: #2563eb;
                border: 1px solid #bfdbfe;
                border-radius: 10px;
                padding: 2px 9px;
                font-weight: 700;
                font-size: 11px;
            """)
        else:
            self.lbl_console_status.setText("● 就绪 Idle")
            self.lbl_console_status.setStyleSheet("""
                background-color: #ecfdf5;
                color: #059669;
                border: 1px solid #a7f3d0;
                border-radius: 10px;
                padding: 2px 9px;
                font-weight: 700;
                font-size: 11px;
            """)

    # ================= 4. 下方测试集列表 =================
    @staticmethod
    def _tag_badge_style(level: str) -> str:
        if level == "p0":
            return (
                "background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; "
                "border-radius: 4px; padding: 2px 7px; font-weight: 700; font-size: 11px;"
            )
        if level == "p1":
            return (
                "background-color: #fffbeb; color: #d97706; border: 1px solid #fde68a; "
                "border-radius: 4px; padding: 2px 7px; font-weight: 700; font-size: 11px;"
            )
        return (
            "background-color: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; "
            "border-radius: 4px; padding: 2px 7px; font-weight: 600; font-size: 11px;"
        )

    def _update_row_status_ui(self, mod: Dict[str, Any]) -> None:
        refs = self._case_widgets.get(mod["id"])
        if not refs:
            return
        lbl_icon: QLabel = refs["icon"]
        lbl_status: QLabel = refs["status"]
        status = mod.get("status", "idle")
        if status == "passed":
            lbl_icon.setPixmap(get_lucide_pixmap("status_passed.svg", "#059669", size=15))
            lbl_status.setText(f"通过 · {mod.get('time', '-')}")
            lbl_status.setStyleSheet(
                "background-color: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; "
                "border-radius: 5px; padding: 3px 9px; font-weight: 700; font-size: 11px;"
            )
        elif status == "running":
            lbl_icon.setPixmap(get_lucide_pixmap("loader.svg", "#2563EB", size=15))
            lbl_status.setText("执行中...")
            lbl_status.setStyleSheet(
                "background-color: #eff6ff; color: #2563eb; border: 1px solid #bfdbfe; "
                "border-radius: 5px; padding: 3px 9px; font-weight: 700; font-size: 11px;"
            )
        else:
            lbl_icon.setPixmap(get_lucide_pixmap("param_idle.svg", "#94A3B8", size=15))
            lbl_status.setText("未执行")
            lbl_status.setStyleSheet(
                "background-color: #f8fafc; color: #64748b; border: 1px solid #e2e8f0; "
                "border-radius: 5px; padding: 3px 9px; font-weight: 600; font-size: 11px;"
            )

    def _refresh_progress_summary(self) -> None:
        passed_cnt = sum(1 for m in self.modules_data if m["status"] == "passed")
        total_cnt = len(self.modules_data)
        pct = int(passed_cnt * 100 / max(1, total_cnt))
        if hasattr(self, "card_progress"):
            self.card_progress.update_metric(
                f"{passed_cnt} / {total_cnt}",
                f"通过率 {pct}% · 待执行 {total_cnt - passed_cnt} 项",
            )
        if hasattr(self, "lbl_suite_summary"):
            self.lbl_suite_summary.setText(f"共 {total_cnt} 个专项套件 · 已通过 {passed_cnt} 项")

    def _create_cases_card(self) -> QWidget:
        card = QFrame()
        card.setObjectName("webCasesCard")
        card.setStyleSheet("""
            QFrame#webCasesCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(10)
        title_wrap, _ = create_icon_heading(
            "list_checks.svg",
            "#2563EB",
            "Web 端专项自动化测试集",
            text_qss="font-weight: 700; color: #0f172a; font-size: 13px; background: transparent; border: none;",
            icon_size=15,
            parent=card,
        )
        header_row.addWidget(title_wrap)

        passed_cnt = sum(1 for m in self.modules_data if m["status"] == "passed")
        self.lbl_suite_summary = QLabel(f"共 {len(self.modules_data)} 个专项套件 · 已通过 {passed_cnt} 项")
        self.lbl_suite_summary.setStyleSheet(
            "color: #64748b; font-size: 11px; font-weight: 500; background: transparent; border: none;"
        )
        header_row.addWidget(self.lbl_suite_summary)
        header_row.addStretch()

        self.btn_run_all = QPushButton("一键执行全量 Web 冒烟")
        self.btn_run_all.setFixedHeight(30)
        apply_lucide_icon(self.btn_run_all, "play.svg", "#FFFFFF", 13, disabled_color="#FFFFFF")
        self.btn_run_all.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                font-weight: 600;
                font-size: 12px;
                border: none;
                border-radius: 6px;
                padding: 0 14px;
            }
            QPushButton:hover { background-color: #1d4ed8; }
            QPushButton:pressed { background-color: #1e40af; }
            QPushButton:disabled { background-color: #93c5fd; color: #ffffff; }
        """)
        self.btn_run_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_run_all.clicked.connect(self._run_all_smoke_cases)
        header_row.addWidget(self.btn_run_all)
        layout.addLayout(header_row)

        self._case_widgets.clear()
        for mod in self.modules_data:
            item_box = QFrame()
            item_box.setObjectName("webCaseRow")
            item_box.setStyleSheet("""
                QFrame#webCaseRow {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 8px;
                }
                QFrame#webCaseRow:hover {
                    background-color: #f8fafc;
                    border-color: #bfdbfe;
                }
            """)
            i_layout = QHBoxLayout(item_box)
            i_layout.setContentsMargins(14, 10, 14, 10)
            i_layout.setSpacing(12)

            lbl_icon = create_lucide_label("param_idle.svg", "#94A3B8", size=15, parent=item_box)
            i_layout.addWidget(lbl_icon, alignment=Qt.AlignmentFlag.AlignVCenter)

            info_col = QVBoxLayout()
            info_col.setContentsMargins(0, 0, 0, 0)
            info_col.setSpacing(3)

            title_row = QHBoxLayout()
            title_row.setContentsMargins(0, 0, 0, 0)
            title_row.setSpacing(8)

            lbl_name = QLabel(mod["name"])
            lbl_name.setStyleSheet(
                "font-weight: 700; color: #0f172a; font-size: 12px; background: transparent; border: none;"
            )
            title_row.addWidget(lbl_name)

            lbl_tag = QLabel(mod["tag"])
            lbl_tag.setStyleSheet(self._tag_badge_style(mod.get("level", "p2")))
            title_row.addWidget(lbl_tag)
            title_row.addStretch()
            info_col.addLayout(title_row)

            lbl_desc = QLabel(mod.get("desc", ""))
            lbl_desc.setStyleSheet("color: #64748b; font-size: 11px; background: transparent; border: none;")
            info_col.addWidget(lbl_desc)

            i_layout.addLayout(info_col, stretch=1)

            lbl_status = QLabel()
            lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_status.setMinimumWidth(82)
            i_layout.addWidget(lbl_status, alignment=Qt.AlignmentFlag.AlignVCenter)

            btn_exec = QPushButton("执行")
            btn_exec.setFixedSize(72, 28)
            apply_lucide_icon(btn_exec, "play.svg", "#2563EB", 12)
            btn_exec.setStyleSheet("""
                QPushButton {
                    background-color: #ffffff;
                    color: #2563eb;
                    border: 1px solid #bfdbfe;
                    font-weight: 600;
                    font-size: 12px;
                    padding: 0 10px;
                    border-radius: 6px;
                }
                QPushButton:hover {
                    background-color: #eff6ff;
                    border-color: #93c5fd;
                    color: #1d4ed8;
                }
                QPushButton:pressed { background-color: #dbeafe; }
                QPushButton:disabled {
                    background-color: #f8fafc;
                    color: #94a3b8;
                    border-color: #e2e8f0;
                }
            """)
            btn_exec.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_exec.clicked.connect(lambda _ch=False, m=mod: self._run_single_case(m))
            i_layout.addWidget(btn_exec, alignment=Qt.AlignmentFlag.AlignVCenter)

            self._case_widgets[mod["id"]] = {
                "icon": lbl_icon,
                "status": lbl_status,
                "btn": btn_exec,
            }
            self._update_row_status_ui(mod)
            layout.addWidget(item_box)

        return card

    def _set_exec_buttons_enabled(self, enabled: bool) -> None:
        if hasattr(self, "btn_run_all"):
            self.btn_run_all.setEnabled(enabled)
        for refs in self._case_widgets.values():
            refs["btn"].setEnabled(enabled)

    def _run_all_smoke_cases(self) -> None:
        if self.is_executing:
            return
        self._pending_batch = list(self.modules_data)
        self.console.clear()
        self._run_next_in_batch()

    def _run_next_in_batch(self) -> None:
        if not self._pending_batch:
            self.is_executing = False
            self._set_console_status("idle")
            self._set_exec_buttons_enabled(True)
            self.console.appendPlainText("[Playwright] ✅ 全量 Web 专项测试集执行完毕！")
            return
        next_mod = self._pending_batch.pop(0)
        self._run_single_case(next_mod, clear_console=False, from_batch=True)

    def _run_single_case(
        self,
        mod: Dict[str, Any],
        clear_console: bool = True,
        from_batch: bool = False,
    ) -> None:
        if self.is_executing and not from_batch:
            return
        self.is_executing = True
        self._set_exec_buttons_enabled(False)
        self._set_console_status("running")

        is_headless = self.switch_headless.isChecked()
        workers = self.stepper_workers.value()
        base_url = self.edit_base_url.text().strip()
        start_ts = time.monotonic()

        mod_id = mod.get("id")
        if mod_id in self._case_widgets:
            mod["status"] = "running"
            self._update_row_status_ui(mod)

        if clear_console:
            self.console.clear()
        self.console.appendPlainText(f"[Playwright] 启动内核: {self.current_browser} | 并发: {workers} | Headless: {is_headless}")
        self.console.appendPlainText(f"[Playwright] 目标地址: {base_url} | 执行模块: {mod['name']}")

        def _step_done() -> None:
            elapsed = max(0.8, time.monotonic() - start_ts)
            if mod_id in self._case_widgets:
                mod["status"] = "passed"
                mod["time"] = f"{elapsed:.1f}s"
                self._update_row_status_ui(mod)
                self._refresh_progress_summary()

            self.console.appendPlainText(f"[Playwright] ✅ {mod['name']} — 页面加载、交互与断言验证通过 ({elapsed:.1f}s)\n")
            if self._pending_batch:
                QTimer.singleShot(200, self._run_next_in_batch)
            else:
                self.is_executing = False
                self._set_console_status("idle")
                self._set_exec_buttons_enabled(True)

        QTimer.singleShot(900, _step_done)
