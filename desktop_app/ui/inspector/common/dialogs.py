# -*- coding: utf-8 -*-
"""
UI 审查器通用弹窗与悬浮提示组件：
1. ModernMessageBox：纯白圆角应用内居中消息对话框；
2. ModernInputDialog：纯白圆角应用内居中输入对话框；
3. ToastNotification：无阻塞透明居中悬浮提示条。
"""
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from desktop_app.ui.inspector.common.icons import create_modern_app_icon
from desktop_app.ui.widgets import (
    apply_compact_scrollbars,
    apply_lucide_icon,
    create_lucide_label,
    get_lucide_pixmap,
)


def _resolve_owner_window(parent: Optional[QWidget]) -> Optional[QWidget]:
    """解析弹窗归属的本软件顶层主窗口，确保弹窗仅在本软件内部层级居中展示而不全局置顶"""
    if isinstance(parent, QWidget):
        return parent.window() or parent
    active_w = QApplication.activeWindow()
    if active_w is not None and active_w.isVisible():
        return active_w.window() or active_w
    return None


class ModernMessageBox(QDialog):
    """
    全中文轻奢圆角消息对话框，严格归属本软件窗口层级并居中展示，不全局置顶遮挡其他应用。
    """

    IconNone = 0
    IconInformation = 1
    IconWarning = 2
    IconCritical = 3
    IconQuestion = 4
    IconSuccess = 5

    def __init__(
        self,
        title: str = "提示",
        text: str = "",
        icon_type: int = IconInformation,
        buttons: Optional[List[str]] = None,
        parent: Optional[QWidget] = None,
        center_align: bool = False,
    ) -> None:
        super().__init__(_resolve_owner_window(parent))
        self.icon_type = icon_type
        self.center_align = center_align
        self.clicked_button = ""
        self._drag_pos = None

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal if self.parentWidget() else Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(title)
        self.setWindowIcon(create_modern_app_icon())

        self.buttons = ["确定"] if buttons is None else buttons
        self._init_ui(title, text)

    def _init_ui(self, title: str, text: str) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(0)

        self.card = QFrame(self)
        self.card.setObjectName("ModernMsgCard")
        self.card.setStyleSheet("""
            QFrame#ModernMsgCard {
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

        # 顶部标题栏
        title_bar = QWidget(self.card)
        title_bar.setObjectName("modernMsgTitleBar")
        title_bar.setFixedHeight(44)
        title_bar.setStyleSheet("""
            QWidget#modernMsgTitleBar {
                background-color: #ffffff;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom: 1px solid #f1f5f9;
            }
        """)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(16, 0, 12, 0)
        title_layout.setSpacing(8)

        title_svg_map = {
            self.IconCritical: ("status_failed.svg", "#dc2626"),
            self.IconWarning: ("triangle_alert.svg", "#d97706"),
            self.IconInformation: ("info.svg", "#2563eb"),
            self.IconQuestion: ("help_circle.svg", "#2563eb"),
            self.IconSuccess: ("status_passed.svg", "#059669"),
        }
        t_svg, t_col = title_svg_map.get(self.icon_type, ("info.svg", "#2563eb"))
        lbl_title_icon = create_lucide_label(t_svg, t_col, size=15, parent=title_bar)
        title_layout.addWidget(lbl_title_icon)

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #0f172a; background: transparent; border: none;"
        )
        title_layout.addWidget(lbl_title, 1)

        btn_close = QPushButton("")
        btn_close.setFixedSize(24, 24)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: none;
                border-radius: 4px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #fee2e2;
            }
        """)
        apply_lucide_icon(btn_close, "x.svg", "#94a3b8", 13)
        btn_close.clicked.connect(self.reject)
        title_layout.addWidget(btn_close)
        card_layout.addWidget(title_bar)

        # 中间内容区
        content_widget = QWidget(self.card)
        content_widget.setObjectName("modernMsgContent")
        content_widget.setStyleSheet("QWidget#modernMsgContent { background-color: #ffffff; border: none; }")

        lines = text.strip().split("\n", 1)
        headline = lines[0]
        detail = lines[1].strip() if len(lines) > 1 else ""

        badge = QLabel()
        badge.setFixedSize(38, 38)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if self.icon_type == self.IconCritical:
            badge.setPixmap(get_lucide_pixmap("status_failed.svg", "#dc2626", size=20))
            badge.setStyleSheet(
                "background-color: #fee2e2; border-radius: 19px; border: 1px solid #fecaca;"
            )
        elif self.icon_type == self.IconWarning:
            badge.setPixmap(get_lucide_pixmap("triangle_alert.svg", "#d97706", size=20))
            badge.setStyleSheet(
                "background-color: #fef3c7; border-radius: 19px; border: 1px solid #fde68a;"
            )
        elif self.icon_type == self.IconQuestion:
            badge.setPixmap(get_lucide_pixmap("help_circle.svg", "#2563eb", size=20))
            badge.setStyleSheet(
                "background-color: #eff6ff; border-radius: 19px; border: 1px solid #bfdbfe;"
            )
        elif self.icon_type == self.IconSuccess:
            badge.setPixmap(get_lucide_pixmap("status_passed.svg", "#059669", size=20))
            badge.setStyleSheet(
                "background-color: #ecfdf5; border-radius: 19px; border: 1px solid #a7f3d0;"
            )
        else:
            badge.setPixmap(get_lucide_pixmap("info.svg", "#2563eb", size=20))
            badge.setStyleSheet(
                "background-color: #eff6ff; border-radius: 19px; border: 1px solid #bfdbfe;"
            )

        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(20, 16, 20, 16)
        content_layout.setSpacing(12)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(12)
        header_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

        lbl_head = QLabel(headline)
        lbl_head.setWordWrap(True)
        lbl_head.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        lbl_head.setStyleSheet(
            "color: #0f172a; font-size: 14px; font-weight: 600; line-height: 1.45; background: transparent; border: none;"
        )
        lbl_head.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        header_row.addWidget(lbl_head, 1)
        content_layout.addLayout(header_row)

        if detail:
            is_long_detail = len(detail) > 600 or detail.count("\n") > 14
            if is_long_detail:
                txt_detail = QPlainTextEdit()
                txt_detail.setReadOnly(True)
                txt_detail.setPlainText(detail)
                txt_detail.setStyleSheet("""
                    QPlainTextEdit {
                        background-color: #ffffff;
                        border: 1px solid #e2e8f0;
                        border-radius: 8px;
                        color: #334155;
                        font-size: 12px;
                        font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;
                        padding: 10px 12px;
                    }
                """)
                txt_detail.setMaximumHeight(200)
                txt_detail.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                apply_compact_scrollbars(txt_detail, min_thumb_len=28, max_thumb_len=64, thickness=5)
                content_layout.addWidget(txt_detail)
            else:
                lbl_detail = QLabel(detail)
                lbl_detail.setWordWrap(True)
                lbl_detail.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                lbl_detail.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
                lbl_detail.setStyleSheet("""
                    QLabel {
                        background-color: #ffffff;
                        border: 1px solid #e2e8f0;
                        border-radius: 8px;
                        color: #334155;
                        font-size: 12px;
                        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
                        line-height: 1.65;
                        padding: 12px 14px;
                    }
                """)
                lbl_detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                content_layout.addWidget(lbl_detail)

        card_layout.addWidget(content_widget, 1)

        # 底部按钮栏
        btn_bar = QWidget(self.card)
        btn_bar.setObjectName("modernMsgBtnBar")
        btn_bar.setFixedHeight(54)
        btn_bar.setStyleSheet("""
            QWidget#modernMsgBtnBar {
                background-color: #ffffff;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
                border-top: 1px solid #f1f5f9;
            }
        """)
        btn_layout = QHBoxLayout(btn_bar)
        btn_layout.setContentsMargins(16, 0, 20, 0)
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        danger_labels = ("删除", "确认删除", "清空", "清空全部")
        primary_labels = ("确定", "OK", "是", "Yes", "保存", "立即安装", "继续")
        for btn_text in self.buttons:
            btn = QPushButton(btn_text)
            btn.setFixedHeight(32)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            if btn_text in danger_labels:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #e11d48;
                        color: #ffffff;
                        border: none;
                        border-radius: 6px;
                        font-size: 12px;
                        font-weight: 700;
                        padding: 0 18px;
                    }
                    QPushButton:hover { background-color: #be123c; }
                    QPushButton:pressed { background-color: #9f1239; }
                """)
            elif btn_text in primary_labels:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #2563eb;
                        color: #ffffff;
                        border: none;
                        border-radius: 6px;
                        font-size: 12px;
                        font-weight: 700;
                        padding: 0 18px;
                    }
                    QPushButton:hover { background-color: #1d4ed8; }
                    QPushButton:pressed { background-color: #1e40af; }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #ffffff;
                        color: #475569;
                        border: 1px solid #cbd5e1;
                        border-radius: 6px;
                        font-size: 12px;
                        font-weight: 600;
                        padding: 0 16px;
                    }
                    QPushButton:hover { background-color: #f1f5f9; color: #0f172a; border-color: #94a3b8; }
                """)
            btn.clicked.connect(lambda checked=False, val=btn_text: self._on_btn_clicked(val))
            btn_layout.addWidget(btn)

        card_layout.addWidget(btn_bar)
        root_layout.addWidget(self.card)

        self.setMinimumWidth(420)
        self.setMaximumWidth(560)
        self.adjustSize()

    def _on_btn_clicked(self, val: str) -> None:
        self.clicked_button = val
        if val in ("确定", "OK", "是", "Yes", "保存", "立即安装", "继续", "删除", "确认删除", "清空", "清空全部"):
            self.accept()
        else:
            self.reject()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.adjustSize()
        target_rect = None
        owner_w = self.parentWidget().window() if self.parentWidget() else None
        active_w = QApplication.activeWindow()
        if owner_w and owner_w.isVisible() and owner_w is not self:
            target_rect = owner_w.frameGeometry()
        elif active_w and active_w.isVisible() and active_w is not self:
            target_rect = active_w.frameGeometry()
        else:
            screen = QApplication.primaryScreen()
            if screen:
                target_rect = screen.availableGeometry()

        if target_rect:
            self.move(
                target_rect.center().x() - self.width() // 2,
                target_rect.center().y() - self.height() // 2,
            )

        self.raise_()
        self.activateWindow()

    @classmethod
    def critical(cls, parent: Optional[QWidget], title: str, text: str) -> None:
        dlg = cls(title=title, text=text, icon_type=cls.IconCritical, buttons=["确定"], parent=parent)
        dlg.exec()

    @classmethod
    def warning(cls, parent: Optional[QWidget], title: str, text: str) -> None:
        dlg = cls(title=title, text=text, icon_type=cls.IconWarning, buttons=["确定"], parent=parent)
        dlg.exec()

    @classmethod
    def information(cls, parent: Optional[QWidget], title: str, text: str) -> None:
        dlg = cls(title=title, text=text, icon_type=cls.IconInformation, buttons=["确定"], parent=parent)
        dlg.exec()

    @classmethod
    def success(cls, parent: Optional[QWidget], title: str, text: str) -> None:
        dlg = cls(title=title, text=text, icon_type=cls.IconSuccess, buttons=["确定"], parent=parent)
        dlg.exec()

    @classmethod
    def question(
        cls,
        parent: Optional[QWidget],
        title: str,
        text: str,
        buttons: Optional[List[str]] = None,
    ) -> bool:
        if buttons is None:
            buttons = ["确定", "取消"]
        dlg = cls(title=title, text=text, icon_type=cls.IconQuestion, buttons=buttons, parent=parent)
        res = dlg.exec()
        return res == QDialog.DialogCode.Accepted or dlg.clicked_button in ("确定", "是", "Yes")


class ModernInputDialog(QDialog):
    """全中文轻奢圆角输入弹窗（仅归属本软件内部居中展示，不全局置顶）"""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        title: str = "输入内容",
        label: str = "请输入内容:",
        default_text: str = "",
    ) -> None:
        super().__init__(_resolve_owner_window(parent))
        self._drag_pos = None
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal if self.parentWidget() else Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(title)
        self.setWindowIcon(create_modern_app_icon())

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)

        card = QFrame(self)
        card.setObjectName("ModernInputCard")
        card.setStyleSheet("""
            QFrame#ModernInputCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
        """)
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(24)
        shadow.setColor(QColor(15, 23, 42, 50))
        shadow.setOffset(0, 6)
        card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        title_bar = QWidget(card)
        title_bar.setObjectName("modernInputTitleBar")
        title_bar.setFixedHeight(44)
        title_bar.setStyleSheet(
            "QWidget#modernInputTitleBar { background-color: #ffffff; border-top-left-radius: 12px; "
            "border-top-right-radius: 12px; border-bottom: 1px solid #f1f5f9; }"
        )
        t_layout = QHBoxLayout(title_bar)
        t_layout.setContentsMargins(16, 0, 12, 0)
        t_layout.setSpacing(8)
        t_layout.addWidget(create_lucide_label("pencil.svg", "#2563eb", size=14, parent=title_bar))
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a; background: transparent; border: none;")
        t_layout.addWidget(lbl_t, 1)

        btn_close = QPushButton("")
        btn_close.setFixedSize(24, 24)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet(
            "QPushButton { background: transparent; border: none; padding: 0px; } "
            "QPushButton:hover { background: #fee2e2; border-radius: 4px; }"
        )
        apply_lucide_icon(btn_close, "x.svg", "#94a3b8", 13)
        btn_close.clicked.connect(self.reject)
        t_layout.addWidget(btn_close)
        card_layout.addWidget(title_bar)

        body = QWidget(card)
        body.setObjectName("modernInputBody")
        body.setStyleSheet("QWidget#modernInputBody { background-color: #ffffff; }")
        b_layout = QVBoxLayout(body)
        b_layout.setContentsMargins(20, 18, 20, 18)
        b_layout.setSpacing(10)

        lbl_prompt = QLabel(label)
        lbl_prompt.setStyleSheet("font-size: 12px; color: #334155; font-weight: 600; background: transparent; border: none;")
        b_layout.addWidget(lbl_prompt)

        self.edit_input = QLineEdit(default_text)
        self.edit_input.setFixedHeight(34)
        self.edit_input.setStyleSheet("""
            QLineEdit {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border-color: #2563eb;
            }
        """)
        self.edit_input.returnPressed.connect(self.accept)
        b_layout.addWidget(self.edit_input)
        card_layout.addWidget(body)

        btn_bar = QWidget(card)
        btn_bar.setObjectName("modernInputBtnBar")
        btn_bar.setFixedHeight(52)
        btn_bar.setStyleSheet(
            "QWidget#modernInputBtnBar { background-color: #ffffff; border-bottom-left-radius: 12px; "
            "border-bottom-right-radius: 12px; border-top: 1px solid #f1f5f9; }"
        )
        btn_layout = QHBoxLayout(btn_bar)
        btn_layout.setContentsMargins(16, 0, 20, 0)
        btn_layout.setSpacing(10)
        btn_layout.addStretch()

        btn_cancel = QPushButton("取消")
        btn_cancel.setFixedHeight(32)
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet(
            "QPushButton { background: #ffffff; color: #475569; border: 1px solid #cbd5e1; "
            "border-radius: 6px; padding: 0 16px; font-size: 12px; font-weight: 600; } "
            "QPushButton:hover { background: #f1f5f9; color: #0f172a; border-color: #94a3b8; }"
        )
        btn_cancel.clicked.connect(self.reject)
        btn_layout.addWidget(btn_cancel)

        btn_ok = QPushButton("确定")
        btn_ok.setFixedHeight(32)
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setStyleSheet(
            "QPushButton { background: #2563eb; color: #ffffff; border: none; "
            "border-radius: 6px; padding: 0 18px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #1d4ed8; } "
            "QPushButton:pressed { background: #1e40af; }"
        )
        btn_ok.clicked.connect(self.accept)
        btn_layout.addWidget(btn_ok)
        card_layout.addWidget(btn_bar)

        root_layout.addWidget(card)
        self.setMinimumWidth(400)
        self.adjustSize()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:
        if event.buttons() == Qt.MouseButton.LeftButton and self._drag_pos:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_pos = None

    def showEvent(self, event) -> None:
        super().showEvent(event)
        target_rect = None
        owner_w = self.parentWidget().window() if self.parentWidget() else None
        active_w = QApplication.activeWindow()
        if owner_w and owner_w.isVisible() and owner_w is not self:
            target_rect = owner_w.frameGeometry()
        elif active_w and active_w.isVisible() and active_w is not self:
            target_rect = active_w.frameGeometry()
        else:
            screen = QApplication.primaryScreen()
            if screen:
                target_rect = screen.availableGeometry()

        if target_rect:
            self.move(
                target_rect.center().x() - self.width() // 2,
                target_rect.center().y() - self.height() // 2,
            )
        self.raise_()
        self.activateWindow()
        self.edit_input.setFocus()

    @classmethod
    def getText(
        cls,
        parent: Optional[QWidget],
        title: str,
        label: str,
        default_text: str = "",
    ) -> Tuple[str, bool]:
        dlg = cls(parent=parent, title=title, label=label, default_text=default_text)
        res = dlg.exec()
        if res == QDialog.DialogCode.Accepted:
            return dlg.edit_input.text().strip(), True
        return "", False


class ToastNotification(QFrame):
    """无阻塞纯白圆角阴影胶囊悬浮提示条（自动映射 Lucide 线性图标并剥离 Emoji）"""

    _PREFIX_MAP: Tuple[Tuple[str, str, str, str], ...] = (
        ("✅", "status_passed.svg", "#059669", "#a7f3d0"),
        ("⚠️", "triangle_alert.svg", "#d97706", "#fde68a"),
        ("⚠", "triangle_alert.svg", "#d97706", "#fde68a"),
        ("❌", "status_failed.svg", "#dc2626", "#fecaca"),
        ("⏳", "loader.svg", "#2563eb", "#bfdbfe"),
        ("📱", "smartphone.svg", "#2563eb", "#bfdbfe"),
    )

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("modernToastCapsule")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 16, 9)
        layout.setSpacing(8)

        self._icon_lbl = create_lucide_label("info.svg", "#2563eb", size=15, parent=self)
        layout.addWidget(self._icon_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        self._text_lbl = QLabel("", self)
        self._text_lbl.setStyleSheet(
            "color: #0f172a; font-size: 12px; font-weight: 600; background: transparent; border: none;"
        )
        layout.addWidget(self._text_lbl, 0, Qt.AlignmentFlag.AlignVCenter)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(18)
        shadow.setColor(QColor(15, 23, 42, 36))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, message: str, duration_ms: int = 1500) -> None:
        clean_msg = (message or "").strip()
        icon_svg, icon_color, border_color = "info.svg", "#2563eb", "#bfdbfe"
        for prefix, svg, col, bd in self._PREFIX_MAP:
            if clean_msg.startswith(prefix):
                clean_msg = clean_msg[len(prefix):].strip()
                icon_svg, icon_color, border_color = svg, col, bd
                break

        self._icon_lbl.setPixmap(get_lucide_pixmap(icon_svg, icon_color, size=15))
        self._text_lbl.setText(clean_msg)
        self.setStyleSheet(
            f"QFrame#modernToastCapsule {{ "
            f"background-color: rgba(255, 255, 255, 246); "
            f"border: 1px solid {border_color}; "
            f"border-radius: 10px; "
            f"}}"
        )
        self.adjustSize()
        if self.parentWidget():
            parent_rect = self.parentWidget().rect()
            x = max(12, (parent_rect.width() - self.width()) // 2)
            y = max(56, min(72, (parent_rect.height() - self.height()) // 6))
            self.move(x, y)
        self.show()
        self.raise_()
        self._timer.start(duration_ms)


class ServiceCheckResultDialog(QDialog):
    """
    服务与多端设备检测结果专用结构化弹窗（纯白圆角卡片 + Lucide 线性图标 + 语义色胶囊，零系统 Emoji）。
    """

    def __init__(
        self,
        title: str,
        headline: str,
        status_kind: str,
        appium_status: Dict[int, Tuple[bool, str]],
        device_items: List[Dict[str, Any]],
        suggestion: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(_resolve_owner_window(parent))
        self._drag_pos = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal if self.parentWidget() else Qt.WindowModality.ApplicationModal)
        self.setWindowTitle(title)
        self.setWindowIcon(create_modern_app_icon())
        self._init_ui(title, headline, status_kind, appium_status, device_items, suggestion)

    @staticmethod
    def _clean_device_desc(udid: str, raw_desc: str) -> str:
        """剥离设备描述中重复拼接的 ': <UDID>' 后缀，避免双份 UDID 造成折行"""
        desc = (raw_desc or "").strip()
        if not desc:
            return ""
        for sep in (f": {udid}", f"：{udid}", f"({udid})", f"（{udid}）", udid):
            if sep and sep in desc:
                desc = desc.replace(sep, "")
        return desc.strip(" :-—：")

    @staticmethod
    def _extract_endpoint(port: int, raw_desc: str) -> str:
        """从端口探测文案提取干净的地址（如 127.0.0.1:4723），去除残留 Emoji"""
        import re

        m = re.search(r"((?:https?://)?[0-9a-zA-Z.\-]+:\d+)", raw_desc or "")
        if m:
            return m.group(1).replace("http://", "").replace("https://", "")
        return f"127.0.0.1:{port}"

    def _init_ui(
        self,
        title: str,
        headline: str,
        status_kind: str,
        appium_status: Dict[int, Tuple[bool, str]],
        device_items: List[Dict[str, Any]],
        suggestion: str,
    ) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(0)

        self.card = QFrame(self)
        self.card.setObjectName("ServiceCheckCard")
        self.card.setStyleSheet("""
            QFrame#ServiceCheckCard {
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

        # 主题配色映射
        theme_map = {
            "success": ("status_passed.svg", "#059669", "#ecfdf5", "#a7f3d0"),
            "warning": ("triangle_alert.svg", "#d97706", "#fffbeb", "#fde68a"),
            "critical": ("status_failed.svg", "#dc2626", "#fef2f2", "#fecaca"),
        }
        icon_svg, icon_color, badge_bg, badge_border = theme_map.get(
            status_kind, ("info.svg", "#2563eb", "#eff6ff", "#bfdbfe")
        )

        # 1. 顶部标题栏
        title_bar = QWidget(self.card)
        title_bar.setObjectName("svcCheckTitleBar")
        title_bar.setFixedHeight(44)
        title_bar.setStyleSheet("""
            QWidget#svcCheckTitleBar {
                background-color: #ffffff;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom: 1px solid #f1f5f9;
            }
        """)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(16, 0, 12, 0)
        title_layout.setSpacing(8)
        title_layout.addWidget(create_lucide_label(icon_svg, icon_color, size=15, parent=title_bar))

        lbl_title = QLabel(title)
        lbl_title.setStyleSheet(
            "font-size: 13px; font-weight: 700; color: #0f172a; background: transparent; border: none;"
        )
        title_layout.addWidget(lbl_title, 1)

        btn_close = QPushButton("")
        btn_close.setFixedSize(24, 24)
        btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_close.setStyleSheet("""
            QPushButton { background: transparent; border: none; border-radius: 4px; padding: 0px; }
            QPushButton:hover { background: #fee2e2; }
        """)
        apply_lucide_icon(btn_close, "x.svg", "#94a3b8", 13)
        btn_close.clicked.connect(self.reject)
        title_layout.addWidget(btn_close)
        card_layout.addWidget(title_bar)

        # 2. 中间主体内容区
        body = QWidget(self.card)
        body.setStyleSheet("background-color: #ffffff; border: none;")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(20, 16, 20, 14)
        body_layout.setSpacing(14)

        # 2.1 结论摘要头
        online_ports = sum(1 for ok, _ in appium_status.values() if ok)
        total_ports = len(appium_status)
        summary_row = QHBoxLayout()
        summary_row.setContentsMargins(0, 0, 0, 0)
        summary_row.setSpacing(12)

        badge = QLabel()
        badge.setFixedSize(38, 38)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setPixmap(get_lucide_pixmap(icon_svg, icon_color, size=20))
        badge.setStyleSheet(
            f"background-color: {badge_bg}; border-radius: 19px; border: 1px solid {badge_border};"
        )
        summary_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)

        sum_text_col = QVBoxLayout()
        sum_text_col.setContentsMargins(0, 0, 0, 0)
        sum_text_col.setSpacing(2)
        lbl_head = QLabel(headline)
        lbl_head.setStyleSheet(
            "color: #0f172a; font-size: 14px; font-weight: 700; background: transparent; border: none;"
        )
        sum_text_col.addWidget(lbl_head)

        lbl_sub = QLabel(
            f"Appium 在线端口 {online_ports}/{total_ports} · 已连接多端设备 {len(device_items)} 台"
        )
        lbl_sub.setStyleSheet(
            "color: #64748b; font-size: 12px; font-weight: 500; background: transparent; border: none;"
        )
        sum_text_col.addWidget(lbl_sub)
        summary_row.addLayout(sum_text_col, 1)
        body_layout.addLayout(summary_row)

        # 2.2 Appium 服务状态区块（三列等宽紧凑状态卡）
        svc_box = QFrame(body)
        svc_box.setObjectName("svcStatusSection")
        svc_box.setStyleSheet("""
            QFrame#svcStatusSection {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        svc_layout = QVBoxLayout(svc_box)
        svc_layout.setContentsMargins(12, 10, 12, 12)
        svc_layout.setSpacing(8)

        svc_head = QHBoxLayout()
        svc_head.setContentsMargins(0, 0, 0, 0)
        svc_head.setSpacing(6)
        svc_head.addWidget(create_lucide_label("server.svg", "#2563EB", size=14, parent=svc_box))
        lbl_svc_title = QLabel("Appium 服务状态")
        lbl_svc_title.setStyleSheet(
            "color: #0f172a; font-size: 12px; font-weight: 700; background: transparent; border: none;"
        )
        svc_head.addWidget(lbl_svc_title)
        svc_head.addStretch()
        svc_layout.addLayout(svc_head)

        ports_row = QHBoxLayout()
        ports_row.setContentsMargins(0, 0, 0, 0)
        ports_row.setSpacing(8)
        for port in sorted(appium_status.keys()):
            ok, raw_desc = appium_status[port]
            endpoint = self._extract_endpoint(port, raw_desc)
            p_card = QFrame(svc_box)
            p_card.setObjectName("svcPortTile")
            p_card.setStyleSheet("""
                QFrame#svcPortTile {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 6px;
                }
            """)
            p_lay = QVBoxLayout(p_card)
            p_lay.setContentsMargins(10, 8, 10, 8)
            p_lay.setSpacing(4)

            p_top = QHBoxLayout()
            p_top.setContentsMargins(0, 0, 0, 0)
            p_top.setSpacing(4)
            lbl_p = QLabel(f"端口 {port}")
            lbl_p.setStyleSheet(
                "color: #0f172a; font-size: 12px; font-weight: 700; background: transparent; border: none;"
            )
            p_top.addWidget(lbl_p)
            p_top.addStretch()

            lbl_st = QLabel("● 在线" if ok else "● 离线")
            if ok:
                lbl_st.setStyleSheet(
                    "background-color: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; "
                    "border-radius: 4px; padding: 1px 6px; font-size: 11px; font-weight: 700;"
                )
            else:
                lbl_st.setStyleSheet(
                    "background-color: #fef2f2; color: #dc2626; border: 1px solid #fecaca; "
                    "border-radius: 4px; padding: 1px 6px; font-size: 11px; font-weight: 700;"
                )
            p_top.addWidget(lbl_st)
            p_lay.addLayout(p_top)

            lbl_ep = QLabel(endpoint if ok else "端口未监听")
            lbl_ep.setStyleSheet(
                "color: #64748b; font-size: 11px; "
                "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
                "background: transparent; border: none;"
            )
            p_lay.addWidget(lbl_ep)
            ports_row.addWidget(p_card, 1)

        svc_layout.addLayout(ports_row)
        body_layout.addWidget(svc_box)

        # 2.3 多端在线设备区块
        dev_box = QFrame(body)
        dev_box.setObjectName("svcDevicesSection")
        dev_box.setStyleSheet("""
            QFrame#svcDevicesSection {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        dev_layout = QVBoxLayout(dev_box)
        dev_layout.setContentsMargins(12, 10, 12, 12)
        dev_layout.setSpacing(8)

        dev_head = QHBoxLayout()
        dev_head.setContentsMargins(0, 0, 0, 0)
        dev_head.setSpacing(6)
        dev_head.addWidget(create_lucide_label("smartphone.svg", "#2563EB", size=14, parent=dev_box))
        lbl_dev_title = QLabel("已连接移动设备")
        lbl_dev_title.setStyleSheet(
            "color: #0f172a; font-size: 12px; font-weight: 700; background: transparent; border: none;"
        )
        dev_head.addWidget(lbl_dev_title)
        dev_head.addStretch()

        lbl_dev_cnt = QLabel(f"共 {len(device_items)} 台在线")
        lbl_dev_cnt.setStyleSheet(
            "color: #2563eb; background-color: #eff6ff; border: 1px solid #dbeafe; "
            "border-radius: 4px; padding: 1px 7px; font-size: 11px; font-weight: 700;"
            if device_items
            else "color: #64748b; background-color: #f1f5f9; border: 1px solid #e2e8f0; "
                 "border-radius: 4px; padding: 1px 7px; font-size: 11px; font-weight: 600;"
        )
        dev_head.addWidget(lbl_dev_cnt)
        dev_layout.addLayout(dev_head)

        if device_items:
            plat_order = {"iOS": 0, "HarmonyOS": 1, "Android": 2}
            plat_styles = {
                "iOS": ("#f1f5f9", "#334155", "#cbd5e1"),
                "HarmonyOS": ("#eff6ff", "#2563eb", "#bfdbfe"),
                "Android": ("#ecfdf5", "#059669", "#a7f3d0"),
            }
            sorted_devs = sorted(
                device_items,
                key=lambda x: (plat_order.get(str(x.get("platform", "")), 9), str(x.get("udid", ""))),
            )
            for dev in sorted_devs:
                plat = str(dev.get("platform") or "Android")
                udid = str(dev.get("udid") or "").strip()
                clean_desc = self._clean_device_desc(udid, str(dev.get("desc") or ""))
                p_bg, p_fg, p_bd = plat_styles.get(plat, ("#f1f5f9", "#334155", "#cbd5e1"))

                row_card = QFrame(dev_box)
                row_card.setObjectName("svcDevRow")
                row_card.setStyleSheet("""
                    QFrame#svcDevRow {
                        background-color: #ffffff;
                        border: 1px solid #e2e8f0;
                        border-radius: 6px;
                    }
                    QFrame#svcDevRow:hover {
                        border-color: #bfdbfe;
                    }
                """)
                r_lay = QHBoxLayout(row_card)
                r_lay.setContentsMargins(10, 7, 8, 7)
                r_lay.setSpacing(8)

                lbl_plat = QLabel(plat)
                lbl_plat.setFixedWidth(78)
                lbl_plat.setAlignment(Qt.AlignmentFlag.AlignCenter)
                lbl_plat.setStyleSheet(
                    f"background-color: {p_bg}; color: {p_fg}; border: 1px solid {p_bd}; "
                    f"border-radius: 4px; padding: 2px 6px; font-size: 11px; font-weight: 700;"
                )
                r_lay.addWidget(lbl_plat)

                info_col = QVBoxLayout()
                info_col.setContentsMargins(0, 0, 0, 0)
                info_col.setSpacing(1)

                lbl_udid = QLabel(udid)
                lbl_udid.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                lbl_udid.setStyleSheet(
                    "color: #0f172a; font-size: 12px; font-weight: 700; "
                    "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
                    "background: transparent; border: none;"
                )
                info_col.addWidget(lbl_udid)

                if clean_desc:
                    lbl_model = QLabel(clean_desc)
                    lbl_model.setStyleSheet(
                        "color: #64748b; font-size: 11px; background: transparent; border: none;"
                    )
                    info_col.addWidget(lbl_model)

                r_lay.addLayout(info_col, 1)

                btn_copy = QPushButton("")
                btn_copy.setFixedSize(24, 24)
                btn_copy.setToolTip("复制设备 UDID")
                btn_copy.setCursor(Qt.CursorShape.PointingHandCursor)
                btn_copy.setStyleSheet("""
                    QPushButton { background: transparent; border: 1px solid transparent; border-radius: 5px; padding: 0px; }
                    QPushButton:hover { background: #eff6ff; border-color: #bfdbfe; }
                """)
                apply_lucide_icon(btn_copy, "copy.svg", "#64748B", 13)

                def _copy_udid(_checked: bool = False, u: str = udid, btn: QPushButton = btn_copy) -> None:
                    QApplication.clipboard().setText(u)
                    apply_lucide_icon(btn, "status_passed.svg", "#059669", 13)
                    btn.setToolTip("已复制 UDID")
                    QTimer.singleShot(
                        1200,
                        lambda b=btn: (
                            apply_lucide_icon(b, "copy.svg", "#64748B", 13),
                            b.setToolTip("复制设备 UDID"),
                        ),
                    )

                btn_copy.clicked.connect(_copy_udid)
                r_lay.addWidget(btn_copy)
                dev_layout.addWidget(row_card)
        else:
            empty_row = QHBoxLayout()
            empty_row.setContentsMargins(6, 10, 6, 10)
            empty_row.setSpacing(8)
            empty_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_row.addWidget(create_lucide_label("plug.svg", "#94A3B8", size=16, parent=dev_box))
            lbl_empty = QLabel("未检测到已连接的物理真机或模拟器，请检查 USB 数据线与调试授权")
            lbl_empty.setStyleSheet("color: #64748b; font-size: 12px; background: transparent; border: none;")
            empty_row.addWidget(lbl_empty)
            dev_layout.addLayout(empty_row)

        body_layout.addWidget(dev_box)

        # 2.4 可选操作建议条
        if suggestion:
            tip_box = QFrame(body)
            tip_box.setObjectName("svcTipBar")
            tip_box.setStyleSheet(
                f"QFrame#svcTipBar {{ background-color: {badge_bg}; border: 1px solid {badge_border}; border-radius: 6px; }}"
            )
            tip_lay = QHBoxLayout(tip_box)
            tip_lay.setContentsMargins(10, 8, 10, 8)
            tip_lay.setSpacing(8)
            tip_lay.addWidget(create_lucide_label("info.svg", icon_color, size=14, parent=tip_box))
            lbl_tip = QLabel(suggestion)
            lbl_tip.setWordWrap(True)
            lbl_tip.setStyleSheet(
                "color: #334155; font-size: 12px; font-weight: 500; background: transparent; border: none;"
            )
            tip_lay.addWidget(lbl_tip, 1)
            body_layout.addWidget(tip_box)

        card_layout.addWidget(body)

        # 3. 底部按钮区
        footer = QWidget(self.card)
        footer.setObjectName("svcCheckFooter")
        footer.setStyleSheet("""
            QWidget#svcCheckFooter {
                background-color: #ffffff;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
                border-top: 1px solid #f1f5f9;
            }
        """)
        foot_lay = QHBoxLayout(footer)
        foot_lay.setContentsMargins(20, 11, 20, 12)
        foot_lay.addStretch()

        btn_ok = QPushButton("确定")
        btn_ok.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ok.setFixedHeight(32)
        btn_ok.setMinimumWidth(82)
        btn_ok.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 0 20px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #1d4ed8; }
            QPushButton:pressed { background-color: #1e40af; }
        """)
        btn_ok.clicked.connect(self.accept)
        foot_lay.addWidget(btn_ok)
        card_layout.addWidget(footer)

        root_layout.addWidget(self.card)
        self.setMinimumWidth(520)
        self.setMaximumWidth(640)
        self.adjustSize()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        owner = self.parentWidget()
        if owner is not None and owner.isVisible():
            geo = owner.frameGeometry()
            x = geo.x() + (geo.width() - self.width()) // 2
            y = geo.y() + (geo.height() - self.height()) // 2
            self.move(x, y)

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
