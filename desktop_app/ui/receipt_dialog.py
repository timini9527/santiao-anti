# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 - 填写测试结果 Web 回执模态对话框
=======================================================
1:1 像素级复刻 Web 端 (MobilePlatform.vue) 的【📝 填写测试结果 Web 回执】：
1. 顶部标题栏：📝 填写测试结果 Web 回执 + 说明文案
2. 动态表单项列表 (带滚动)：
   - 键名输入框 (如 设备1, 私聊用户1) + 值输入框 (占位提示: 值...) + 红色圆形删除按钮 (🗑️)
3. 3 大快捷插入按键：
   - ＋ 添加测试设备 (浅蓝胶囊)
   - ＋ 添加测试账号 (浅绿胶囊)
   - ＋ 增加普通项 (浅灰胶囊)
4. 底部操作栏：取消 + 保存配置 (高定科技蓝)
"""
from typing import List, Dict, Optional, Tuple
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QScrollArea, QWidget, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from .widgets import RedTrashButton, create_lucide_label, apply_lucide_icon, apply_compact_scrollbars
from .inspector.common.dialogs import _resolve_owner_window
from .inspector.common.icons import create_modern_app_icon


class WebReceiptDialog(QDialog):
    """填写测试结果 Web 回执模态对话框（统一无框圆角白金卡片 + 应用内居中模态）"""

    def __init__(self, current_fields: List[Dict[str, str]], parent: Optional[QWidget] = None):
        super().__init__(_resolve_owner_window(parent))
        self._drag_pos = None
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal if self.parentWidget() else Qt.WindowModality.ApplicationModal)
        self.setWindowTitle("填写测试结果 Web 回执")
        self.setWindowIcon(create_modern_app_icon())
        self.resize(580, 520)
        self.setMinimumSize(520, 440)

        # 深度复制一份原始数据，防止用户点击取消时污染原数据
        self.fields_data = [dict(f) for f in current_fields] if current_fields else [
            {"key": "设备1", "val": ""},
            {"key": "私聊用户1", "val": ""},
            {"key": "私聊用户2", "val": ""},
            {"key": "群聊名称1", "val": ""},
            {"key": "群聊名称2", "val": ""},
        ]

        self.row_widgets: List[Tuple[QLineEdit, QLineEdit, QWidget]] = []
        self.init_ui()

    def init_ui(self):
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(16, 16, 16, 16)
        root_layout.setSpacing(0)

        self.card = QFrame(self)
        self.card.setObjectName("WebReceiptCard")
        self.card.setStyleSheet("""
            QFrame#WebReceiptCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 12px;
            }
            QLabel {
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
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
        title_bar.setObjectName("receiptTitleBar")
        title_bar.setFixedHeight(44)
        title_bar.setStyleSheet("""
            QWidget#receiptTitleBar {
                background-color: #ffffff;
                border-top-left-radius: 12px;
                border-top-right-radius: 12px;
                border-bottom: 1px solid #f1f5f9;
            }
        """)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(16, 0, 12, 0)
        title_layout.setSpacing(8)
        title_layout.addWidget(create_lucide_label("file_pen.svg", "#2563EB", size=15, parent=title_bar))

        lbl_title = QLabel("填写测试结果 Web 回执")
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

        # 2. 中间表单内容区
        body = QWidget(self.card)
        body.setStyleSheet("background-color: #ffffff; border: none;")
        main_layout = QVBoxLayout(body)
        main_layout.setContentsMargins(20, 14, 20, 14)
        main_layout.setSpacing(10)

        lbl_desc = QLabel("配置其他测试的数据列表回执内容（执行测试时将通过环境变量自动注入）：")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("font-size: 12px; color: #64748b; background: transparent; border: none;")
        main_layout.addWidget(lbl_desc)

        # 3. 动态表单项列表区 (挂载统一限长胶囊滚动条)
        self.scroll_area = QScrollArea(body)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        apply_compact_scrollbars(self.scroll_area, min_thumb_len=28, max_thumb_len=64, thickness=5)

        self.rows_container = QWidget()
        self.rows_container.setObjectName("receiptRowsContainer")
        self.rows_container.setStyleSheet("QWidget#receiptRowsContainer { background: transparent; }")
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 6, 0)
        self.rows_layout.setSpacing(10)
        self.rows_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        for item in self.fields_data:
            self._add_row_ui(item.get("key", ""), item.get("val", ""))

        self.scroll_area.setWidget(self.rows_container)
        main_layout.addWidget(self.scroll_area, stretch=1)

        # 4. 快捷增加按键组 (添加测试设备 / 添加测试账号 / 增加普通项)
        btn_bar = QHBoxLayout()
        btn_bar.setContentsMargins(0, 4, 0, 2)
        btn_bar.setSpacing(10)

        # 4.1 添加测试设备 (浅蓝底)
        btn_add_device = QPushButton("添加测试设备")
        btn_add_device.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(btn_add_device, "plus.svg", "#2563EB", 13)
        btn_add_device.setStyleSheet("""
            QPushButton {
                background-color: #eff6ff;
                color: #2563eb;
                border: 1px solid #bfdbfe;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #dbeafe;
                border-color: #93c5fd;
            }
            QPushButton:pressed {
                background-color: #bfdbfe;
            }
        """)
        btn_add_device.clicked.connect(self._on_add_device)
        btn_bar.addWidget(btn_add_device)

        # 4.2 添加测试账号 (浅绿底)
        btn_add_user = QPushButton("添加测试账号")
        btn_add_user.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(btn_add_user, "plus.svg", "#16A34A", 13)
        btn_add_user.setStyleSheet("""
            QPushButton {
                background-color: #f0fdf4;
                color: #16a34a;
                border: 1px solid #bbf7d0;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #dcfce7;
                border-color: #86efac;
            }
            QPushButton:pressed {
                background-color: #bbf7d0;
            }
        """)
        btn_add_user.clicked.connect(self._on_add_user)
        btn_bar.addWidget(btn_add_user)

        # 4.3 增加普通项 (纯白底)
        btn_add_custom = QPushButton("增加普通项")
        btn_add_custom.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(btn_add_custom, "plus.svg", "#475569", 13)
        btn_add_custom.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #475569;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #f1f5f9;
                border-color: #cbd5e1;
            }
            QPushButton:pressed {
                background-color: #e2e8f0;
            }
        """)
        btn_add_custom.clicked.connect(self._on_add_custom)
        btn_bar.addWidget(btn_add_custom)

        btn_bar.addStretch()
        main_layout.addLayout(btn_bar)
        card_layout.addWidget(body, stretch=1)

        # 5. 底部统一分割线操作按钮栏 (取消 / 保存配置)
        footer = QWidget(self.card)
        footer.setObjectName("receiptFooter")
        footer.setStyleSheet("""
            QWidget#receiptFooter {
                background-color: #ffffff;
                border-bottom-left-radius: 12px;
                border-bottom-right-radius: 12px;
                border-top: 1px solid #f1f5f9;
            }
        """)
        footer_row = QHBoxLayout(footer)
        footer_row.setContentsMargins(20, 11, 20, 12)
        footer_row.setSpacing(10)
        footer_row.addStretch()

        btn_cancel = QPushButton("取消")
        btn_cancel.setFixedSize(76, 32)
        btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cancel.setStyleSheet("""
            QPushButton {
                background-color: #ffffff;
                color: #475569;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #f1f5f9;
                color: #0f172a;
                border-color: #94a3b8;
            }
            QPushButton:pressed {
                background-color: #e2e8f0;
            }
        """)
        btn_cancel.clicked.connect(self.reject)
        footer_row.addWidget(btn_cancel)

        btn_save = QPushButton("保存配置")
        btn_save.setFixedSize(88, 32)
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #1d4ed8; }
            QPushButton:pressed { background-color: #1e40af; }
        """)
        btn_save.clicked.connect(self._on_save)
        footer_row.addWidget(btn_save)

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

    def _add_row_ui(self, key_text: str = "", val_text: str = ""):
        """动态增加单条键值对表单行"""
        row_widget = QWidget()
        row_widget.setObjectName("receiptRow")
        row_widget.setStyleSheet("QWidget#receiptRow { background: transparent; }")
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(10)

        # 1. 键名输入框
        edit_key = QLineEdit(key_text)
        edit_key.setPlaceholderText("项目")
        edit_key.setFixedWidth(136)
        edit_key.setStyleSheet("""
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
                color: #0f172a;
                font-weight: 600;
            }
            QLineEdit:focus {
                border-color: #2563eb;
                background-color: #ffffff;
            }
        """)

        # 2. 键值输入框
        edit_val = QLineEdit(val_text)
        edit_val.setPlaceholderText("值...")
        edit_val.setStyleSheet("""
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
                color: #0f172a;
            }
            QLineEdit:focus {
                border-color: #2563eb;
                background-color: #ffffff;
            }
        """)

        # 3. 红色高亮圆形矢量垃圾桶删除按钮 (纯原生矢量渲染，彻底杜绝 Emoji 灰色铁丝网)
        btn_delete = RedTrashButton(parent=row_widget, is_circle=True)
        btn_delete.setFixedSize(30, 30)
        btn_delete.setToolTip("删除该项配置")

        tuple_ref = (edit_key, edit_val, row_widget)
        self.row_widgets.append(tuple_ref)

        # 绑定删除事件
        btn_delete.clicked.connect(lambda: self._on_delete_row(tuple_ref))

        row_layout.addWidget(edit_key)
        row_layout.addWidget(edit_val, stretch=1)
        row_layout.addWidget(btn_delete)

        self.rows_layout.addWidget(row_widget)

    def _on_delete_row(self, tuple_ref: Tuple[QLineEdit, QLineEdit, QWidget]):
        """从界面与记录中移除对应行"""
        if tuple_ref in self.row_widgets:
            self.row_widgets.remove(tuple_ref)
            _, _, row_widget = tuple_ref
            self.rows_layout.removeWidget(row_widget)
            row_widget.deleteLater()

    def _on_add_device(self):
        """自动计算已有设备数并追加『设备N』"""
        dev_count = sum(1 for k, _, _ in self.row_widgets if k.text().strip().startswith("设备")) + 1
        self._add_row_ui(f"设备{dev_count}", "")
        # 自动滚屏到底部
        self._scroll_to_bottom()

    def _on_add_user(self):
        """自动计算已有用户数并追加『私聊用户N』"""
        user_count = sum(1 for k, _, _ in self.row_widgets if k.text().strip().startswith("私聊用户")) + 1
        self._add_row_ui(f"私聊用户{user_count}", "")
        self._scroll_to_bottom()

    def _on_add_custom(self):
        """增加空白普通项"""
        self._add_row_ui("", "")
        self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        """平滑滚动到底部"""
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(50, lambda: self.scroll_area.verticalScrollBar().setValue(
            self.scroll_area.verticalScrollBar().maximum()
        ))

    def _on_save(self):
        """收集所有有效字段数据并保存"""
        collected = []
        for edit_key, edit_val, _ in self.row_widgets:
            k = edit_key.text().strip()
            v = edit_val.text().strip()
            if k:  # 只保留有 key 的项
                collected.append({"key": k, "val": v})
        self.fields_data = collected
        self.accept()

    def get_receipt_fields(self) -> List[Dict[str, str]]:
        """获取结构化字段列表"""
        return self.fields_data

    def get_receipt_dict(self) -> Dict[str, str]:
        """获取扁平键值对映射字典"""
        return {item["key"]: item["val"] for item in self.fields_data if item.get("key")}
