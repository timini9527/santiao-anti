# -*- coding: utf-8 -*-
"""
可插拔压测与造数工具面板注册表：
1. BaseStressToolPanel：统一插件接口，新增压测工具仅需实现一个轻量 Panel 并注册至 STRESS_TOOL_PANELS；
2. ImSendToolPanel：协议发消息与高并发压测 (tools/im_client.py)；
3. ImGroupToolPanel：协议极速建群与群拓扑治理 (tools/im_group_client.py)。
所有配置解析均零第三方依赖，100% 兼容冻结打包态 (.exe / .app) 且绝不改写仓库 YAML 源文件。
"""
import json
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Type

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractSpinBox,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from desktop_app.ui.widgets import (
    apply_lucide_icon,
    apply_translucent_combo_popup,
    show_app_message,
)


def pill_qss(active: bool) -> str:
    """统一药丸切换按钮样式。"""
    if active:
        return (
            "QPushButton { background: #2563eb; color: #ffffff; border: 1px solid #2563eb; "
            "border-radius: 6px; font-size: 12px; font-weight: 700; padding: 0 12px; min-height: 28px; } "
            "QPushButton:hover { background: #1d4ed8; }"
        )
    return (
        "QPushButton { background: #f8fafc; color: #475569; border: 1px solid #cbd5e1; "
        "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 12px; min-height: 28px; } "
        "QPushButton:hover { background: #eff6ff; color: #2563eb; border-color: #93c5fd; }"
    )


def form_input_qss() -> str:
    """统一表单输入控件样式（含无多余微调箭头、可编辑下拉框重置与轻盈现代禁用态）。"""
    return (
        "QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox { "
        "background: #ffffff; color: #0f172a; border: 1px solid #cbd5e1; "
        "border-radius: 6px; padding: 2px 8px; font-size: 12px; } "
        "QPlainTextEdit { padding: 6px 8px; } "
        "QSpinBox::up-button, QSpinBox::down-button, "
        "QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { "
        "width: 0px; height: 0px; border: none; background: transparent; } "
        "QLineEdit:hover, QPlainTextEdit:hover, QSpinBox:hover, QDoubleSpinBox:hover, QComboBox:hover { "
        "border-color: #94a3b8; } "
        "QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, "
        "QComboBox:focus, QComboBox:on { "
        "border: 1px solid #2563eb; } "
        "QComboBox { combobox-popup: 0; padding: 2px 26px 2px 8px; } "
        "QComboBox::drop-down { width: 24px; border-left: 1px solid #e2e8f0; "
        "border-top-right-radius: 5px; border-bottom-right-radius: 5px; background: #ffffff; } "
        "QComboBox:editable QLineEdit, QComboBox QLineEdit { "
        "background: transparent; border: none; padding: 0px 2px; margin: 0px; "
        "font-size: 12px; color: #0f172a; } "
        "QLineEdit:disabled, QPlainTextEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled { "
        "background: #f8fafc; color: #94a3b8; border: 1px dashed #dbe4ee; } "
        "QComboBox:disabled { padding: 2px 8px; } "
        "QComboBox:disabled::drop-down { width: 0px; background: transparent; border-left: none; } "
        "QComboBox:disabled::down-arrow { image: none; width: 0px; height: 0px; } "
        "QComboBox:disabled QLineEdit { color: #94a3b8; } "
        "QCheckBox:disabled { color: #a1aebf; } "
        "QCheckBox::indicator:disabled { background: #f1f5f9; border: 1px solid #dbe4ee; border-radius: 3px; }"
    )


def _configure_compact_combo(combo: QComboBox, font_size: int = 12) -> None:
    """限制长下拉项撑爆 QScrollArea 最小宽度，同时保留弹出列表完整展示。"""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(6)
    combo.setMinimumWidth(68)
    combo.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    apply_translucent_combo_popup(combo, font_size=font_size)


def _compact_grid_input(widget: QWidget, min_w: int = 64) -> None:
    """防止大范围 QSpinBox / QLineEdit 在 4 列网格中撑宽左侧滚动视口。"""
    widget.setMinimumWidth(min_w)
    widget.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)


def make_section_box(title: str) -> QFrame:
    """构造带标题的纯白分区卡片。"""
    box = QFrame()
    box.setObjectName("apiSecBox")
    box.setStyleSheet(
        "QFrame#apiSecBox { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
    )
    lay = QVBoxLayout(box)
    lay.setContentsMargins(10, 8, 10, 10)
    lay.setSpacing(8)
    lbl = QLabel(title)
    lbl.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 800; background: transparent; border: none;")
    lay.addWidget(lbl)
    return box


class BaseStressToolPanel(QWidget):
    """压测与造数插件配置面板基类（主框架仅依赖此接口，扩展新工具 0 改动主框架）。"""

    state_changed = pyqtSignal()

    tool_id: str = ""
    tool_name: str = ""
    tool_short_label: str = ""
    tool_category: str = "通用工具"
    tool_icon: str = "zap.svg"
    tool_desc: str = ""
    script_rel_path: str = ""
    start_button_text: str = "开始执行"
    discover_button_text: str = "探测设备与目标"
    kpi_titles: Tuple[str, str, str, str] = (
        "在线通道设备",
        "实时吞吐",
        "执行进度 (成功/总量)",
        "在途水位 / 运行耗时",
    )

    def __init__(
        self,
        workspace_root_getter: Callable[[], str],
        log_callback: Callable[[str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self._get_workspace_root = workspace_root_getter
        self._append_log = log_callback
        self.setStyleSheet(form_input_qss() + " QWidget { background: transparent; }")

    def reload_presets(self) -> None:
        """重新从 config/*.yaml 刷新预设下拉项。"""

    def reset_to_config(self) -> str:
        """将当前工具面板全部参数重置为配置文件中的最新配置，返回简短提示文案。"""
        self.reload_presets()
        return f"已重置 {self.tool_short_label or self.tool_name} 参数"

    def export_state(self) -> Dict[str, Any]:
        """导出当前面板全部用户参数快照，用于本地持久化记忆。"""
        return {}

    def import_state(self, state: Dict[str, Any]) -> None:
        """将本地记忆的参数快照回填到面板控件（容错忽略未知或缺失键）。"""

    def _bind_auto_persist(self) -> None:
        """自动监听面板内全部表单输入控件变化，触发本地记忆防抖保存（跳过实时设备 UDID 下拉框）。"""
        skip_widgets = set()
        dev_combo = getattr(self, "combo_device", None)
        if isinstance(dev_combo, QComboBox):
            skip_widgets.add(dev_combo)
            if dev_combo.lineEdit() is not None:
                skip_widgets.add(dev_combo.lineEdit())

        emit = self.state_changed.emit
        for w in self.findChildren(QLineEdit):
            if w in skip_widgets:
                continue
            w.textChanged.connect(lambda _v: emit())
        for w in self.findChildren(QPlainTextEdit):
            w.textChanged.connect(emit)
        for w in self.findChildren(QSpinBox):
            w.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            w.valueChanged.connect(lambda _v: emit())
        for w in self.findChildren(QDoubleSpinBox):
            w.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            w.valueChanged.connect(lambda _v: emit())
        for w in self.findChildren(QCheckBox):
            w.toggled.connect(lambda _v: emit())
        for w in self.findChildren(QComboBox):
            if w in skip_widgets:
                continue
            w.currentIndexChanged.connect(lambda _v: emit())
            if w.isEditable():
                w.editTextChanged.connect(lambda _v: emit())

    def build_discover_args(self) -> List[str]:
        """返回传给对应引擎脚本的探测 CLI 参数列表。"""
        return ["--discover-json"]

    def on_discover_result(self, snap: Dict[str, Any]) -> Tuple[str, str, str]:
        """消费探测 JSON 结果，返回首张 KPI 卡 (主值, 副文本, 颜色HEX)。"""
        online = snap.get("online_devices") or []
        return f"{len(online)} 台在线", ", ".join(online[:3]) or "无在线设备", "#059669" if online else "#dc2626"

    def _apply_shared_device_list(self, snap: Dict[str, Any]) -> List[str]:
        """将任意工具探测到的实时在线设备快照同步到当前面板的 combo_device，免切换工具重复刷新。"""
        online_list: List[str] = [str(d).strip() for d in (snap.get("online_devices") or []) if str(d).strip()]
        raw_devices = [
            info for info in (snap.get("devices") or [])
            if isinstance(info, dict) and str(info.get("device_id") or "").strip() and info.get("online", True)
        ]
        seen_ids = {str(info.get("device_id")).strip() for info in raw_devices}
        for dev_id in online_list:
            if dev_id not in seen_ids:
                raw_devices.append({"device_id": dev_id, "online": True})
                seen_ids.add(dev_id)

        combo = getattr(self, "combo_device", None)
        if not isinstance(combo, QComboBox):
            return online_list

        prev_raw = combo.currentData() or combo.currentText().strip()
        prev_dev = str(prev_raw).split()[0] if prev_raw else ""
        discovery_dev = str(snap.get("discovery_device") or "").strip()
        installed = [str(d).strip() for d in (snap.get("installed_devices") or []) if str(d).strip()]
        online_set = set(online_list) or seen_ids

        combo.blockSignals(True)
        try:
            combo.clear()
            for info in raw_devices:
                dev_id = str(info.get("device_id", "")).strip()
                if not dev_id:
                    continue
                user_name = str(info.get("sender_name") or "").strip()
                cur_env = str(info.get("current_env") or "").strip()
                android_rel = str(info.get("android_release") or "").strip()
                if user_name:
                    label = f"{dev_id} ({user_name} · 在线)"
                elif cur_env or android_rel:
                    meta_parts = [p for p in (f"Android {android_rel}" if android_rel else "", f"环境: {cur_env}" if cur_env else "") if p]
                    label = f"{dev_id} ({' · '.join(meta_parts)})"
                elif "installed" in info:
                    tag = "已安装目标包" if info.get("installed") else "未安装目标包"
                    label = f"{dev_id} ({tag})"
                else:
                    label = f"{dev_id} (在线)"
                combo.addItem(label, dev_id)

            if not raw_devices:
                if combo.isEditable():
                    combo.setEditText("")
            else:
                fallback_dev = discovery_dev or (installed[0] if installed else str(raw_devices[0].get("device_id", "")))
                preferred_dev = prev_dev if (prev_dev and prev_dev in online_set) else fallback_dev
                matched_idx = combo.findData(preferred_dev)
                combo.setCurrentIndex(matched_idx if matched_idx >= 0 else 0)
        finally:
            combo.blockSignals(False)
        return online_list

    def sync_shared_devices(self, snap: Dict[str, Any]) -> None:
        """接收同板块其他工具的探测快照并同步在线设备列表（子类可按需更新提示文案）。"""
        self._apply_shared_device_list(snap)

    def build_task_config(self) -> Optional[Dict[str, Any]]:
        """校验界面输入并返回任务 JSON 字典；校验不通过返回 None。"""
        raise NotImplementedError

    def format_start_banner(self, task_cfg: Dict[str, Any]) -> str:
        """返回启动任务时输出到日志终端的首行提示。"""
        return f"🚀 启动任务: {self.tool_name}"


# ======================================================================
# 插件 1：协议发消息与高并发压测 (tools/im_client.py)
# ======================================================================
class ImSendToolPanel(BaseStressToolPanel):
    """IM 协议发消息与高并发压测配置面板。"""

    tool_id = "im_send"
    tool_name = "协议发消息压测"
    tool_short_label = "协议发消息压测"
    tool_category = "消息与压测"
    tool_icon = "send.svg"
    tool_desc = "Frida 协议长连接单机/多机集群高并发发消息压测"
    script_rel_path = os.path.join("tools", "im_client.py")
    start_button_text = "开始发送消息"
    discover_button_text = "探测设备与会话"
    kpi_titles = (
        "在线通道设备",
        "实时吞吐 (TPS)",
        "发送进度 (成功/总量)",
        "在途水位 / 运行耗时",
    )

    def __init__(
        self,
        workspace_root_getter: Callable[[], str],
        log_callback: Callable[[str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(workspace_root_getter, log_callback, parent)
        self._run_mode: str = "single"
        self._target_source: str = "profile"
        self._content_source: str = "custom"
        self._profiles_meta: Dict[str, Dict[str, Any]] = {}
        self._init_ui()
        self.reload_presets()
        self._bind_auto_persist()

    def _init_ui(self) -> None:
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)
        form.setAlignment(Qt.AlignmentFlag.AlignTop)

        # ---- 区块 1：设备与目标会话 ----
        sec1 = make_section_box("1. 设备与目标会话")
        s1_layout = sec1.layout()

        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        lbl_mode = QLabel("运行模式")
        lbl_mode.setFixedWidth(64)
        lbl_mode.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        mode_row.addWidget(lbl_mode)

        self.btn_mode_single = QPushButton("单机模式")
        self.btn_mode_cluster = QPushButton("多机集群")
        self.btn_mode_single.setToolTip("USE_CLUSTER = False：单台设备独立发消息")
        self.btn_mode_cluster.setToolTip("USE_CLUSTER = True：多台设备集群协同并发压测")
        for b in (self.btn_mode_single, self.btn_mode_cluster):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
        self.btn_mode_single.clicked.connect(lambda: self._set_run_mode("single"))
        self.btn_mode_cluster.clicked.connect(lambda: self._set_run_mode("cluster"))
        mode_row.addWidget(self.btn_mode_single)
        mode_row.addWidget(self.btn_mode_cluster)
        mode_row.addStretch()
        s1_layout.addLayout(mode_row)

        src_row = QHBoxLayout()
        src_row.setSpacing(8)
        lbl_tgt_src = QLabel("目标来源")
        lbl_tgt_src.setFixedWidth(64)
        lbl_tgt_src.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        src_row.addWidget(lbl_tgt_src)

        self.btn_tgt_profile = QPushButton("场景预设")
        self.btn_tgt_manual = QPushButton("手动指定单目标")
        self.btn_tgt_profile.setToolTip("从 config/im_targets.yaml 读取场景预设与 SQLite 动态会话")
        for b in (self.btn_tgt_profile, self.btn_tgt_manual):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
        self.btn_tgt_profile.clicked.connect(lambda: self._set_target_source("profile"))
        self.btn_tgt_manual.clicked.connect(lambda: self._set_target_source("manual"))
        src_row.addWidget(self.btn_tgt_profile)
        src_row.addWidget(self.btn_tgt_manual)
        src_row.addStretch()
        s1_layout.addLayout(src_row)

        # 单机设备下拉
        self.dev_row_widget = QWidget()
        dev_row = QHBoxLayout(self.dev_row_widget)
        dev_row.setContentsMargins(0, 0, 0, 0)
        dev_row.setSpacing(8)
        lbl_dev = QLabel("发送设备")
        lbl_dev.setFixedWidth(64)
        lbl_dev.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        dev_row.addWidget(lbl_dev)
        self.combo_device = QComboBox()
        self.combo_device.setEditable(True)
        self.combo_device.setFixedHeight(30)
        if self.combo_device.lineEdit() is not None:
            self.combo_device.lineEdit().setPlaceholderText("待探测在线设备（留空自动选用首台在线设备）")
        _configure_compact_combo(self.combo_device, font_size=12)
        dev_row.addWidget(self.combo_device, stretch=1)
        s1_layout.addWidget(self.dev_row_widget)

        # 场景预设容器
        self.profile_box = QWidget()
        p_layout = QVBoxLayout(self.profile_box)
        p_layout.setContentsMargins(0, 0, 0, 0)
        p_layout.setSpacing(8)
        p_row = QHBoxLayout()
        p_row.setSpacing(8)
        lbl_prof = QLabel("压测场景")
        lbl_prof.setFixedWidth(64)
        lbl_prof.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        p_row.addWidget(lbl_prof)
        self.combo_profile = QComboBox()
        self.combo_profile.setFixedHeight(30)
        _configure_compact_combo(self.combo_profile, font_size=12)
        self.combo_profile.currentIndexChanged.connect(self._on_profile_changed)
        p_row.addWidget(self.combo_profile, stretch=1)
        p_layout.addLayout(p_row)

        prof_grid = QGridLayout()
        prof_grid.setContentsMargins(0, 0, 0, 0)
        prof_grid.setHorizontalSpacing(8)
        prof_grid.setVerticalSpacing(8)

        lbl_dmode = QLabel("发现模式")
        lbl_dmode.setFixedWidth(64)
        lbl_dmode.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        prof_grid.addWidget(lbl_dmode, 0, 0)
        self.combo_discovery_mode = QComboBox()
        self.combo_discovery_mode.setFixedHeight(30)
        self.combo_discovery_mode.addItem("auto (在线→本地库)", "auto")
        self.combo_discovery_mode.addItem("local_db (本地已导出库)", "local_db")
        self.combo_discovery_mode.addItem("static (YAML静态)", "static")
        _configure_compact_combo(self.combo_discovery_mode, font_size=12)
        prof_grid.addWidget(self.combo_discovery_mode, 0, 1)

        lbl_max_n = QLabel("最大数量")
        lbl_max_n.setFixedWidth(56)
        lbl_max_n.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        prof_grid.addWidget(lbl_max_n, 0, 2)
        self.spin_max_targets = QSpinBox()
        self.spin_max_targets.setRange(1, 5000)
        self.spin_max_targets.setValue(50)
        self.spin_max_targets.setFixedHeight(30)
        _compact_grid_input(self.spin_max_targets, 64)
        self.spin_max_targets.setToolTip("群聊场景对应 max_groups，单聊场景对应 max_friends")
        prof_grid.addWidget(self.spin_max_targets, 0, 3)

        lbl_prefix = QLabel("群名匹配")
        lbl_prefix.setFixedWidth(64)
        lbl_prefix.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        prof_grid.addWidget(lbl_prefix, 1, 0)
        self.edit_pattern_prefix = QLineEdit()
        self.edit_pattern_prefix.setFixedHeight(30)
        _compact_grid_input(self.edit_pattern_prefix, 80)
        self.edit_pattern_prefix.setPlaceholderText("输入群名关键词（留空则匹配当前号全部真实群聊）")
        prof_grid.addWidget(self.edit_pattern_prefix, 1, 1, 1, 3)
        prof_grid.setColumnStretch(1, 1)
        prof_grid.setColumnStretch(3, 1)
        p_layout.addLayout(prof_grid)

        prof_chk_row = QHBoxLayout()
        prof_chk_row.setSpacing(12)
        self.chk_shard_device = QCheckBox("多机分片发送")
        self.chk_shard_device.setToolTip("shard_by_device：集群模式下每群仅由单台设备发送")
        self.chk_shard_device.setChecked(True)
        self.chk_shard_device.setStyleSheet("color: #334155; font-size: 12px;")
        prof_chk_row.addWidget(self.chk_shard_device)

        self.chk_include_dedicated = QCheckBox("包含设备专属群")
        self.chk_include_dedicated.setChecked(False)
        self.chk_include_dedicated.setStyleSheet("color: #334155; font-size: 12px;")
        prof_chk_row.addWidget(self.chk_include_dedicated)
        prof_chk_row.addStretch()
        p_layout.addLayout(prof_chk_row)

        self.lbl_target_preview = QLabel("提示：点击右上角【探测设备与会话】可拉取在线模拟器账号及命中会话")
        self.lbl_target_preview.setWordWrap(True)
        self.lbl_target_preview.setStyleSheet(
            "color: #64748b; font-size: 11px; background: #f8fafc; "
            "border: 1px solid #e2e8f0; border-radius: 5px; padding: 5px 8px;"
        )
        p_layout.addWidget(self.lbl_target_preview)
        s1_layout.addWidget(self.profile_box)

        # 手动指定目标容器
        self.manual_box = QWidget()
        m_layout = QVBoxLayout(self.manual_box)
        m_layout.setContentsMargins(0, 0, 0, 0)
        m_layout.setSpacing(6)
        m_row1 = QHBoxLayout()
        m_row1.setSpacing(8)
        lbl_mtype = QLabel("会话类型")
        lbl_mtype.setFixedWidth(64)
        lbl_mtype.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        m_row1.addWidget(lbl_mtype)
        self.combo_manual_type = QComboBox()
        self.combo_manual_type.setFixedHeight(30)
        self.combo_manual_type.addItem("单聊 (to_cust_id)", "SINGLE")
        self.combo_manual_type.addItem("群聊 (chat_id)", "GROUP")
        _configure_compact_combo(self.combo_manual_type, font_size=12)
        m_row1.addWidget(self.combo_manual_type, stretch=1)

        self.edit_manual_name = QLineEdit()
        self.edit_manual_name.setFixedHeight(30)
        self.edit_manual_name.setPlaceholderText("会话备注名 (可选)")
        m_row1.addWidget(self.edit_manual_name, stretch=1)
        m_layout.addLayout(m_row1)

        m_row2 = QHBoxLayout()
        m_row2.setSpacing(8)
        lbl_mid = QLabel("目标群/好友")
        lbl_mid.setFixedWidth(64)
        lbl_mid.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        m_row2.addWidget(lbl_mid)
        self.edit_manual_id = QLineEdit()
        self.edit_manual_id.setFixedHeight(30)
        self.edit_manual_id.setPlaceholderText("支持直接输入群名称/好友昵称，或 19 位数字 ID")
        m_row2.addWidget(self.edit_manual_id, stretch=1)
        m_layout.addLayout(m_row2)
        s1_layout.addWidget(self.manual_box)
        form.addWidget(sec1)

        # ---- 区块 2：发消息内容与投放量 ----
        sec2 = make_section_box("2. 发消息内容与投放量")
        s2_layout = sec2.layout()

        type_row = QHBoxLayout()
        type_row.setSpacing(8)
        lbl_msg_type = QLabel("消息类型")
        lbl_msg_type.setFixedWidth(64)
        lbl_msg_type.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        type_row.addWidget(lbl_msg_type)
        self.combo_msg_type = QComboBox()
        self.combo_msg_type.setFixedHeight(30)
        self.combo_msg_type.addItem("文本消息 (sendTextMessage · 已打通)", "text")
        _configure_compact_combo(self.combo_msg_type, font_size=12)
        type_row.addWidget(self.combo_msg_type, stretch=1)
        s2_layout.addLayout(type_row)

        csrc_row = QHBoxLayout()
        csrc_row.setSpacing(8)
        lbl_csrc = QLabel("内容来源")
        lbl_csrc.setFixedWidth(64)
        lbl_csrc.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        csrc_row.addWidget(lbl_csrc)

        self.btn_content_custom = QPushButton("自定义文本")
        self.btn_content_corpus = QPushButton("语料文件")
        for b in (self.btn_content_custom, self.btn_content_corpus):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
        self.btn_content_custom.clicked.connect(lambda: self._set_content_source("custom"))
        self.btn_content_corpus.clicked.connect(lambda: self._set_content_source("corpus"))
        csrc_row.addWidget(self.btn_content_custom)
        csrc_row.addWidget(self.btn_content_corpus)
        csrc_row.addStretch()
        s2_layout.addLayout(csrc_row)

        self.custom_content_box = QWidget()
        cc_layout = QVBoxLayout(self.custom_content_box)
        cc_layout.setContentsMargins(0, 0, 0, 0)
        cc_layout.setSpacing(6)
        self.edit_custom_text = QPlainTextEdit()
        self.edit_custom_text.setFixedHeight(78)
        self.edit_custom_text.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.edit_custom_text.setPlaceholderText("请输入要发送的消息内容（勾选下方可按行拆分为多条依次循环发送）")
        self.edit_custom_text.setPlainText("三条 IM 协议消息发送通道连通测试")
        cc_layout.addWidget(self.edit_custom_text)
        self.chk_split_lines = QCheckBox("按行拆分为多条消息依次循环发送")
        self.chk_split_lines.setStyleSheet("color: #334155; font-size: 12px;")
        cc_layout.addWidget(self.chk_split_lines)
        s2_layout.addWidget(self.custom_content_box)

        self.corpus_content_box = QWidget()
        cf_layout = QVBoxLayout(self.corpus_content_box)
        cf_layout.setContentsMargins(0, 0, 0, 0)
        cf_layout.setSpacing(6)
        cf_row = QHBoxLayout()
        cf_row.setSpacing(6)
        self.edit_corpus_file = QLineEdit("chat/chat_messages.csv")
        self.edit_corpus_file.setFixedHeight(30)
        cf_row.addWidget(self.edit_corpus_file, stretch=1)
        btn_browse = QPushButton("选择文件")
        btn_browse.setFixedHeight(30)
        btn_browse.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(btn_browse, "file.svg", "#475569", 13)
        btn_browse.setStyleSheet(
            "QPushButton { background: #ffffff; color: #334155; border: 1px solid #cbd5e1; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; } "
            "QPushButton:hover { background: #f1f5f9; }"
        )
        btn_browse.clicked.connect(self._browse_corpus_file)
        cf_row.addWidget(btn_browse)
        cf_layout.addLayout(cf_row)
        self.chk_case_id = QCheckBox("附带语料 case_id 前缀")
        self.chk_case_id.setToolTip("格式: case_id:原文")
        self.chk_case_id.setChecked(True)
        self.chk_case_id.setStyleSheet("color: #334155; font-size: 12px;")
        cf_layout.addWidget(self.chk_case_id)
        s2_layout.addWidget(self.corpus_content_box)

        quota_row = QHBoxLayout()
        quota_row.setSpacing(8)
        lbl_cnt = QLabel("每会话条数")
        lbl_cnt.setFixedWidth(64)
        lbl_cnt.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        quota_row.addWidget(lbl_cnt)
        self.spin_count = QSpinBox()
        self.spin_count.setRange(1, 1000000)
        self.spin_count.setValue(200)
        self.spin_count.setSingleStep(10)
        self.spin_count.setFixedHeight(30)
        self.spin_count.setFixedWidth(104)
        quota_row.addWidget(self.spin_count)
        self.chk_seq_prefix = QCheckBox("附带 #SEQ 序号")
        self.chk_seq_prefix.setStyleSheet("color: #334155; font-size: 12px;")
        quota_row.addWidget(self.chk_seq_prefix)
        quota_row.addStretch()
        s2_layout.addLayout(quota_row)

        loop_row = QHBoxLayout()
        loop_row.setSpacing(8)
        lbl_loop = QLabel("循环发送")
        lbl_loop.setFixedWidth(64)
        lbl_loop.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        loop_row.addWidget(lbl_loop)
        self.chk_loop_send = QCheckBox("持续循环发送")
        self.chk_loop_send.setToolTip("LOOP_SEND：按设定间隔持续循环投递")
        self.chk_loop_send.setStyleSheet("color: #334155; font-size: 12px;")
        self.chk_loop_send.toggled.connect(lambda checked: self.spin_loop_interval.setEnabled(checked))
        loop_row.addWidget(self.chk_loop_send)
        lbl_interval = QLabel("间隔")
        lbl_interval.setStyleSheet("color: #64748b; font-size: 12px; font-weight: 600;")
        loop_row.addWidget(lbl_interval)
        self.spin_loop_interval = QDoubleSpinBox()
        self.spin_loop_interval.setRange(0.5, 3600.0)
        self.spin_loop_interval.setValue(5.0)
        self.spin_loop_interval.setSuffix("s")
        self.spin_loop_interval.setFixedHeight(30)
        self.spin_loop_interval.setFixedWidth(74)
        self.spin_loop_interval.setEnabled(False)
        loop_row.addWidget(self.spin_loop_interval)
        loop_row.addStretch()
        s2_layout.addLayout(loop_row)
        form.addWidget(sec2)

        # ---- 区块 3：高级流控参数（默认折叠） ----
        self.btn_toggle_adv = QPushButton("展开高级流控参数 (Batch / 水位 / 退避)")
        self.btn_toggle_adv.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(self.btn_toggle_adv, "chevron_right.svg", "#475569", 13)
        self.btn_toggle_adv.setStyleSheet(
            "QPushButton { text-align: left; background: #ffffff; color: #475569; "
            "border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px 10px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #eff6ff; color: #2563eb; border-color: #bfdbfe; }"
        )
        self.btn_toggle_adv.clicked.connect(self._toggle_advanced_panel)
        form.addWidget(self.btn_toggle_adv)

        self.adv_panel = QFrame()
        self.adv_panel.setObjectName("apiAdvPanel")
        self.adv_panel.setStyleSheet(
            "QFrame#apiAdvPanel { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        adv_layout = QVBoxLayout(self.adv_panel)
        adv_layout.setContentsMargins(10, 8, 10, 8)
        adv_layout.setSpacing(8)

        num_grid = QGridLayout()
        num_grid.setHorizontalSpacing(10)
        num_grid.setVerticalSpacing(6)
        self.spin_batch = self._add_grid_spin(num_grid, 0, 0, "Batch 大小", 1, 500, 200)
        self.spin_delay = self._add_grid_dspin(num_grid, 0, 2, "批次间隔(s)", 0.0, 10.0, 0.2, 0.05)
        self.spin_high_wm = self._add_grid_spin(num_grid, 1, 0, "高水位线", 1, 1000, 50)
        self.spin_low_wm = self._add_grid_spin(num_grid, 1, 2, "低水位线", 0, 1000, 20)
        self.spin_max_pace = self._add_grid_dspin(num_grid, 2, 0, "退避上限(s)", 0.0, 30.0, 1.0, 0.1)
        self.spin_report_interval = self._add_grid_spin(num_grid, 2, 2, "打点间隔", 1, 5000, 200)
        num_grid.setColumnStretch(1, 1)
        num_grid.setColumnStretch(3, 1)
        adv_layout.addLayout(num_grid)

        chk_grid = QGridLayout()
        chk_grid.setHorizontalSpacing(10)
        chk_grid.setVerticalSpacing(6)
        self.chk_skip_db = QCheckBox("免落库极速模式")
        self.chk_skip_db.setToolTip("skip_local_db：跳过本地 SQLite 写入以提升吞吐")
        self.chk_skip_db.setChecked(True)
        self.chk_persist_first = QCheckBox("首条落库展示会话")
        self.chk_persist_first.setChecked(True)
        self.chk_fifo = QCheckBox("严格保序 (FIFO)")
        self.chk_fifo.setChecked(True)
        self.chk_drain = QCheckBox("发前排空离线队列")
        self.chk_drain.setChecked(True)
        for chk, r, c in (
            (self.chk_skip_db, 0, 0),
            (self.chk_persist_first, 0, 1),
            (self.chk_fifo, 1, 0),
            (self.chk_drain, 1, 1),
        ):
            chk.setStyleSheet("color: #334155; font-size: 12px;")
            chk_grid.addWidget(chk, r, c)
        adv_layout.addLayout(chk_grid)
        self.adv_panel.setVisible(False)
        form.addWidget(self.adv_panel)

        self._set_run_mode("single")
        self._set_target_source("profile")
        self._set_content_source("custom")

    @staticmethod
    def _add_grid_spin(grid: QGridLayout, row: int, col: int, label: str, low: int, high: int, val: int) -> QSpinBox:
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        grid.addWidget(lbl, row, col)
        spin = QSpinBox()
        spin.setRange(low, high)
        spin.setValue(val)
        spin.setFixedHeight(30)
        _compact_grid_input(spin, 62)
        grid.addWidget(spin, row, col + 1)
        return spin

    @staticmethod
    def _add_grid_dspin(
        grid: QGridLayout, row: int, col: int, label: str, low: float, high: float, val: float, step: float
    ) -> QDoubleSpinBox:
        lbl = QLabel(label)
        lbl.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        grid.addWidget(lbl, row, col)
        spin = QDoubleSpinBox()
        spin.setRange(low, high)
        spin.setValue(val)
        spin.setSingleStep(step)
        spin.setDecimals(2)
        spin.setFixedHeight(30)
        _compact_grid_input(spin, 62)
        grid.addWidget(spin, row, col + 1)
        return spin

    def _set_run_mode(self, mode: str) -> None:
        self._run_mode = mode
        self.btn_mode_single.setStyleSheet(pill_qss(mode == "single"))
        self.btn_mode_cluster.setStyleSheet(pill_qss(mode == "cluster"))
        self.dev_row_widget.setVisible(mode == "single")
        self.state_changed.emit()

    def _set_target_source(self, src: str) -> None:
        self._target_source = src
        self.btn_tgt_profile.setStyleSheet(pill_qss(src == "profile"))
        self.btn_tgt_manual.setStyleSheet(pill_qss(src == "manual"))
        self.profile_box.setVisible(src == "profile")
        self.manual_box.setVisible(src == "manual")
        self.state_changed.emit()

    def _set_content_source(self, src: str) -> None:
        self._content_source = src
        self.btn_content_custom.setStyleSheet(pill_qss(src == "custom"))
        self.btn_content_corpus.setStyleSheet(pill_qss(src == "corpus"))
        self.custom_content_box.setVisible(src == "custom")
        self.corpus_content_box.setVisible(src == "corpus")
        self.state_changed.emit()

    def _toggle_advanced_panel(self) -> None:
        vis = self.adv_panel.isHidden()
        self.adv_panel.setVisible(vis)
        apply_lucide_icon(self.btn_toggle_adv, "chevron_down.svg" if vis else "chevron_right.svg", "#475569", 13)
        prefix = "收起" if vis else "展开"
        self.btn_toggle_adv.setText(f"{prefix}高级流控参数 (Batch / 水位 / 退避)")
        self.state_changed.emit()

    def _browse_corpus_file(self) -> None:
        root_dir = self._get_workspace_root()
        default_dir = os.path.join(root_dir, "data")
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择消息语料文件",
            default_dir if os.path.isdir(default_dir) else root_dir,
            "语料文件 (*.csv *.xlsx *.xls *.txt *.yaml *.yml);;所有文件 (*.*)",
        )
        if path:
            self.edit_corpus_file.setText(path)

    @staticmethod
    def read_im_targets_profiles(yaml_path: str) -> Tuple[str, Dict[str, Dict[str, Any]]]:
        """零第三方依赖读取 config/im_targets.yaml 的 active_profile 与 profiles 配置。"""
        if not os.path.isfile(yaml_path):
            return "", {}
        raw_text = Path(yaml_path).read_text(encoding="utf-8", errors="ignore")
        try:
            import yaml as _yaml

            cfg = _yaml.safe_load(raw_text) or {}
            if isinstance(cfg, dict) and isinstance(cfg.get("profiles"), dict):
                return str(cfg.get("active_profile") or "").strip(), cfg["profiles"]
        except Exception:
            pass

        active_profile = ""
        m_act = re.search(r'^\s*active_profile\s*:\s*["\']?([A-Za-z0-9_\-]+)["\']?', raw_text, flags=re.MULTILINE)
        if m_act:
            active_profile = m_act.group(1).strip()

        profiles_map: Dict[str, Dict[str, Any]] = {}
        in_profiles = False
        cur_key = ""
        for line in raw_text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip(" "))
            if indent == 0:
                in_profiles = stripped.startswith("profiles:")
                cur_key = ""
                continue
            if not in_profiles:
                continue
            if indent == 2 and stripped.endswith(":"):
                cur_key = stripped[:-1].strip().strip("\"'")
                if cur_key:
                    profiles_map[cur_key] = {"description": cur_key}
            elif indent >= 4 and cur_key and ":" in stripped:
                k_part, v_part = stripped.split(":", 1)
                field_name = k_part.strip()
                raw_val = v_part.strip()
                if "#" in raw_val and not (raw_val.startswith('"') or raw_val.startswith("'")):
                    raw_val = raw_val.split("#", 1)[0].strip()
                elif "#" in raw_val and (raw_val.startswith('"') or raw_val.startswith("'")):
                    q = raw_val[0]
                    end_q = raw_val.find(q, 1)
                    if end_q != -1:
                        raw_val = raw_val[1:end_q]
                clean_val = raw_val.strip().strip("\"'")
                if field_name in ("description", "discovery_mode", "pattern_prefix"):
                    profiles_map[cur_key][field_name] = clean_val
                elif field_name in ("max_groups", "max_friends"):
                    try:
                        profiles_map[cur_key][field_name] = int(clean_val)
                    except ValueError:
                        pass
                elif field_name in ("shard_by_device", "include_dedicated_group"):
                    profiles_map[cur_key][field_name] = clean_val.lower() in ("true", "1", "yes")
        return active_profile, profiles_map

    def reload_presets(self) -> None:
        self.combo_profile.blockSignals(True)
        self.combo_profile.clear()
        try:
            yaml_path = os.path.join(self._get_workspace_root(), "config", "im_targets.yaml")
            active, profiles = self.read_im_targets_profiles(yaml_path)
            self._profiles_meta = profiles
            active_idx = 0
            for idx, (key, meta) in enumerate(self._profiles_meta.items()):
                desc = meta.get("description", key) if isinstance(meta, dict) else str(key)
                self.combo_profile.addItem(f"{key} — {desc}", key)
                if key == active:
                    active_idx = idx
            if self.combo_profile.count() == 0:
                self.combo_profile.addItem("offline_groups — 默认场景", "offline_groups")
            else:
                self.combo_profile.setCurrentIndex(active_idx)
        except Exception as e:
            self.combo_profile.addItem("offline_groups — 默认场景", "offline_groups")
            self._append_log(f"⚠️ 读取 config/im_targets.yaml 失败: {e}")
        finally:
            self.combo_profile.blockSignals(False)
        self._on_profile_changed()

    def _on_profile_changed(self) -> None:
        profile_key = str(self.combo_profile.currentData() or "").strip()
        meta = self._profiles_meta.get(profile_key, {}) if isinstance(self._profiles_meta, dict) else {}
        if not isinstance(meta, dict):
            meta = {}
        is_single_chat = profile_key == "single_chat"
        d_mode = str(meta.get("discovery_mode", "auto") or "auto").strip().lower()
        d_idx = self.combo_discovery_mode.findData(d_mode)
        self.combo_discovery_mode.setCurrentIndex(d_idx if d_idx >= 0 else 0)
        self.edit_pattern_prefix.setEnabled(not is_single_chat)
        self.edit_pattern_prefix.setText("" if is_single_chat else str(meta.get("pattern_prefix", "") or ""))
        max_val = int(meta.get("max_friends", 1000) or 1000) if is_single_chat else int(meta.get("max_groups", 50) or 50)
        self.spin_max_targets.setValue(max(1, min(5000, max_val)))
        self.chk_shard_device.setChecked(bool(meta.get("shard_by_device", not is_single_chat)))
        self.chk_include_dedicated.setChecked(bool(meta.get("include_dedicated_group", False)))

    def _collect_profile_overrides(self) -> Dict[str, Any]:
        profile_key = str(self.combo_profile.currentData() or "").strip()
        is_single_chat = profile_key == "single_chat"
        max_n = int(self.spin_max_targets.value())
        overrides: Dict[str, Any] = {
            "discovery_mode": str(self.combo_discovery_mode.currentData() or "auto"),
            "pattern_prefix": "" if is_single_chat else self.edit_pattern_prefix.text().strip(),
            "shard_by_device": self.chk_shard_device.isChecked(),
            "include_dedicated_group": self.chk_include_dedicated.isChecked(),
        }
        overrides["max_friends" if is_single_chat else "max_groups"] = max_n
        return overrides

    def reset_to_config(self) -> str:
        """重新读取 config/im_targets.yaml 并将面板全部参数恢复为配置文件与默认基线。"""
        self._set_run_mode("single")
        self._set_target_source("profile")
        self._set_content_source("custom")

        self.combo_manual_type.setCurrentIndex(0)
        self.edit_manual_name.clear()
        self.edit_manual_id.clear()

        self.combo_msg_type.setCurrentIndex(0)
        self.edit_custom_text.setPlainText("三条 IM 协议消息发送通道连通测试")
        self.chk_split_lines.setChecked(False)
        self.edit_corpus_file.setText("chat/chat_messages.csv")
        self.chk_case_id.setChecked(True)
        self.spin_count.setValue(200)
        self.chk_seq_prefix.setChecked(False)
        self.chk_loop_send.setChecked(False)
        self.spin_loop_interval.setValue(5.0)

        self.spin_batch.setValue(200)
        self.spin_delay.setValue(0.2)
        self.spin_high_wm.setValue(50)
        self.spin_low_wm.setValue(20)
        self.spin_max_pace.setValue(1.0)
        self.spin_report_interval.setValue(200)
        self.chk_skip_db.setChecked(True)
        self.chk_persist_first.setChecked(True)
        self.chk_fifo.setChecked(True)
        self.chk_drain.setChecked(True)

        self.reload_presets()
        active_prof = str(self.combo_profile.currentData() or "")
        return f"已重置为 config/im_targets.yaml 当前配置 (场景: {active_prof})"

    def export_state(self) -> Dict[str, Any]:
        return {
            "run_mode": self._run_mode,
            "target_source": self._target_source,
            "profile": str(self.combo_profile.currentData() or ""),
            "discovery_mode": str(self.combo_discovery_mode.currentData() or "auto"),
            "max_targets": int(self.spin_max_targets.value()),
            "pattern_prefix": self.edit_pattern_prefix.text(),
            "shard_by_device": self.chk_shard_device.isChecked(),
            "include_dedicated_group": self.chk_include_dedicated.isChecked(),
            "manual_chat_type": str(self.combo_manual_type.currentData() or "SINGLE"),
            "manual_target_name": self.edit_manual_name.text(),
            "manual_target_id": self.edit_manual_id.text(),
            "content_source": self._content_source,
            "custom_text": self.edit_custom_text.toPlainText(),
            "split_lines": self.chk_split_lines.isChecked(),
            "corpus_file": self.edit_corpus_file.text(),
            "include_case_id": self.chk_case_id.isChecked(),
            "count_per_target": int(self.spin_count.value()),
            "include_seq_prefix": self.chk_seq_prefix.isChecked(),
            "loop_send": self.chk_loop_send.isChecked(),
            "loop_interval": float(self.spin_loop_interval.value()),
            "adv_expanded": not self.adv_panel.isHidden(),
            "batch_size": int(self.spin_batch.value()),
            "delay_between_batches": float(self.spin_delay.value()),
            "high_watermark": int(self.spin_high_wm.value()),
            "low_watermark": int(self.spin_low_wm.value()),
            "max_pace": float(self.spin_max_pace.value()),
            "report_interval": int(self.spin_report_interval.value()),
            "skip_local_db": self.chk_skip_db.isChecked(),
            "persist_first_message": self.chk_persist_first.isChecked(),
            "enforce_fifo_order": self.chk_fifo.isChecked(),
            "drain_offline": self.chk_drain.isChecked(),
        }

    def import_state(self, state: Dict[str, Any]) -> None:
        if not isinstance(state, dict) or not state:
            return
        if state.get("run_mode") in ("single", "cluster"):
            self._set_run_mode(str(state["run_mode"]))
        if state.get("target_source") in ("profile", "manual"):
            self._set_target_source(str(state["target_source"]))
        if state.get("content_source") in ("custom", "corpus"):
            self._set_content_source(str(state["content_source"]))

        # 先切场景，再用记忆的 5 项场景策略覆写，避免 _on_profile_changed 冲掉用户微调值
        prof = str(state.get("profile") or "").strip()
        if prof:
            p_idx = self.combo_profile.findData(prof)
            if p_idx >= 0:
                self.combo_profile.setCurrentIndex(p_idx)
        if "discovery_mode" in state:
            dm_idx = self.combo_discovery_mode.findData(str(state["discovery_mode"]))
            if dm_idx >= 0:
                self.combo_discovery_mode.setCurrentIndex(dm_idx)
        if "max_targets" in state:
            try:
                self.spin_max_targets.setValue(int(state["max_targets"]))
            except (TypeError, ValueError):
                pass
        if "pattern_prefix" in state and self.edit_pattern_prefix.isEnabled():
            self.edit_pattern_prefix.setText(str(state["pattern_prefix"]))
        if "shard_by_device" in state:
            self.chk_shard_device.setChecked(bool(state["shard_by_device"]))
        if "include_dedicated_group" in state:
            self.chk_include_dedicated.setChecked(bool(state["include_dedicated_group"]))

        if "manual_chat_type" in state:
            mt_idx = self.combo_manual_type.findData(str(state["manual_chat_type"]))
            if mt_idx >= 0:
                self.combo_manual_type.setCurrentIndex(mt_idx)
        if "manual_target_name" in state:
            self.edit_manual_name.setText(str(state["manual_target_name"]))
        if "manual_target_id" in state:
            self.edit_manual_id.setText(str(state["manual_target_id"]))
        if "custom_text" in state:
            self.edit_custom_text.setPlainText(str(state["custom_text"]))
        if "split_lines" in state:
            self.chk_split_lines.setChecked(bool(state["split_lines"]))
        if "corpus_file" in state:
            self.edit_corpus_file.setText(str(state["corpus_file"]))
        if "include_case_id" in state:
            self.chk_case_id.setChecked(bool(state["include_case_id"]))
        if "include_seq_prefix" in state:
            self.chk_seq_prefix.setChecked(bool(state["include_seq_prefix"]))
        if "loop_send" in state:
            self.chk_loop_send.setChecked(bool(state["loop_send"]))

        for key, spin in (
            ("count_per_target", self.spin_count),
            ("batch_size", self.spin_batch),
            ("high_watermark", self.spin_high_wm),
            ("low_watermark", self.spin_low_wm),
            ("report_interval", self.spin_report_interval),
        ):
            if key in state:
                try:
                    spin.setValue(int(state[key]))
                except (TypeError, ValueError):
                    pass
        for key, dspin in (
            ("loop_interval", self.spin_loop_interval),
            ("delay_between_batches", self.spin_delay),
            ("max_pace", self.spin_max_pace),
        ):
            if key in state:
                try:
                    dspin.setValue(float(state[key]))
                except (TypeError, ValueError):
                    pass

        for key, chk in (
            ("skip_local_db", self.chk_skip_db),
            ("persist_first_message", self.chk_persist_first),
            ("enforce_fifo_order", self.chk_fifo),
            ("drain_offline", self.chk_drain),
        ):
            if key in state:
                chk.setChecked(bool(state[key]))

        if bool(state.get("adv_expanded", False)) != (not self.adv_panel.isHidden()):
            self._toggle_advanced_panel()

    def build_discover_args(self) -> List[str]:
        profile = str(self.combo_profile.currentData() or "")
        raw_dev = self.combo_device.currentData() or self.combo_device.currentText().strip()
        selected_dev = str(raw_dev).split()[0] if raw_dev else ""
        args = ["--discover-json"]
        if selected_dev:
            args.extend(["--device", selected_dev])
        if profile:
            args.extend(["--profile", profile])
        args.extend(["--profile-overrides-json", json.dumps(self._collect_profile_overrides(), ensure_ascii=False)])
        return args

    def on_discover_result(self, snap: Dict[str, Any]) -> Tuple[str, str, str]:
        online_list: List[str] = snap.get("online_devices") or []
        devices_info: List[Dict[str, Any]] = [
            info for info in (snap.get("devices") or []) if info.get("online", True)
        ]
        targets_count = int(snap.get("targets_count", 0))
        preview_list: List[Dict[str, Any]] = snap.get("targets_preview") or []

        prev_raw = self.combo_device.currentData() or self.combo_device.currentText().strip()
        prev_dev = str(prev_raw).split()[0] if prev_raw else ""
        discovery_dev = str(snap.get("discovery_device") or "").strip()
        online_set = set(online_list)
        self.combo_device.clear()
        for info in devices_info:
            dev_id = str(info.get("device_id", ""))
            if not dev_id:
                continue
            user_name = str(info.get("sender_name") or "")
            label = f"{dev_id} ({user_name} · 在线)" if user_name else f"{dev_id} (在线)"
            self.combo_device.addItem(label, dev_id)
        if not devices_info:
            self.combo_device.setEditText("")
        else:
            preferred_dev = prev_dev if (prev_dev and prev_dev in online_set) else (discovery_dev or online_list[0])
            matched_idx = self.combo_device.findData(preferred_dev)
            self.combo_device.setCurrentIndex(matched_idx if matched_idx >= 0 else 0)

        preview_names = [str(t.get("name", "")) for t in preview_list[:6] if t.get("name")]
        suffix = f" 等 {targets_count} 个会话" if targets_count > len(preview_names) else f" (共 {targets_count} 个)"
        self.lbl_target_preview.setText(
            f"已命中 {targets_count} 个目标会话：" + ("、".join(preview_names) + suffix if preview_names else "无匹配会话")
        )
        self._append_log(f"🔍 探测完成：实时在线设备 {len(online_list)} 台，当前场景命中 {targets_count} 个目标会话。")
        return (
            f"{len(online_list)} 台在线",
            "在线 ADB: " + (", ".join(online_list[:3]) if online_list else "无在线设备"),
            "#059669" if online_list else "#dc2626",
        )

    def sync_shared_devices(self, snap: Dict[str, Any]) -> None:
        online_list = self._apply_shared_device_list(snap)
        cur_txt = self.lbl_target_preview.text()
        if not cur_txt or cur_txt.startswith(("提示：", "已同步")):
            if online_list:
                self.lbl_target_preview.setText(
                    f"已同步 {len(online_list)} 台在线设备 ({', '.join(online_list[:3])})，可直接开始发送"
                )
            else:
                self.lbl_target_preview.setText("已同步探测结果：当前无在线 ADB 设备")

    def build_task_config(self) -> Optional[Dict[str, Any]]:
        if self._target_source == "manual" and not self.edit_manual_id.text().strip():
            show_app_message(self, "warning", "缺少发送目标", "手动指定目标模式下，请输入目标群名称/好友昵称，或 19 位数字 ID。")
            return None
        if self._content_source == "custom" and not self.edit_custom_text.toPlainText().strip():
            show_app_message(self, "warning", "消息内容为空", "请输入要发送的自定义消息内容，或切换为【语料文件】模式。")
            return None
        if self._content_source == "corpus" and not self.edit_corpus_file.text().strip():
            show_app_message(self, "warning", "语料路径为空", "请指定消息语料文件路径。")
            return None

        raw_dev_data = self.combo_device.currentData()
        raw_dev_text = self.combo_device.currentText().strip()
        selected_device = str(raw_dev_data or (raw_dev_text.split()[0] if raw_dev_text else "")).strip()

        return {
            "run_mode": self._run_mode,
            "target_source": self._target_source,
            "profile": str(self.combo_profile.currentData() or ""),
            "profile_overrides": self._collect_profile_overrides(),
            "device_id": selected_device,
            "manual_chat_type": str(self.combo_manual_type.currentData() or "SINGLE"),
            "manual_target_id": self.edit_manual_id.text().strip(),
            "manual_target_name": self.edit_manual_name.text().strip(),
            "message_type": str(self.combo_msg_type.currentData() or "text"),
            "content_source": self._content_source,
            "custom_text": self.edit_custom_text.toPlainText(),
            "split_lines": self.chk_split_lines.isChecked(),
            "corpus_file": self.edit_corpus_file.text().strip(),
            "include_case_id": self.chk_case_id.isChecked(),
            "include_seq_prefix": self.chk_seq_prefix.isChecked(),
            "count_per_target": int(self.spin_count.value()),
            "loop_send": self.chk_loop_send.isChecked(),
            "loop_interval": float(self.spin_loop_interval.value()),
            "batch_size": int(self.spin_batch.value()),
            "delay_between_batches": float(self.spin_delay.value()),
            "high_watermark": int(self.spin_high_wm.value()),
            "low_watermark": int(self.spin_low_wm.value()),
            "max_pace": float(self.spin_max_pace.value()),
            "report_interval": int(self.spin_report_interval.value()),
            "skip_local_db": self.chk_skip_db.isChecked(),
            "persist_first_message": self.chk_persist_first.isChecked(),
            "enforce_fifo_order": self.chk_fifo.isChecked(),
            "drain_offline": self.chk_drain.isChecked(),
        }

    def format_start_banner(self, task_cfg: Dict[str, Any]) -> str:
        mode_label = "多机集群" if task_cfg.get("run_mode") == "cluster" else f"单机 ({task_cfg.get('device_id') or '默认设备'})"
        src_label = "自定义文本" if task_cfg.get("content_source") == "custom" else f"语料文件 ({task_cfg.get('corpus_file')})"
        return (
            f"\n🚀 启动协议发消息压测 | 模式: {mode_label} | 内容: {src_label} | "
            f"每会话: {task_cfg.get('count_per_target')} 条"
        )


# ======================================================================
# 插件 2：协议极速建群与群拓扑治理 (tools/im_group_client.py)
# ======================================================================
class ImGroupToolPanel(BaseStressToolPanel):
    """IM 协议批量建群、转让群主、退群与解散拓扑治理配置面板。"""

    tool_id = "im_group"
    tool_name = "协议批量建群与治理"
    tool_short_label = "协议批量建群"
    tool_category = "群组与造数"
    tool_icon = "server.svg"
    tool_desc = "纯协议极速批量建群、转让群主、退群与解散治理"
    script_rel_path = os.path.join("tools", "im_group_client.py")
    start_button_text = "执行群拓扑任务"
    discover_button_text = "探测设备与群聊"
    kpi_titles = (
        "在线通道设备",
        "建群/治理速率",
        "任务进度 (成功/总量)",
        "当前阶段 / 运行耗时",
    )

    _MODE_ITEMS: Tuple[Tuple[str, str], ...] = (
        ("single", "单群创建 (single)"),
        ("single_transfer", "单群转让群主 (single_transfer)"),
        ("single_quit", "单群退出群聊 (single_quit)"),
        ("single_disband", "单群解散群聊 (single_disband)"),
        ("batch_single", "批量递增建群 (batch_single)"),
        ("batch_transfer", "批量转让群主 (batch_transfer)"),
        ("batch_quit", "批量退出群聊 (batch_quit)"),
        ("batch_disband", "批量解散群聊 (batch_disband)"),
    )

    def __init__(
        self,
        workspace_root_getter: Callable[[], str],
        log_callback: Callable[[str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(workspace_root_getter, log_callback, parent)
        self._friend_profiles_meta: Dict[str, Dict[str, Any]] = {}
        self._init_ui()
        self.reload_presets()
        self._bind_auto_persist()

    def _init_ui(self) -> None:
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)
        form.setAlignment(Qt.AlignmentFlag.AlignTop)

        # ---- 区块 1：操作模式与执行设备 ----
        sec1 = make_section_box("1. 群治理模式与设备")
        s1 = sec1.layout()

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        lbl_m = QLabel("任务模式")
        lbl_m.setFixedWidth(64)
        lbl_m.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        r1.addWidget(lbl_m)
        self.combo_mode = QComboBox()
        self.combo_mode.setFixedHeight(30)
        for key, title in self._MODE_ITEMS:
            self.combo_mode.addItem(title, key)
        _configure_compact_combo(self.combo_mode, font_size=12)
        self.combo_mode.currentIndexChanged.connect(self._sync_mode_fields)
        r1.addWidget(self.combo_mode, stretch=1)
        s1.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.lbl_group_device = QLabel("执行设备")
        self.lbl_group_device.setFixedWidth(64)
        self.lbl_group_device.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        r2.addWidget(self.lbl_group_device)
        self.combo_device = QComboBox()
        self.combo_device.setEditable(True)
        self.combo_device.setFixedHeight(30)
        if self.combo_device.lineEdit() is not None:
            self.combo_device.lineEdit().setPlaceholderText("待探测在线设备（留空自动选用首台在线设备）")
        _configure_compact_combo(self.combo_device, font_size=12)
        r2.addWidget(self.combo_device, stretch=1)
        s1.addLayout(r2)

        self.lbl_group_preview = QLabel("提示：点击右上角【探测设备与群聊】可拉取在线设备与当前已有群数量")
        self.lbl_group_preview.setWordWrap(True)
        self.lbl_group_preview.setStyleSheet(
            "color: #64748b; font-size: 11px; background: #f8fafc; "
            "border: 1px solid #e2e8f0; border-radius: 5px; padding: 5px 8px;"
        )
        s1.addWidget(self.lbl_group_preview)
        form.addWidget(sec1)

        # ---- 区块 2：群命名、数量与拉人好友池 ----
        sec2 = make_section_box("2. 群参数与好友池 (仅内存传参)")
        s2 = sec2.layout()

        mm_row = QHBoxLayout()
        mm_row.setSpacing(8)
        self.lbl_match_mode = QLabel("匹配方式")
        self.lbl_match_mode.setFixedWidth(64)
        self.lbl_match_mode.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        mm_row.addWidget(self.lbl_match_mode)
        self.combo_match_mode = QComboBox()
        self.combo_match_mode.setFixedHeight(30)
        self.combo_match_mode.addItem("模糊匹配 (包含关键词)", "fuzzy")
        self.combo_match_mode.addItem("精确匹配 (名称完全一致)", "exact")
        _configure_compact_combo(self.combo_match_mode, font_size=12)
        mm_row.addWidget(self.combo_match_mode, stretch=1)
        s2.addLayout(mm_row)

        g_grid = QGridLayout()
        g_grid.setHorizontalSpacing(8)
        g_grid.setVerticalSpacing(8)

        self.lbl_group_prefix = QLabel("群名前缀")
        self.lbl_group_prefix.setFixedWidth(64)
        self.lbl_group_prefix.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        g_grid.addWidget(self.lbl_group_prefix, 0, 0)
        self.edit_group_prefix = QLineEdit("多会话群")
        self.edit_group_prefix.setFixedHeight(30)
        _compact_grid_input(self.edit_group_prefix, 64)
        g_grid.addWidget(self.edit_group_prefix, 0, 1)

        self.lbl_single_name = QLabel("单群名称")
        self.lbl_single_name.setFixedWidth(56)
        self.lbl_single_name.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        g_grid.addWidget(self.lbl_single_name, 0, 2)
        self.edit_target_group = QLineEdit("正式群001")
        self.edit_target_group.setFixedHeight(30)
        _compact_grid_input(self.edit_target_group, 64)
        g_grid.addWidget(self.edit_target_group, 0, 3)

        self.lbl_batch_count = QLabel("建群数量")
        self.lbl_batch_count.setFixedWidth(64)
        self.lbl_batch_count.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        g_grid.addWidget(self.lbl_batch_count, 1, 0)
        self.spin_batch_count = QSpinBox()
        self.spin_batch_count.setRange(1, 50000)
        self.spin_batch_count.setValue(10)
        self.spin_batch_count.setFixedHeight(30)
        _compact_grid_input(self.spin_batch_count, 64)
        g_grid.addWidget(self.spin_batch_count, 1, 1)

        self.lbl_digits = QLabel("补零位数")
        self.lbl_digits.setFixedWidth(56)
        self.lbl_digits.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        g_grid.addWidget(self.lbl_digits, 1, 2)
        self.spin_digits = QSpinBox()
        self.spin_digits.setRange(1, 6)
        self.spin_digits.setValue(3)
        self.spin_digits.setFixedHeight(30)
        _compact_grid_input(self.spin_digits, 64)
        g_grid.addWidget(self.spin_digits, 1, 3)

        self.lbl_start_idx = QLabel("起始序号")
        self.lbl_start_idx.setFixedWidth(64)
        self.lbl_start_idx.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        g_grid.addWidget(self.lbl_start_idx, 2, 0)
        self.spin_start_idx = QSpinBox()
        self.spin_start_idx.setRange(0, 100000)
        self.spin_start_idx.setValue(1)
        self.spin_start_idx.setToolTip("0 表示自动顺延本地已有最大序号")
        self.spin_start_idx.setFixedHeight(30)
        _compact_grid_input(self.spin_start_idx, 64)
        g_grid.addWidget(self.spin_start_idx, 2, 1)

        self.lbl_end_idx = QLabel("截止序号")
        self.lbl_end_idx.setFixedWidth(56)
        self.lbl_end_idx.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        g_grid.addWidget(self.lbl_end_idx, 2, 2)
        self.spin_end_idx = QSpinBox()
        self.spin_end_idx.setRange(0, 100000)
        self.spin_end_idx.setValue(50)
        self.spin_end_idx.setToolTip("批量转让/退群/解散时生效，0 表示不限")
        self.spin_end_idx.setFixedHeight(30)
        _compact_grid_input(self.spin_end_idx, 64)
        g_grid.addWidget(self.spin_end_idx, 2, 3)

        g_grid.setColumnStretch(1, 1)
        g_grid.setColumnStretch(3, 1)
        s2.addLayout(g_grid)

        fp_row = QHBoxLayout()
        fp_row.setSpacing(8)
        self.lbl_friend_profile = QLabel("好友池")
        self.lbl_friend_profile.setFixedWidth(64)
        self.lbl_friend_profile.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        fp_row.addWidget(self.lbl_friend_profile)
        self.combo_friend_profile = QComboBox()
        self.combo_friend_profile.setFixedHeight(30)
        _configure_compact_combo(self.combo_friend_profile, font_size=12)
        self.combo_friend_profile.currentIndexChanged.connect(self._on_friend_profile_changed)
        fp_row.addWidget(self.combo_friend_profile, stretch=1)
        s2.addLayout(fp_row)

        cf_row = QHBoxLayout()
        cf_row.setSpacing(8)
        self.lbl_custom_friends = QLabel("指定好友")
        self.lbl_custom_friends.setFixedWidth(64)
        self.lbl_custom_friends.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        cf_row.addWidget(self.lbl_custom_friends)
        self.edit_custom_friends = QLineEdit()
        self.edit_custom_friends.setFixedHeight(30)
        self.edit_custom_friends.setPlaceholderText("多个好友用逗号/顿号分隔，如：测试205, A204（支持模糊/精确匹配）")
        cf_row.addWidget(self.edit_custom_friends, stretch=1)
        s2.addLayout(cf_row)

        tr_grid = QGridLayout()
        tr_grid.setHorizontalSpacing(8)
        tr_grid.setVerticalSpacing(8)
        self.lbl_max_invite = QLabel("拉人上限")
        self.lbl_max_invite.setFixedWidth(64)
        self.lbl_max_invite.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        tr_grid.addWidget(self.lbl_max_invite, 0, 0)
        self.spin_max_invite = QSpinBox()
        self.spin_max_invite.setRange(1, 500)
        self.spin_max_invite.setValue(200)
        self.spin_max_invite.setFixedHeight(30)
        _compact_grid_input(self.spin_max_invite, 64)
        tr_grid.addWidget(self.spin_max_invite, 0, 1)

        self.lbl_transfer_to = QLabel("转让给")
        self.lbl_transfer_to.setFixedWidth(56)
        self.lbl_transfer_to.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        tr_grid.addWidget(self.lbl_transfer_to, 0, 2)
        self.edit_transfer_to = QLineEdit("A0110")
        self.edit_transfer_to.setFixedHeight(30)
        _compact_grid_input(self.edit_transfer_to, 64)
        self.edit_transfer_to.setPlaceholderText("昵称/手机号/open_id")
        tr_grid.addWidget(self.edit_transfer_to, 0, 3)
        tr_grid.setColumnStretch(1, 1)
        tr_grid.setColumnStretch(3, 1)
        s2.addLayout(tr_grid)

        form.addWidget(sec2)
        self._sync_mode_fields()

    @staticmethod
    def read_group_targets_yaml(yaml_path: str) -> Tuple[str, Dict[str, Any], Dict[str, Dict[str, Any]]]:
        """零第三方依赖读取 config/im_group_targets.yaml 的默认参数与 friend_profiles。"""
        if not os.path.isfile(yaml_path):
            return "", {}, {}
        raw_text = Path(yaml_path).read_text(encoding="utf-8", errors="ignore")
        try:
            import yaml as _yaml

            cfg = _yaml.safe_load(raw_text) or {}
            if isinstance(cfg, dict):
                return (
                    str(cfg.get("active_profile") or "").strip(),
                    cfg.get("group_task") if isinstance(cfg.get("group_task"), dict) else {},
                    cfg.get("friend_profiles") if isinstance(cfg.get("friend_profiles"), dict) else {},
                )
        except Exception:
            pass

        active_profile = ""
        m_act = re.search(r'^\s*active_profile\s*:\s*["\']?([A-Za-z0-9_\-]+)["\']?', raw_text, flags=re.MULTILINE)
        if m_act:
            active_profile = m_act.group(1).strip()

        task_map: Dict[str, Any] = {}
        fp_map: Dict[str, Dict[str, Any]] = {}
        section = ""
        cur_fp = ""
        for line in raw_text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = len(line) - len(line.lstrip(" "))
            if indent == 0:
                if stripped.startswith("group_task:"):
                    section = "group_task"
                elif stripped.startswith("friend_profiles:"):
                    section = "friend_profiles"
                else:
                    section = ""
                cur_fp = ""
                continue

            if section == "group_task" and indent == 2 and ":" in stripped:
                k, v = stripped.split(":", 1)
                v_clean = v.split("#", 1)[0].strip().strip("\"'")
                task_map[k.strip()] = v_clean
            elif section == "friend_profiles":
                if indent == 2 and stripped.endswith(":"):
                    cur_fp = stripped[:-1].strip().strip("\"'")
                    if cur_fp:
                        fp_map[cur_fp] = {"description": cur_fp}
                elif indent == 4 and cur_fp and ":" in stripped:
                    k, v = stripped.split(":", 1)
                    kf = k.strip()
                    vf = v.split("#", 1)[0].strip().strip("\"'")
                    if kf == "description":
                        fp_map[cur_fp][kf] = vf
                    elif kf == "max_invite_count":
                        try:
                            fp_map[cur_fp][kf] = int(vf)
                        except ValueError:
                            pass
                    elif kf == "prefixes":
                        fp_map[cur_fp]["prefixes"] = []
                        if vf.startswith("[") and vf.endswith("]"):
                            items = [x.strip().strip("\"'") for x in vf[1:-1].split(",") if x.strip().strip("\"'")]
                            fp_map[cur_fp]["prefixes"] = items
                elif indent >= 6 and cur_fp and stripped.startswith("- "):
                    if isinstance(fp_map.get(cur_fp, {}).get("prefixes"), list):
                        item_val = stripped[2:].split("#", 1)[0].strip().strip("\"'")
                        if item_val:
                            fp_map[cur_fp]["prefixes"].append(item_val)
        return active_profile, task_map, fp_map

    def reload_presets(self) -> None:
        self.combo_friend_profile.blockSignals(True)
        self.combo_friend_profile.clear()
        try:
            yaml_path = os.path.join(self._get_workspace_root(), "config", "im_group_targets.yaml")
            active_fp, task_map, fp_map = self.read_group_targets_yaml(yaml_path)
            self._friend_profiles_meta = fp_map
            active_idx = 0
            for idx, (k, meta) in enumerate(fp_map.items()):
                desc = meta.get("description", k) if isinstance(meta, dict) else str(k)
                self.combo_friend_profile.addItem(f"{k} — {desc}", k)
                if k == active_fp:
                    active_idx = idx
            self.combo_friend_profile.addItem(
                "local_db_all_friends — 本地已导出库全部有效好友 (免YAML · 适配新号)",
                "local_db_all_friends",
            )
            self.combo_friend_profile.addItem(
                "custom_friends — 手动指定好友建群 (按昵称/备注/手机号模糊或精确匹配)",
                "custom_friends",
            )
            if self.combo_friend_profile.count() == 1:
                self.combo_friend_profile.setCurrentIndex(0)
            else:
                self.combo_friend_profile.setCurrentIndex(active_idx)

            if task_map:
                m_idx = self.combo_mode.findData(str(task_map.get("mode") or "batch_single"))
                if m_idx >= 0:
                    self.combo_mode.setCurrentIndex(m_idx)
                if task_map.get("group_prefix"):
                    self.edit_group_prefix.setText(str(task_map["group_prefix"]))
                if task_map.get("target_group_name"):
                    self.edit_target_group.setText(str(task_map["target_group_name"]))
                if task_map.get("transfer_owner_to"):
                    self.edit_transfer_to.setText(str(task_map["transfer_owner_to"]))
                for field_name, widget in (
                    ("batch_count", self.spin_batch_count),
                    ("digits_padding", self.spin_digits),
                    ("start_index", self.spin_start_idx),
                    ("end_index", self.spin_end_idx),
                ):
                    raw_v = task_map.get(field_name)
                    if raw_v in (None, "", "null", "None"):
                        if field_name in ("start_index", "end_index"):
                            widget.setValue(0)
                    else:
                        try:
                            widget.setValue(max(widget.minimum(), min(widget.maximum(), int(raw_v))))
                        except ValueError:
                            pass
        except Exception as e:
            self.combo_friend_profile.addItem("a0110_selected_friends — 默认好友池", "a0110_selected_friends")
            self._append_log(f"⚠️ 读取 config/im_group_targets.yaml 失败: {e}")
        finally:
            self.combo_friend_profile.blockSignals(False)
        self._on_friend_profile_changed()
        self._sync_mode_fields()

    def _on_friend_profile_changed(self) -> None:
        key = str(self.combo_friend_profile.currentData() or "")
        meta = self._friend_profiles_meta.get(key) or {}
        if isinstance(meta, dict) and meta.get("max_invite_count"):
            try:
                self.spin_max_invite.setValue(max(1, min(500, int(meta["max_invite_count"]))))
            except ValueError:
                pass
        if key == "prefix_rule_friends":
            if not self.edit_custom_friends.text().strip():
                raw_prefixes = meta.get("prefixes") if isinstance(meta, dict) else None
                if isinstance(raw_prefixes, list) and raw_prefixes:
                    self.edit_custom_friends.setText(", ".join(str(x).strip() for x in raw_prefixes if str(x).strip()))
            fuzzy_idx = self.combo_match_mode.findData("fuzzy")
            if fuzzy_idx >= 0:
                self.combo_match_mode.setCurrentIndex(fuzzy_idx)
        self._sync_mode_fields()

    def _sync_mode_fields(self) -> None:
        mode = str(self.combo_mode.currentData() or "batch_single")
        is_create = mode in ("batch_single", "single")
        is_single_named = mode in ("single", "single_transfer", "single_quit", "single_disband")
        is_transfer = "transfer" in mode
        is_batch = mode.startswith("batch_")
        is_batch_manage = mode in ("batch_transfer", "batch_quit", "batch_disband")
        fp_key = str(self.combo_friend_profile.currentData() or "")
        is_friend_filter_editable = is_create and fp_key in ("custom_friends", "prefix_rule_friends")
        enable_match_mode = (not is_create) or is_friend_filter_editable

        self.lbl_group_prefix.setText("群名关键词" if is_batch_manage else "群名前缀")
        self.lbl_custom_friends.setText("好友前缀" if fp_key == "prefix_rule_friends" else "指定好友")

        field_states: Tuple[Tuple[QWidget, QLabel, bool], ...] = (
            (self.combo_device, self.lbl_group_device, True),
            (self.combo_match_mode, self.lbl_match_mode, enable_match_mode),
            (self.edit_group_prefix, self.lbl_group_prefix, not is_single_named),
            (self.edit_target_group, self.lbl_single_name, is_single_named),
            (self.spin_batch_count, self.lbl_batch_count, mode == "batch_single"),
            (self.spin_digits, self.lbl_digits, mode == "batch_single"),
            (self.spin_start_idx, self.lbl_start_idx, is_batch),
            (self.spin_end_idx, self.lbl_end_idx, is_batch_manage),
            (self.combo_friend_profile, self.lbl_friend_profile, is_create),
            (self.edit_custom_friends, self.lbl_custom_friends, is_friend_filter_editable),
            (self.spin_max_invite, self.lbl_max_invite, is_create),
            (self.edit_transfer_to, self.lbl_transfer_to, is_transfer),
        )
        for widget, label, enabled in field_states:
            widget.setEnabled(enabled)
            label.setStyleSheet(
                "color: #334155; font-size: 12px; font-weight: 700;"
                if enabled
                else "color: #a1aebf; font-size: 12px; font-weight: 500;"
            )

    def reset_to_config(self) -> str:
        """重新读取 config/im_group_targets.yaml 并恢复全部群治理与好友池参数。"""
        self.combo_match_mode.setCurrentIndex(0)
        self.edit_custom_friends.clear()
        self.reload_presets()
        mode = str(self.combo_mode.currentData() or "")
        fp = str(self.combo_friend_profile.currentData() or "")
        return f"已重置为 config/im_group_targets.yaml 当前配置 (模式: {mode} | 好友池: {fp})"

    def export_state(self) -> Dict[str, Any]:
        return {
            "mode": str(self.combo_mode.currentData() or "batch_single"),
            "match_mode": str(self.combo_match_mode.currentData() or "fuzzy"),
            "group_prefix": self.edit_group_prefix.text(),
            "target_group_name": self.edit_target_group.text(),
            "batch_count": int(self.spin_batch_count.value()),
            "digits_padding": int(self.spin_digits.value()),
            "start_index": int(self.spin_start_idx.value()),
            "end_index": int(self.spin_end_idx.value()),
            "friend_profile": str(self.combo_friend_profile.currentData() or ""),
            "custom_friends": self.edit_custom_friends.text(),
            "max_invite_count": int(self.spin_max_invite.value()),
            "transfer_owner_to": self.edit_transfer_to.text(),
        }

    def import_state(self, state: Dict[str, Any]) -> None:
        if not isinstance(state, dict) or not state:
            return
        if "mode" in state:
            m_idx = self.combo_mode.findData(str(state["mode"]))
            if m_idx >= 0:
                self.combo_mode.setCurrentIndex(m_idx)
        if "match_mode" in state:
            mm_idx = self.combo_match_mode.findData(str(state["match_mode"]))
            if mm_idx >= 0:
                self.combo_match_mode.setCurrentIndex(mm_idx)
        if "friend_profile" in state:
            fp_idx = self.combo_friend_profile.findData(str(state["friend_profile"]))
            if fp_idx >= 0:
                self.combo_friend_profile.setCurrentIndex(fp_idx)
        if "custom_friends" in state:
            saved_cf = str(state["custom_friends"])
            if saved_cf.strip() or str(self.combo_friend_profile.currentData() or "") != "prefix_rule_friends":
                self.edit_custom_friends.setText(saved_cf)
        if "group_prefix" in state:
            self.edit_group_prefix.setText(str(state["group_prefix"]))
        if "target_group_name" in state:
            self.edit_target_group.setText(str(state["target_group_name"]))
        if "transfer_owner_to" in state:
            self.edit_transfer_to.setText(str(state["transfer_owner_to"]))
        for key, spin in (
            ("batch_count", self.spin_batch_count),
            ("digits_padding", self.spin_digits),
            ("start_index", self.spin_start_idx),
            ("end_index", self.spin_end_idx),
            ("max_invite_count", self.spin_max_invite),
        ):
            if key in state:
                try:
                    spin.setValue(int(state[key]))
                except (TypeError, ValueError):
                    pass
        self._sync_mode_fields()

    def build_discover_args(self) -> List[str]:
        raw_dev = self.combo_device.currentData() or self.combo_device.currentText().strip()
        dev = str(raw_dev).split()[0] if raw_dev else ""
        args = ["--discover-json"]
        if dev:
            args.extend(["--device", dev])
        return args

    def on_discover_result(self, snap: Dict[str, Any]) -> Tuple[str, str, str]:
        online_list: List[str] = snap.get("online_devices") or []
        devices_info: List[Dict[str, Any]] = [
            info for info in (snap.get("devices") or []) if info.get("online", True)
        ]
        groups_cnt = int(snap.get("groups_count", 0))
        groups_preview: List[str] = [str(g.get("name", "")) for g in (snap.get("groups_preview") or [])[:6]]

        prev_raw = self.combo_device.currentData() or self.combo_device.currentText().strip()
        prev_dev = str(prev_raw).split()[0] if prev_raw else ""
        discovery_dev = str(snap.get("discovery_device") or "").strip()
        online_set = set(online_list)
        self.combo_device.clear()
        for info in devices_info:
            dev_id = str(info.get("device_id", ""))
            if not dev_id:
                continue
            user_name = str(info.get("sender_name") or "")
            label = f"{dev_id} ({user_name} · 在线)" if user_name else f"{dev_id} (在线)"
            self.combo_device.addItem(label, dev_id)
        if not devices_info:
            self.combo_device.setEditText("")
        else:
            preferred_dev = prev_dev if (prev_dev and prev_dev in online_set) else (discovery_dev or online_list[0])
            idx = self.combo_device.findData(preferred_dev)
            self.combo_device.setCurrentIndex(idx if idx >= 0 else 0)

        self.lbl_group_preview.setText(
            f"当前设备已发现 {groups_cnt} 个本地群聊："
            + ("、".join(groups_preview) + (f" 等 {groups_cnt} 个" if groups_cnt > len(groups_preview) else "") if groups_preview else "暂无")
        )
        self._append_log(f"🔍 群拓扑探测完成：实时在线设备 {len(online_list)} 台，本地发现 {groups_cnt} 个群聊。")
        return (
            f"{len(online_list)} 台在线",
            "在线 ADB: " + (", ".join(online_list[:3]) if online_list else "无在线设备"),
            "#059669" if online_list else "#dc2626",
        )

    def sync_shared_devices(self, snap: Dict[str, Any]) -> None:
        online_list = self._apply_shared_device_list(snap)
        cur_txt = self.lbl_group_preview.text()
        if not cur_txt or cur_txt.startswith(("提示：", "已同步")):
            if online_list:
                self.lbl_group_preview.setText(
                    f"已同步 {len(online_list)} 台在线设备 ({', '.join(online_list[:3])})，可直接执行群拓扑任务"
                )
            else:
                self.lbl_group_preview.setText("已同步探测结果：当前无在线 ADB 设备")

    def build_task_config(self) -> Optional[Dict[str, Any]]:
        mode = str(self.combo_mode.currentData() or "batch_single")
        raw_dev = self.combo_device.currentData() or self.combo_device.currentText().strip()
        selected_dev = str(raw_dev).split()[0] if raw_dev else ""

        if mode in ("single", "single_transfer", "single_quit", "single_disband") and not self.edit_target_group.text().strip():
            show_app_message(self, "warning", "缺少群名称", "单群操作模式下必须填写目标群名称或群 ID。")
            return None
        if "transfer" in mode and not self.edit_transfer_to.text().strip():
            show_app_message(self, "warning", "缺少接收人", "转让群主模式下必须填写接收方昵称 / 手机号 / open_id。")
            return None

        fp_val = str(self.combo_friend_profile.currentData() or "a0110_selected_friends")
        custom_friends_text = self.edit_custom_friends.text().strip()
        if mode in ("batch_single", "single") and fp_val == "custom_friends" and not custom_friends_text:
            show_app_message(self, "warning", "缺少指定好友", "手动指定好友建群模式下，请填写至少一个好友昵称、备注或手机号。")
            return None

        return {
            "mode": mode,
            "match_mode": str(self.combo_match_mode.currentData() or "fuzzy"),
            "device_id": selected_dev,
            "group_prefix": self.edit_group_prefix.text().strip() or "测试群",
            "target_group_name": self.edit_target_group.text().strip(),
            "batch_count": int(self.spin_batch_count.value()),
            "digits_padding": int(self.spin_digits.value()),
            "start_index": int(self.spin_start_idx.value()) or None,
            "end_index": int(self.spin_end_idx.value()) or None,
            "friend_profile": fp_val,
            "custom_friends": custom_friends_text,
            "max_invite_count": int(self.spin_max_invite.value()),
            "transfer_owner_to": self.edit_transfer_to.text().strip(),
        }

    def format_start_banner(self, task_cfg: Dict[str, Any]) -> str:
        mode = str(task_cfg.get("mode") or "")
        is_single = mode in ("single", "single_transfer", "single_quit", "single_disband")
        target_label = f"单群: {task_cfg.get('target_group_name')}" if is_single else f"前缀/关键词: {task_cfg.get('group_prefix')}"
        mm_txt = "精确匹配" if str(task_cfg.get("match_mode") or "").lower() == "exact" else "模糊匹配"
        return (
            f"\n🚀 启动协议群拓扑治理 | 模式: {mode} | "
            f"设备: {task_cfg.get('device_id') or '自动在线设备'} | {target_label} | 匹配: {mm_txt}"
        )


# ======================================================================
# 插件 3：本地 SQLite 数据库一键穿透导出 (tools/export_im_database.py)
# ======================================================================
class ImDbExportToolPanel(BaseStressToolPanel):
    """真机/模拟器私有沙盒 SQLite 数据库一键导出配置面板。"""

    tool_id = "im_db_export"
    tool_name = "导出本地数据库"
    tool_short_label = "导出本地数据库"
    tool_category = "数据与核验"
    tool_icon = "save.svg"
    tool_desc = "免 Root / Root 穿透导出设备私有沙盒 SQLite 聊天记录库、元数据库与 FTS 索引"
    script_rel_path = os.path.join("tools", "export_im_database.py")
    start_button_text = "开始导出数据库"
    discover_button_text = "探测在线设备"
    kpi_titles = (
        "在线可用设备",
        "导出速率 (MB/s)",
        "设备进度 (成功/总量)",
        "导出状态 / 运行耗时",
    )

    def __init__(
        self,
        workspace_root_getter: Callable[[], str],
        log_callback: Callable[[str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(workspace_root_getter, log_callback, parent)
        self._export_scope: str = "all"
        self._init_ui()
        self._bind_auto_persist()

    def _init_ui(self) -> None:
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)
        form.setAlignment(Qt.AlignmentFlag.AlignTop)

        # ---- 区块 1：导出范围与目标设备 ----
        sec1 = make_section_box("1. 导出范围与设备")
        s1 = sec1.layout()

        scope_row = QHBoxLayout()
        scope_row.setSpacing(8)
        lbl_scope = QLabel("导出范围")
        lbl_scope.setFixedWidth(64)
        lbl_scope.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        scope_row.addWidget(lbl_scope)

        self.btn_scope_all = QPushButton("全部在线设备")
        self.btn_scope_single = QPushButton("指定单设备")
        for b in (self.btn_scope_all, self.btn_scope_single):
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(28)
        self.btn_scope_all.clicked.connect(lambda: self._set_export_scope("all"))
        self.btn_scope_single.clicked.connect(lambda: self._set_export_scope("single"))
        scope_row.addWidget(self.btn_scope_all)
        scope_row.addWidget(self.btn_scope_single)
        scope_row.addStretch()
        s1.addLayout(scope_row)

        self.dev_row_widget = QWidget()
        dev_row = QHBoxLayout(self.dev_row_widget)
        dev_row.setContentsMargins(0, 0, 0, 0)
        dev_row.setSpacing(8)
        lbl_dev = QLabel("目标设备")
        lbl_dev.setFixedWidth(64)
        lbl_dev.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        dev_row.addWidget(lbl_dev)
        self.combo_device = QComboBox()
        self.combo_device.setEditable(True)
        self.combo_device.setFixedHeight(30)
        if self.combo_device.lineEdit() is not None:
            self.combo_device.lineEdit().setPlaceholderText("待探测在线设备，或手动输入目标设备 UDID")
        _configure_compact_combo(self.combo_device, font_size=12)
        dev_row.addWidget(self.combo_device, stretch=1)
        s1.addWidget(self.dev_row_widget)

        self.lbl_db_preview = QLabel("提示：点击右上角【探测在线设备】可检测已安装三条 IM 的 Android 真机/模拟器")
        self.lbl_db_preview.setWordWrap(True)
        self.lbl_db_preview.setStyleSheet(
            "color: #64748b; font-size: 11px; background: #f8fafc; "
            "border: 1px solid #e2e8f0; border-radius: 5px; padding: 5px 8px;"
        )
        s1.addWidget(self.lbl_db_preview)
        form.addWidget(sec1)

        # ---- 区块 2：应用包名与输出选项 ----
        sec2 = make_section_box("2. 应用包名与导出目录")
        s2 = sec2.layout()

        pkg_row = QHBoxLayout()
        pkg_row.setSpacing(8)
        lbl_pkg = QLabel("目标包名")
        lbl_pkg.setFixedWidth(64)
        lbl_pkg.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        pkg_row.addWidget(lbl_pkg)
        self.edit_package = QLineEdit("com.santiaotalk.im")
        self.edit_package.setFixedHeight(30)
        pkg_row.addWidget(self.edit_package, stretch=1)
        s2.addLayout(pkg_row)

        out_row = QHBoxLayout()
        out_row.setSpacing(8)
        lbl_out = QLabel("导出目录")
        lbl_out.setFixedWidth(64)
        lbl_out.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        out_row.addWidget(lbl_out)
        self.edit_output_dir = QLineEdit("")
        self.edit_output_dir.setFixedHeight(30)
        self.edit_output_dir.setPlaceholderText("留空默认保存至 local_databases/<设备UDID>/（自动删旧存新）")
        out_row.addWidget(self.edit_output_dir, stretch=1)

        btn_browse_dir = QPushButton("选择目录")
        btn_browse_dir.setFixedHeight(30)
        btn_browse_dir.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(btn_browse_dir, "file.svg", "#475569", 13)
        btn_browse_dir.setStyleSheet(
            "QPushButton { background: #ffffff; color: #334155; border: 1px solid #cbd5e1; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; } "
            "QPushButton:hover { background: #f1f5f9; }"
        )
        btn_browse_dir.clicked.connect(self._browse_output_dir)
        out_row.addWidget(btn_browse_dir)
        s2.addLayout(out_row)

        self.chk_db_alias = QCheckBox("自动补全 .db 扩展名副本")
        self.chk_db_alias.setToolTip("为无扩展名的 SQLite 文件自动生成 .db 副本，便于 Navicat / DB Browser 直接打开")
        self.chk_db_alias.setChecked(True)
        self.chk_db_alias.setStyleSheet("color: #334155; font-size: 12px;")
        s2.addWidget(self.chk_db_alias)

        form.addWidget(sec2)
        self._set_export_scope("all")

    def _set_export_scope(self, scope: str) -> None:
        self._export_scope = scope
        self.btn_scope_all.setStyleSheet(pill_qss(scope == "all"))
        self.btn_scope_single.setStyleSheet(pill_qss(scope == "single"))
        self.dev_row_widget.setVisible(scope == "single")
        self.state_changed.emit()

    def _browse_output_dir(self) -> None:
        from desktop_app.core.paths import WRITABLE_ROOT

        root_dir = self._get_workspace_root()
        start_dir = next(
            (
                cand for cand in (
                    os.path.join(WRITABLE_ROOT, "local_databases"),
                    os.path.join(root_dir, "local_databases"),
                    WRITABLE_ROOT,
                    os.path.expanduser("~"),
                )
                if cand and os.path.isdir(cand)
            ),
            os.path.expanduser("~"),
        )
        chosen = QFileDialog.getExistingDirectory(
            self,
            "选择数据库导出目录",
            start_dir,
        )
        if chosen:
            self.edit_output_dir.setText(chosen)

    def reset_to_config(self) -> str:
        """恢复为 tools/export_im_database.py 默认导出参数。"""
        self._set_export_scope("all")
        self.edit_package.setText("com.santiaotalk.im")
        self.edit_output_dir.clear()
        self.chk_db_alias.setChecked(True)
        return "已重置为本地数据库导出默认参数 (com.santiaotalk.im · 全部在线设备)"

    def export_state(self) -> Dict[str, Any]:
        return {
            "export_scope": self._export_scope,
            "package_name": self.edit_package.text(),
            "output_dir": self.edit_output_dir.text(),
            "generate_db_alias": self.chk_db_alias.isChecked(),
        }

    def import_state(self, state: Dict[str, Any]) -> None:
        if not isinstance(state, dict) or not state:
            return
        if state.get("export_scope") in ("all", "single"):
            self._set_export_scope(str(state["export_scope"]))
        if "package_name" in state:
            self.edit_package.setText(str(state["package_name"]))
        if "output_dir" in state:
            self.edit_output_dir.setText(str(state["output_dir"]))
        if "generate_db_alias" in state:
            self.chk_db_alias.setChecked(bool(state["generate_db_alias"]))

    def build_discover_args(self) -> List[str]:
        pkg = self.edit_package.text().strip() or "com.santiaotalk.im"
        return ["--discover-json", "--package", pkg]

    def on_discover_result(self, snap: Dict[str, Any]) -> Tuple[str, str, str]:
        online: List[str] = snap.get("online_devices") or []
        installed: List[str] = snap.get("installed_devices") or []
        devices_info: List[Dict[str, Any]] = snap.get("devices") or []

        prev_raw = self.combo_device.currentData() or self.combo_device.currentText().strip()
        prev_dev = str(prev_raw).split()[0] if prev_raw else ""
        online_set = set(online)
        self.combo_device.clear()
        for info in devices_info:
            dev_id = str(info.get("device_id", ""))
            tag = "已安装目标包" if info.get("installed") else "未安装目标包"
            self.combo_device.addItem(f"{dev_id} ({tag})", dev_id)
        fallback_dev = installed[0] if installed else (online[0] if online else "")
        preferred_dev = prev_dev if (prev_dev and (not online_set or prev_dev in online_set)) else (fallback_dev or prev_dev)
        if preferred_dev:
            idx = self.combo_device.findData(preferred_dev)
            if idx >= 0:
                self.combo_device.setCurrentIndex(idx)

        self.lbl_db_preview.setText(
            f"在线 Android 设备 {len(online)} 台，其中已安装 {snap.get('package_name', '目标包')}：{len(installed)} 台"
            + (f" ({', '.join(installed[:4])})" if installed else "")
        )
        self._append_log(f"🔍 数据库导出探测完成：在线 {len(online)} 台，可导出设备 {len(installed)} 台。")
        return (
            f"{len(installed)} / {len(online)} 台可导出",
            "可导出: " + (", ".join(installed[:3]) if installed else "未检测到目标包"),
            "#059669" if installed else "#dc2626",
        )

    def sync_shared_devices(self, snap: Dict[str, Any]) -> None:
        online_list = self._apply_shared_device_list(snap)
        cur_txt = self.lbl_db_preview.text()
        if not cur_txt or cur_txt.startswith(("提示：", "已同步")):
            if online_list:
                self.lbl_db_preview.setText(
                    f"已同步 {len(online_list)} 台在线设备 ({', '.join(online_list[:3])})，可直接导出数据库"
                )
            else:
                self.lbl_db_preview.setText("已同步探测结果：当前无在线 ADB 设备")

    def build_task_config(self) -> Optional[Dict[str, Any]]:
        pkg = self.edit_package.text().strip()
        if not pkg:
            show_app_message(self, "warning", "缺少包名", "请填写目标应用包名（默认 com.santiaotalk.im）。")
            return None
        raw_dev = self.combo_device.currentData() or self.combo_device.currentText().strip()
        selected_dev = str(raw_dev).split()[0] if raw_dev else ""
        if self._export_scope == "single" and not selected_dev:
            show_app_message(self, "warning", "缺少设备 ID", "指定单设备模式下请选择或输入目标 Android 设备 ID。")
            return None
        return {
            "export_scope": self._export_scope,
            "device_id": selected_dev,
            "package_name": pkg,
            "output_dir": self.edit_output_dir.text().strip(),
            "generate_db_alias": self.chk_db_alias.isChecked(),
        }

    def format_start_banner(self, task_cfg: Dict[str, Any]) -> str:
        scope_txt = "全部在线设备" if task_cfg.get("export_scope") == "all" else f"单设备 {task_cfg.get('device_id')}"
        return f"\n🚀 启动本地 SQLite 数据库穿透导出 | 范围: {scope_txt} | 包名: {task_cfg.get('package_name')}"


# ======================================================================
# 插件 4：免 Root APK 注包重签、一键切环境与 Frida Gadget 体检
# ======================================================================
class ApkGadgetToolPanel(BaseStressToolPanel):
    """Android 真机免 Root Frida Gadget 注包重签、环境切换与通道体检面板。"""

    tool_id = "apk_gadget"
    tool_name = "APK 注包与切环境"
    tool_short_label = "APK 注包与切环境"
    tool_category = "设备与包管理"
    tool_icon = "smartphone.svg"
    tool_desc = "免 Root 真机 Frida Gadget 一键注包重签、切换测试/灰度/正式/商店环境与通道体检"
    script_rel_path = os.path.join("tools", "patch_apk_frida_gadget.py")
    start_button_text = "执行包治理任务"
    discover_button_text = "探测设备与环境"
    kpi_titles = (
        "在线 Android 设备",
        "处理速率",
        "执行进度 (通过/总项)",
        "当前阶段 / 运行耗时",
    )

    _ACTION_ITEMS: Tuple[Tuple[str, str], ...] = (
        ("patch_from_device", "1. 从真机提取并注包重签 (patch_from_device)"),
        ("patch_local_apk", "2. 本地 APK 注包重签 (patch_local_apk)"),
        ("switch_env", "3. 一键切换业务环境 (switch_env)"),
        ("check_gadget", "4. Frida Gadget 通道体检 (check_gadget)"),
    )

    _ENV_ITEMS: Tuple[Tuple[str, str], ...] = (
        ("dev", "测试服 (dev · 27.155.82.46)"),
        ("gray", "灰度服 (gray · api.3tai.vip)"),
        ("official", "正式服 (official · gateway.3ts.xin)"),
        ("store", "商店服 (store · gateway.3ts.xin)"),
    )

    def __init__(
        self,
        workspace_root_getter: Callable[[], str],
        log_callback: Callable[[str], None],
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(workspace_root_getter, log_callback, parent)
        self._init_ui()
        self._bind_auto_persist()

    def _init_ui(self) -> None:
        form = QVBoxLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(10)
        form.setAlignment(Qt.AlignmentFlag.AlignTop)

        # ---- 区块 1：操作模式与目标设备 ----
        sec1 = make_section_box("1. 操作类型与目标设备")
        s1 = sec1.layout()

        r1 = QHBoxLayout()
        r1.setSpacing(8)
        lbl_act = QLabel("操作类型")
        lbl_act.setFixedWidth(64)
        lbl_act.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        r1.addWidget(lbl_act)
        self.combo_action = QComboBox()
        self.combo_action.setFixedHeight(30)
        for key, title in self._ACTION_ITEMS:
            self.combo_action.addItem(title, key)
        sw_idx = self.combo_action.findData("switch_env")
        if sw_idx >= 0:
            self.combo_action.setCurrentIndex(sw_idx)
        _configure_compact_combo(self.combo_action, font_size=12)
        self.combo_action.currentIndexChanged.connect(self._sync_action_fields)
        r1.addWidget(self.combo_action, stretch=1)
        s1.addLayout(r1)

        r2 = QHBoxLayout()
        r2.setSpacing(8)
        self.lbl_gadget_device = QLabel("目标设备")
        self.lbl_gadget_device.setFixedWidth(64)
        self.lbl_gadget_device.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        r2.addWidget(self.lbl_gadget_device)
        self.combo_device = QComboBox()
        self.combo_device.setEditable(True)
        self.combo_device.setFixedHeight(30)
        if self.combo_device.lineEdit() is not None:
            self.combo_device.lineEdit().setPlaceholderText("待探测在线设备（留空自动选用首台在线设备）")
        _configure_compact_combo(self.combo_device, font_size=12)
        r2.addWidget(self.combo_device, stretch=1)
        s1.addLayout(r2)

        self.lbl_gadget_preview = QLabel("提示：点击右上角【探测设备与环境】可查看设备 Android 版本、是否 Debug 包与当前业务环境")
        self.lbl_gadget_preview.setWordWrap(True)
        self.lbl_gadget_preview.setStyleSheet(
            "color: #64748b; font-size: 11px; background: #f8fafc; "
            "border: 1px solid #e2e8f0; border-radius: 5px; padding: 5px 8px;"
        )
        s1.addWidget(self.lbl_gadget_preview)
        form.addWidget(sec1)

        # ---- 区块 2：环境切换 / 注包重签参数 ----
        sec2 = make_section_box("2. 环境与注包参数配置")
        s2 = sec2.layout()

        env_row = QHBoxLayout()
        env_row.setSpacing(8)
        self.lbl_target_env = QLabel("目标环境")
        self.lbl_target_env.setFixedWidth(64)
        self.lbl_target_env.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        env_row.addWidget(self.lbl_target_env)
        self.combo_target_env = QComboBox()
        self.combo_target_env.setFixedHeight(30)
        for key, title in self._ENV_ITEMS:
            self.combo_target_env.addItem(title, key)
        self.combo_target_env.setCurrentIndex(2)  # 默认正式服
        _configure_compact_combo(self.combo_target_env, font_size=12)
        env_row.addWidget(self.combo_target_env, stretch=1)
        s2.addLayout(env_row)

        apk_row = QHBoxLayout()
        apk_row.setSpacing(8)
        self.lbl_apk_path = QLabel("本地 APK")
        self.lbl_apk_path.setFixedWidth(64)
        self.lbl_apk_path.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        apk_row.addWidget(self.lbl_apk_path)
        self.edit_apk_path = QLineEdit("")
        self.edit_apk_path.setFixedHeight(30)
        self.edit_apk_path.setPlaceholderText("选择本地 Debug APK 文件进行无损注包与重签名")
        apk_row.addWidget(self.edit_apk_path, stretch=1)
        self.btn_browse_apk = QPushButton("选择 APK")
        self.btn_browse_apk.setFixedHeight(30)
        self.btn_browse_apk.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(self.btn_browse_apk, "file.svg", "#475569", 13)
        self.btn_browse_apk.setStyleSheet(
            "QPushButton { background: #ffffff; color: #334155; border: 1px solid #cbd5e1; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; } "
            "QPushButton:hover { background: #f1f5f9; } "
            "QPushButton:disabled { background: #f8fafc; color: #94a3b8; border: 1px dashed #dbe4ee; }"
        )
        self.btn_browse_apk.clicked.connect(self._browse_apk_file)
        apk_row.addWidget(self.btn_browse_apk)
        s2.addLayout(apk_row)

        out_row = QHBoxLayout()
        out_row.setSpacing(8)
        self.lbl_out_dir = QLabel("输出目录")
        self.lbl_out_dir.setFixedWidth(64)
        self.lbl_out_dir.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        out_row.addWidget(self.lbl_out_dir)
        self.edit_output_dir = QLineEdit("")
        self.edit_output_dir.setFixedHeight(30)
        self.edit_output_dir.setPlaceholderText("留空默认保存至 outputs/gadget_apks/")
        out_row.addWidget(self.edit_output_dir, stretch=1)
        self.btn_browse_out = QPushButton("选择目录")
        self.btn_browse_out.setFixedHeight(30)
        self.btn_browse_out.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(self.btn_browse_out, "file.svg", "#475569", 13)
        self.btn_browse_out.setStyleSheet(
            "QPushButton { background: #ffffff; color: #334155; border: 1px solid #cbd5e1; "
            "border-radius: 6px; font-size: 12px; font-weight: 600; padding: 0 10px; } "
            "QPushButton:hover { background: #f1f5f9; } "
            "QPushButton:disabled { background: #f8fafc; color: #94a3b8; border: 1px dashed #dbe4ee; }"
        )
        self.btn_browse_out.clicked.connect(self._browse_output_dir)
        out_row.addWidget(self.btn_browse_out)
        s2.addLayout(out_row)

        chk_row = QHBoxLayout()
        chk_row.setSpacing(14)
        self.chk_auto_install = QCheckBox("注包完成后自动安装到目标设备")
        self.chk_auto_install.setChecked(True)
        self.chk_auto_install.setStyleSheet(
            "QCheckBox { color: #334155; font-size: 12px; } "
            "QCheckBox:disabled { color: #a1aebf; }"
        )
        self.chk_auto_install.toggled.connect(self._sync_action_fields)
        chk_row.addWidget(self.chk_auto_install)

        self.chk_uninstall_first = QCheckBox("首次切签名先卸载原包")
        self.chk_uninstall_first.setToolTip("首次从官方原签名切换为本地调试签名时勾选，避免 INSTALL_FAILED_UPDATE_INCOMPATIBLE")
        self.chk_uninstall_first.setChecked(False)
        self.chk_uninstall_first.setStyleSheet(
            "QCheckBox { color: #334155; font-size: 12px; } "
            "QCheckBox:disabled { color: #a1aebf; }"
        )
        chk_row.addWidget(self.chk_uninstall_first)
        chk_row.addStretch()
        s2.addLayout(chk_row)

        form.addWidget(sec2)

        # ---- 区块 3：底层高级参数（默认折叠，日常三条 IM 无需修改） ----
        self.btn_toggle_adv = QPushButton("展开高级参数 (包名 / ABI / 宿主 .so / 端口)")
        self.btn_toggle_adv.setCursor(Qt.CursorShape.PointingHandCursor)
        apply_lucide_icon(self.btn_toggle_adv, "chevron_right.svg", "#475569", 13)
        self.btn_toggle_adv.setStyleSheet(
            "QPushButton { text-align: left; background: #ffffff; color: #475569; "
            "border: 1px solid #e2e8f0; border-radius: 6px; padding: 6px 10px; font-size: 12px; font-weight: 700; } "
            "QPushButton:hover { background: #eff6ff; color: #2563eb; border-color: #bfdbfe; }"
        )
        self.btn_toggle_adv.clicked.connect(self._toggle_advanced_panel)
        form.addWidget(self.btn_toggle_adv)

        self.adv_panel = QFrame()
        self.adv_panel.setObjectName("apiAdvPanel")
        self.adv_panel.setStyleSheet(
            "QFrame#apiAdvPanel { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; }"
        )
        adv_layout = QVBoxLayout(self.adv_panel)
        adv_layout.setContentsMargins(10, 8, 10, 8)
        adv_layout.setSpacing(8)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)

        self.lbl_pkg = QLabel("应用包名")
        self.lbl_pkg.setFixedWidth(64)
        self.lbl_pkg.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        grid.addWidget(self.lbl_pkg, 0, 0)
        self.edit_package = QLineEdit("com.santiaotalk.im")
        self.edit_package.setFixedHeight(30)
        _compact_grid_input(self.edit_package, 64)
        grid.addWidget(self.edit_package, 0, 1)

        self.lbl_abi = QLabel("目标 ABI")
        self.lbl_abi.setFixedWidth(56)
        self.lbl_abi.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        grid.addWidget(self.lbl_abi, 0, 2)
        self.combo_abi = QComboBox()
        self.combo_abi.setFixedHeight(30)
        for abi_val in ("arm64-v8a", "armeabi-v7a", "x86_64"):
            self.combo_abi.addItem(abi_val, abi_val)
        _configure_compact_combo(self.combo_abi, font_size=12)
        grid.addWidget(self.combo_abi, 0, 3)

        self.lbl_target_so = QLabel("宿主 .so")
        self.lbl_target_so.setFixedWidth(64)
        self.lbl_target_so.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        grid.addWidget(self.lbl_target_so, 1, 0)
        self.edit_target_so = QLineEdit("")
        self.edit_target_so.setFixedHeight(30)
        self.edit_target_so.setPlaceholderText("留空自动选 libmmkv.so")
        _compact_grid_input(self.edit_target_so, 64)
        grid.addWidget(self.edit_target_so, 1, 1)

        self.lbl_port = QLabel("监听端口")
        self.lbl_port.setFixedWidth(56)
        self.lbl_port.setStyleSheet("color: #334155; font-size: 12px; font-weight: 700;")
        grid.addWidget(self.lbl_port, 1, 2)
        self.spin_port = QSpinBox()
        self.spin_port.setRange(1024, 65535)
        self.spin_port.setValue(27042)
        self.spin_port.setToolTip("默认 27042，需与压测/建群引擎保持一致，非必要勿改")
        self.spin_port.setFixedHeight(30)
        _compact_grid_input(self.spin_port, 64)
        grid.addWidget(self.spin_port, 1, 3)

        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        adv_layout.addLayout(grid)

        self.adv_panel.setVisible(False)
        form.addWidget(self.adv_panel)
        self._sync_action_fields()

    def _toggle_advanced_panel(self) -> None:
        visible = not self.adv_panel.isVisible()
        self.adv_panel.setVisible(visible)
        self.btn_toggle_adv.setText(
            "收起高级参数 (包名 / ABI / 宿主 .so / 端口)"
            if visible
            else "展开高级参数 (包名 / ABI / 宿主 .so / 端口)"
        )
        apply_lucide_icon(
            self.btn_toggle_adv,
            "chevron_down.svg" if visible else "chevron_right.svg",
            "#2563eb" if visible else "#475569",
            13,
        )

    def _default_gadget_dir(self) -> str:
        """优先定位存在的可写 gadget_apks 目录（兼容 macOS 只读 .app 回落至 ~/SantiaoAutoTest）。"""
        root_dir = self._get_workspace_root()
        for cand in (
            os.path.join(root_dir, "outputs", "gadget_apks"),
            os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "outputs", "gadget_apks"),
            root_dir,
        ):
            if cand and os.path.isdir(cand):
                return cand
        return os.path.expanduser("~")

    def _browse_apk_file(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(
            self,
            "选择本地 Android APK 文件",
            self._default_gadget_dir(),
            "Android 安装包 (*.apk);;所有文件 (*)",
        )
        if chosen:
            self.edit_apk_path.setText(chosen)

    def _browse_output_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            "选择注包重签输出目录",
            self._default_gadget_dir(),
        )
        if chosen:
            self.edit_output_dir.setText(chosen)

    def _sync_action_fields(self) -> None:
        action = str(self.combo_action.currentData() or "switch_env")
        is_switch = action == "switch_env"
        is_patch = action in ("patch_from_device", "patch_local_apk")
        is_local_apk = action == "patch_local_apk"
        need_device = (not is_local_apk) or self.chk_auto_install.isChecked()

        field_states: Tuple[Tuple[QWidget, Optional[QLabel], bool], ...] = (
            (self.combo_device, self.lbl_gadget_device, need_device),
            (self.combo_target_env, self.lbl_target_env, is_switch),
            (self.edit_apk_path, self.lbl_apk_path, is_local_apk),
            (self.btn_browse_apk, None, is_local_apk),
            (self.edit_package, self.lbl_pkg, True),
            (self.combo_abi, self.lbl_abi, is_patch),
            (self.edit_target_so, self.lbl_target_so, is_patch),
            (self.spin_port, self.lbl_port, True),
            (self.edit_output_dir, self.lbl_out_dir, is_patch),
            (self.btn_browse_out, None, is_patch),
            (self.chk_auto_install, None, is_patch),
            (self.chk_uninstall_first, None, is_patch and self.chk_auto_install.isChecked()),
        )
        for widget, label, enabled in field_states:
            widget.setEnabled(enabled)
            if label is not None:
                label.setStyleSheet(
                    "color: #334155; font-size: 12px; font-weight: 700;"
                    if enabled
                    else "color: #a1aebf; font-size: 12px; font-weight: 500;"
                )

    def reset_to_config(self) -> str:
        """恢复为 APK 注包与切环境默认参数。"""
        sw_idx = self.combo_action.findData("switch_env")
        self.combo_action.setCurrentIndex(sw_idx if sw_idx >= 0 else 0)
        self.combo_target_env.setCurrentIndex(2)
        self.edit_apk_path.clear()
        self.edit_package.setText("com.santiaotalk.im")
        self.combo_abi.setCurrentIndex(0)
        self.edit_target_so.clear()
        self.spin_port.setValue(27042)
        self.edit_output_dir.clear()
        self.chk_auto_install.setChecked(True)
        self.chk_uninstall_first.setChecked(False)
        self._sync_action_fields()
        return "已重置为 APK 注包与切环境默认参数 (com.santiaotalk.im · 27042)"

    def export_state(self) -> Dict[str, Any]:
        return {
            "action": str(self.combo_action.currentData() or "switch_env"),
            "target_env": str(self.combo_target_env.currentData() or "official"),
            "apk_path": self.edit_apk_path.text(),
            "package": self.edit_package.text(),
            "abi": str(self.combo_abi.currentData() or "arm64-v8a"),
            "target_so": self.edit_target_so.text(),
            "port": int(self.spin_port.value()),
            "output_dir": self.edit_output_dir.text(),
            "auto_install": self.chk_auto_install.isChecked(),
            "uninstall_first": self.chk_uninstall_first.isChecked(),
        }

    def import_state(self, state: Dict[str, Any]) -> None:
        if not isinstance(state, dict) or not state:
            return
        if "action" in state:
            idx = self.combo_action.findData(str(state["action"]))
            if idx >= 0:
                self.combo_action.setCurrentIndex(idx)
        if "target_env" in state:
            idx = self.combo_target_env.findData(str(state["target_env"]))
            if idx >= 0:
                self.combo_target_env.setCurrentIndex(idx)
        if "abi" in state:
            idx = self.combo_abi.findData(str(state["abi"]))
            if idx >= 0:
                self.combo_abi.setCurrentIndex(idx)
        if "apk_path" in state:
            self.edit_apk_path.setText(str(state["apk_path"]))
        if "package" in state:
            self.edit_package.setText(str(state["package"]))
        if "target_so" in state:
            self.edit_target_so.setText(str(state["target_so"]))
        if "output_dir" in state:
            self.edit_output_dir.setText(str(state["output_dir"]))
        if "port" in state:
            try:
                self.spin_port.setValue(max(1024, min(65535, int(state["port"]))))
            except (TypeError, ValueError):
                pass
        if "auto_install" in state:
            self.chk_auto_install.setChecked(bool(state["auto_install"]))
        if "uninstall_first" in state:
            self.chk_uninstall_first.setChecked(bool(state["uninstall_first"]))
        self._sync_action_fields()

    def build_discover_args(self) -> List[str]:
        pkg = self.edit_package.text().strip() or "com.santiaotalk.im"
        return ["--discover-json", "--package", pkg]

    def on_discover_result(self, snap: Dict[str, Any]) -> Tuple[str, str, str]:
        online_list = self._apply_shared_device_list(snap)
        devices_info: List[Dict[str, Any]] = snap.get("devices") or []
        frida_ver = str(snap.get("local_frida") or "").strip()
        summary_parts: List[str] = []
        for info in devices_info[:3]:
            dev_id = str(info.get("device_id") or "")
            if not dev_id:
                continue
            rel = str(info.get("android_release") or "")
            env_tag = str(info.get("current_env") or ("Release/非Debug" if info.get("installed") and not info.get("debuggable") else "未装包"))
            summary_parts.append(f"{dev_id} (Android {rel or '?'} · {env_tag})")
        self.lbl_gadget_preview.setText(
            (f"本机 Frida {frida_ver} | " if frida_ver else "")
            + ("在线设备：" + "；".join(summary_parts) if summary_parts else "未检测到在线 Android 设备")
        )
        self._append_log(f"🔍 设备与环境探测完成：实时在线 {len(online_list)} 台" + (f" | 本机 Frida {frida_ver}" if frida_ver else "") + "。")
        return (
            f"{len(online_list)} 台在线",
            "在线 ADB: " + (", ".join(online_list[:3]) if online_list else "无在线设备"),
            "#059669" if online_list else "#dc2626",
        )

    def sync_shared_devices(self, snap: Dict[str, Any]) -> None:
        online_list = self._apply_shared_device_list(snap)
        cur_txt = self.lbl_gadget_preview.text()
        if not cur_txt or cur_txt.startswith(("提示：", "已同步")):
            if online_list:
                self.lbl_gadget_preview.setText(
                    f"已同步 {len(online_list)} 台在线设备 ({', '.join(online_list[:3])})，可直接切环境、体检或注包"
                )
            else:
                self.lbl_gadget_preview.setText("已同步探测结果：当前无在线 ADB 设备")

    def build_task_config(self) -> Optional[Dict[str, Any]]:
        action = str(self.combo_action.currentData() or "switch_env")
        raw_dev = self.combo_device.currentData() or self.combo_device.currentText().strip()
        selected_dev = str(raw_dev).split()[0] if raw_dev else ""
        pkg = self.edit_package.text().strip() or "com.santiaotalk.im"
        apk_path = self.edit_apk_path.text().strip()

        if action == "patch_local_apk":
            if not apk_path:
                show_app_message(self, "warning", "缺少本地 APK", "请选择待注入 Frida Gadget 的本地 APK 文件。")
                return None
            if not os.path.isfile(apk_path):
                show_app_message(self, "warning", "APK 文件不存在", f"未找到指定本地 APK：\n{apk_path}")
                return None
        if action in ("switch_env", "check_gadget", "patch_from_device") and not selected_dev:
            # 允许留空由底层自动选用首台在线设备，无需硬阻断
            pass

        return {
            "action": action,
            "device_id": selected_dev,
            "package": pkg,
            "target_env": str(self.combo_target_env.currentData() or "official"),
            "apk_path": apk_path,
            "abi": str(self.combo_abi.currentData() or "arm64-v8a"),
            "target_so": self.edit_target_so.text().strip(),
            "port": int(self.spin_port.value()),
            "output_dir": self.edit_output_dir.text().strip(),
            "auto_install": self.chk_auto_install.isChecked(),
            "uninstall_first": self.chk_uninstall_first.isChecked(),
        }

    def format_start_banner(self, task_cfg: Dict[str, Any]) -> str:
        act = str(task_cfg.get("action") or "")
        act_label = {
            "switch_env": f"一键切换环境 -> {task_cfg.get('target_env')}",
            "check_gadget": "Frida Gadget 通道体检",
            "patch_from_device": "真机提取并注包重签",
            "patch_local_apk": f"本地 APK 注包重签 ({os.path.basename(str(task_cfg.get('apk_path') or ''))})",
        }.get(act, act)
        return (
            f"\n🚀 启动 APK 注包与切环境 | 动作: {act_label} | "
            f"设备: {task_cfg.get('device_id') or '自动首台在线设备'} | 包名: {task_cfg.get('package')}"
        )


# 插件注册表：后续新增 Locust / 富媒体压测 仅需追加 Panel 类即可自动挂载到主控制台
STRESS_TOOL_PANELS: Tuple[Type[BaseStressToolPanel], ...] = (
    ImSendToolPanel,
    ImGroupToolPanel,
    ImDbExportToolPanel,
    ApkGadgetToolPanel,
)
