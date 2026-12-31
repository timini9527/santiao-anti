# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - AI 智能测试助手
=======================================================
Phase 1 交付范围：
1. 顶部统一模型配置抽屉（OpenAI 兼容多供应商预设 + 本机隔离密钥存储 + 连通性检测）；
2. 失败报告自动分析（支持单条失败用例图文多模态深度归因 & 整份报告失败聚类，联动报告中心直达）；
3. 需求生成测试用例（支持粘贴 PRD / 导入 .md/.txt/.docx/.pdf / 附带原型截图，对齐 gen-testcases 8 列表格规范，一键导出 XMind / Word / PDF / CSV / HTML / Markdown）；
4. 二期「辅助写脚本」与三期「AI 操作真机」占位演进视图。
"""
from __future__ import annotations

import html
import os
import re
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from PyQt6.QtCore import QBuffer, QIODevice, QMimeData, QPoint, QSize, QSizeF, Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QImage, QPageLayout, QPageSize, QPdfWriter, QPixmap, QTextDocument
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from desktop_app.ai.config_store import (
    AI_PROVIDER_PRESETS,
    AI_SECRET_FILE,
    AiSettings,
    get_provider_preset,
    load_ai_settings,
    load_provider_api_key,
    reset_ai_settings,
    save_ai_settings,
)
from desktop_app.ai.history_store import (
    TestcaseHistoryItem,
    add_report_history,
    add_tc_history,
    clear_report_history,
    clear_tc_history,
    delete_report_history_item,
    delete_tc_history_item,
    ensure_report_files_dir,
    ensure_tc_files_dir,
    list_report_history,
    list_tc_history,
)
from desktop_app.ai.llm_client import (
    AiClientError,
    fetch_available_models,
    stream_chat_completion,
    test_ai_connection,
)
from desktop_app.ai.markdown_renderer import (
    render_markdown_to_html,
    unwrap_outer_markdown_fence,
)
from desktop_app.ai.prompts import BATCH_REPORT_SUMMARY_PROMPT
from desktop_app.ai.report_analyzer import (
    FailedCaseRecord,
    build_batch_summary_prompt,
    build_single_case_prompt,
    delete_failed_case_record,
    load_failed_cases_from_report,
)
from desktop_app.ai.template_store import (
    SCOPE_REPORT,
    SCOPE_TESTCASE,
    get_template_by_id,
    list_templates,
)
from desktop_app.ai.testcase_generator import (
    build_testcase_generation_prompt,
    export_testcases_to_csv,
    export_testcases_to_html,
    export_testcases_to_markdown,
    export_testcases_to_word,
    export_testcases_to_xmind,
    parse_clipboard_html,
    parse_markdown_testcase_tables,
    read_requirement_file_with_images,
    save_image_bytes_to_cache,
)
from desktop_app.config import desktop_config
from desktop_app.core.operation_logger import log_user_op
from desktop_app.core.report_scanner import delete_report_batch, scan_available_reports
from desktop_app.ui.ai_template_dialog import AiTemplateDialog
from desktop_app.ui.widgets import (
    apply_lucide_icon,
    apply_translucent_combo_popup,
    apply_translucent_menu_style,
    create_console_header,
    create_icon_heading,
    get_lucide_icon,
    get_lucide_pixmap,
    show_app_message,
)


class _RequirementPasteEdit(QPlainTextEdit):
    """支持富文本表格转 Markdown 与剪贴板/图文图片自动提取的需求输入框。"""

    paste_payload_sig = pyqtSignal(list, str)

    _IMAGE_EXTS = frozenset((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"))

    def canInsertFromMimeData(self, source: Optional[QMimeData]) -> bool:
        if source is None:
            return False
        if source.hasImage() or source.hasUrls() or source.hasHtml() or source.hasText():
            return True
        return super().canInsertFromMimeData(source)

    @staticmethod
    def _save_qimage_from_mime(source: QMimeData) -> Optional[str]:
        raw_img = source.imageData()
        if isinstance(raw_img, QPixmap):
            qimg = raw_img.toImage()
        elif isinstance(raw_img, QImage):
            qimg = raw_img
        else:
            return None
        if qimg.isNull():
            return None
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        ok = qimg.save(buf, "PNG")
        buf.close()
        if not ok:
            return None
        return save_image_bytes_to_cache(bytes(buf.data()), prefix="paste_img", min_edge_px=24)

    def insertFromMimeData(self, source: Optional[QMimeData]) -> None:
        if source is None:
            return

        # 1. 从文件管理器直接复制粘贴本地图片文件
        if source.hasUrls():
            url_imgs: List[str] = []
            for url in source.urls():
                if url.isLocalFile():
                    fp = url.toLocalFile()
                    if os.path.isfile(fp) and os.path.splitext(fp)[1].lower() in self._IMAGE_EXTS:
                        url_imgs.append(fp)
            if url_imgs:
                self.paste_payload_sig.emit(url_imgs, f"已粘贴 {len(url_imgs)} 张本地图片")
                return

        # 2. 富文本 HTML 粘贴（Word / WPS / 飞书 / 钉钉 / 网页含表格或内嵌图片）
        if source.hasHtml():
            html_str = source.html() or ""
            low_html = html_str.lower()
            if "<table" in low_html or "<img" in low_html:
                md_text, html_imgs, has_table = parse_clipboard_html(html_str)
                if not html_imgs and source.hasImage():
                    saved = self._save_qimage_from_mime(source)
                    if saved:
                        html_imgs.append(saved)
                        if not md_text:
                            md_text = "[原型图]"
                if md_text:
                    self.insertPlainText(md_text)
                hints: List[str] = []
                if has_table:
                    hints.append("已保留粘贴表格为 Markdown 格式")
                if html_imgs:
                    hints.append(f"已自动提取 {len(html_imgs)} 张图片")
                if hints:
                    self.paste_payload_sig.emit(html_imgs, "，".join(hints))
                if md_text or html_imgs:
                    return

        # 3. 剪贴板直接截图 / 复制的图片数据（微信/QQ/系统截屏/右键复制图片）
        if source.hasImage():
            saved = self._save_qimage_from_mime(source)
            if saved:
                if source.hasText() and source.text().strip():
                    self.insertPlainText(source.text())
                self.paste_payload_sig.emit([saved], "已从剪贴板直接粘贴 1 张原型图片")
                return

        super().insertFromMimeData(source)


class _AiConnTestWorker(QThread):
    """后台异步检测大模型 API 连通性。"""

    done_sig = pyqtSignal(bool, str)

    def __init__(self, settings: AiSettings, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._settings = settings

    def run(self) -> None:
        ok, msg = test_ai_connection(self._settings)
        self.done_sig.emit(ok, msg)


class _AiModelFetchWorker(QThread):
    """后台异步拉取当前网关支持的模型 ID 列表。"""

    done_sig = pyqtSignal(bool, list, str, str)

    def __init__(self, settings: AiSettings, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._settings = settings

    def run(self) -> None:
        ok, models, norm_base, msg = fetch_available_models(self._settings)
        self.done_sig.emit(ok, models, norm_base, msg)


class _AiStreamWorker(QThread):
    """后台流式调用大模型，支持随时通过 cancel() 即时断开底层 HTTP 流。"""

    chunk_sig = pyqtSignal(str)
    status_sig = pyqtSignal(str)
    done_sig = pyqtSignal(str, bool)
    error_sig = pyqtSignal(str)

    def __init__(
        self,
        settings: AiSettings,
        system_prompt: str,
        user_text: str,
        image_paths: Optional[List[str]] = None,
        max_tokens: int = 4096,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self._settings = settings
        self._system_prompt = system_prompt
        self._user_text = user_text
        self._image_paths = list(image_paths or [])
        self._max_tokens = max_tokens
        self._cancel_event = threading.Event()
        self._resp_lock = threading.Lock()
        self._active_resp: Any = None

    def _set_active_response(self, resp: Any) -> None:
        with self._resp_lock:
            self._active_resp = resp
        if resp is not None and self._cancel_event.is_set():
            self._close_response_safely(resp)

    @staticmethod
    def _close_response_safely(resp: Any) -> None:
        import socket as _socket

        try:
            raw = getattr(resp, "raw", None)
            fp = getattr(raw, "_fp", None)
            buf = getattr(fp, "fp", None)
            sock_io = getattr(buf, "raw", None)
            raw_sock = getattr(sock_io, "_sock", None)
            if raw_sock is not None:
                # SocketIO 会持有 _io_refs=1 导致普通 sock.close() 延迟生效，
                # 需先 shutdown 再调用 _real_close() 立刻唤醒阻塞在 recv() 的内核套接字
                try:
                    raw_sock.shutdown(_socket.SHUT_RDWR)
                except Exception:
                    pass
                try:
                    if hasattr(raw_sock, "_real_close"):
                        raw_sock._real_close()
                    else:
                        raw_sock.close()
                except Exception:
                    pass
            if raw is not None and hasattr(raw, "close"):
                raw.close()
            resp.close()
        except Exception:
            pass

    def cancel(self) -> None:
        self._cancel_event.set()
        with self._resp_lock:
            resp = self._active_resp
        if resp is not None:
            self._close_response_safely(resp)

    def is_cancelled(self) -> bool:
        return self._cancel_event.is_set()

    def run(self) -> None:
        try:
            full_text = stream_chat_completion(
                settings=self._settings,
                system_prompt=self._system_prompt,
                user_text=self._user_text,
                image_paths=self._image_paths,
                on_chunk=self.chunk_sig.emit,
                cancel_event=self._cancel_event,
                max_tokens=self._max_tokens,
                on_status=self.status_sig.emit,
                on_response=self._set_active_response,
            )
            self.done_sig.emit(full_text, self._cancel_event.is_set())
        except AiClientError as exc:
            self.error_sig.emit(str(exc))
        except Exception as exc:
            self.error_sig.emit(f"AI 任务执行异常：{exc}")


class _ReportLoadWorker(QThread):
    """后台扫描可用历史报告列表，避免切页阻塞主线程。"""

    done_sig = pyqtSignal(list)

    def run(self) -> None:
        try:
            self.done_sig.emit(scan_available_reports() or [])
        except Exception:
            self.done_sig.emit([])


class _TcHistoryCard(QFrame):
    """对齐接口压测历史战报风格的圆角测试用例历史卡片（支持点击回看、勾选批量删除与单条删除）。"""

    replay_requested = pyqtSignal(object)
    delete_requested = pyqtSignal(str)
    check_changed = pyqtSignal()

    def __init__(self, item: TestcaseHistoryItem, count_suffix: str = "条用例", parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.item = item
        self._active = False
        self.setObjectName("tcHistCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._apply_card_style(False)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 9, 10, 9)
        lay.setSpacing(6)

        row1 = QHBoxLayout()
        row1.setSpacing(7)

        self.chk_select = QCheckBox()
        self.chk_select.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_select.setToolTip("勾选此条用于批量删除")
        self.chk_select.stateChanged.connect(lambda _s: self.check_changed.emit())
        row1.addWidget(self.chk_select)

        lbl_mod = QLabel(item.module_name or "未命名模块")
        lbl_mod.setStyleSheet(
            "background-color: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; "
            "border-radius: 5px; padding: 1px 7px; font-size: 11px; font-weight: 700;"
        )
        row1.addWidget(lbl_mod)

        lbl_cnt = QLabel(f"{item.case_count} {count_suffix}")
        lbl_cnt.setStyleSheet(
            "background-color: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; "
            "border-radius: 9px; padding: 1px 7px; font-size: 11px; font-weight: 700;"
        )
        row1.addWidget(lbl_cnt)

        if item.template_name:
            lbl_tpl = QLabel(item.template_name)
            lbl_tpl.setStyleSheet(
                "background-color: #f8fafc; color: #475569; border: 1px solid #e2e8f0; "
                "border-radius: 5px; padding: 1px 6px; font-size: 11px; font-weight: 600;"
            )
            row1.addWidget(lbl_tpl)

        lbl_time = QLabel(item.created_at or "-")
        lbl_time.setStyleSheet(
            "color: #64748b; font-size: 11px; font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "background: transparent; border: none;"
        )
        row1.addWidget(lbl_time)
        row1.addStretch()

        btn_del = QPushButton("")
        btn_del.setFixedSize(22, 22)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setToolTip("删除此条历史记录及归档文件")
        apply_lucide_icon(btn_del, "trash_2.svg", "#94a3b8", 12)
        btn_del.setStyleSheet(
            "QPushButton { background: transparent; border: none; border-radius: 5px; } "
            "QPushButton:hover { background-color: #fef2f2; }"
        )
        rid = item.record_id
        btn_del.clicked.connect(lambda _c=False, rec_id=rid: self.delete_requested.emit(rec_id))
        row1.addWidget(btn_del)
        lay.addLayout(row1)

        summary_txt = item.requirement_preview or "点击此卡片回看完整测试用例内容"
        lbl_desc = QLabel(summary_txt)
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(
            "color: #334155; font-size: 12px; font-weight: 500; padding-left: 24px; "
            "background: transparent; border: none;"
        )
        lay.addWidget(lbl_desc)

    def is_checked(self) -> bool:
        return self.chk_select.isChecked()

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self._apply_card_style(active)

    def _apply_card_style(self, active: bool) -> None:
        if active:
            self.setStyleSheet(
                "QFrame#tcHistCard { background-color: #ffffff; border: 1.5px solid #2563eb; border-radius: 8px; }"
            )
        else:
            self.setStyleSheet(
                "QFrame#tcHistCard { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; } "
                "QFrame#tcHistCard:hover { background-color: #f8fafc; border-color: #93c5fd; }"
            )

    def mousePressEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            if child is not self.chk_select:
                self.replay_requested.emit(self.item)
        super().mousePressEvent(event)


def _build_tc_empty_state_card(icon_svg: str, title: str, desc: str) -> QFrame:
    """对齐全站历史战报空态的纯白居中引导卡片。"""
    wrap = QFrame()
    wrap.setObjectName("tcHistEmptyWrap")
    wrap.setStyleSheet(
        "QFrame#tcHistEmptyWrap { background-color: #ffffff; border: 1px solid #f1f5f9; border-radius: 8px; }"
    )
    lay = QVBoxLayout(wrap)
    lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lay.setSpacing(10)

    icon_circle = QLabel()
    icon_circle.setFixedSize(46, 46)
    icon_circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_circle.setStyleSheet("background-color: #eff6ff; border-radius: 23px; border: none;")
    icon_circle.setPixmap(get_lucide_pixmap(icon_svg, "#2563eb", size=20))
    lay.addWidget(icon_circle, alignment=Qt.AlignmentFlag.AlignHCenter)

    lbl_t = QLabel(title)
    lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_t.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 800; background: transparent; border: none;")
    lay.addWidget(lbl_t)

    lbl_d = QLabel(desc)
    lbl_d.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_d.setWordWrap(True)
    lbl_d.setFixedWidth(300)
    lbl_d.setStyleSheet("color: #64748b; font-size: 12px; background: transparent; border: none;")
    lay.addWidget(lbl_d, alignment=Qt.AlignmentFlag.AlignHCenter)
    return wrap


class AiPage(QWidget):
    """AI 智能测试助手主工作台（4 大业务子模块 + 顶部统一模型配置）"""

    # 四个主功能页签对应的 Lucide SVG 图标（与桌面端全站图标规范一致）
    _MAIN_TAB_ICONS: tuple[str, ...] = (
        "list_checks.svg",
        "bug.svg",
        "file_pen.svg",
        "smartphone.svg",
    )

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._settings: AiSettings = load_ai_settings()
        self._reports_cache: List[Dict[str, Any]] = []
        self._failed_cases: List[FailedCaseRecord] = []
        self._req_images: List[str] = []

        self._report_raw_md: str = ""
        self._tc_raw_md: str = ""
        self._report_stream_buf: List[str] = []
        self._tc_stream_buf: List[str] = []
        self._report_raw_mode: bool = False
        self._tc_raw_mode: bool = False
        self._tc_history: List[TestcaseHistoryItem] = []
        self._tc_history_cards: List[_TcHistoryCard] = []
        self._active_tc_history_id: str = ""
        self._rep_history: List[TestcaseHistoryItem] = []
        self._rep_history_cards: List[_TcHistoryCard] = []
        self._active_rep_history_id: str = ""

        self._conn_worker: Optional[_AiConnTestWorker] = None
        self._model_fetch_worker: Optional[_AiModelFetchWorker] = None
        self._report_scan_worker: Optional[_ReportLoadWorker] = None
        self._report_ai_worker: Optional[_AiStreamWorker] = None
        self._tc_ai_worker: Optional[_AiStreamWorker] = None
        self._fetched_models: List[str] = list(self._settings.cached_models)

        self._pending_report_task_id: str = ""
        self._pending_auto_analyze: bool = False
        self._suppress_provider_change: bool = False

        # 测试用例生成实时耗时与阶段状态跟踪
        self._tc_gen_start_ts: float = 0.0
        self._tc_gen_stage: str = ""
        self._tc_gen_tpl_name: str = ""
        self._tc_gen_model_label: str = ""
        self._tc_gen_img_tip: str = ""
        self._tc_gen_preview_live: bool = False
        self._tc_elapsed_timer = QTimer(self)
        self._tc_elapsed_timer.setInterval(1000)
        self._tc_elapsed_timer.timeout.connect(self._update_tc_running_status)

        self._init_ui()
        self._load_settings_into_ui()
        QTimer.singleShot(350, self.refresh_reports_async)

    # ==========================================================================
    # UI 构建
    # ==========================================================================
    def _init_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(10)

        # 1. 顶部统一控制台 Header
        header_card, self.top_status_pill = create_console_header(
            icon_emoji="✨",
            main_title="AI 智能测试助手",
            sub_title="失败报告多模态归因 · PRD 标准化用例生成 · 辅助脚本与真机 Agent 演进工作台",
            on_refresh=self.refresh_reports_async,
            parent=self,
        )
        root.addWidget(header_card)

        # 2. 顶部可折叠模型配置卡片
        root.addWidget(self._create_model_config_card())

        # 3. 核心四板块 Tab 容器
        self.tab_widget = QTabWidget()
        self.tab_widget.setObjectName("aiMainTabs")
        self.tab_widget.setIconSize(QSize(14, 14))
        self.tab_widget.setStyleSheet("""
            QTabWidget#aiMainTabs::pane {
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                background: #ffffff;
                top: -1px;
            }
            QTabBar::tab {
                background: #f8fafc;
                color: #475569;
                border: 1px solid #e2e8f0;
                border-bottom: none;
                border-top-left-radius: 7px;
                border-top-right-radius: 7px;
                padding: 8px 16px;
                margin-right: 4px;
                font-size: 12px;
                font-weight: 700;
            }
            QTabBar::tab:hover {
                background: #eff6ff;
                color: #1d4ed8;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                color: #2563eb;
                border-color: #cbd5e1;
                border-bottom: 2px solid #2563eb;
            }
        """)

        self.tab_widget.addTab(self._create_testcase_gen_tab(), "需求生成用例")
        self.tab_widget.addTab(self._create_report_analysis_tab(), "失败报告分析")
        self.tab_widget.addTab(
            self._create_roadmap_tab(
                phase_badge="二期接入",
                title="AI 辅助写脚本（联动 UI 审查器）",
                summary="选中 Android / iOS / HarmonyOS 审查器节点后，一键发送节点属性与局部祖先 XML，按项目 AGENTS.md 三端分层规范自动产出可落盘代码。",
                highlights=[
                    "在【UI 审查】右侧属性面板新增「发往 AI 生成代码」直达按钮；",
                    "自动识别当前平台并按规范拆分 locators/ 定位器、pages/ 页面业务方法与 tests/ 扁平用例；",
                    "严格禁止 tests/ 层直接写定位器或套 try/except，生成后支持一键跑离线静态质量门禁校验。",
                ],
            ),
            "辅助写脚本 (二期)",
        )
        self.tab_widget.addTab(
            self._create_roadmap_tab(
                phase_badge="三期接入",
                title="AI 自动操作真机（视觉 + DOM 混合 Agent）",
                summary="复用控制台现有三端截屏与控制通道（ADB / WDA / HDC uitest），通过自然语言任务驱动真机探索测试，并内置完整安全护栏。",
                highlights=[
                    "混合决策闭环：实时截屏 + 轻量 DOM 树 → 视觉模型规划点击/滑动/输入动作 → 驱动三端真机；",
                    "强制安全护栏：默认最大步数上限、单步超时、随时「紧急停止」、可选「单步红框预览确认」；",
                    "高危动作（删除好友、退群、清空聊天记录等）强制暂停审批，跑通后支持将步骤轨迹一键导出为 Pytest 脚本草稿。",
                ],
            ),
            "AI 操作真机 (三期)",
        )
        self.tab_widget.currentChanged.connect(self._sync_main_tab_icons)
        self._sync_main_tab_icons(self.tab_widget.currentIndex())
        root.addWidget(self.tab_widget, stretch=1)

    def _sync_main_tab_icons(self, active_index: int) -> None:
        """同步主功能页签的 Lucide SVG 图标着色（激活态科技蓝，未激活态冷灰）。"""
        for idx, svg_name in enumerate(self._MAIN_TAB_ICONS):
            if idx < self.tab_widget.count():
                color = "#2563eb" if idx == active_index else "#475569"
                self.tab_widget.setTabIcon(idx, get_lucide_icon(svg_name, color, size=14))

    # ==========================================================================
    # 顶部模型配置卡片
    # ==========================================================================
    def _create_model_config_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("aiConfigCard")
        card.setStyleSheet(
            "QFrame#aiConfigCard { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        outer = QVBoxLayout(card)
        outer.setContentsMargins(12, 8, 12, 8)
        outer.setSpacing(8)

        # 摘要顶栏
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        head_wrap, _ = create_icon_heading(
            "sparkles.svg",
            "#7c3aed",
            "模型与接口配置",
            text_qss="font-weight: 800; color: #0f172a; font-size: 13px; background: transparent; border: none;",
            icon_size=14,
            parent=card,
        )
        top_row.addWidget(head_wrap)

        self.lbl_cfg_summary = QLabel("未配置模型")
        self.lbl_cfg_summary.setStyleSheet(
            "color: #475569; font-size: 11px; background: #f8fafc; border: 1px solid #e2e8f0; "
            "border-radius: 5px; padding: 2px 8px;"
        )
        top_row.addWidget(self.lbl_cfg_summary)

        self.lbl_key_badge = QLabel("未配置密钥")
        self.lbl_key_badge.setStyleSheet(
            "color: #b45309; font-size: 11px; font-weight: 700; background: #fffbeb; "
            "border: 1px solid #fde68a; border-radius: 5px; padding: 2px 8px;"
        )
        top_row.addWidget(self.lbl_key_badge)
        top_row.addStretch()

        self.btn_fetch_models = QPushButton("拉取模型")
        self.btn_fetch_models.setFixedHeight(28)
        self.btn_fetch_models.setToolTip("从当前 API Base URL 自动拉取可用模型列表供下拉选择")
        self.btn_fetch_models.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fetch_models.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(self.btn_fetch_models, "refresh.svg", "#2563eb", 13)
        self.btn_fetch_models.clicked.connect(self._on_fetch_models)
        top_row.addWidget(self.btn_fetch_models)

        self.btn_test_conn = QPushButton("测试连通")
        self.btn_test_conn.setFixedHeight(28)
        self.btn_test_conn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_test_conn.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(self.btn_test_conn, "plug.svg", "#2563eb", 13)
        self.btn_test_conn.clicked.connect(self._on_test_connection)
        top_row.addWidget(self.btn_test_conn)

        self.btn_reset_cfg = QPushButton("重置配置")
        self.btn_reset_cfg.setFixedHeight(28)
        self.btn_reset_cfg.setToolTip("恢复默认 AI 参数配置并清空本机已保存密钥与拉取的模型缓存")
        self.btn_reset_cfg.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_reset_cfg.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(self.btn_reset_cfg, "refresh.svg", "#dc2626", 12)
        self.btn_reset_cfg.clicked.connect(self._on_reset_config)
        top_row.addWidget(self.btn_reset_cfg)

        self.btn_toggle_cfg = QPushButton("展开配置")
        self.btn_toggle_cfg.setFixedHeight(28)
        self.btn_toggle_cfg.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_cfg.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(self.btn_toggle_cfg, "chevron_down.svg", "#475569", 13)
        self.btn_toggle_cfg.clicked.connect(self._toggle_config_panel)
        top_row.addWidget(self.btn_toggle_cfg)

        outer.addLayout(top_row)

        # 展开配置面板
        self.cfg_panel = QFrame()
        self.cfg_panel.setObjectName("aiConfigForm")
        self.cfg_panel.setStyleSheet(
            "QFrame#aiConfigForm { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; }"
        )
        grid = QGridLayout(self.cfg_panel)
        grid.setContentsMargins(10, 8, 10, 8)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)

        lbl_qss = "color: #334155; font-size: 12px; font-weight: 700; background: transparent; border: none;"
        input_qss = (
            "QLineEdit { background: #ffffff; color: #0f172a; border: 1px solid #cbd5e1; "
            "border-radius: 6px; padding: 4px 8px; font-size: 12px; } "
            "QLineEdit:hover { border-color: #94a3b8; } "
            "QLineEdit:focus { border: 1px solid #2563eb; }"
        )

        # Row 0: 供应商预设 + Base URL
        l_prov = QLabel("供应商预设")
        l_prov.setStyleSheet(lbl_qss)
        self.combo_provider = QComboBox()
        self.combo_provider.setFixedHeight(30)
        for p in AI_PROVIDER_PRESETS:
            self.combo_provider.addItem(p["label"], p["id"])
        apply_translucent_combo_popup(self.combo_provider)
        self.combo_provider.currentIndexChanged.connect(self._on_provider_changed)

        l_url = QLabel("API Base URL")
        l_url.setStyleSheet(lbl_qss)
        self.edit_base_url = QLineEdit()
        self.edit_base_url.setFixedHeight(30)
        self.edit_base_url.setPlaceholderText("例如 https://dashscope.aliyuncs.com/compatible-mode/v1")
        self.edit_base_url.setStyleSheet(input_qss)

        grid.addWidget(l_prov, 0, 0)
        grid.addWidget(self.combo_provider, 0, 1)
        grid.addWidget(l_url, 0, 2)
        grid.addWidget(self.edit_base_url, 0, 3, 1, 3)

        # Row 1: 文本模型（可下拉选择 + 手动输入）+ 视觉模型（可下拉选择 + 手动输入）
        l_tm = QLabel("文本模型")
        l_tm.setStyleSheet(lbl_qss)
        self.combo_text_model = QComboBox()
        self.combo_text_model.setEditable(True)
        self.combo_text_model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo_text_model.setFixedHeight(30)
        apply_translucent_combo_popup(self.combo_text_model)
        if self.combo_text_model.lineEdit() is not None:
            self.combo_text_model.lineEdit().setPlaceholderText("下拉选择或手动输入模型名（可点右上角【拉取模型】）")
        self.combo_text_model.currentTextChanged.connect(lambda _t: self._refresh_config_summary())

        l_vm = QLabel("视觉模型 (看图)")
        l_vm.setStyleSheet(lbl_qss)
        self.combo_vision_model = QComboBox()
        self.combo_vision_model.setEditable(True)
        self.combo_vision_model.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.combo_vision_model.setFixedHeight(30)
        apply_translucent_combo_popup(self.combo_vision_model)
        if self.combo_vision_model.lineEdit() is not None:
            self.combo_vision_model.lineEdit().setPlaceholderText("留空则自动复用文本模型，或下拉选择视觉模型")
        self.combo_vision_model.currentTextChanged.connect(lambda _t: self._refresh_config_summary())

        grid.addWidget(l_tm, 1, 0)
        grid.addWidget(self.combo_text_model, 1, 1)
        grid.addWidget(l_vm, 1, 2)
        grid.addWidget(self.combo_vision_model, 1, 3, 1, 3)

        # Row 2: API Key + 显隐 + 保存
        l_key = QLabel("API Key (本机隔离)")
        l_key.setStyleSheet(lbl_qss)
        self.edit_api_key = QLineEdit()
        self.edit_api_key.setFixedHeight(30)
        self.edit_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_api_key.setPlaceholderText("仅保存在本机用户目录，绝不写入项目代码仓库")
        self.edit_api_key.setStyleSheet(input_qss)

        self.chk_show_key = QCheckBox("显示密钥")
        self.chk_show_key.setStyleSheet("color: #334155; font-size: 12px; background: transparent;")
        self.chk_show_key.toggled.connect(
            lambda checked: self.edit_api_key.setEchoMode(
                QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
            )
        )

        self.btn_save_cfg = QPushButton("保存配置")
        self.btn_save_cfg.setFixedHeight(30)
        self.btn_save_cfg.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_save_cfg.setStyleSheet(self._primary_btn_qss())
        apply_lucide_icon(self.btn_save_cfg, "save.svg", "#ffffff", 13)
        self.btn_save_cfg.clicked.connect(self._on_save_config)

        grid.addWidget(l_key, 2, 0)
        grid.addWidget(self.edit_api_key, 2, 1, 1, 3)
        grid.addWidget(self.chk_show_key, 2, 4)
        grid.addWidget(self.btn_save_cfg, 2, 5)

        self.lbl_provider_hint = QLabel("")
        self.lbl_provider_hint.setWordWrap(True)
        self.lbl_provider_hint.setStyleSheet("color: #64748b; font-size: 11px; background: transparent;")
        grid.addWidget(self.lbl_provider_hint, 3, 0, 1, 6)

        grid.setColumnStretch(1, 3)
        grid.setColumnStretch(3, 3)

        # 若尚未配置 API Key，默认展开方便首次配置
        need_expand = not self._settings.api_key
        self.cfg_panel.setVisible(need_expand)
        self.btn_toggle_cfg.setText("收起配置" if need_expand else "展开配置")
        apply_lucide_icon(self.btn_toggle_cfg, "chevron_up.svg" if need_expand else "chevron_down.svg", "#475569", 13)

        outer.addWidget(self.cfg_panel)
        return card

    # ==========================================================================
    # Tab 1: 失败报告自动分析
    # ==========================================================================
    def _create_report_analysis_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)
        splitter.setStyleSheet("QSplitter::handle { background: transparent; }")

        # 左侧：顶部元信息配置（报告批次 + 输出模板，与需求生成用例对齐）+ 失败用例清单 + 现场预览 + 底部主操作栏
        left_frame = QFrame()
        left_frame.setObjectName("aiReportLeft")
        left_frame.setStyleSheet(
            "QFrame#aiReportLeft { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)

        meta_grid = QGridLayout()
        meta_grid.setHorizontalSpacing(8)
        meta_grid.setVerticalSpacing(6)
        lbl_qss = "font-weight: 700; color: #334155; font-size: 12px;"

        lbl_rep = QLabel("报告批次")
        lbl_rep.setStyleSheet(lbl_qss)
        rep_wrap = QHBoxLayout()
        rep_wrap.setContentsMargins(0, 0, 0, 0)
        rep_wrap.setSpacing(6)
        self.combo_reports = QComboBox()
        self.combo_reports.setFixedHeight(30)
        apply_translucent_combo_popup(self.combo_reports)
        self.combo_reports.currentIndexChanged.connect(self._on_report_batch_changed)

        self.btn_refresh_rep = QPushButton("")
        self.btn_refresh_rep.setFixedSize(30, 30)
        self.btn_refresh_rep.setToolTip("刷新本地历史测试报告")
        self.btn_refresh_rep.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh_rep.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(self.btn_refresh_rep, "refresh.svg", "#475569", 13)
        self.btn_refresh_rep.clicked.connect(self.refresh_reports_async)

        self.btn_delete_rep = QPushButton("")
        self.btn_delete_rep.setFixedSize(30, 30)
        self.btn_delete_rep.setEnabled(False)
        self.btn_delete_rep.setToolTip("删除报告批次（支持删除当前批次 / 清空全部报告）")
        self.btn_delete_rep.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_delete_rep.setStyleSheet(
            "QPushButton { background: #ffffff; color: #dc2626; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 0px; } "
            "QPushButton:hover { background: #fef2f2; border-color: #f87171; } "
            "QPushButton:pressed { background: #fee2e2; } "
            "QPushButton:disabled { background: #f8fafc; border-color: #e2e8f0; }"
        )
        apply_lucide_icon(self.btn_delete_rep, "trash_2.svg", "#dc2626", 13, disabled_color="#cbd5e1")
        self.btn_delete_rep.clicked.connect(self._on_click_delete_report_menu)

        rep_wrap.addWidget(self.combo_reports, stretch=1)
        rep_wrap.addWidget(self.btn_refresh_rep)
        rep_wrap.addWidget(self.btn_delete_rep)

        lbl_rep_tpl = QLabel("输出模板")
        lbl_rep_tpl.setStyleSheet(lbl_qss)
        tpl_wrap = QHBoxLayout()
        tpl_wrap.setContentsMargins(0, 0, 0, 0)
        tpl_wrap.setSpacing(6)
        self.combo_report_tpl = QComboBox()
        self.combo_report_tpl.setFixedHeight(30)
        apply_translucent_combo_popup(self.combo_report_tpl)
        self.combo_report_tpl.currentIndexChanged.connect(
            lambda _i: desktop_config.set("ai", "report_template_id", str(self.combo_report_tpl.currentData() or ""))
        )
        btn_manage_rep_tpl = QPushButton("管理模板")
        btn_manage_rep_tpl.setFixedHeight(30)
        btn_manage_rep_tpl.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_manage_rep_tpl.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_manage_rep_tpl, "settings.svg", "#475569", 13)
        btn_manage_rep_tpl.clicked.connect(lambda: self._open_template_manager(SCOPE_REPORT))
        tpl_wrap.addWidget(self.combo_report_tpl, stretch=1)
        tpl_wrap.addWidget(btn_manage_rep_tpl)

        meta_grid.addWidget(lbl_rep, 0, 0)
        meta_grid.addLayout(rep_wrap, 0, 1)
        meta_grid.addWidget(lbl_rep_tpl, 1, 0)
        meta_grid.addLayout(tpl_wrap, 1, 1)
        left_layout.addLayout(meta_grid)
        self._reload_template_combo(SCOPE_REPORT)

        row_sub = QHBoxLayout()
        self.lbl_failed_count = QLabel("失败 / 异常用例：0 条")
        self.lbl_failed_count.setStyleSheet("color: #dc2626; font-weight: 700; font-size: 12px;")
        row_sub.addWidget(self.lbl_failed_count)
        row_sub.addStretch()

        self.btn_batch_analyze = QPushButton("整份报告聚类分析")
        self.btn_batch_analyze.setFixedHeight(28)
        self.btn_batch_analyze.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_batch_analyze.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(self.btn_batch_analyze, "bar_chart_3.svg", "#2563eb", 13)
        self.btn_batch_analyze.clicked.connect(self._on_analyze_batch_report)
        row_sub.addWidget(self.btn_batch_analyze)
        left_layout.addLayout(row_sub)

        self.list_failed_cases = QListWidget()
        self.list_failed_cases.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_failed_cases.setStyleSheet("""
            QListWidget {
                background: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 4px;
                font-size: 12px;
                color: #0f172a;
            }
            QListWidget::item {
                background: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 0px;
                margin-bottom: 5px;
            }
            QListWidget::item:hover {
                border-color: #bfdbfe;
            }
            QListWidget::item:selected {
                background: #eff6ff;
                border: 1px solid #2563eb;
                color: #1e3a8a;
            }
        """)
        self.list_failed_cases.currentRowChanged.connect(self._on_failed_case_selected)
        left_layout.addWidget(self.list_failed_cases, stretch=3)

        # 选中用例摘要 & 失败截图缩略预览
        preview_box = QFrame()
        preview_box.setObjectName("aiCasePreview")
        preview_box.setStyleSheet(
            "QFrame#aiCasePreview { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; }"
        )
        pv_layout = QHBoxLayout(preview_box)
        pv_layout.setContentsMargins(8, 8, 8, 8)
        pv_layout.setSpacing(8)

        self.txt_case_preview = QPlainTextEdit()
        self.txt_case_preview.setReadOnly(True)
        self.txt_case_preview.setMaximumHeight(115)
        self.txt_case_preview.setPlaceholderText("选择上方失败用例后，这里将预览报错摘要与最后步骤...")
        self.txt_case_preview.setStyleSheet(
            "QPlainTextEdit { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 5px; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "font-size: 12px; color: #334155; padding: 4px; }"
        )
        pv_layout.addWidget(self.txt_case_preview, stretch=1)

        self.lbl_case_thumb = QLabel("无失败截图")
        self.lbl_case_thumb.setFixedSize(78, 115)
        self.lbl_case_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_case_thumb.setStyleSheet(
            "background: #ffffff; border: 1px dashed #cbd5e1; border-radius: 5px; color: #94a3b8; font-size: 11px;"
        )
        pv_layout.addWidget(self.lbl_case_thumb)
        left_layout.addWidget(preview_box)

        self.edit_report_extra = QLineEdit()
        self.edit_report_extra.setFixedHeight(30)
        self.edit_report_extra.setPlaceholderText("补充背景（选填，例如：本次为 iOS 18 真机回归 / 刚改过聊天页定位器）")
        self.edit_report_extra.setStyleSheet(
            "QLineEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; "
            "padding: 4px 8px; font-size: 12px; color: #0f172a; }"
        )
        left_layout.addWidget(self.edit_report_extra)

        self.chk_send_screenshot = QCheckBox("附带失败截图供视觉模型看图（需配置支持 Vision 的模型）")
        self.chk_send_screenshot.setChecked(True)
        self.chk_send_screenshot.setStyleSheet("color: #334155; font-size: 12px;")
        left_layout.addWidget(self.chk_send_screenshot)

        # 底部主操作栏（与需求生成用例完全对称：全宽主按钮 + 停止按钮）
        rep_gen_row = QHBoxLayout()
        rep_gen_row.setSpacing(6)
        self.btn_analyze_single = QPushButton("AI 深度归因（当前用例）")
        self.btn_analyze_single.setFixedHeight(34)
        self.btn_analyze_single.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_analyze_single.setStyleSheet(self._primary_btn_qss())
        apply_lucide_icon(self.btn_analyze_single, "sparkles.svg", "#ffffff", 14)
        self.btn_analyze_single.clicked.connect(self._on_analyze_single_case)
        rep_gen_row.addWidget(self.btn_analyze_single, stretch=1)

        self.btn_stop_report_ai = QPushButton("停止")
        self.btn_stop_report_ai.setFixedHeight(34)
        self.btn_stop_report_ai.setEnabled(False)
        self.btn_stop_report_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop_report_ai.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(self.btn_stop_report_ai, "square.svg", "#dc2626", 12)
        self.btn_stop_report_ai.clicked.connect(self._stop_report_ai)
        rep_gen_row.addWidget(self.btn_stop_report_ai)
        left_layout.addLayout(rep_gen_row)

        # 右侧：与需求生成用例完全一致的单行菜单栏 + 双视图切换栈（分析结果 / 历史记录卡片页）
        right_frame = QFrame()
        right_frame.setObjectName("aiReportRight")
        right_frame.setStyleSheet(
            "QFrame#aiReportRight { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(10, 10, 10, 10)
        right_layout.setSpacing(8)

        act_bar = QHBoxLayout()
        act_bar.setSpacing(6)

        self.lbl_report_ai_status = QLabel("就绪")
        self.lbl_report_ai_status.setStyleSheet("color: #475569; font-weight: 700; font-size: 12px;")
        act_bar.addWidget(self.lbl_report_ai_status)
        act_bar.addStretch()

        self.btn_toggle_rep_view = QPushButton("查看原文")
        self.btn_toggle_rep_view.setFixedHeight(28)
        self.btn_toggle_rep_view.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_rep_view.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(self.btn_toggle_rep_view, "file_pen.svg", "#475569", 13)
        self.btn_toggle_rep_view.clicked.connect(self._toggle_report_view_mode)
        act_bar.addWidget(self.btn_toggle_rep_view)

        btn_copy_rep = QPushButton("复制 MD")
        btn_copy_rep.setFixedHeight(28)
        btn_copy_rep.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_copy_rep.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_copy_rep, "copy.svg", "#475569", 13)
        btn_copy_rep.clicked.connect(lambda: self._copy_text(self._report_raw_md, "分析结论"))
        act_bar.addWidget(btn_copy_rep)

        btn_export_rep = QPushButton("导出 Markdown")
        btn_export_rep.setFixedHeight(28)
        btn_export_rep.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_export_rep.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(btn_export_rep, "file.svg", "#2563eb", 13)
        btn_export_rep.clicked.connect(self._on_export_report_md)
        act_bar.addWidget(btn_export_rep)

        btn_clear_rep_out = QPushButton("清空内容")
        btn_clear_rep_out.setFixedHeight(28)
        btn_clear_rep_out.setToolTip("清空当前右侧分析结论（不会删除已保存的历史记录）")
        btn_clear_rep_out.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear_rep_out.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(btn_clear_rep_out, "trash_2.svg", "#dc2626", 13)
        btn_clear_rep_out.clicked.connect(self._on_clear_report_output)
        act_bar.addWidget(btn_clear_rep_out)

        self.btn_toggle_rep_history = QPushButton("历史记录")
        self.btn_toggle_rep_history.setFixedHeight(28)
        self.btn_toggle_rep_history.setToolTip("切换到失败报告分析历史记录页面（再次点击返回分析结论）")
        self.btn_toggle_rep_history.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_rep_history.clicked.connect(self._on_toggle_rep_history_page)
        act_bar.addWidget(self.btn_toggle_rep_history)

        btn_open_rep_dir = QPushButton("打开目录")
        btn_open_rep_dir.setFixedHeight(28)
        btn_open_rep_dir.setToolTip("打开本机失败报告分析归档目录，直接查看历史 .md 分析报告")
        btn_open_rep_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open_rep_dir.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_open_rep_dir, "external_link.svg", "#2563eb", 13)
        btn_open_rep_dir.clicked.connect(self._on_open_rep_local_dir)
        act_bar.addWidget(btn_open_rep_dir)

        right_layout.addLayout(act_bar)

        self.rep_right_stack = QStackedWidget()

        self.browser_report_output = QTextBrowser()
        self.browser_report_output.setOpenExternalLinks(True)
        self.browser_report_output.setPlaceholderText(
            "选择左侧失败用例并点击「AI 深度归因」，或点击「整份报告聚类分析」，"
            "AI 将结合堆栈、执行步骤与失败截图输出结构化根因诊断与修复建议。"
        )
        self.browser_report_output.setStyleSheet(self._markdown_browser_qss())
        self.rep_right_stack.addWidget(self.browser_report_output)
        self.rep_right_stack.addWidget(self._build_rep_history_page())
        self.rep_right_stack.setCurrentIndex(0)

        right_layout.addWidget(self.rep_right_stack, stretch=1)
        self._apply_rep_history_btn_style(False)
        self._refresh_rep_history_cards()

        splitter.addWidget(left_frame)
        splitter.addWidget(right_frame)
        splitter.setSizes([480, 720])
        layout.addWidget(splitter, stretch=1)
        return page

    def _build_rep_history_page(self) -> QWidget:
        """构建与测试用例历史页 1:1 一致的失败报告分析历史记录子页。"""
        tab = QWidget()
        tab.setStyleSheet("background-color: #ffffff;")
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(6)
        btn_hist_qss = (
            "QPushButton { background-color: #ffffff; color: #475569; border: 1px solid #e2e8f0; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #eff6ff; color: #2563eb; border-color: #bfdbfe; } "
            "QPushButton:disabled { color: #cbd5e1; border-color: #f1f5f9; background-color: #f8fafc; }"
        )
        self.btn_rep_hist_refresh = QPushButton("刷新")
        self.btn_rep_hist_del_sel = QPushButton("删除选中")
        self.btn_rep_hist_clear_all = QPushButton("全部删除")
        apply_lucide_icon(self.btn_rep_hist_refresh, "refresh.svg", "#475569", 12)
        apply_lucide_icon(self.btn_rep_hist_del_sel, "trash_2.svg", "#dc2626", 12)
        apply_lucide_icon(self.btn_rep_hist_clear_all, "trash_2.svg", "#dc2626", 12)

        for b in (self.btn_rep_hist_refresh, self.btn_rep_hist_del_sel, self.btn_rep_hist_clear_all):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(btn_hist_qss)

        self.btn_rep_hist_refresh.clicked.connect(self._refresh_rep_history_cards)
        self.btn_rep_hist_del_sel.clicked.connect(self._on_delete_checked_rep_history)
        self.btn_rep_hist_clear_all.clicked.connect(self._on_clear_all_rep_history)

        self.lbl_rep_hist_summary = QLabel("共 0 条 · 点击卡片回看详情")
        self.lbl_rep_hist_summary.setStyleSheet("color: #94a3b8; font-size: 11px;")

        bar.addWidget(self.btn_rep_hist_refresh)
        bar.addWidget(self.btn_rep_hist_del_sel)
        bar.addWidget(self.btn_rep_hist_clear_all)
        bar.addStretch()
        bar.addWidget(self.lbl_rep_hist_summary)
        lay.addLayout(bar)

        self.rep_hist_state_stack = QStackedWidget()
        self.rep_hist_state_stack.addWidget(
            _build_tc_empty_state_card(
                "file_bar_chart.svg",
                "暂无失败报告分析历史记录",
                "每次执行单用例深度归因或整份报告聚类分析后，系统会自动归档到本地目录，支持点击卡片一键回看与管理。",
            )
        )

        self.rep_hist_scroll = QScrollArea()
        self.rep_hist_scroll.setWidgetResizable(True)
        self.rep_hist_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.rep_hist_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rep_hist_scroll.setStyleSheet("QScrollArea { background-color: #ffffff; border: none; }")

        self.rep_hist_list_container = QWidget()
        self.rep_hist_list_container.setStyleSheet("background-color: #ffffff;")
        self.rep_hist_cards_layout = QVBoxLayout(self.rep_hist_list_container)
        self.rep_hist_cards_layout.setContentsMargins(0, 2, 0, 2)
        self.rep_hist_cards_layout.setSpacing(8)
        self.rep_hist_cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.rep_hist_scroll.setWidget(self.rep_hist_list_container)
        self.rep_hist_state_stack.addWidget(self.rep_hist_scroll)
        lay.addWidget(self.rep_hist_state_stack, stretch=1)
        return tab

    # ==========================================================================
    # Tab 2: 需求生成测试用例
    # ==========================================================================
    def _create_testcase_gen_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(6)
        splitter.setStyleSheet("QSplitter::handle { background: transparent; }")

        # 左侧：需求输入与文档/截图导入
        left_frame = QFrame()
        left_frame.setObjectName("aiTcLeft")
        left_frame.setStyleSheet(
            "QFrame#aiTcLeft { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)

        meta_grid = QGridLayout()
        meta_grid.setHorizontalSpacing(8)
        meta_grid.setVerticalSpacing(6)

        lbl_qss = "font-weight: 700; color: #334155; font-size: 12px;"
        inp_qss = (
            "QLineEdit { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; "
            "padding: 4px 8px; font-size: 12px; color: #0f172a; } "
            "QLineEdit:focus { border-color: #2563eb; }"
        )

        l_mod = QLabel("功能模块")
        l_mod.setStyleSheet(lbl_qss)
        self.edit_tc_module = QLineEdit()
        self.edit_tc_module.setFixedHeight(30)
        self.edit_tc_module.setPlaceholderText("例如：会话侧滑菜单 / 群公告 / 好友动态")
        self.edit_tc_module.setStyleSheet(inp_qss)

        l_plat = QLabel("覆盖端侧")
        l_plat.setStyleSheet(lbl_qss)
        self.edit_tc_platforms = QLineEdit("Android / iOS / HarmonyOS")
        self.edit_tc_platforms.setFixedHeight(30)
        self.edit_tc_platforms.setStyleSheet(inp_qss)

        l_tpl = QLabel("输出模板")
        l_tpl.setStyleSheet(lbl_qss)
        tpl_wrap = QHBoxLayout()
        tpl_wrap.setContentsMargins(0, 0, 0, 0)
        tpl_wrap.setSpacing(6)
        self.combo_tc_tpl = QComboBox()
        self.combo_tc_tpl.setFixedHeight(30)
        apply_translucent_combo_popup(self.combo_tc_tpl)
        self.combo_tc_tpl.currentIndexChanged.connect(
            lambda _i: desktop_config.set("ai", "tc_template_id", str(self.combo_tc_tpl.currentData() or ""))
        )
        btn_manage_tc_tpl = QPushButton("管理模板")
        btn_manage_tc_tpl.setFixedHeight(30)
        btn_manage_tc_tpl.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_manage_tc_tpl.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_manage_tc_tpl, "settings.svg", "#475569", 13)
        btn_manage_tc_tpl.clicked.connect(lambda: self._open_template_manager(SCOPE_TESTCASE))
        tpl_wrap.addWidget(self.combo_tc_tpl, stretch=1)
        tpl_wrap.addWidget(btn_manage_tc_tpl)

        meta_grid.addWidget(l_mod, 0, 0)
        meta_grid.addWidget(self.edit_tc_module, 0, 1)
        meta_grid.addWidget(l_plat, 1, 0)
        meta_grid.addWidget(self.edit_tc_platforms, 1, 1)
        meta_grid.addWidget(l_tpl, 2, 0)
        meta_grid.addLayout(tpl_wrap, 2, 1)
        left_layout.addLayout(meta_grid)
        self._reload_template_combo(SCOPE_TESTCASE)

        import_row = QHBoxLayout()
        import_row.setSpacing(6)

        btn_import_doc = QPushButton("导入需求文档")
        btn_import_doc.setFixedHeight(28)
        btn_import_doc.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_import_doc.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(btn_import_doc, "book_open.svg", "#2563eb", 13)
        btn_import_doc.clicked.connect(self._on_import_requirement_file)
        import_row.addWidget(btn_import_doc)

        btn_add_img = QPushButton("添加原型截图")
        btn_add_img.setFixedHeight(28)
        btn_add_img.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_add_img.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_add_img, "plus.svg", "#475569", 13)
        btn_add_img.clicked.connect(self._on_add_requirement_images)
        import_row.addWidget(btn_add_img)

        self.btn_clear_img = QPushButton("清空截图")
        self.btn_clear_img.setFixedHeight(28)
        self.btn_clear_img.setToolTip("一键清空当前已附带的全部原型截图")
        self.btn_clear_img.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_img.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(self.btn_clear_img, "trash_2.svg", "#dc2626", 13)
        self.btn_clear_img.clicked.connect(self._on_clear_requirement_images)
        self.btn_clear_img.setVisible(False)
        import_row.addWidget(self.btn_clear_img)
        import_row.addStretch()
        left_layout.addLayout(import_row)

        self.lbl_req_attach = QLabel(
            "支持直接粘贴 PRD（自动保留表格与图片），或导入 .md / .txt / .docx / .doc / .pdf 文档与原型截图（不限张数）"
        )
        self.lbl_req_attach.setWordWrap(True)
        self.lbl_req_attach.setStyleSheet("color: #64748b; font-size: 11px;")
        left_layout.addWidget(self.lbl_req_attach)

        # 统一需求输入容器：右上角内嵌「清空内容」按钮，底部内嵌图片缩略图画廊条（无图自动隐藏）
        req_editor_box = QFrame()
        req_editor_box.setObjectName("aiReqEditorBox")
        req_editor_box.setStyleSheet(
            "QFrame#aiReqEditorBox { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; }"
        )
        req_box_layout = QVBoxLayout(req_editor_box)
        req_box_layout.setContentsMargins(0, 0, 0, 0)
        req_box_layout.setSpacing(0)

        req_inner_top = QFrame(req_editor_box)
        req_inner_top.setStyleSheet("QFrame { background: transparent; border: none; }")
        req_top_lay = QHBoxLayout(req_inner_top)
        req_top_lay.setContentsMargins(10, 6, 8, 2)
        req_top_lay.setSpacing(6)

        self.lbl_req_char_count = QLabel("需求正文")
        self.lbl_req_char_count.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 600;")
        req_top_lay.addWidget(self.lbl_req_char_count)
        req_top_lay.addStretch()

        self.btn_clear_req = QPushButton("清空内容")
        self.btn_clear_req.setFixedHeight(22)
        self.btn_clear_req.setToolTip("清空当前需求输入内容、额外关注重点与已附带截图")
        self.btn_clear_req.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_clear_req.setStyleSheet(
            "QPushButton { background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; "
            "border-radius: 5px; padding: 0 8px; font-size: 11px; font-weight: 600; } "
            "QPushButton:hover { background: #fee2e2; border-color: #f87171; }"
        )
        apply_lucide_icon(self.btn_clear_req, "trash_2.svg", "#dc2626", 11)
        self.btn_clear_req.clicked.connect(self._on_clear_requirement_content)
        req_top_lay.addWidget(self.btn_clear_req)
        req_box_layout.addWidget(req_inner_top)

        self.txt_requirement = _RequirementPasteEdit()
        self.txt_requirement.setPlaceholderText(
            "在此直接粘贴 Word / 飞书 / 网页需求（自动识别表格与截图），或点击上方「导入需求文档」...\n\n"
            "AI 将严格按照项目 gen-testcases 规范输出：\n"
            "- 冒烟 / 正向 / 反向 / 异常 / 边界值五类全覆盖\n"
            "- 严格 P0 → P1 → P2 排序与标准 8 列表格\n"
            "- 自动识别需求待确认项，支持导出 XMind / Word / PDF / CSV / HTML / Markdown"
        )
        self.txt_requirement.setStyleSheet(
            "QPlainTextEdit { background: transparent; border: none; "
            "padding: 2px 10px 8px 10px; font-size: 12px; color: #0f172a; }"
        )
        self.txt_requirement.paste_payload_sig.connect(self._on_requirement_pasted_payload)
        self.txt_requirement.textChanged.connect(self._on_requirement_text_changed)
        req_box_layout.addWidget(self.txt_requirement, stretch=1)

        # 已附带/粘贴图片缩略图画廊条（嵌于内容框底部，无图片时自动隐藏，不占空间）
        self.req_img_strip_scroll = QScrollArea(req_editor_box)
        self.req_img_strip_scroll.setFixedHeight(88)
        self.req_img_strip_scroll.setWidgetResizable(True)
        self.req_img_strip_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.req_img_strip_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.req_img_strip_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.req_img_strip_scroll.setStyleSheet(
            "QScrollArea { background: #f8fafc; border: none; border-top: 1px solid #e2e8f0; "
            "border-bottom-left-radius: 7px; border-bottom-right-radius: 7px; }"
        )
        self._req_img_strip_inner = QWidget()
        self._req_img_strip_inner.setStyleSheet("background: transparent;")
        self._req_img_strip_layout = QHBoxLayout(self._req_img_strip_inner)
        self._req_img_strip_layout.setContentsMargins(8, 8, 8, 8)
        self._req_img_strip_layout.setSpacing(8)
        self._req_img_strip_layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.req_img_strip_scroll.setWidget(self._req_img_strip_inner)
        self.req_img_strip_scroll.setVisible(False)
        req_box_layout.addWidget(self.req_img_strip_scroll)

        left_layout.addWidget(req_editor_box, stretch=1)

        self.edit_tc_extra = QLineEdit()
        self.edit_tc_extra.setFixedHeight(30)
        self.edit_tc_extra.setPlaceholderText("额外关注重点（选填，如：重点覆盖弱网重发、多端同步、账号切换隔离）")
        self.edit_tc_extra.setStyleSheet(inp_qss)
        left_layout.addWidget(self.edit_tc_extra)

        gen_row = QHBoxLayout()
        gen_row.setSpacing(6)
        self.btn_gen_tc = QPushButton("生成标准化测试用例")
        self.btn_gen_tc.setFixedHeight(34)
        self.btn_gen_tc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_gen_tc.setStyleSheet(self._primary_btn_qss())
        apply_lucide_icon(self.btn_gen_tc, "sparkles.svg", "#ffffff", 14)
        self.btn_gen_tc.clicked.connect(self._on_generate_testcases)
        gen_row.addWidget(self.btn_gen_tc, stretch=1)

        self.btn_stop_tc = QPushButton("停止")
        self.btn_stop_tc.setFixedHeight(34)
        self.btn_stop_tc.setEnabled(False)
        self.btn_stop_tc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop_tc.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(self.btn_stop_tc, "square.svg", "#dc2626", 12)
        self.btn_stop_tc.clicked.connect(self._stop_tc_ai)
        gen_row.addWidget(self.btn_stop_tc)
        left_layout.addLayout(gen_row)

        # 右侧：生成结果与导出区
        right_frame = QFrame()
        right_frame.setObjectName("aiTcRight")
        right_frame.setStyleSheet(
            "QFrame#aiTcRight { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(10, 10, 10, 10)
        right_layout.setSpacing(8)

        # 顶部单行状态与操作菜单栏（清空内容 / 历史记录 / 打开目录 排在后面）
        out_bar = QHBoxLayout()
        out_bar.setSpacing(6)
        self.lbl_tc_status = QLabel("就绪 · 已识别 0 条用例")
        self.lbl_tc_status.setStyleSheet("color: #475569; font-weight: 700; font-size: 12px;")
        out_bar.addWidget(self.lbl_tc_status)
        out_bar.addStretch()

        self.btn_refresh_tc = QPushButton("刷新")
        self.btn_refresh_tc.setFixedHeight(28)
        self.btn_refresh_tc.setToolTip("生成中点击立即同步刷新进度并预览已接收内容；空闲时刷新历史记录与当前用例视图")
        self.btn_refresh_tc.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh_tc.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(self.btn_refresh_tc, "refresh.svg", "#2563eb", 13)
        self.btn_refresh_tc.clicked.connect(self._on_refresh_tc_status)
        out_bar.addWidget(self.btn_refresh_tc)

        self.btn_toggle_tc_view = QPushButton("查看原文")
        self.btn_toggle_tc_view.setFixedHeight(28)
        self.btn_toggle_tc_view.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_tc_view.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(self.btn_toggle_tc_view, "file_pen.svg", "#475569", 13)
        self.btn_toggle_tc_view.clicked.connect(self._toggle_tc_view_mode)
        out_bar.addWidget(self.btn_toggle_tc_view)

        self.btn_export_tc_menu = QPushButton("导出文档 ▾")
        self.btn_export_tc_menu.setFixedHeight(28)
        self.btn_export_tc_menu.setToolTip("下拉选择导出格式：XMind / Word / PDF / CSV / HTML / Markdown")
        self.btn_export_tc_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_export_tc_menu.setStyleSheet(self._secondary_btn_qss())
        apply_lucide_icon(self.btn_export_tc_menu, "file.svg", "#2563eb", 13)
        self.btn_export_tc_menu.clicked.connect(self._on_show_tc_export_menu)
        out_bar.addWidget(self.btn_export_tc_menu)

        btn_clear_tc_out = QPushButton("清空内容")
        btn_clear_tc_out.setFixedHeight(28)
        btn_clear_tc_out.setToolTip("清空当前右侧展示内容（不会删除已保存的历史记录）")
        btn_clear_tc_out.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear_tc_out.setStyleSheet(self._danger_btn_qss())
        apply_lucide_icon(btn_clear_tc_out, "trash_2.svg", "#dc2626", 13)
        btn_clear_tc_out.clicked.connect(self._on_clear_tc_output)
        out_bar.addWidget(btn_clear_tc_out)

        self.btn_toggle_tc_history = QPushButton("历史记录")
        self.btn_toggle_tc_history.setFixedHeight(28)
        self.btn_toggle_tc_history.setToolTip("切换到测试用例生成历史记录页面（再次点击返回用例预览）")
        self.btn_toggle_tc_history.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_tc_history.clicked.connect(self._on_toggle_tc_history_page)
        out_bar.addWidget(self.btn_toggle_tc_history)

        btn_open_tc_dir = QPushButton("打开目录")
        btn_open_tc_dir.setFixedHeight(28)
        btn_open_tc_dir.setToolTip("打开本机测试用例归档文件夹，直接查看已导出的各类测试用例文档")
        btn_open_tc_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_open_tc_dir.setStyleSheet(self._neutral_btn_qss())
        apply_lucide_icon(btn_open_tc_dir, "external_link.svg", "#2563eb", 13)
        btn_open_tc_dir.clicked.connect(self._on_open_tc_local_dir)
        out_bar.addWidget(btn_open_tc_dir)

        right_layout.addLayout(out_bar)

        # 下方双视图切换栈：index 0 = 用例排版预览/原文，index 1 = 历史记录卡片页（结构布局对齐历史战报）
        self.tc_right_stack = QStackedWidget()

        self.browser_tc_output = QTextBrowser()
        self.browser_tc_output.setOpenExternalLinks(True)
        self.browser_tc_output.setPlaceholderText(
            "生成的标准化测试用例文档将在完成后直接呈现，支持下拉一键导出 XMind / Word / PDF / CSV / HTML / Markdown。"
        )
        self.browser_tc_output.setStyleSheet(self._markdown_browser_qss())
        self.tc_right_stack.addWidget(self.browser_tc_output)
        self.tc_right_stack.addWidget(self._build_tc_history_page())
        self.tc_right_stack.setCurrentIndex(0)

        right_layout.addWidget(self.tc_right_stack, stretch=1)
        self._apply_tc_history_btn_style(False)
        self._refresh_tc_history_cards()

        splitter.addWidget(left_frame)
        splitter.addWidget(right_frame)
        splitter.setSizes([480, 720])
        layout.addWidget(splitter, stretch=1)
        return page

    def _build_tc_history_page(self) -> QWidget:
        """构建对齐【历史战报】风格的测试用例历史记录子页（顶部操作条 + 空态/卡片流切换）。"""
        tab = QWidget()
        tab.setStyleSheet("background-color: #ffffff;")
        lay = QVBoxLayout(tab)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        bar.setSpacing(6)

        btn_hist_qss = (
            "QPushButton { background-color: #ffffff; color: #475569; border: 1px solid #e2e8f0; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; min-height: 28px; } "
            "QPushButton:hover { background-color: #eff6ff; color: #2563eb; border-color: #bfdbfe; } "
            "QPushButton:disabled { color: #cbd5e1; border-color: #f1f5f9; background-color: #f8fafc; }"
        )
        self.btn_tc_hist_refresh = QPushButton("刷新")
        self.btn_tc_hist_del_sel = QPushButton("删除选中")
        self.btn_tc_hist_clear_all = QPushButton("全部删除")
        apply_lucide_icon(self.btn_tc_hist_refresh, "refresh.svg", "#475569", 12)
        apply_lucide_icon(self.btn_tc_hist_del_sel, "trash_2.svg", "#dc2626", 12)
        apply_lucide_icon(self.btn_tc_hist_clear_all, "trash_2.svg", "#dc2626", 12)

        for b in (self.btn_tc_hist_refresh, self.btn_tc_hist_del_sel, self.btn_tc_hist_clear_all):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(btn_hist_qss)

        self.btn_tc_hist_refresh.clicked.connect(self._refresh_tc_history_cards)
        self.btn_tc_hist_del_sel.clicked.connect(self._on_delete_checked_tc_history)
        self.btn_tc_hist_clear_all.clicked.connect(self._on_clear_all_tc_history)

        self.lbl_tc_hist_summary = QLabel("共 0 条 · 点击卡片回看详情")
        self.lbl_tc_hist_summary.setStyleSheet("color: #94a3b8; font-size: 11px;")

        bar.addWidget(self.btn_tc_hist_refresh)
        bar.addWidget(self.btn_tc_hist_del_sel)
        bar.addWidget(self.btn_tc_hist_clear_all)
        bar.addStretch()
        bar.addWidget(self.lbl_tc_hist_summary)
        lay.addLayout(bar)

        self.tc_hist_state_stack = QStackedWidget()
        self.tc_hist_state_stack.addWidget(
            _build_tc_empty_state_card(
                "file_bar_chart.svg",
                "暂无测试用例历史记录",
                "每次需求生成测试用例完成后，系统会自动归档到本地目录，支持点击卡片一键回看、导出与管理。",
            )
        )

        self.tc_hist_scroll = QScrollArea()
        self.tc_hist_scroll.setWidgetResizable(True)
        self.tc_hist_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.tc_hist_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tc_hist_scroll.setStyleSheet("QScrollArea { background-color: #ffffff; border: none; }")

        self.tc_hist_list_container = QWidget()
        self.tc_hist_list_container.setStyleSheet("background-color: #ffffff;")
        self.tc_hist_cards_layout = QVBoxLayout(self.tc_hist_list_container)
        self.tc_hist_cards_layout.setContentsMargins(0, 2, 0, 2)
        self.tc_hist_cards_layout.setSpacing(8)
        self.tc_hist_cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.tc_hist_scroll.setWidget(self.tc_hist_list_container)
        self.tc_hist_state_stack.addWidget(self.tc_hist_scroll)
        lay.addWidget(self.tc_hist_state_stack, stretch=1)
        return tab

    # ==========================================================================
    # Tab 3 & Tab 4: 二期 / 三期演进说明卡
    # ==========================================================================
    def _create_roadmap_tab(
        self,
        phase_badge: str,
        title: str,
        summary: str,
        highlights: List[str],
    ) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(container)
        outer.setContentsMargins(24, 24, 24, 24)
        outer.addStretch(1)

        card = QFrame()
        card.setObjectName("aiRoadmapCard")
        card.setFixedWidth(680)
        card.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        card.setStyleSheet(
            "QFrame#aiRoadmapCard { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; }"
        )
        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 24, 28, 26)
        cl.setSpacing(14)

        badge = QLabel(phase_badge)
        badge.setFixedSize(76, 24)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setStyleSheet(
            "background: #ede9fe; color: #6d28d9; font-weight: 800; font-size: 11px; "
            "border-radius: 10px; border: none;"
        )
        cl.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)

        lbl_t = QLabel(title)
        lbl_t.setWordWrap(True)
        lbl_t.setMinimumHeight(28)
        lbl_t.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        lbl_t.setStyleSheet(
            "color: #0f172a; font-size: 15px; font-weight: 800; padding: 2px 0; "
            "background: transparent; border: none;"
        )
        cl.addWidget(lbl_t)

        # 使用 Qt 富文本 HTML 渲染多行正文与列表，规避高 DPI 下 QLabel 自动换行高度裁切问题
        items_html = "".join(
            f'<li style="margin-bottom: 8px;">{item}</li>' for item in highlights
        )
        body_html = (
            f'<div style="color:#475569; font-size:12px; line-height:175%;">'
            f'<p style="margin:0 0 12px 0;">{summary}</p>'
            f'<ul style="margin:0; padding-left:18px; color:#334155; font-size:12px; line-height:175%;">'
            f'{items_html}'
            f'</ul>'
            f'</div>'
        )
        lbl_body = QLabel()
        lbl_body.setTextFormat(Qt.TextFormat.RichText)
        lbl_body.setText(body_html)
        lbl_body.setWordWrap(True)
        lbl_body.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        lbl_body.setStyleSheet("background: transparent; border: none;")
        cl.addWidget(lbl_body)

        h_center = QHBoxLayout()
        h_center.setContentsMargins(0, 0, 0, 0)
        h_center.addStretch(1)
        h_center.addWidget(card)
        h_center.addStretch(1)
        outer.addLayout(h_center)
        outer.addStretch(1)

        scroll.setWidget(container)
        return scroll

    # ==========================================================================
    # 配置管理事件
    # ==========================================================================
    def _populate_model_combos(
        self,
        text_candidates: List[str],
        vision_candidates: List[str],
        selected_text: str,
        selected_vision: str,
    ) -> None:
        """填充文本模型与视觉模型可编辑下拉框，保留当前已选值并保证视觉模型支持留空。"""
        def _unique_list(items: List[str], extra: str = "") -> List[str]:
            seen = set()
            out: List[str] = []
            for raw in items + ([extra] if extra else []):
                val = str(raw or "").strip()
                if val and val not in seen:
                    seen.add(val)
                    out.append(val)
            return out

        t_opts = _unique_list(text_candidates, selected_text)
        v_opts = _unique_list(vision_candidates, selected_vision)

        self.combo_text_model.blockSignals(True)
        self.combo_text_model.clear()
        self.combo_text_model.addItems(t_opts)
        self.combo_text_model.setCurrentText(selected_text.strip())
        self.combo_text_model.blockSignals(False)

        self.combo_vision_model.blockSignals(True)
        self.combo_vision_model.clear()
        self.combo_vision_model.addItem("")
        self.combo_vision_model.addItems(v_opts)
        self.combo_vision_model.setCurrentText(selected_vision.strip())
        self.combo_vision_model.blockSignals(False)

    def _load_settings_into_ui(self) -> None:
        self._suppress_provider_change = True
        try:
            idx = self.combo_provider.findData(self._settings.provider)
            if idx < 0:
                idx = self.combo_provider.count() - 1
            self.combo_provider.setCurrentIndex(idx)
            self.edit_base_url.setText(self._settings.base_url)
            self.edit_api_key.setText(self._settings.api_key)

            preset = get_provider_preset(self._settings.provider)
            self._fetched_models = list(self._settings.cached_models)
            text_cands = list(self._fetched_models) + list(preset.get("text_models") or [])
            vision_cands = list(self._fetched_models) + list(preset.get("vision_models") or [])
            self._populate_model_combos(
                text_candidates=text_cands,
                vision_candidates=vision_cands,
                selected_text=self._settings.text_model,
                selected_vision=self._settings.vision_model,
            )
            self.lbl_provider_hint.setText(f"提示：{preset.get('hint', '')}（本机密钥文件：{AI_SECRET_FILE}）")
        finally:
            self._suppress_provider_change = False
        self._refresh_config_summary()

    def _collect_settings_from_ui(self) -> AiSettings:
        return AiSettings(
            provider=str(self.combo_provider.currentData() or "custom"),
            base_url=self.edit_base_url.text().strip(),
            text_model=self.combo_text_model.currentText().strip(),
            vision_model=self.combo_vision_model.currentText().strip(),
            api_key=self.edit_api_key.text().strip(),
            temperature=self._settings.temperature,
            cached_models=list(self._fetched_models),
        )

    def _refresh_config_summary(self) -> None:
        s = self._collect_settings_from_ui()
        preset_label = get_provider_preset(s.provider).get("label", s.provider)
        vm_part = f" / 视觉: {s.vision_model}" if s.vision_model else ""
        self.lbl_cfg_summary.setText(f"{preset_label} · 文本: {s.text_model or '未填写'}{vm_part}")

        if s.api_key:
            self.lbl_key_badge.setText("已配置本机密钥")
            self.lbl_key_badge.setStyleSheet(
                "color: #059669; font-size: 11px; font-weight: 700; background: #ecfdf5; "
                "border: 1px solid #a7f3d0; border-radius: 5px; padding: 2px 8px;"
            )
        else:
            self.lbl_key_badge.setText("未配置 API Key")
            self.lbl_key_badge.setStyleSheet(
                "color: #b45309; font-size: 11px; font-weight: 700; background: #fffbeb; "
                "border: 1px solid #fde68a; border-radius: 5px; padding: 2px 8px;"
            )

    def _toggle_config_panel(self) -> None:
        vis = not self.cfg_panel.isVisible()
        self.cfg_panel.setVisible(vis)
        self.btn_toggle_cfg.setText("收起配置" if vis else "展开配置")
        apply_lucide_icon(self.btn_toggle_cfg, "chevron_up.svg" if vis else "chevron_down.svg", "#475569", 13)

    def _on_provider_changed(self) -> None:
        if self._suppress_provider_change:
            return
        pid = str(self.combo_provider.currentData() or "custom")
        preset = get_provider_preset(pid)
        self._fetched_models = []
        if pid != "custom":
            self.edit_base_url.setText(str(preset.get("base_url") or ""))
            sel_text = str(preset.get("text_model") or "")
            sel_vision = str(preset.get("vision_model") or "")
        else:
            sel_text = ""
            sel_vision = ""

        self._populate_model_combos(
            text_candidates=list(preset.get("text_models") or []),
            vision_candidates=list(preset.get("vision_models") or []),
            selected_text=sel_text,
            selected_vision=sel_vision,
        )
        saved_key = load_provider_api_key(pid)
        self.edit_api_key.setText(saved_key)
        self.lbl_provider_hint.setText(f"提示：{preset.get('hint', '')}（本机密钥文件：{AI_SECRET_FILE}）")
        self._refresh_config_summary()

    def _on_fetch_models(self) -> None:
        """后台拉取当前网关可用模型列表并填充到文本/视觉模型下拉框。"""
        if self._model_fetch_worker is not None and self._model_fetch_worker.isRunning():
            return
        settings = self._collect_settings_from_ui()
        if not settings.base_url:
            show_app_message(self, "warning", "缺少地址", "请先填写 API Base URL 后再拉取模型列表。")
            if not self.cfg_panel.isVisible():
                self._toggle_config_panel()
            return

        self.btn_fetch_models.setEnabled(False)
        self.btn_fetch_models.setText("拉取中...")
        worker = _AiModelFetchWorker(settings, parent=self)
        self._model_fetch_worker = worker

        def _on_done(ok: bool, models: List[str], norm_base: str, msg: str) -> None:
            if self._model_fetch_worker is worker:
                self._model_fetch_worker = None
            self.btn_fetch_models.setEnabled(True)
            self.btn_fetch_models.setText("拉取模型")

            if not ok:
                show_app_message(self, "warning", "拉取模型失败", msg)
                return

            if norm_base and norm_base != self.edit_base_url.text().strip():
                self.edit_base_url.setText(norm_base)

            self._fetched_models = list(models)
            cur_text = self.combo_text_model.currentText().strip()
            cur_vision = self.combo_vision_model.currentText().strip()
            if not cur_text and models:
                cur_text = models[0]
            self._populate_model_combos(
                text_candidates=models,
                vision_candidates=models,
                selected_text=cur_text,
                selected_vision=cur_vision,
            )
            self._settings = self._collect_settings_from_ui()
            save_ai_settings(self._settings)
            self._refresh_config_summary()
            if not self.cfg_panel.isVisible():
                self._toggle_config_panel()
            log_user_op("AI助手", "拉取模型列表", f"count={len(models)}, base_url={norm_base}")
            show_app_message(self, "success", "拉取模型成功", f"{msg}\n现在可在「文本模型 / 视觉模型」下拉框中自由选择。")

        worker.done_sig.connect(_on_done)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _on_reset_config(self) -> None:
        """一键重置全部 AI 参数配置为默认值并清空本机保存密钥与拉取模型缓存。"""
        if not show_app_message(
            self,
            "warning_confirm",
            "确认重置 AI 配置",
            "确定要重置 AI 模型与接口配置吗？\n\n将恢复默认供应商与模型参数，并清空本机保存的 API Key 及已拉取的模型列表缓存。",
            buttons=["确认重置", "取消"],
        ):
            return
        self._settings = reset_ai_settings()
        self._fetched_models = []
        self._load_settings_into_ui()
        if not self.cfg_panel.isVisible():
            self._toggle_config_panel()
        log_user_op("AI助手", "重置模型配置")
        show_app_message(self, "success", "重置完成", "AI 模型配置与本机密钥已恢复为默认状态。")

    def _on_save_config(self) -> None:
        self._settings = self._collect_settings_from_ui()
        save_ai_settings(self._settings)
        self._refresh_config_summary()
        log_user_op("AI助手", "保存模型配置", f"provider={self._settings.provider}, model={self._settings.text_model}")
        show_app_message(self, "success", "配置已保存", "模型配置已持久化，API Key 已安全隔离保存于本机用户目录。")

    def _on_test_connection(self) -> None:
        if self._conn_worker is not None and self._conn_worker.isRunning():
            return
        settings = self._collect_settings_from_ui()
        self._settings = settings
        save_ai_settings(settings)
        self._refresh_config_summary()

        self.btn_test_conn.setEnabled(False)
        self.btn_test_conn.setText("检测中...")
        worker = _AiConnTestWorker(settings, parent=self)
        self._conn_worker = worker

        def _on_done(ok: bool, msg: str) -> None:
            if self._conn_worker is worker:
                self._conn_worker = None
            self.btn_test_conn.setEnabled(True)
            self.btn_test_conn.setText("测试连通")
            show_app_message(self, "success" if ok else "warning", "连通性测试", msg)

        worker.done_sig.connect(_on_done)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    # ==========================================================================
    # 失败报告加载与跨页联动
    # ==========================================================================
    def open_report_for_analysis(self, task_data: Dict[str, Any], auto_batch: bool = False) -> None:
        """供主窗口/报告中心调用：切换到失败报告分析页（索引 1）并选中指定报告批次。"""
        self.tab_widget.setCurrentIndex(1)
        task_id = str(task_data.get("task_id") or "").strip()
        self._pending_report_task_id = task_id
        self._pending_auto_analyze = auto_batch

        if self._reports_cache:
            idx = self.combo_reports.findData(task_id)
            if idx >= 0:
                self.combo_reports.setCurrentIndex(idx)
                self._pending_report_task_id = ""
                if auto_batch and self._failed_cases:
                    self._pending_auto_analyze = False
                    self._on_analyze_batch_report()
                return
        self.refresh_reports_async()

    def refresh_reports_async(self, *_args: Any) -> None:
        """后台刷新可用历史报告列表。"""
        if self._report_scan_worker is not None and self._report_scan_worker.isRunning():
            return
        worker = _ReportLoadWorker(parent=self)
        self._report_scan_worker = worker

        def _on_done(rep_list: List[Dict[str, Any]]) -> None:
            if self._report_scan_worker is worker:
                self._report_scan_worker = None
            self._reports_cache = rep_list
            self.top_status_pill.update_report_count(len(rep_list))

            prev_id = self._pending_report_task_id or str(self.combo_reports.currentData() or "")
            self.combo_reports.blockSignals(True)
            self.combo_reports.clear()
            for r in rep_list:
                tid = str(r.get("task_id") or "")
                t_str = str(r.get("time") or "")
                cnt = r.get("cases", 0)
                self.combo_reports.addItem(f"{tid}  ({t_str} · {cnt}例)", tid)
            target_idx = self.combo_reports.findData(prev_id) if prev_id else 0
            if target_idx < 0 and self.combo_reports.count() > 0:
                target_idx = 0
            if target_idx >= 0:
                self.combo_reports.setCurrentIndex(target_idx)
            self.combo_reports.blockSignals(False)
            self.btn_delete_rep.setEnabled(bool(rep_list))
            self._pending_report_task_id = ""
            self._on_report_batch_changed()

            if self._pending_auto_analyze:
                self._pending_auto_analyze = False
                if self._failed_cases:
                    self._on_analyze_batch_report()

        worker.done_sig.connect(_on_done)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _current_report_task(self) -> Optional[Dict[str, Any]]:
        tid = str(self.combo_reports.currentData() or "")
        for r in self._reports_cache:
            if str(r.get("task_id") or "") == tid:
                return r
        return None

    def _on_report_batch_changed(self) -> None:
        task_data = self._current_report_task()
        self.list_failed_cases.clear()
        self._failed_cases = []
        self.txt_case_preview.clear()
        self.lbl_case_thumb.setPixmap(QPixmap())
        self.lbl_case_thumb.setText("无失败截图")

        if not task_data:
            self.lbl_failed_count.setText("失败 / 异常用例：0 条（暂无报告）")
            return

        self._failed_cases = load_failed_cases_from_report(task_data)
        self.lbl_failed_count.setText(f"失败 / 异常用例：{len(self._failed_cases)} 条")

        for rec in self._failed_cases:
            item = QListWidgetItem()
            row_widget = self._build_failed_case_item_widget(rec)
            item.setSizeHint(QSize(0, max(50, row_widget.sizeHint().height())))
            self.list_failed_cases.addItem(item)
            self.list_failed_cases.setItemWidget(item, row_widget)

        if self._failed_cases:
            self.list_failed_cases.setCurrentRow(0)
        else:
            self.txt_case_preview.setPlainText("当前选中的测试报告中无 failed / broken 失败用例，全部通过。")

    def _build_failed_case_item_widget(self, rec: FailedCaseRecord) -> QWidget:
        """构建失败/异常用例行组件（左侧标题与报错摘要 + 右侧内联删除按钮）。"""
        row = QWidget()
        row.setStyleSheet("background: transparent; border: none;")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(10, 7, 8, 7)
        lay.setSpacing(8)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(3)

        tag = "FAILED" if rec.status == "failed" else "BROKEN"
        img_mark = f"  [截图×{len(rec.screenshot_paths)}]" if rec.screenshot_paths else ""
        title_text = f"[{tag}] {rec.name}{img_mark}"

        lbl_title = QLabel(title_text)
        lbl_title.setToolTip(title_text)
        lbl_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lbl_title.setStyleSheet(
            "color: #0f172a; font-size: 12px; font-weight: 700; background: transparent; border: none;"
        )
        text_col.addWidget(lbl_title)

        lbl_err = QLabel(rec.short_error)
        lbl_err.setToolTip(rec.error_message or rec.short_error)
        lbl_err.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lbl_err.setStyleSheet(
            "color: #64748b; font-size: 11px; font-weight: 500; background: transparent; border: none;"
        )
        text_col.addWidget(lbl_err)
        lay.addLayout(text_col, stretch=1)

        btn_del = QPushButton("")
        btn_del.setFixedSize(24, 24)
        btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_del.setToolTip("删除此条失败用例记录")
        btn_del.setStyleSheet(
            "QPushButton { background: transparent; border: 1px solid transparent; border-radius: 5px; padding: 0px; } "
            "QPushButton:hover { background: #fef2f2; border-color: #fecaca; } "
            "QPushButton:pressed { background: #fee2e2; }"
        )
        apply_lucide_icon(btn_del, "trash_2.svg", "#94a3b8", 13)
        btn_del.clicked.connect(lambda _ch=False, target=rec: self._on_delete_single_failed_case(target))
        lay.addWidget(btn_del, alignment=Qt.AlignmentFlag.AlignVCenter)
        return row

    def _on_click_delete_report_menu(self) -> None:
        """点击报告批次删除按钮，弹出操作菜单（删除当前批次 / 清空全部报告批次）。"""
        if not self._reports_cache:
            return
        menu = QMenu(self)
        apply_translucent_menu_style(
            menu,
            selected_bg="rgba(254, 226, 226, 225)",
            selected_color="#dc2626",
            font_size=12,
        )

        curr_task = self._current_report_task()
        curr_id = str(curr_task.get("task_id") or "") if curr_task else ""
        short_id = (curr_id[:20] + "...") if len(curr_id) > 22 else curr_id

        act_del_curr = menu.addAction(
            get_lucide_icon("trash_2.svg", "#dc2626", 13),
            f"删除当前报告批次 ({short_id or '未选择'})",
        )
        act_del_curr.setEnabled(bool(curr_task))
        act_del_curr.triggered.connect(self._on_delete_current_report_batch)

        menu.addSeparator()

        act_clear_all = menu.addAction(
            get_lucide_icon("trash_2.svg", "#dc2626", 13),
            f"清空全部报告批次 (共 {len(self._reports_cache)} 份)",
        )
        act_clear_all.triggered.connect(self._on_clear_all_report_batches)

        menu.exec(self.btn_delete_rep.mapToGlobal(self.btn_delete_rep.rect().bottomLeft()))
        menu.deleteLater()

    def _on_delete_current_report_batch(self) -> None:
        """删除当前选中的整个测试报告批次文件并同步刷新列表。"""
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在执行 AI 分析，请先点击【停止】再删除报告。")
            return
        task_data = self._current_report_task()
        if not task_data:
            return
        task_id = str(task_data.get("task_id") or "")
        if not show_app_message(
            self,
            "warning_confirm",
            "确认删除报告批次",
            f"确定要彻底删除当前测试报告批次吗？\n\n报告批次：{task_id}\n生成时间：{task_data.get('time', '未知')}\n\n该操作将从磁盘永久清除该批次的所有结果文件与失败截图。",
            buttons=["确认删除", "取消"],
        ):
            return
        delete_report_batch(task_id, task_data.get("path"))
        log_user_op("AI助手", "删除报告批次", f"task_id={task_id}")
        self.refresh_reports_async()

    def _on_clear_all_report_batches(self) -> None:
        """一键清空本地全部测试报告批次并同步刷新列表。"""
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在执行 AI 分析，请先点击【停止】再清空报告。")
            return
        if not self._reports_cache:
            return
        total = len(self._reports_cache)
        if not show_app_message(
            self,
            "warning_confirm",
            "确认清空全部报告批次",
            f"确定要一键清空本地全部测试报告批次吗？（共 {total} 份）\n\n该操作将永久删除磁盘上的所有历史测试报告、JSON 结果与失败截图，不可恢复。",
            buttons=["清空全部", "取消"],
        ):
            return
        for item in list(self._reports_cache):
            delete_report_batch(str(item.get("task_id") or ""), item.get("path"))
        log_user_op("AI助手", "清空全部报告批次", f"count={total}")
        self.refresh_reports_async()

    def _on_delete_single_failed_case(self, rec: FailedCaseRecord) -> None:
        """删除当前报告批次中的单条失败/异常用例记录并同步刷新列表。"""
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在执行 AI 分析，请先点击【停止】再删除用例。")
            return
        task_data = self._current_report_task()
        if not task_data:
            return
        if not show_app_message(
            self,
            "warning_confirm",
            "确认删除失败用例",
            f"确定要从报告批次【{task_data.get('task_id', '')}】中删除此条失败用例吗？\n\n用例名称：{rec.name}\n\n删除后将永久移除该用例对应的磁盘结果文件。",
            buttons=["确认删除", "取消"],
        ):
            return
        delete_failed_case_record(task_data, rec)
        log_user_op("AI助手", "删除失败用例", f"task_id={task_data.get('task_id', '')}, case={rec.name}")
        self.refresh_reports_async()

    def _on_failed_case_selected(self, row: int) -> None:
        if row < 0 or row >= len(self._failed_cases):
            return
        rec = self._failed_cases[row]
        preview_lines = [
            f"用例: {rec.name}",
            f"模块: {rec.suite or '-'}  |  状态: {rec.status.upper()}  |  耗时: {rec.duration_ms / 1000.0:.2f}s",
            f"报错: {rec.error_message or rec.short_error}",
        ]
        if rec.steps_summary:
            tail_steps = rec.steps_summary.splitlines()[-5:]
            preview_lines.append("最后步骤:\n" + "\n".join(tail_steps))
        self.txt_case_preview.setPlainText("\n".join(preview_lines))

        if rec.screenshot_paths and os.path.isfile(rec.screenshot_paths[-1]):
            pm = QPixmap(rec.screenshot_paths[-1])
            if not pm.isNull():
                scaled = pm.scaled(
                    self.lbl_case_thumb.width() - 4,
                    self.lbl_case_thumb.height() - 4,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.lbl_case_thumb.setPixmap(scaled)
                self.lbl_case_thumb.setToolTip(f"失败截图：{rec.screenshot_paths[-1]}")
                return
        self.lbl_case_thumb.setPixmap(QPixmap())
        self.lbl_case_thumb.setText("无失败截图")
        self.lbl_case_thumb.setToolTip("")

    def _validate_ready_for_ai(self) -> Optional[AiSettings]:
        settings = self._collect_settings_from_ui()
        if not settings.base_url:
            show_app_message(self, "warning", "缺少配置", "请先展开顶部【模型与接口配置】填写 API Base URL。")
            return None
        if not settings.resolve_model(False):
            show_app_message(self, "warning", "缺少配置", "请先填写文本模型名称。")
            return None
        if not settings.api_key:
            show_app_message(self, "warning", "缺少密钥", "请先填写 API Key（将仅保存在本机用户目录，不写入仓库）。")
            if not self.cfg_panel.isVisible():
                self._toggle_config_panel()
            return None
        self._settings = settings
        save_ai_settings(settings)
        self._refresh_config_summary()
        return settings

    def _reload_template_combo(self, scope: str, select_id: str = "") -> None:
        """刷新指定场景的模板下拉列表，并恢复上次选中的模板。"""
        combo = self.combo_tc_tpl if scope == SCOPE_TESTCASE else self.combo_report_tpl
        cfg_key = "tc_template_id" if scope == SCOPE_TESTCASE else "report_template_id"
        wanted_id = select_id or str(desktop_config.get("ai", cfg_key, "") or "")

        templates = list_templates(scope)
        combo.blockSignals(True)
        combo.clear()
        target_idx = 0
        for idx, tpl in enumerate(templates):
            prefix = "[自定义] " if not tpl.is_builtin else ""
            combo.addItem(f"{prefix}{tpl.name}", tpl.template_id)
            combo.setItemData(idx, tpl.description, Qt.ItemDataRole.ToolTipRole)
            if wanted_id and tpl.template_id == wanted_id:
                target_idx = idx
        if combo.count() > 0:
            combo.setCurrentIndex(target_idx)
        combo.blockSignals(False)

    def _open_template_manager(self, scope: str) -> None:
        combo = self.combo_tc_tpl if scope == SCOPE_TESTCASE else self.combo_report_tpl
        cur_id = str(combo.currentData() or "")
        dlg = AiTemplateDialog(scope=scope, current_template_id=cur_id, parent=self)
        if dlg.exec() == AiTemplateDialog.DialogCode.Accepted and dlg.selected_template_id:
            self._reload_template_combo(scope, select_id=dlg.selected_template_id)
            cfg_key = "tc_template_id" if scope == SCOPE_TESTCASE else "report_template_id"
            desktop_config.set("ai", cfg_key, dlg.selected_template_id)
        else:
            self._reload_template_combo(scope, select_id=cur_id)

    def _render_report_output(self) -> None:
        if not self._report_raw_md:
            self.browser_report_output.clear()
            return
        if self._report_raw_mode:
            self.browser_report_output.setPlainText(self._report_raw_md)
        else:
            self.browser_report_output.setHtml(render_markdown_to_html(self._report_raw_md))

    def _toggle_report_view_mode(self) -> None:
        if self.rep_right_stack.currentIndex() != 0:
            self._switch_rep_right_page(0)
        self._report_raw_mode = not self._report_raw_mode
        self.btn_toggle_rep_view.setText("排版预览" if self._report_raw_mode else "查看原文")
        apply_lucide_icon(self.btn_toggle_rep_view, "book_open.svg" if self._report_raw_mode else "file_pen.svg", "#475569", 13)
        self._render_report_output()

    def _apply_rep_history_btn_style(self, active: bool) -> None:
        count = len(self._rep_history)
        self.btn_toggle_rep_history.setText(f"历史记录 ({count})" if count else "历史记录")
        if active:
            self.btn_toggle_rep_history.setStyleSheet(
                "QPushButton { background: #eff6ff; color: #2563eb; border: 1px solid #93c5fd; "
                "border-radius: 6px; padding: 0 11px; font-size: 12px; font-weight: 700; }"
            )
            apply_lucide_icon(self.btn_toggle_rep_history, "file_bar_chart.svg", "#2563eb", 13)
        else:
            self.btn_toggle_rep_history.setStyleSheet(self._neutral_btn_qss())
            apply_lucide_icon(self.btn_toggle_rep_history, "file_bar_chart.svg", "#475569", 13)

    def _switch_rep_right_page(self, index: int) -> None:
        self.rep_right_stack.setCurrentIndex(index)
        self._apply_rep_history_btn_style(index == 1)

    def _on_toggle_rep_history_page(self) -> None:
        if self.rep_right_stack.currentIndex() == 1:
            self._switch_rep_right_page(0)
        else:
            self._refresh_rep_history_cards()
            self._switch_rep_right_page(1)

    def _on_clear_report_output(self) -> None:
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在执行 AI 分析，请先点击【停止】再清空。")
            return
        self._report_raw_md = ""
        self._report_stream_buf = []
        self._active_rep_history_id = ""
        self.browser_report_output.clear()
        self.lbl_report_ai_status.setText("就绪")
        for card in self._rep_history_cards:
            card.set_active(False)

    def _on_open_rep_local_dir(self) -> None:
        folder = ensure_report_files_dir()
        ok = QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        if not ok:
            show_app_message(self, "info", "本地目录路径", f"未能自动拉起系统文件管理器，本地归档目录为：\n{folder}")

    def _refresh_rep_history_cards(self, active_record_id: str = "") -> None:
        if active_record_id:
            self._active_rep_history_id = active_record_id
        self._rep_history = list_report_history()
        total = len(self._rep_history)

        for card in self._rep_history_cards:
            card.deleteLater()
        self._rep_history_cards = []
        while self.rep_hist_cards_layout.count():
            child = self.rep_hist_cards_layout.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

        for item in self._rep_history:
            card = _TcHistoryCard(item, count_suffix="条失败", parent=self.rep_hist_list_container)
            card.set_active(item.record_id == self._active_rep_history_id)
            card.replay_requested.connect(self._on_replay_rep_history_item)
            card.delete_requested.connect(self._on_delete_single_rep_history)
            card.check_changed.connect(self._sync_rep_history_buttons)
            self.rep_hist_cards_layout.addWidget(card)
            self._rep_history_cards.append(card)

        self.rep_hist_state_stack.setCurrentIndex(1 if total > 0 else 0)
        self.lbl_rep_hist_summary.setText(f"共 {total} 条 · 点击卡片回看详情")
        self._apply_rep_history_btn_style(self.rep_right_stack.currentIndex() == 1)
        self._sync_rep_history_buttons()

    def _sync_rep_history_buttons(self) -> None:
        checked_cnt = sum(1 for c in self._rep_history_cards if c.is_checked())
        self.btn_rep_hist_del_sel.setText(f"删除选中 ({checked_cnt})" if checked_cnt else "删除选中")
        self.btn_rep_hist_del_sel.setEnabled(checked_cnt > 0)
        self.btn_rep_hist_clear_all.setEnabled(bool(self._rep_history))

    def _on_replay_rep_history_item(self, item: TestcaseHistoryItem) -> None:
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在流式分析，请等待完成或点击【停止】后再回看历史记录。")
            return
        self._active_rep_history_id = item.record_id
        for card in self._rep_history_cards:
            card.set_active(card.item.record_id == item.record_id)
        self._report_raw_md = item.markdown
        self._render_report_output()
        self.lbl_report_ai_status.setText(f"历史回看 ({item.created_at})")
        self._switch_rep_right_page(0)

    def _on_delete_single_rep_history(self, record_id: str) -> None:
        matched = next((x for x in self._rep_history if x.record_id == record_id), None)
        title = matched.module_name if matched else record_id
        if not show_app_message(
            self,
            "warning_confirm",
            "确认删除历史记录",
            f"确定要删除这条失败报告分析记录吗？\n\n分析对象：{title}\n生成时间：{matched.created_at if matched else ''}",
            buttons=["确认删除", "取消"],
        ):
            return
        if delete_report_history_item(record_id):
            log_user_op("AI助手", "删除单条报告分析历史", f"record_id={record_id}")
            if self._active_rep_history_id == record_id:
                self._active_rep_history_id = ""
            self._refresh_rep_history_cards()

    def _on_delete_checked_rep_history(self) -> None:
        checked_ids = [c.item.record_id for c in self._rep_history_cards if c.is_checked()]
        if not checked_ids:
            show_app_message(self, "info", "提示", "请先勾选要删除的历史记录卡片。")
            return
        if not show_app_message(
            self,
            "warning_confirm",
            "确认批量删除历史记录",
            f"确定要删除已勾选的 {len(checked_ids)} 条失败报告分析记录吗？\n\n此操作将同步清理本地归档文件且不可撤回。",
            buttons=["确认删除", "取消"],
        ):
            return
        for rid in checked_ids:
            delete_report_history_item(rid)
            if self._active_rep_history_id == rid:
                self._active_rep_history_id = ""
        log_user_op("AI助手", "批量删除报告分析历史", f"count={len(checked_ids)}")
        self._refresh_rep_history_cards()

    def _on_clear_all_rep_history(self) -> None:
        if not self._rep_history:
            return
        if not show_app_message(
            self,
            "warning_confirm",
            "确认清空全部历史记录",
            f"确定要删除本地保存的全部 {len(self._rep_history)} 条失败报告分析历史记录吗？\n\n此操作不可撤回。",
            buttons=["全部删除", "取消"],
        ):
            return
        clear_report_history()
        self._active_rep_history_id = ""
        log_user_op("AI助手", "清空全部报告分析历史")
        self._refresh_rep_history_cards()
        show_app_message(self, "success", "已清空", "已清空全部失败报告分析历史记录。")

    def _render_tc_output(self) -> None:
        if self._tc_ai_worker is not None and self._tc_ai_worker.isRunning():
            if not self._tc_gen_preview_live:
                return
            live_md = unwrap_outer_markdown_fence("".join(self._tc_stream_buf))
            if not live_md.strip():
                return
            if self._tc_raw_mode:
                self.browser_tc_output.setPlainText(live_md)
            else:
                self.browser_tc_output.setHtml(render_markdown_to_html(live_md))
            return
        if not self._tc_raw_md:
            self.browser_tc_output.clear()
            return
        if self._tc_raw_mode:
            self.browser_tc_output.setPlainText(self._tc_raw_md)
        else:
            self.browser_tc_output.setHtml(render_markdown_to_html(self._tc_raw_md))

    def _toggle_tc_view_mode(self) -> None:
        if self.tc_right_stack.currentIndex() != 0:
            self._switch_tc_right_page(0)
        self._tc_raw_mode = not self._tc_raw_mode
        self.btn_toggle_tc_view.setText("排版预览" if self._tc_raw_mode else "查看原文")
        apply_lucide_icon(self.btn_toggle_tc_view, "book_open.svg" if self._tc_raw_mode else "file_pen.svg", "#475569", 13)
        self._render_tc_output()

    def _on_analyze_single_case(self) -> None:
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            return
        task_data = self._current_report_task()
        row = self.list_failed_cases.currentRow()
        if not task_data or row < 0 or row >= len(self._failed_cases):
            show_app_message(self, "info", "提示", "请先选择一条失败或异常用例。")
            return
        settings = self._validate_ready_for_ai()
        if settings is None:
            return

        rec = self._failed_cases[row]
        tpl = get_template_by_id(SCOPE_REPORT, str(self.combo_report_tpl.currentData() or ""))
        prompt_text, images = build_single_case_prompt(task_data, rec, self.edit_report_extra.text())
        use_images = images if self.chk_send_screenshot.isChecked() else []
        log_user_op("AI助手", "单用例失败归因", f"case={rec.name}, tpl={tpl.name}, images={len(use_images)}")
        self._start_report_stream(
            settings=settings,
            system_prompt=tpl.content,
            user_text=prompt_text,
            image_paths=use_images,
            status_label=(
                f"正在按「{tpl.name}」分析 [{rec.name}]"
                + (f"（附 {len(use_images)} 张截图）" if use_images else "")
                + "..."
            ),
            archive_title=rec.name,
            archive_template=tpl.name,
            archive_case_count=1,
            archive_preview=rec.short_error,
        )

    def _on_analyze_batch_report(self) -> None:
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            return
        task_data = self._current_report_task()
        if not task_data or not self._failed_cases:
            show_app_message(self, "info", "提示", "当前报告中没有失败或异常用例可供聚类分析。")
            return
        settings = self._validate_ready_for_ai()
        if settings is None:
            return

        tpl = get_template_by_id(SCOPE_REPORT, str(self.combo_report_tpl.currentData() or ""))
        sys_prompt = BATCH_REPORT_SUMMARY_PROMPT if tpl.template_id == "builtin_rep_deep_rca" else (
            BATCH_REPORT_SUMMARY_PROMPT + "\n\n【附加输出风格/模板要求】\n" + tpl.content
        )
        prompt_text = build_batch_summary_prompt(task_data, self._failed_cases, self.edit_report_extra.text())
        task_id = str(task_data.get("task_id") or "报告批次")
        log_user_op("AI助手", "整份报告失败聚类", f"task_id={task_id}, tpl={tpl.name}, failed={len(self._failed_cases)}")
        self._start_report_stream(
            settings=settings,
            system_prompt=sys_prompt,
            user_text=prompt_text,
            image_paths=[],
            status_label=f"正在对 {len(self._failed_cases)} 条失败用例进行根因聚类...",
            archive_title=f"聚类·{task_id}",
            archive_template=tpl.name,
            archive_case_count=len(self._failed_cases),
            archive_preview=f"整份报告失败聚类分析（共 {len(self._failed_cases)} 条失败/异常用例）",
        )

    def _start_report_stream(
        self,
        settings: AiSettings,
        system_prompt: str,
        user_text: str,
        image_paths: List[str],
        status_label: str,
        archive_title: str = "失败报告分析",
        archive_template: str = "",
        archive_case_count: int = 1,
        archive_preview: str = "",
    ) -> None:
        self._report_raw_md = ""
        self._report_stream_buf = []
        self._switch_rep_right_page(0)
        self.browser_report_output.clear()
        self.lbl_report_ai_status.setText(status_label)
        self.btn_analyze_single.setEnabled(False)
        self.btn_batch_analyze.setEnabled(False)
        self.btn_stop_report_ai.setEnabled(True)

        worker = _AiStreamWorker(
            settings=settings,
            system_prompt=system_prompt,
            user_text=user_text,
            image_paths=image_paths,
            max_tokens=4096,
            parent=self,
        )
        self._report_ai_worker = worker

        def _on_chunk(chunk: str) -> None:
            self._report_stream_buf.append(chunk)
            self._report_raw_md = "".join(self._report_stream_buf)
            self.browser_report_output.setPlainText(self._report_raw_md)
            sb = self.browser_report_output.verticalScrollBar()
            if sb is not None:
                sb.setValue(sb.maximum())

        def _on_done(full_text: str, cancelled: bool) -> None:
            if self._report_ai_worker is worker:
                self._report_ai_worker = None
            self._report_raw_md = unwrap_outer_markdown_fence(full_text or self._report_raw_md)
            self._render_report_output()
            self.lbl_report_ai_status.setText("已手动停止" if cancelled else "分析完成")
            self.btn_analyze_single.setEnabled(True)
            self.btn_batch_analyze.setEnabled(True)
            self.btn_stop_report_ai.setEnabled(False)
            if self._report_raw_md.strip():
                saved_item = add_report_history(
                    markdown=self._report_raw_md,
                    title=archive_title,
                    template_name=archive_template,
                    case_count=archive_case_count,
                    summary_preview=archive_preview,
                )
                self._refresh_rep_history_cards(active_record_id=saved_item.record_id)

        def _on_err(err_msg: str) -> None:
            if self._report_ai_worker is worker:
                self._report_ai_worker = None
            self.lbl_report_ai_status.setText("分析失败")
            self.btn_analyze_single.setEnabled(True)
            self.btn_batch_analyze.setEnabled(True)
            self.btn_stop_report_ai.setEnabled(False)
            show_app_message(self, "warning", "AI 分析失败", err_msg)

        worker.chunk_sig.connect(_on_chunk)
        worker.done_sig.connect(_on_done)
        worker.error_sig.connect(_on_err)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _stop_report_ai(self) -> None:
        if self._report_ai_worker is not None and self._report_ai_worker.isRunning():
            self._report_ai_worker.cancel()
            self.lbl_report_ai_status.setText("正在停止...")

    def _on_export_report_md(self) -> None:
        if not self._report_raw_md.strip():
            show_app_message(self, "info", "提示", "暂无可导出的分析结论。")
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_path = os.path.join(ensure_report_files_dir(), f"AI失败归因分析_{stamp}.md")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出失败归因报告",
            default_path,
            "Markdown 文件 (*.md)",
        )
        if not path:
            return
        if not path.lower().endswith(".md"):
            path = f"{path}.md"
        export_testcases_to_markdown(self._report_raw_md, path)
        show_app_message(self, "success", "导出成功", f"已保存至：\n{path}")

    # ==========================================================================
    # 需求生成测试用例事件
    # ==========================================================================
    def _append_requirement_images(self, paths: List[str]) -> int:
        """追加原型截图至附件列表（自动去重，不限制张数），返回实际新增数量。"""
        added = 0
        for p in paths:
            if not p or not os.path.isfile(p) or p in self._req_images:
                continue
            self._req_images.append(p)
            added += 1
        self._refresh_req_image_strip()
        return added

    def _remove_single_requirement_image(self, img_path: str) -> None:
        if img_path in self._req_images:
            self._req_images.remove(img_path)
            self._refresh_req_image_strip()
            self._update_req_attach_label()

    def _on_requirement_text_changed(self) -> None:
        chars = len(self.txt_requirement.toPlainText().strip())
        self.lbl_req_char_count.setText(f"需求正文 · {chars:,} 字" if chars > 0 else "需求正文")

    def _refresh_req_image_strip(self) -> None:
        """刷新内容框底部的方图缩略画廊条，并同步「清空截图」按钮显隐状态。"""
        while self._req_img_strip_layout.count():
            child = self._req_img_strip_layout.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

        img_count = len(self._req_images)
        self.btn_clear_img.setVisible(img_count > 0)
        if img_count > 0:
            self.btn_clear_img.setText(f"清空截图 ({img_count})")

        if img_count == 0:
            self.req_img_strip_scroll.setVisible(False)
            return

        for idx, img_path in enumerate(self._req_images, start=1):
            fname = os.path.basename(img_path)
            tile = QFrame(self._req_img_strip_inner)
            tile.setFixedSize(70, 70)
            tile.setStyleSheet(
                "QFrame { background: #ffffff; border: 1px solid #cbd5e1; border-radius: 7px; } "
                "QFrame:hover { border-color: #3b82f6; }"
            )

            thumb_btn = QPushButton(tile)
            thumb_btn.setGeometry(3, 3, 64, 64)
            thumb_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            thumb_btn.setToolTip(f"图{idx}：{fname}\n点击查看大图")
            thumb_btn.setStyleSheet(
                "QPushButton { border: none; border-radius: 5px; background: #f1f5f9; padding: 0; }"
            )
            pix = QPixmap(img_path)
            if not pix.isNull():
                scaled = pix.scaled(62, 62, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                thumb_btn.setIconSize(scaled.size())
                thumb_btn.setIcon(QIcon(scaled))
            thumb_btn.clicked.connect(lambda _checked=False, fp=img_path: QDesktopServices.openUrl(QUrl.fromLocalFile(fp)))

            # 左下角角标（图1 / 图2 ...）
            badge = QLabel(f"图{idx}", tile)
            badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            badge.setStyleSheet(
                "QLabel { background: rgba(15, 23, 42, 0.62); color: #ffffff; "
                "font-size: 10px; font-weight: 700; border-radius: 4px; padding: 1px 4px; border: none; }"
            )
            badge.adjustSize()
            badge.move(5, 70 - badge.height() - 4)

            # 右上角圆形单图删除按钮
            btn_del = QPushButton("×", tile)
            btn_del.setFixedSize(18, 18)
            btn_del.move(50, 2)
            btn_del.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_del.setToolTip(f"移除图{idx} ({fname})")
            btn_del.setStyleSheet(
                "QPushButton { background: rgba(15, 23, 42, 0.62); color: #ffffff; border: none; "
                "border-radius: 9px; font-size: 12px; font-weight: 700; padding: 0 0 1px 0; } "
                "QPushButton:hover { background: #ef4444; color: #ffffff; }"
            )
            btn_del.clicked.connect(lambda _checked=False, fp=img_path: self._remove_single_requirement_image(fp))

            self._req_img_strip_layout.addWidget(tile)

        self.req_img_strip_scroll.setVisible(True)

    def _on_requirement_pasted_payload(self, image_paths: List[str], note: str) -> None:
        """接收需求输入框粘贴事件提取出的图片与表格提示。"""
        self._append_requirement_images(image_paths)
        self._update_req_attach_label(extra_note=note)

    def _on_import_requirement_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择需求文档",
            "",
            "需求文档 (*.md *.markdown *.txt *.docx *.doc *.pdf);;Word / PDF 文档 (*.docx *.doc *.pdf);;所有文件 (*.*)",
        )
        if not path:
            return
        try:
            text, note, extracted_imgs = read_requirement_file_with_images(path)
        except Exception as exc:
            show_app_message(self, "warning", "导入失败", str(exc))
            return

        self.txt_requirement.setPlainText(text)
        self._req_images.clear()
        self._append_requirement_images(extracted_imgs)
        if not self.edit_tc_module.text().strip():
            self.edit_tc_module.setText(os.path.splitext(os.path.basename(path))[0])
        self._update_req_attach_label(extra_note=note)

    def _on_add_requirement_images(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "选择需求/原型截图（可多选，不限张数）",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.webp *.bmp)",
        )
        if not paths:
            return
        self._append_requirement_images(paths)
        self._update_req_attach_label()

    def _on_clear_requirement_images(self) -> None:
        self._req_images.clear()
        self._refresh_req_image_strip()
        self._update_req_attach_label()

    def _on_clear_requirement_content(self) -> None:
        """清空左侧需求文本、额外重点说明与已附带截图。"""
        self.txt_requirement.clear()
        self.edit_tc_extra.clear()
        self._req_images.clear()
        self._refresh_req_image_strip()
        self._update_req_attach_label()

    def _apply_tc_history_btn_style(self, active: bool) -> None:
        count = len(self._tc_history)
        self.btn_toggle_tc_history.setText(f"历史记录 ({count})" if count else "历史记录")
        if active:
            self.btn_toggle_tc_history.setStyleSheet(
                "QPushButton { background: #eff6ff; color: #2563eb; border: 1px solid #93c5fd; "
                "border-radius: 6px; padding: 0 11px; font-size: 12px; font-weight: 700; }"
            )
            apply_lucide_icon(self.btn_toggle_tc_history, "file_bar_chart.svg", "#2563eb", 13)
        else:
            self.btn_toggle_tc_history.setStyleSheet(self._neutral_btn_qss())
            apply_lucide_icon(self.btn_toggle_tc_history, "file_bar_chart.svg", "#475569", 13)

    def _switch_tc_right_page(self, index: int) -> None:
        self.tc_right_stack.setCurrentIndex(index)
        self._apply_tc_history_btn_style(index == 1)

    def _on_toggle_tc_history_page(self) -> None:
        """点击【历史记录】按钮在下方切换历史记录卡片页 / 返回用例预览页。"""
        if self.tc_right_stack.currentIndex() == 1:
            self._switch_tc_right_page(0)
        else:
            self._refresh_tc_history_cards()
            self._switch_tc_right_page(1)

    def _on_clear_tc_output(self) -> None:
        """清空右侧当前展示的测试用例预览内容（不影响已归档的历史记录）。"""
        if self._tc_ai_worker is not None and self._tc_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在生成测试用例，请先点击【停止】再清空。")
            return
        self._tc_raw_md = ""
        self._tc_stream_buf = []
        self._active_tc_history_id = ""
        self.browser_tc_output.clear()
        self.lbl_tc_status.setText("就绪 · 已识别 0 条用例")
        for card in self._tc_history_cards:
            card.set_active(False)

    def _refresh_tc_history_cards(self, active_record_id: str = "") -> None:
        """刷新下方历史记录卡片流并同步数量徽章与按钮状态。"""
        if active_record_id:
            self._active_tc_history_id = active_record_id
        self._tc_history = list_tc_history()
        total = len(self._tc_history)

        for card in self._tc_history_cards:
            card.deleteLater()
        self._tc_history_cards = []
        while self.tc_hist_cards_layout.count():
            child = self.tc_hist_cards_layout.takeAt(0)
            w = child.widget()
            if w is not None:
                w.deleteLater()

        for item in self._tc_history:
            card = _TcHistoryCard(item, parent=self.tc_hist_list_container)
            card.set_active(item.record_id == self._active_tc_history_id)
            card.replay_requested.connect(self._on_replay_tc_history_item)
            card.delete_requested.connect(self._on_delete_single_tc_history)
            card.check_changed.connect(self._sync_tc_history_buttons)
            self.tc_hist_cards_layout.addWidget(card)
            self._tc_history_cards.append(card)

        self.tc_hist_state_stack.setCurrentIndex(1 if total > 0 else 0)
        self.lbl_tc_hist_summary.setText(f"共 {total} 条 · 点击卡片回看详情")
        self._apply_tc_history_btn_style(self.tc_right_stack.currentIndex() == 1)
        self._sync_tc_history_buttons()

    def _sync_tc_history_buttons(self) -> None:
        checked_cnt = sum(1 for c in self._tc_history_cards if c.is_checked())
        self.btn_tc_hist_del_sel.setText(f"删除选中 ({checked_cnt})" if checked_cnt else "删除选中")
        self.btn_tc_hist_del_sel.setEnabled(checked_cnt > 0)
        self.btn_tc_hist_clear_all.setEnabled(bool(self._tc_history))

    def _on_replay_tc_history_item(self, item: TestcaseHistoryItem) -> None:
        """点击历史卡片一键回看完整测试用例并自动切回预览页。"""
        if self._tc_ai_worker is not None and self._tc_ai_worker.isRunning():
            show_app_message(self, "info", "提示", "当前正在生成测试用例，请等待完成或点击【停止】后再回看历史记录。")
            return
        self._active_tc_history_id = item.record_id
        for card in self._tc_history_cards:
            card.set_active(card.item.record_id == item.record_id)
        self._tc_raw_md = item.markdown
        self._render_tc_output()
        self.lbl_tc_status.setText(f"历史回看 ({item.created_at}) · 已识别 {item.case_count} 条用例")
        self._switch_tc_right_page(0)

    def _on_delete_single_tc_history(self, record_id: str) -> None:
        matched = next((x for x in self._tc_history if x.record_id == record_id), None)
        title = matched.module_name if matched else record_id
        if not show_app_message(
            self,
            "warning_confirm",
            "确认删除历史记录",
            f"确定要删除这条测试用例生成记录吗？\n\n模块：{title}\n生成时间：{matched.created_at if matched else ''}",
            buttons=["确认删除", "取消"],
        ):
            return
        if delete_tc_history_item(record_id):
            log_user_op("AI助手", "删除单条用例历史", f"record_id={record_id}")
            if self._active_tc_history_id == record_id:
                self._active_tc_history_id = ""
            self._refresh_tc_history_cards()

    def _on_delete_checked_tc_history(self) -> None:
        checked_ids = [c.item.record_id for c in self._tc_history_cards if c.is_checked()]
        if not checked_ids:
            show_app_message(self, "info", "提示", "请先勾选要删除的历史记录卡片。")
            return
        if not show_app_message(
            self,
            "warning_confirm",
            "确认批量删除历史记录",
            f"确定要删除已勾选的 {len(checked_ids)} 条测试用例生成记录吗？\n\n此操作将同步清理本地归档文件且不可撤回。",
            buttons=["确认删除", "取消"],
        ):
            return
        for rid in checked_ids:
            delete_tc_history_item(rid)
            if self._active_tc_history_id == rid:
                self._active_tc_history_id = ""
        log_user_op("AI助手", "批量删除用例历史", f"count={len(checked_ids)}")
        self._refresh_tc_history_cards()

    def _on_clear_all_tc_history(self) -> None:
        if not self._tc_history:
            return
        if not show_app_message(
            self,
            "warning_confirm",
            "确认清空全部历史记录",
            f"确定要删除本地保存的全部 {len(self._tc_history)} 条测试用例生成历史记录吗？\n\n此操作不可撤回。",
            buttons=["全部删除", "取消"],
        ):
            return
        clear_tc_history()
        self._active_tc_history_id = ""
        log_user_op("AI助手", "清空全部用例历史")
        self._refresh_tc_history_cards()
        show_app_message(self, "success", "已清空", "已清空全部测试用例生成历史记录。")

    def _update_req_attach_label(self, extra_note: str = "") -> None:
        parts: List[str] = []
        if extra_note:
            parts.append(extra_note)
        if self._req_images:
            parts.append(f"已附带 {len(self._req_images)} 张原型图（点击缩略图查看大图，点角标 × 删除单张）")
        if not parts:
            self.lbl_req_attach.setText(
                "支持直接粘贴 PRD（自动保留表格与图片），或导入 .md / .txt / .docx / .doc / .pdf 文档与原型截图（不限张数）"
            )
        else:
            self.lbl_req_attach.setText("  ·  ".join(parts))

    def _render_tc_waiting_card(self, elapsed_sec: int = 0) -> None:
        """渲染生成等待页并动态展示已耗时、当前网关阶段与已收字数。"""
        safe_tpl = html.escape(self._tc_gen_tpl_name)
        safe_model = html.escape(self._tc_gen_model_label)
        safe_img_tip = html.escape(self._tc_gen_img_tip)
        rec_chars = sum(len(x) for x in self._tc_stream_buf)
        if rec_chars > 0:
            stage_text = f"正在接收测试用例正文（已接收 {rec_chars:,} 字）· 点击右上角「刷新」可立即预览已收内容"
        else:
            stage_text = self._tc_gen_stage or "正在连接模型网关并等待首包响应..."
        safe_stage = html.escape(stage_text)
        self.browser_tc_output.setHtml(
            "<div style='padding: 48px 24px; text-align: center; color: #475569;'>"
            "<div style='font-size: 15px; font-weight: 700; color: #1e293b; margin-bottom: 10px;'>"
            f"正在生成标准化测试用例，请稍候...（已耗时 {elapsed_sec}s）</div>"
            f"<div style='font-size: 12px; color: #2563eb; font-weight: 600; margin-bottom: 8px;'>{safe_stage}</div>"
            f"<div style='font-size: 12px; color: #64748b; line-height: 1.8;'>"
            f"当前模板：{safe_tpl} · 使用模型：{safe_model}{safe_img_tip}<br>"
            "生成完成后将自动展示完整排版结果，可随时点击右上角「刷新」同步进度或左下角「停止」中止任务。</div>"
            "</div>"
        )

    def _update_tc_running_status(self) -> None:
        """每秒刷新运行中任务的耗时与阶段文案，避免界面长时间静态卡顿感。"""
        worker = self._tc_ai_worker
        if worker is None or not worker.isRunning():
            if self._tc_elapsed_timer.isActive():
                self._tc_elapsed_timer.stop()
            return
        if worker.is_cancelled():
            return
        elapsed = max(0, int(time.monotonic() - self._tc_gen_start_ts))
        rec_chars = sum(len(x) for x in self._tc_stream_buf)
        if rec_chars > 0:
            self.lbl_tc_status.setText(
                f"生成中 ({elapsed}s) · 已接收 {rec_chars:,} 字（{self._tc_gen_model_label}）"
            )
        else:
            stage_short = self._tc_gen_stage or "等待网关响应..."
            self.lbl_tc_status.setText(f"生成中 ({elapsed}s) · {stage_short}")
        if not self._tc_gen_preview_live:
            self._render_tc_waiting_card(elapsed)

    def _on_refresh_tc_status(self) -> None:
        """刷新按钮：生成中立即同步后台进度并预览已收内容；空闲时刷新历史记录与当前用例视图。"""
        worker = self._tc_ai_worker
        if worker is not None and worker.isRunning():
            self._switch_tc_right_page(0)
            elapsed = max(0, int(time.monotonic() - self._tc_gen_start_ts))
            partial = unwrap_outer_markdown_fence("".join(self._tc_stream_buf))
            if partial.strip():
                self._tc_gen_preview_live = True
                if self._tc_raw_mode:
                    self.browser_tc_output.setPlainText(partial)
                else:
                    self.browser_tc_output.setHtml(render_markdown_to_html(partial))
                parsed_cnt = len(parse_markdown_testcase_tables(partial))
                self.lbl_tc_status.setText(
                    f"生成中 ({elapsed}s) · 已同步预览 {len(partial):,} 字（已识别 {parsed_cnt} 条用例）"
                )
            else:
                self._tc_gen_preview_live = False
                self._update_tc_running_status()
            return

        # 空闲态：刷新历史记录并重新校验当前展示内容
        self._refresh_tc_history_cards(active_record_id=self._active_tc_history_id)
        if self._tc_raw_md.strip():
            self._render_tc_output()
            parsed_cnt = len(parse_markdown_testcase_tables(self._tc_raw_md))
            self.lbl_tc_status.setText(f"已刷新 · 已识别 {parsed_cnt} 条用例")
        else:
            self.lbl_tc_status.setText(f"已刷新 · 暂无待生成任务（历史记录 {len(self._tc_history)} 条）")

    def _on_generate_testcases(self) -> None:
        if self._tc_ai_worker is not None and self._tc_ai_worker.isRunning():
            return
        req_text = self.txt_requirement.toPlainText().strip()
        if not req_text and not self._req_images:
            show_app_message(self, "info", "提示", "请先粘贴需求文本、导入需求文档，或添加原型截图。")
            return
        settings = self._validate_ready_for_ai()
        if settings is None:
            return

        tpl = get_template_by_id(SCOPE_TESTCASE, str(self.combo_tc_tpl.currentData() or ""))
        prompt_text = build_testcase_generation_prompt(
            requirement_text=req_text,
            module_name=self.edit_tc_module.text(),
            platforms=self.edit_tc_platforms.text(),
            extra_requirements=self.edit_tc_extra.text(),
            image_count=len(self._req_images),
            template_name=tpl.name,
        )
        log_user_op(
            "AI助手",
            "需求生成测试用例",
            f"module={self.edit_tc_module.text().strip()}, tpl={tpl.name}, chars={len(req_text)}, images={len(self._req_images)}",
        )

        self._tc_raw_md = ""
        self._tc_stream_buf = []
        self._switch_tc_right_page(0)
        used_model = settings.resolve_model(need_vision=bool(self._req_images))
        self._tc_gen_start_ts = time.monotonic()
        self._tc_gen_stage = "正在连接模型网关并等待首包响应..."
        self._tc_gen_tpl_name = tpl.name
        self._tc_gen_model_label = used_model
        self._tc_gen_img_tip = f"（附 {len(self._req_images)} 张原型图）" if self._req_images else ""
        self._tc_gen_preview_live = False
        self.lbl_tc_status.setText(f"生成中 (0s) · {self._tc_gen_stage}")
        self._render_tc_waiting_card(0)
        self._tc_elapsed_timer.start()
        self.btn_gen_tc.setEnabled(False)
        self.btn_stop_tc.setEnabled(True)

        worker = _AiStreamWorker(
            settings=settings,
            system_prompt=tpl.content,
            user_text=prompt_text,
            image_paths=list(self._req_images),
            max_tokens=8192,
            parent=self,
        )
        self._tc_ai_worker = worker
        last_status_ts = 0.0

        def _on_status(stage_msg: str) -> None:
            if worker.is_cancelled():
                return
            self._tc_gen_stage = stage_msg
            self._update_tc_running_status()

        def _on_chunk(chunk: str) -> None:
            nonlocal last_status_ts
            self._tc_stream_buf.append(chunk)
            now = time.monotonic()
            if not worker.is_cancelled() and now - last_status_ts >= 0.4:
                last_status_ts = now
                self._update_tc_running_status()

        def _on_done(full_text: str, cancelled: bool) -> None:
            self._tc_elapsed_timer.stop()
            self._tc_gen_preview_live = False
            if self._tc_ai_worker is worker:
                self._tc_ai_worker = None
            self._tc_raw_md = unwrap_outer_markdown_fence(full_text or "".join(self._tc_stream_buf))
            self._render_tc_output()
            parsed_count = len(parse_markdown_testcase_tables(self._tc_raw_md))
            elapsed = max(0, int(time.monotonic() - self._tc_gen_start_ts))
            if not cancelled and not self._tc_raw_md.strip():
                self.lbl_tc_status.setText(f"生成失败 ({elapsed}s) · 模型未返回有效内容")
            else:
                state_txt = "已停止" if cancelled else "生成完成"
                self.lbl_tc_status.setText(f"{state_txt} ({elapsed}s) · 已识别 {parsed_count} 条用例")
            self.btn_gen_tc.setEnabled(True)
            self.btn_stop_tc.setEnabled(False)

            if self._tc_raw_md.strip():
                saved_item = add_tc_history(
                    markdown=self._tc_raw_md,
                    module_name=self.edit_tc_module.text(),
                    template_name=tpl.name,
                    case_count=parsed_count,
                    requirement_text=req_text,
                )
                self._refresh_tc_history_cards(active_record_id=saved_item.record_id)

        def _on_err(err_msg: str) -> None:
            self._tc_elapsed_timer.stop()
            self._tc_gen_preview_live = False
            if self._tc_ai_worker is worker:
                self._tc_ai_worker = None
            # 若已收到部分流式内容，保留展示不清空
            if not self._tc_raw_md.strip() and self._tc_stream_buf:
                self._tc_raw_md = unwrap_outer_markdown_fence("".join(self._tc_stream_buf))
            self._render_tc_output()
            self.lbl_tc_status.setText("生成失败")
            self.btn_gen_tc.setEnabled(True)
            self.btn_stop_tc.setEnabled(False)
            show_app_message(self, "warning", "生成用例失败", err_msg)

        worker.status_sig.connect(_on_status)
        worker.chunk_sig.connect(_on_chunk)
        worker.done_sig.connect(_on_done)
        worker.error_sig.connect(_on_err)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _stop_tc_ai(self) -> None:
        if self._tc_ai_worker is not None and self._tc_ai_worker.isRunning():
            self._tc_ai_worker.cancel()
            self.lbl_tc_status.setText("正在停止...")

    def _on_open_tc_local_dir(self) -> None:
        """在系统文件管理器中打开本地测试用例归档目录。"""
        folder = ensure_tc_files_dir()
        ok = QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
        if not ok:
            show_app_message(self, "info", "本地目录路径", f"未能自动拉起系统文件管理器，本地归档目录为：\n{folder}")

    def _on_show_tc_export_menu(self) -> None:
        """弹出统一多格式导出菜单，支持 XMind / Word / PDF / CSV / HTML / Markdown。"""
        if not self._tc_raw_md.strip():
            show_app_message(self, "info", "提示", "暂无可导出的测试用例内容。")
            return
        menu = QMenu(self)
        apply_translucent_menu_style(menu)

        primary_items = (
            ("xmind", "XMind 思维导图 (.xmind)  — 按模块/场景自动分层"),
            ("docx", "Word 文档 (.docx)  — 规范排版与表格"),
            ("pdf", "PDF 文档 (.pdf)  — 适合评审归档打印"),
        )
        secondary_items = (
            ("csv", "CSV 表格 (.csv)  — 禅道 / Jira / TAPD 导入"),
            ("html", "HTML 网页 (.html)  — 浏览器直接打开预览"),
            ("md", "Markdown 原文 (.md)  — 原始文档归档"),
        )
        for fmt, label in primary_items:
            act = menu.addAction(label)
            act.triggered.connect(lambda _checked=False, f=fmt: self._on_export_tc_format(f))
        menu.addSeparator()
        for fmt, label in secondary_items:
            act = menu.addAction(label)
            act.triggered.connect(lambda _checked=False, f=fmt: self._on_export_tc_format(f))
        menu.addSeparator()
        act_copy = menu.addAction("复制 Markdown 原文  — 写入系统剪贴板")
        act_copy.triggered.connect(lambda _checked=False: self._copy_text(self._tc_raw_md, "测试用例 Markdown"))

        pos = self.btn_export_tc_menu.mapToGlobal(QPoint(0, self.btn_export_tc_menu.height() + 4))
        menu.exec(pos)

    def _export_tc_pdf_file(self, output_path: str) -> str:
        """使用 PyQt6 原生 QPdfWriter + QTextDocument 将排版后的测试用例渲染输出为横向 A4 PDF。"""
        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        writer = QPdfWriter(output_path)
        writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        writer.setPageOrientation(QPageLayout.Orientation.Landscape)
        writer.setResolution(120)

        doc = QTextDocument()
        doc.setHtml(render_markdown_to_html(self._tc_raw_md))
        rect = writer.pageLayout().paintRectPixels(writer.resolution())
        doc.setPageSize(QSizeF(rect.width(), rect.height()))
        doc.print(writer)
        return output_path

    def _resolve_active_tc_module_name(self) -> str:
        """优先读取当前回看历史记录的模块名，其次读取左侧模块输入框，兜底返回默认名称。"""
        if self._active_tc_history_id:
            matched = next(
                (x for x in self._tc_history if x.record_id == self._active_tc_history_id),
                None,
            )
            if matched is not None and (matched.module_name or "").strip():
                return matched.module_name.strip()
        return self.edit_tc_module.text().strip() or "AI测试用例"

    def _on_export_tc_format(self, fmt: str) -> None:
        if not self._tc_raw_md.strip():
            show_app_message(self, "info", "提示", "暂无可导出的测试用例内容。")
            return
        mod_name = self._resolve_active_tc_module_name()
        safe_mod_name = re.sub(r'[\\/:*?"<>|\s]+', "_", mod_name).strip("_")[:36] or "AI测试用例"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        meta_map = {
            "xmind": ("导出 XMind 思维导图", "xmind", "XMind 思维导图 (*.xmind)"),
            "docx": ("导出 Word 测试用例文档", "docx", "Word 文档 (*.docx)"),
            "pdf": ("导出 PDF 测试用例文档", "pdf", "PDF 文档 (*.pdf)"),
            "csv": ("导出 CSV 测试用例表格", "csv", "CSV 表格 (*.csv)"),
            "html": ("导出 HTML 网页报告", "html", "HTML 网页 (*.html)"),
            "md": ("导出 Markdown 测试用例", "md", "Markdown 文件 (*.md)"),
        }
        dlg_title, ext, file_filter = meta_map.get(fmt, meta_map["md"])
        default_path = os.path.join(ensure_tc_files_dir(), f"{safe_mod_name}_测试用例_{stamp}.{ext}")
        path, _ = QFileDialog.getSaveFileName(self, dlg_title, default_path, file_filter)
        if not path:
            return
        if not path.lower().endswith(f".{ext}"):
            path = f"{path}.{ext}"

        try:
            if fmt == "xmind":
                final_path, count = export_testcases_to_xmind(self._tc_raw_md, path, root_title=mod_name)
                msg = f"已成功生成包含 {count} 条用例的 XMind 思维导图：\n{final_path}"
            elif fmt == "docx":
                final_path = export_testcases_to_word(self._tc_raw_md, path, title=f"{mod_name} - 测试用例文档")
                msg = f"Word 测试用例文档已保存至：\n{final_path}"
            elif fmt == "pdf":
                final_path = self._export_tc_pdf_file(path)
                msg = f"PDF 测试用例文档已保存至：\n{final_path}"
            elif fmt == "csv":
                final_path, count = export_testcases_to_csv(self._tc_raw_md, path)
                msg = f"已成功导出 {count} 条测试用例 CSV 至：\n{final_path}"
            elif fmt == "html":
                final_path = export_testcases_to_html(self._tc_raw_md, path, title=f"{mod_name} - 测试用例")
                msg = f"HTML 网页测试用例已保存至：\n{final_path}"
            else:
                final_path = export_testcases_to_markdown(self._tc_raw_md, path)
                msg = f"Markdown 测试用例已保存至：\n{final_path}"
        except Exception as exc:
            show_app_message(self, "warning", "导出失败", str(exc))
            return

        log_user_op("AI助手", f"导出测试用例 ({fmt.upper()})", f"path={final_path}")
        show_app_message(self, "success", "导出成功", msg)

    # ==========================================================================
    # 工具方法与生命周期回收
    # ==========================================================================
    def _copy_text(self, content: str, label: str) -> None:
        if not content.strip():
            show_app_message(self, "info", "提示", f"当前暂无可复制的{label}。")
            return
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(content)
            show_app_message(self, "success", "已复制", f"{label}已复制到剪贴板。")

    def shutdown(self) -> None:
        """主窗口退出前安全中止并回收全部 AI 后台线程。"""
        if self._tc_elapsed_timer.isActive():
            self._tc_elapsed_timer.stop()
        for w in (self._report_ai_worker, self._tc_ai_worker):
            if w is not None and w.isRunning():
                try:
                    w.cancel()
                    w.wait(1500)
                except Exception:
                    pass
        for th in (
            self._conn_worker,
            self._model_fetch_worker,
            self._report_scan_worker,
            getattr(getattr(self, "top_status_pill", None), "_refresh_thread", None),
        ):
            if th is not None and th.isRunning():
                try:
                    th.quit()
                    th.wait(1000)
                except Exception:
                    pass

    @staticmethod
    def _primary_btn_qss() -> str:
        return (
            "QPushButton { background: #2563eb; color: #ffffff; border: 1px solid #2563eb; "
            "border-radius: 6px; padding: 0 14px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #1d4ed8; border-color: #1d4ed8; } "
            "QPushButton:disabled { background: #93c5fd; border-color: #93c5fd; }"
        )

    @staticmethod
    def _secondary_btn_qss() -> str:
        return (
            "QPushButton { background: #ffffff; color: #2563eb; border: 1px solid #bfdbfe; "
            "border-radius: 6px; padding: 0 12px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #eff6ff; border-color: #93c5fd; } "
            "QPushButton:disabled { color: #94a3b8; border-color: #e2e8f0; }"
        )

    @staticmethod
    def _neutral_btn_qss() -> str:
        return (
            "QPushButton { background: #ffffff; color: #334155; border: 1px solid #cbd5e1; "
            "border-radius: 6px; padding: 0 10px; font-size: 12px; font-weight: 600; } "
            "QPushButton:hover { background: #f8fafc; border-color: #94a3b8; } "
            "QPushButton:disabled { color: #94a3b8; border-color: #e2e8f0; }"
        )

    @staticmethod
    def _danger_btn_qss() -> str:
        return (
            "QPushButton { background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; "
            "border-radius: 6px; padding: 0 12px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #fee2e2; border-color: #f87171; } "
            "QPushButton:disabled { background: #f8fafc; color: #cbd5e1; border-color: #e2e8f0; }"
        )

    @staticmethod
    def _markdown_browser_qss() -> str:
        return (
            "QTextBrowser { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; "
            "padding: 10px; font-size: 12px; color: #0f172a; }"
        )

