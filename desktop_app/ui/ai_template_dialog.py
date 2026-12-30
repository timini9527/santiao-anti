# -*- coding: utf-8 -*-
"""
AI 输出模板管理对话框：
支持查看内置模板、基于内置模板一键复制派生自定义模板、新建/编辑/删除自定义模板，
以及从本地 .md / .txt 文件导入输出格式模板。
"""
from __future__ import annotations

import os
from typing import List, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from desktop_app.ai.template_store import (
    AI_TEMPLATES_FILE,
    SCOPE_TESTCASE,
    AiOutputTemplate,
    delete_custom_template,
    list_templates,
    save_custom_template,
)
from desktop_app.ui.widgets import apply_lucide_icon, show_app_message


class AiTemplateDialog(QDialog):
    """AI 输出模板管理与编辑弹窗"""

    def __init__(
        self,
        scope: str,
        current_template_id: str = "",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._scope = scope
        self._templates: List[AiOutputTemplate] = []
        self._selected_template_id: str = current_template_id
        self._editing_custom_id: Optional[str] = None
        self._is_creating_new: bool = False

        scope_title = "需求生成用例 · 输出模板管理" if scope == SCOPE_TESTCASE else "失败报告分析 · 输出模板管理"
        self.setWindowTitle(scope_title)
        self.resize(920, 600)
        self.setStyleSheet("QDialog { background: #ffffff; }")

        self._init_ui()
        self._reload_list(select_id=current_template_id)

    @property
    def selected_template_id(self) -> str:
        return self._selected_template_id

    def _init_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        hint_lbl = QLabel(
            f"选择内置模板直接使用，或复制/新建自定义模板（支持导入 .md / .txt 规范文件）。"
            f"自定义模板本机存储路径：{AI_TEMPLATES_FILE}"
        )
        hint_lbl.setWordWrap(True)
        hint_lbl.setStyleSheet("color: #64748b; font-size: 11px;")
        root.addWidget(hint_lbl)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)
        splitter.setStyleSheet("QSplitter::handle { background: transparent; }")

        # 左侧模板列表与快捷操作
        left_box = QFrame()
        left_box.setObjectName("tplLeftBox")
        left_box.setStyleSheet(
            "QFrame#tplLeftBox { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        left_layout = QVBoxLayout(left_box)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        btn_new = QPushButton("新建")
        btn_new.setFixedHeight(28)
        btn_new.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_new.setStyleSheet(self._primary_btn_qss())
        apply_lucide_icon(btn_new, "plus.svg", "#ffffff", 13)
        btn_new.clicked.connect(self._on_new_template)
        btn_row.addWidget(btn_new)

        btn_dup = QPushButton("复制派生")
        btn_dup.setFixedHeight(28)
        btn_dup.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_dup.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(btn_dup, "copy.svg", "#2563eb", 13)
        btn_dup.clicked.connect(self._on_duplicate_template)
        btn_row.addWidget(btn_dup)

        btn_imp = QPushButton("导入文件")
        btn_imp.setFixedHeight(28)
        btn_imp.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_imp.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_imp, "book_open.svg", "#475569", 13)
        btn_imp.clicked.connect(self._on_import_template_file)
        btn_row.addWidget(btn_imp)
        left_layout.addLayout(btn_row)

        self.list_widget = QListWidget()
        self.list_widget.setStyleSheet("""
            QListWidget {
                background: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 4px;
                font-size: 12px;
                color: #0f172a;
            }
            QListWidget::item {
                padding: 8px 8px;
                border-radius: 6px;
                margin-bottom: 4px;
            }
            QListWidget::item:selected {
                background: #eff6ff;
                color: #1d4ed8;
                font-weight: 700;
            }
        """)
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        left_layout.addWidget(self.list_widget, stretch=1)

        # 右侧编辑面板
        right_box = QFrame()
        right_box.setObjectName("tplRightBox")
        right_box.setStyleSheet(
            "QFrame#tplRightBox { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        right_layout = QVBoxLayout(right_box)
        right_layout.setContentsMargins(12, 12, 12, 12)
        right_layout.setSpacing(8)

        self.lbl_mode_badge = QLabel("内置只读模板")
        self.lbl_mode_badge.setStyleSheet(
            "color: #475569; font-size: 11px; font-weight: 700; background: #f1f5f9; "
            "border-radius: 4px; padding: 3px 8px;"
        )
        right_layout.addWidget(self.lbl_mode_badge, alignment=Qt.AlignmentFlag.AlignLeft)

        input_qss = (
            "QLineEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; "
            "padding: 4px 8px; font-size: 12px; color: #0f172a; } "
            "QLineEdit:read-only { background: #f8fafc; color: #475569; }"
        )
        lbl_qss = "font-weight: 700; color: #334155; font-size: 12px;"

        l_name = QLabel("模板名称")
        l_name.setStyleSheet(lbl_qss)
        self.edit_name = QLineEdit()
        self.edit_name.setFixedHeight(30)
        self.edit_name.setPlaceholderText("例如：我们团队的 7 列功能用例模板")
        self.edit_name.setStyleSheet(input_qss)

        l_desc = QLabel("模板简介")
        l_desc.setStyleSheet(lbl_qss)
        self.edit_desc = QLineEdit()
        self.edit_desc.setFixedHeight(30)
        self.edit_desc.setPlaceholderText("简述该模板适用的业务场景与格式特点")
        self.edit_desc.setStyleSheet(input_qss)

        l_body = QLabel("输出格式模板 / 系统规则指令（AI 将严格按此结构与列名输出）")
        l_body.setStyleSheet(lbl_qss)
        self.txt_content = QPlainTextEdit()
        self.txt_content.setPlaceholderText(
            "在此编写你期望的 Markdown 章节结构、表格表头列名、编号前缀、优先级规则或示例行..."
        )
        self.txt_content.setStyleSheet(
            "QPlainTextEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; "
            "padding: 8px; font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "font-size: 12px; color: #0f172a; } "
            "QPlainTextEdit:read-only { background: #f8fafc; color: #475569; }"
        )

        right_layout.addWidget(l_name)
        right_layout.addWidget(self.edit_name)
        right_layout.addWidget(l_desc)
        right_layout.addWidget(self.edit_desc)
        right_layout.addWidget(l_body)
        right_layout.addWidget(self.txt_content, stretch=1)

        edit_bar = QHBoxLayout()
        edit_bar.setSpacing(8)
        self.btn_save = QPushButton("保存自定义模板")
        self.btn_save.setFixedHeight(30)
        self.btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save.setStyleSheet(self._primary_btn_qss())
        apply_lucide_icon(self.btn_save, "save.svg", "#ffffff", 13)
        self.btn_save.clicked.connect(self._on_save_custom)
        edit_bar.addWidget(self.btn_save)

        self.btn_delete = QPushButton("删除模板")
        self.btn_delete.setFixedHeight(30)
        self.btn_delete.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(self.btn_delete, "trash_2.svg", "#dc2626", 13)
        self.btn_delete.clicked.connect(self._on_delete_custom)
        edit_bar.addWidget(self.btn_delete)
        edit_bar.addStretch()

        btn_use = QPushButton("应用选中模板")
        btn_use.setFixedHeight(30)
        btn_use.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_use.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(btn_use, "check.svg", "#2563eb", 13)
        btn_use.clicked.connect(self._on_apply_and_close)
        edit_bar.addWidget(btn_use)
        right_layout.addLayout(edit_bar)

        splitter.addWidget(left_box)
        splitter.addWidget(right_box)
        splitter.setSizes([270, 620])
        root.addWidget(splitter, stretch=1)

    def _reload_list(self, select_id: str = "") -> None:
        self._templates = list_templates(self._scope)
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        target_row = 0
        for idx, tpl in enumerate(self._templates):
            tag = "[内置]" if tpl.is_builtin else "[自定义]"
            item = QListWidgetItem(f"{tag} {tpl.name}")
            item.setData(Qt.ItemDataRole.UserRole, tpl.template_id)
            self.list_widget.addItem(item)
            if select_id and tpl.template_id == select_id:
                target_row = idx
        self.list_widget.blockSignals(False)
        if self._templates:
            self.list_widget.setCurrentRow(target_row)
            self._on_row_changed(target_row)

    def _set_editor_editable(self, editable: bool, badge_text: str) -> None:
        self.edit_name.setReadOnly(not editable)
        self.edit_desc.setReadOnly(not editable)
        self.txt_content.setReadOnly(not editable)
        self.btn_save.setEnabled(editable)
        self.lbl_mode_badge.setText(badge_text)
        if editable:
            self.lbl_mode_badge.setStyleSheet(
                "color: #1d4ed8; font-size: 11px; font-weight: 700; background: #eff6ff; "
                "border-radius: 4px; padding: 3px 8px;"
            )
        else:
            self.lbl_mode_badge.setStyleSheet(
                "color: #475569; font-size: 11px; font-weight: 700; background: #f1f5f9; "
                "border-radius: 4px; padding: 3px 8px;"
            )

    def _on_row_changed(self, row: int) -> None:
        if row < 0 or row >= len(self._templates):
            return
        tpl = self._templates[row]
        self._is_creating_new = False
        self._selected_template_id = tpl.template_id
        self._editing_custom_id = None if tpl.is_builtin else tpl.template_id

        self.edit_name.setText(tpl.name)
        self.edit_name.setCursorPosition(0)
        self.edit_desc.setText(tpl.description)
        self.edit_desc.setCursorPosition(0)
        self.edit_desc.setToolTip(tpl.description)
        self.txt_content.setPlainText(tpl.content)

        if tpl.is_builtin:
            self._set_editor_editable(False, "内置只读模板 · 如需修改请点左侧【复制派生】")
            self.btn_delete.setEnabled(False)
        else:
            self._set_editor_editable(True, "用户自定义模板 · 支持自由编辑与保存")
            self.btn_delete.setEnabled(True)

    def _on_new_template(self) -> None:
        self._is_creating_new = True
        self._editing_custom_id = None
        self.list_widget.clearSelection()
        self.edit_name.clear()
        self.edit_desc.clear()
        if self._scope == SCOPE_TESTCASE:
            starter = (
                "请严格按以下自定义模板输出测试用例文档（全部使用简体中文）：\n\n"
                "1. 固定表格表头（严禁改名）：\n"
                "| 用例编号 | 优先级 | 模块 | 测试点 | 前置条件 | 操作步骤 | 预期结果 |\n\n"
                "2. 规则要求：\n"
                "- 编号格式：TC_<模块>_<三位序号>\n"
                "- 按 P0 -> P1 -> P2 排序，覆盖冒烟、正向、反向、异常与边界值\n"
                "- 多步骤与多预期在单元格内使用 <br> 分行编号\n"
            )
        else:
            starter = (
                "请严格按以下自定义模板输出失败分析报告（全部使用简体中文）：\n\n"
                "### 1. 一句话根因结论\n"
                "### 2. 责任归属（客户端研发 / 服务端研发 / 自动化脚本 / 环境）\n"
                "### 3. 复现步骤与关键报错摘录\n"
                "### 4. 修复建议\n"
            )
        self.txt_content.setPlainText(starter)
        self._set_editor_editable(True, "正在新建自定义模板 · 编辑后点击【保存自定义模板】")
        self.btn_delete.setEnabled(False)
        self.edit_name.setFocus()

    def _on_duplicate_template(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self._templates):
            self._on_new_template()
            return
        src = self._templates[row]
        self._is_creating_new = True
        self._editing_custom_id = None
        self.list_widget.clearSelection()
        self.edit_name.setText(f"{src.name} (自定义)")
        self.edit_name.setCursorPosition(0)
        self.edit_desc.setText(src.description)
        self.edit_desc.setCursorPosition(0)
        self.edit_desc.setToolTip(src.description)
        self.txt_content.setPlainText(src.content)
        self._set_editor_editable(True, "已复制模板内容 · 修改后点击【保存自定义模板】")
        self.btn_delete.setEnabled(False)
        self.edit_name.setFocus()

    def _on_import_template_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "导入模板文件",
            "",
            "模板文件 (*.md *.markdown *.txt);;所有文件 (*.*)",
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                raw_bytes = f.read()
            decoded = None
            for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
                try:
                    decoded = raw_bytes.decode(enc)
                    break
                except UnicodeDecodeError:
                    continue
            raw = (decoded if decoded is not None else raw_bytes.decode("utf-8", errors="ignore")).strip()
        except Exception as exc:
            show_app_message(self, "warning", "导入失败", f"读取模板文件失败：{exc}")
            return
        if not raw:
            show_app_message(self, "info", "提示", "所选文件内容为空。")
            return

        self._is_creating_new = True
        self._editing_custom_id = None
        self.list_widget.clearSelection()
        base_name = os.path.splitext(os.path.basename(path))[0]
        self.edit_name.setText(base_name)
        self.edit_name.setCursorPosition(0)
        desc_text = f"从本地文件导入：{os.path.basename(path)}"
        self.edit_desc.setText(desc_text)
        self.edit_desc.setCursorPosition(0)
        self.edit_desc.setToolTip(desc_text)
        self.txt_content.setPlainText(
            "请严格按照下方参考模板的章节结构、表头列名、编号规则与写作风格输出内容（不要照搬示例业务数据，仅套用格式与规范）：\n\n"
            + raw[:12000]
        )
        self._set_editor_editable(True, "已从本地导入模板 · 确认后点击【保存自定义模板】")
        self.btn_delete.setEnabled(False)

    def _on_save_custom(self) -> None:
        try:
            saved = save_custom_template(
                scope=self._scope,
                name=self.edit_name.text(),
                content=self.txt_content.toPlainText(),
                description=self.edit_desc.text(),
                template_id=None if self._is_creating_new else self._editing_custom_id,
            )
        except Exception as exc:
            show_app_message(self, "warning", "保存失败", str(exc))
            return
        self._selected_template_id = saved.template_id
        self._reload_list(select_id=saved.template_id)
        show_app_message(self, "success", "保存成功", f"自定义模板「{saved.name}」已保存。")

    def _on_delete_custom(self) -> None:
        if not self._editing_custom_id:
            return
        if not show_app_message(
            self,
            "warning_confirm",
            "确认删除模板",
            f"确定要删除自定义模板「{self.edit_name.text().strip()}」吗？",
            buttons=["确认删除", "取消"],
        ):
            return
        if delete_custom_template(self._editing_custom_id):
            self._reload_list()

    def _on_apply_and_close(self) -> None:
        if self._is_creating_new and self.edit_name.text().strip() and self.txt_content.toPlainText().strip():
            try:
                saved = save_custom_template(
                    scope=self._scope,
                    name=self.edit_name.text(),
                    content=self.txt_content.toPlainText(),
                    description=self.edit_desc.text(),
                )
                self._selected_template_id = saved.template_id
            except Exception as exc:
                show_app_message(self, "warning", "保存失败", str(exc))
                return
        self.accept()

    @staticmethod
    def _primary_btn_qss() -> str:
        return (
            "QPushButton { background: #2563eb; color: #ffffff; border: 1px solid #2563eb; "
            "border-radius: 6px; padding: 0 12px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #1d4ed8; } "
            "QPushButton:disabled { background: #93c5fd; border-color: #93c5fd; }"
        )

    @staticmethod
    def _secondary_btn_qss() -> str:
        return (
            "QPushButton { background: #ffffff; color: #2563eb; border: 1px solid #bfdbfe; "
            "border-radius: 6px; padding: 0 10px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #eff6ff; }"
        )

    @staticmethod
    def _neutral_btn_qss() -> str:
        return (
            "QPushButton { background: #ffffff; color: #334155; border: 1px solid #cbd5e1; "
            "border-radius: 6px; padding: 0 10px; font-size: 12px; font-weight: 600; } "
            "QPushButton:hover { background: #f8fafc; }"
        )

    @staticmethod
    def _danger_btn_qss() -> str:
        return (
            "QPushButton { background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 0 12px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #fee2e2; } "
            "QPushButton:disabled { background: #f8fafc; color: #cbd5e1; border-color: #e2e8f0; }"
        )

