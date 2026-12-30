# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 通用高级 UI 组件库
=======================================================
提供白金轻奢现代科技风格的专属矢量 UI 控件：
1. RedTrashButton: 高定纯原生矢量红色垃圾桶删除按键 (彻底杜绝系统 Emoji 灰色铁丝网问题)
2. create_red_trash_icon: 矢量红色垃圾桶 QIcon 生成器
"""
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import os
import re
import time
import weakref

from PyQt6.QtWidgets import (
    QApplication, QAbstractItemView, QAbstractScrollArea, QHeaderView, QPushButton, QWidget, QFrame,
    QHBoxLayout, QVBoxLayout, QLabel, QComboBox, QListView, QMenu,
    QDialog, QMessageBox, QScrollBar, QStyledItemDelegate, QToolTip
)
from PyQt6.QtCore import Qt, QRectF, QPoint, QObject, QEvent, QTimer, QThread, QSize, QByteArray, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont,
    QPixmap, QIcon, QMouseEvent, QGuiApplication, QFontMetrics,
    QSyntaxHighlighter, QTextCharFormat
)
try:
    from PyQt6.QtSvg import QSvgRenderer
except (ImportError, ModuleNotFoundError):
    QSvgRenderer = None

_WIDGETS_DIR = Path(__file__).resolve().parent
_LUCIDE_SVG_RAW_CACHE: Dict[str, str] = {}
_LUCIDE_PIXMAP_CACHE: Dict[Tuple[str, str, int], QPixmap] = {}
_LUCIDE_ROT_PIXMAP_CACHE: Dict[Tuple[str, str, int, int], QPixmap] = {}
_LUCIDE_ROT_ICON_CACHE: Dict[Tuple[str, str, int, int], QIcon] = {}
_LUCIDE_ICON_CACHE: Dict[Tuple[str, str, str, int], QIcon] = {}

_HEADER_EMOJI_TO_SVG: Dict[str, str] = {
    "📱": "smartphone.svg",
    "💻": "monitor.svg",
    "🖥️": "monitor.svg",
    "🔗": "link_2.svg",
    "⚙️": "cpu.svg",
    "📊": "bar_chart_3.svg",
    "🔍": "scan_search.svg",
    "✨": "sparkles.svg",
}


def _resolve_lucide_search_dirs() -> List[Path]:
    """返回 Lucide SVG 图标检索目录列表（优先源码/热重载目录，兜底打包资源目录）"""
    dirs: List[Path] = []
    app_root = _WIDGETS_DIR.parent
    for rel in (("resources", "ui_icons"), ("resources", "tree_icons"), ("assets", "icons")):
        cand = app_root.joinpath(*rel)
        if cand.is_dir():
            dirs.append(cand)
    try:
        from desktop_app.core.path_resolver import SmartPathResolver

        for rel_str in (
            "desktop_app/resources/ui_icons",
            "desktop_app/resources/tree_icons",
            "desktop_app/assets/icons",
        ):
            resolved = SmartPathResolver.get_asset_path(rel_str)
            if resolved and os.path.isdir(resolved):
                p = Path(resolved)
                if p not in dirs:
                    dirs.append(p)
    except Exception:
        pass
    return dirs


def _load_lucide_svg(svg_name: str) -> str:
    """读取并缓存官方 Lucide SVG 源码"""
    key = svg_name if svg_name.endswith(".svg") else f"{svg_name}.svg"
    cached = _LUCIDE_SVG_RAW_CACHE.get(key)
    if cached is not None:
        return cached
    content = ""
    for base_dir in _resolve_lucide_search_dirs():
        svg_path = base_dir / key
        if svg_path.is_file():
            try:
                content = svg_path.read_text(encoding="utf-8")
                break
            except OSError:
                pass
    _LUCIDE_SVG_RAW_CACHE[key] = content
    return content


def get_lucide_pixmap(svg_name: str, color_hex: str = "#475569", size: int = 16) -> QPixmap:
    """按指定颜色与尺寸渲染 @2x Retina 官方 Lucide 线性矢量 QPixmap"""
    key = (svg_name, color_hex.upper(), int(size))
    cached = _LUCIDE_PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached

    dpr = 2.0
    px = max(1, int(round(size * dpr)))
    pix = QPixmap(px, px)
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.GlobalColor.transparent)

    svg_template = _load_lucide_svg(svg_name)
    if QSvgRenderer is not None and svg_template:
        colored = svg_template.replace("currentColor", color_hex)
        renderer = QSvgRenderer(QByteArray(colored.encode("utf-8")))
        if renderer.isValid():
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            renderer.render(p, QRectF(0.0, 0.0, float(size), float(size)))
            p.end()

    _LUCIDE_PIXMAP_CACHE[key] = pix
    return pix


def get_lucide_icon(
    svg_name: str,
    color_hex: str = "#475569",
    size: int = 16,
    disabled_color: str = "#94A3B8",
) -> QIcon:
    """生成带 Normal/Disabled 双态着色的官方 Lucide QIcon"""
    key = (svg_name, color_hex.upper(), disabled_color.upper(), int(size))
    cached = _LUCIDE_ICON_CACHE.get(key)
    if cached is not None:
        return cached

    icon = QIcon()
    icon.addPixmap(get_lucide_pixmap(svg_name, color_hex, size=size), QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(get_lucide_pixmap(svg_name, disabled_color, size=size), QIcon.Mode.Disabled, QIcon.State.Off)
    _LUCIDE_ICON_CACHE[key] = icon
    return icon


def apply_lucide_icon(
    button: QPushButton,
    svg_name: str,
    color_hex: str = "#475569",
    size: int = 14,
    disabled_color: str = "#94A3B8",
) -> None:
    """为按钮统一绑定官方 Lucide 线性 SVG 图标"""
    button.setIcon(get_lucide_icon(svg_name, color_hex, size=size, disabled_color=disabled_color))
    button.setIconSize(QSize(size, size))


def get_lucide_rotated_pixmap(svg_name: str, color_hex: str = "#2563EB", size: int = 14, angle: int = 0) -> QPixmap:
    """按指定旋转角度渲染 @2x Retina 官方 Lucide 线性矢量 QPixmap（带帧缓存）"""
    rot = int(angle) % 360
    if rot == 0:
        return get_lucide_pixmap(svg_name, color_hex, size=size)

    key = (svg_name, color_hex.upper(), int(size), rot)
    cached = _LUCIDE_ROT_PIXMAP_CACHE.get(key)
    if cached is not None:
        return cached

    dpr = 2.0
    px = max(1, int(round(size * dpr)))
    pix = QPixmap(px, px)
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.GlobalColor.transparent)

    svg_template = _load_lucide_svg(svg_name)
    if QSvgRenderer is not None and svg_template:
        colored = svg_template.replace("currentColor", color_hex)
        renderer = QSvgRenderer(QByteArray(colored.encode("utf-8")))
        if renderer.isValid():
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            half = float(size) / 2.0
            p.translate(half, half)
            p.rotate(float(rot))
            p.translate(-half, -half)
            renderer.render(p, QRectF(0.0, 0.0, float(size), float(size)))
            p.end()

    _LUCIDE_ROT_PIXMAP_CACHE[key] = pix
    return pix


def get_lucide_rotated_icon(svg_name: str, color_hex: str = "#2563EB", size: int = 14, angle: int = 0) -> QIcon:
    """生成旋转态官方 Lucide QIcon（Normal 与 Disabled 双态均保留鲜明原色，防刷新中变死灰）"""
    rot = int(angle) % 360
    key = (svg_name, color_hex.upper(), int(size), rot)
    cached = _LUCIDE_ROT_ICON_CACHE.get(key)
    if cached is not None:
        return cached

    pix = get_lucide_rotated_pixmap(svg_name, color_hex, size=size, angle=rot)
    icon = QIcon()
    icon.addPixmap(pix, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pix, QIcon.Mode.Disabled, QIcon.State.Off)
    _LUCIDE_ROT_ICON_CACHE[key] = icon
    return icon


class LucideButtonSpinner:
    """
    全站统一按钮刷新/加载旋转控制器：
    1. 支持原图标（如 refresh.svg）原地顺时针平滑旋转，或切换至 loader.svg 旋转；
    2. 刷新中禁用连点但保留鲜明活跃色（不退化为死灰）；
    3. 支持最小展示时长（min_duration_ms），确保极快本地刷新也能清晰感知动画反馈。
    """

    def __init__(
        self,
        button: QPushButton,
        orig_svg: str = "refresh.svg",
        orig_color: str = "#2563EB",
        icon_size: int = 14,
        loading_svg: str = "refresh.svg",
        loading_color: Optional[str] = None,
        disabled_color: str = "#94A3B8",
        active_qss: Optional[str] = None,
    ) -> None:
        self.button = button
        self.orig_svg = orig_svg
        self.orig_color = orig_color
        self.icon_size = icon_size
        self.loading_svg = loading_svg
        self.loading_color = loading_color or orig_color
        self.disabled_color = disabled_color
        self.active_qss = active_qss

        self._angle: int = 0
        self._active: bool = False
        self._started_at: float = 0.0
        self._orig_text: str = button.text()
        self._orig_tooltip: str = button.toolTip()
        self._orig_style: Optional[str] = None

        self._timer = QTimer(button)
        self._timer.timeout.connect(self._on_tick)
        self._stop_timer = QTimer(button)
        self._stop_timer.setSingleShot(True)
        self._stop_timer.timeout.connect(self._finish_stop)
        self._pending_restore_text: bool = True

    @property
    def is_spinning(self) -> bool:
        return self._active

    def start(
        self,
        loading_text: Optional[str] = None,
        loading_tooltip: Optional[str] = None,
        disable: bool = True,
    ) -> None:
        self._stop_timer.stop()
        if not self._active:
            self._orig_text = self.button.text()
            self._orig_tooltip = self.button.toolTip()
            if self.active_qss is not None:
                self._orig_style = self.button.styleSheet()
                self.button.setStyleSheet(self.active_qss)
            self._active = True
        self._started_at = time.monotonic()
        if loading_text is not None:
            self.button.setText(loading_text)
        if loading_tooltip is not None:
            self.button.setToolTip(loading_tooltip)
        if disable:
            self.button.setEnabled(False)
        self._angle = 0
        self.button.setIcon(
            get_lucide_rotated_icon(self.loading_svg, self.loading_color, size=self.icon_size, angle=0)
        )
        self.button.setIconSize(QSize(self.icon_size, self.icon_size))
        self._timer.start(45)

    def _on_tick(self) -> None:
        self._angle = (self._angle + 30) % 360
        self.button.setIcon(
            get_lucide_rotated_icon(self.loading_svg, self.loading_color, size=self.icon_size, angle=self._angle)
        )

    def stop(self, restore_text: bool = True, min_duration_ms: int = 400) -> None:
        if not self._active:
            return
        self._pending_restore_text = restore_text
        elapsed_ms = int((time.monotonic() - self._started_at) * 1000)
        remain_ms = max(0, int(min_duration_ms) - elapsed_ms)
        if remain_ms > 0:
            self._stop_timer.start(remain_ms)
        else:
            self._finish_stop()

    def _finish_stop(self) -> None:
        self._stop_timer.stop()
        self._timer.stop()
        if not self._active:
            return
        self._active = False
        if self.active_qss is not None and self._orig_style is not None:
            self.button.setStyleSheet(self._orig_style)
            self._orig_style = None
        if self._pending_restore_text:
            self.button.setText(self._orig_text)
        self.button.setToolTip(self._orig_tooltip)
        apply_lucide_icon(
            self.button,
            self.orig_svg,
            self.orig_color,
            size=self.icon_size,
            disabled_color=self.disabled_color,
        )
        self.button.setEnabled(True)


class LucideLabelSpinner:
    """通用 QLabel 图标旋转动画控制器（用于内联进度条等加载图标）"""

    def __init__(self, label: QLabel, svg_name: str = "loader.svg", color_hex: str = "#2563EB", size: int = 12) -> None:
        self.label = label
        self.svg_name = svg_name
        self.color_hex = color_hex
        self.size = size
        self._angle: int = 0
        self._timer = QTimer(label)
        self._timer.timeout.connect(self._on_tick)

    def start(self) -> None:
        self._angle = 0
        self.label.setPixmap(get_lucide_rotated_pixmap(self.svg_name, self.color_hex, size=self.size, angle=0))
        self._timer.start(50)

    def _on_tick(self) -> None:
        self._angle = (self._angle + 30) % 360
        self.label.setPixmap(
            get_lucide_rotated_pixmap(self.svg_name, self.color_hex, size=self.size, angle=self._angle)
        )

    def stop(self) -> None:
        self._timer.stop()


def create_lucide_label(
    svg_name: str,
    color_hex: str = "#475569",
    size: int = 16,
    parent: Optional[QWidget] = None,
) -> QLabel:
    """创建透明无边框的官方 Lucide SVG 图标 QLabel"""
    lbl = QLabel(parent)
    lbl.setFixedSize(size, size)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet("background: transparent; border: none;")
    lbl.setPixmap(get_lucide_pixmap(svg_name, color_hex, size=size))
    return lbl


def create_icon_heading(
    svg_name: str,
    color_hex: str,
    text: str,
    text_qss: str = "font-weight: 800; color: #0f172a; font-size: 13px; background: transparent; border: none;",
    icon_size: int = 15,
    spacing: int = 6,
    parent: Optional[QWidget] = None,
) -> Tuple[QWidget, QLabel]:
    """创建【Lucide SVG 图标 + 标题文案】水平组合控件，返回 (容器, 标题QLabel)"""
    wrap = QWidget(parent)
    wrap.setStyleSheet("background: transparent; border: none;")
    row = QHBoxLayout(wrap)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(spacing)
    row.addWidget(create_lucide_label(svg_name, color_hex, size=icon_size, parent=wrap))
    lbl = QLabel(text, wrap)
    lbl.setStyleSheet(text_qss)
    row.addWidget(lbl)
    return wrap, lbl


def scan_unified_connected_devices() -> Dict[str, Any]:
    """
    统一三端在线真机探测入口（供移动控制台、设备矩阵页与顶栏药丸复用）：
    优先聚合 UI 审查器四级探测（iOS 异步 usbmux / Win32 PnP / internal-tidevice + ADB + HDC），
    并补充合并 DeviceManager 探测结果，兼容打包版热重载且杜绝三端漏检。
    """
    merged: List[Dict[str, Any]] = []
    seen: Set[str] = set()

    def _norm_tag(raw_plat: str) -> str:
        low = (raw_plat or "").strip().lower()
        if "ios" in low:
            return "iOS"
        if "harmony" in low or low in ("hos", "ohos", "openharmony"):
            return "HarmonyOS"
        return "Android"

    inspector_ok = False
    try:
        from desktop_app.ui.inspector.platforms.registry import get_connected_devices as inspector_scan

        for dev in inspector_scan() or []:
            udid = str(dev.get("udid") or "").strip()
            if not udid or udid in seen:
                continue
            seen.add(udid)
            tag = _norm_tag(str(dev.get("platform") or "android"))
            is_real = bool(dev.get("is_real", True))
            merged.append({
                "udid": udid,
                "platform": tag,
                "is_real": is_real,
                "desc": str(dev.get("name") or f"{'USB真机' if is_real else '模拟器'} ({tag})"),
            })
        inspector_ok = True
    except Exception:
        pass

    # 仅在四级探测模块不可用时回退 DeviceManager，避免旧打包态未过滤局域网 Wi-Fi 设备重新混入
    if not inspector_ok:
        try:
            from desktop_app.core.device_manager import DeviceManager

            base = DeviceManager.scan_connected_devices() or {}
            for item in base.get("device_items", []):
                udid = str(item.get("udid") or "").strip()
                if not udid or udid in seen:
                    continue
                seen.add(udid)
                tag = _norm_tag(str(item.get("platform") or "android"))
                is_real = bool(item.get("is_real", True))
                merged.append({
                    "udid": udid,
                    "platform": tag,
                    "is_real": is_real,
                    "desc": str(item.get("desc") or f"{'USB真机' if is_real else '模拟器'} ({tag})"),
                })
        except Exception:
            pass

    return {
        "all_devices": [d["udid"] for d in merged],
        "real_devices": [d["udid"] for d in merged if d["is_real"]],
        "emulator_devices": [d["udid"] for d in merged if not d["is_real"]],
        "device_items": merged,
    }


def create_red_trash_icon(size: int = 16, color: str = "#ef4444") -> QIcon:
    """基于官方 Lucide trash_2.svg 生成红色删除图标"""
    return get_lucide_icon("trash_2.svg", color, size=size)


class RedTrashButton(QPushButton):
    """
    统一 Lucide 线性风格的红色垃圾桶删除按钮（Normal/Hover/Pressed 三态柔和粉底圆槽 + trash_2.svg）。
    """

    def __init__(self, parent: Optional[QWidget] = None, is_circle: bool = True):
        super().__init__(parent)
        self.is_circle = is_circle
        self.is_hovered = False
        self.is_pressed = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, event):
        self.is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False
        self.is_pressed = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_pressed = True
            self.update()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.is_pressed = False
            self.update()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        if self.is_pressed:
            bg_color = QColor("#fecdd3")
            border_color = QColor("#f87171")
            trash_hex = "#b91c1c"
        elif self.is_hovered:
            bg_color = QColor("#fee2e2")
            border_color = QColor("#fca5a5")
            trash_hex = "#dc2626"
        else:
            bg_color = QColor("#fef2f2")
            border_color = QColor("#fecdd3")
            trash_hex = "#ef4444"

        painter.setBrush(QBrush(bg_color))
        painter.setPen(QPen(border_color, 1.0))
        if self.is_circle:
            radius = min(w, h) / 2.0 - 1.0
            painter.drawRoundedRect(rect, radius, radius)
        else:
            painter.drawRoundedRect(rect, 6.0, 6.0)

        icon_dim = max(12, int(round(min(w, h) * 0.56)))
        pix = get_lucide_pixmap("trash_2.svg", trash_hex, size=icon_dim)
        ix = (w - icon_dim) / 2.0
        iy = (h - icon_dim) / 2.0
        painter.drawPixmap(QRectF(ix, iy, float(icon_dim), float(icon_dim)), pix, QRectF(pix.rect()))


class TopStatusPillWidget(QFrame):
    """
    顶部药丸状态组通用控件 (🟢 设备在线 | ✏️ 用例总数 | 📑 报告份数 | 🔄 刷新按键)
    供 移动IM控制中心 (MobilePage) 与 报告中心 (ReportsPage) 100% 公用，保持外观与数据绝对一致。
    """
    refresh_clicked = pyqtSignal()
    _instances: Set["TopStatusPillWidget"] = weakref.WeakSet()
    _cached_counts: Optional[Tuple[int, int, int]] = None

    def __init__(self, parent: Optional[QWidget] = None, auto_refresh: bool = True):
        super().__init__(parent)
        self.setObjectName("topStatusPillWidget")
        self.setStyleSheet("""
            QFrame#topStatusPillWidget {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 20px;
            }
        """)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 2, 6, 2)
        layout.setSpacing(8)

        # 药丸 1: 设备在线状态 (Lucide 图标 + 纯净文本)
        dev_wrap = QWidget(self)
        dev_wrap.setStyleSheet("background: transparent; border: none;")
        dev_row = QHBoxLayout(dev_wrap)
        dev_row.setContentsMargins(0, 0, 0, 0)
        dev_row.setSpacing(5)
        self.lbl_device_icon = create_lucide_label("status_passed.svg", "#059669", size=13, parent=dev_wrap)
        self.lbl_device = QLabel("设备: 1 台在线", dev_wrap)
        self.lbl_device.setStyleSheet("color: #059669; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        dev_row.addWidget(self.lbl_device_icon)
        dev_row.addWidget(self.lbl_device)
        layout.addWidget(dev_wrap)

        sep1 = QLabel("|")
        sep1.setStyleSheet("color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(sep1)

        # 药丸 2: 用例总数
        case_wrap = QWidget(self)
        case_wrap.setStyleSheet("background: transparent; border: none;")
        case_row = QHBoxLayout(case_wrap)
        case_row.setContentsMargins(0, 0, 0, 0)
        case_row.setSpacing(5)
        case_row.addWidget(create_lucide_label("list_checks.svg", "#0284c7", size=13, parent=case_wrap))
        self.lbl_case = QLabel("用例: 1383 条", case_wrap)
        self.lbl_case.setStyleSheet("color: #0284c7; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        case_row.addWidget(self.lbl_case)
        layout.addWidget(case_wrap)

        sep2 = QLabel("|")
        sep2.setStyleSheet("color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(sep2)

        # 药丸 3: 报告总数 (实时动态读取报告中心真实份数)
        rep_wrap = QWidget(self)
        rep_wrap.setStyleSheet("background: transparent; border: none;")
        rep_row = QHBoxLayout(rep_wrap)
        rep_row.setContentsMargins(0, 0, 0, 0)
        rep_row.setSpacing(5)
        rep_row.addWidget(create_lucide_label("file_bar_chart.svg", "#7c3aed", size=13, parent=rep_wrap))
        self.lbl_report = QLabel("报告: 0 份", rep_wrap)
        self.lbl_report.setStyleSheet("color: #7c3aed; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        rep_row.addWidget(self.lbl_report)
        layout.addWidget(rep_wrap)

        # 药丸 4: 刷新按键 (Lucide refresh.svg)
        self.btn_refresh = QPushButton("")
        self.btn_refresh.setToolTip("一键扫描在线设备、重新收集用例与统计最新报告")
        self.btn_refresh.setFixedSize(24, 24)
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background-color: #eff6ff;
                border: 1px solid #bfdbfe;
                border-radius: 6px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #dbeafe;
                border-color: #93c5fd;
            }
            QPushButton:pressed {
                background-color: #bfdbfe;
            }
        """)
        apply_lucide_icon(self.btn_refresh, "refresh.svg", "#2563EB", 13)
        self._refresh_spinner = LucideButtonSpinner(
            self.btn_refresh,
            orig_svg="refresh.svg",
            orig_color="#2563EB",
            icon_size=13,
            loading_svg="refresh.svg",
            loading_color="#2563EB",
            active_qss="""
                QPushButton {
                    background-color: #dbeafe;
                    border: 1px solid #93c5fd;
                    border-radius: 6px;
                    padding: 0px;
                }
            """,
        )
        self.btn_refresh.clicked.connect(self._on_btn_refresh_clicked)
        layout.addWidget(self.btn_refresh)

        # 注册当前实例至弱引用集合，用于跨页面全局广播同步
        TopStatusPillWidget._instances.add(self)

        self._refresh_thread: Optional[QThread] = None
        if TopStatusPillWidget._cached_counts is not None:
            dev_c, case_c, rep_c = TopStatusPillWidget._cached_counts
            self.update_device_count(dev_c, broadcast=False)
            self.update_case_count(case_c, broadcast=False)
            self.update_report_count(rep_c, broadcast=False)
        elif auto_refresh:
            self.refresh_all_async(broadcast=False)

    def _on_btn_refresh_clicked(self):
        """点击刷新时异步扫描并广播，绝不阻塞主 UI 线程，随后触发页面特有刷新"""
        self.refresh_all_async(broadcast=True)
        self.refresh_clicked.emit()

    def _apply_refresh_counts(self, dev_count: int, case_count: int, rep_count: int, broadcast: bool = True):
        self.update_device_count(dev_count, broadcast=False)
        self.update_case_count(case_count, broadcast=False)
        self.update_report_count(rep_count, broadcast=False)
        TopStatusPillWidget._cached_counts = (dev_count, case_count, rep_count)

        if broadcast:
            for inst in list(TopStatusPillWidget._instances):
                if inst is not self:
                    try:
                        inst.update_device_count(dev_count, broadcast=False)
                        inst.update_case_count(case_count, broadcast=False)
                        inst.update_report_count(rep_count, broadcast=False)
                    except Exception:
                        pass

    def refresh_all_async(self, broadcast: bool = True):
        """在后台线程异步采集在线设备、用例总数与报告份数，彻底杜绝顶栏点击卡顿"""
        if self._refresh_thread is not None and self._refresh_thread.isRunning():
            return

        class _PillRefreshThread(QThread):
            done_sig = pyqtSignal(int, int, int)

            def run(self):
                dev_count = 0
                try:
                    details = scan_unified_connected_devices()
                    dev_count = len(details.get("all_devices", []))
                except Exception:
                    dev_count = 0

                case_count = 1383
                try:
                    from desktop_app.core.test_collector import TestCollectorService
                    case_count = TestCollectorService.get_total_case_count("mobile")
                except Exception:
                    case_count = 1383

                rep_count = 0
                try:
                    from desktop_app.core.report_scanner import get_reports_count
                    rep_count = get_reports_count()
                except Exception:
                    rep_count = 0

                self.done_sig.emit(dev_count, case_count, rep_count)

        th = _PillRefreshThread(parent=self)
        self._refresh_thread = th
        if hasattr(self, "_refresh_spinner"):
            self._refresh_spinner.start(loading_tooltip="正在刷新设备、用例与报告状态...")

        def _on_done(dev_c: int, case_c: int, rep_c: int):
            if self._refresh_thread is th:
                self._refresh_thread = None
            if hasattr(self, "_refresh_spinner"):
                self._refresh_spinner.stop(restore_text=False, min_duration_ms=420)
            self._apply_refresh_counts(dev_c, case_c, rep_c, broadcast=broadcast)

        th.done_sig.connect(_on_done)
        th.finished.connect(th.deleteLater)
        th.start()

    def update_device_count(self, count: int, broadcast: bool = True):
        """更新在线设备显示状态"""
        if count > 0:
            self.lbl_device_icon.setPixmap(get_lucide_pixmap("status_passed.svg", "#059669", size=13))
            self.lbl_device.setText(f"设备: {count} 台在线")
            self.lbl_device.setStyleSheet("color: #059669; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        else:
            self.lbl_device_icon.setPixmap(get_lucide_pixmap("param_idle.svg", "#94A3B8", size=13))
            self.lbl_device.setText("设备: 0 台在线")
            self.lbl_device.setStyleSheet("color: #64748b; font-weight: 700; font-size: 12px; background: transparent; border: none;")

        if broadcast:
            for inst in list(TopStatusPillWidget._instances):
                if inst is not self:
                    try:
                        inst.update_device_count(count, broadcast=False)
                    except Exception:
                        pass

    def update_case_count(self, count: int, broadcast: bool = True):
        """更新用例条数显示"""
        self.lbl_case.setText(f"用例: {count} 条")
        if broadcast:
            for inst in list(TopStatusPillWidget._instances):
                if inst is not self:
                    try:
                        inst.update_case_count(count, broadcast=False)
                    except Exception:
                        pass

    def update_report_count(self, count: int, broadcast: bool = True):
        """更新报告份数显示"""
        self.lbl_report.setText(f"报告: {count} 份")
        if broadcast:
            for inst in list(TopStatusPillWidget._instances):
                if inst is not self:
                    try:
                        inst.update_report_count(count, broadcast=False)
                    except Exception:
                        pass

    def refresh_all(self, broadcast: bool = True):
        """全量扫描并同步当前系统状态 (在线设备、全量用例数、最新报告份数)"""
        # 1. 扫描在线设备（真实反映 0 台在线，不再伪造 1 台）
        dev_count = 0
        try:
            details = scan_unified_connected_devices()
            all_devs = details.get("all_devices", [])
            dev_count = len(all_devs)
        except Exception:
            dev_count = 0

        # 2. 统计用例总数
        case_count = 1383
        try:
            from desktop_app.core.test_collector import TestCollectorService
            case_count = TestCollectorService.get_total_case_count("mobile")
        except Exception:
            case_count = 1383

        # 3. 统计最新报告总数
        rep_count = 0
        try:
            from desktop_app.core.report_scanner import get_reports_count
            rep_count = get_reports_count()
        except Exception:
            rep_count = 0

        self.update_device_count(dev_count, broadcast=False)
        self.update_case_count(case_count, broadcast=False)
        self.update_report_count(rep_count, broadcast=False)
        TopStatusPillWidget._cached_counts = (dev_count, case_count, rep_count)

        if broadcast:
            for inst in list(TopStatusPillWidget._instances):
                if inst is not self:
                    try:
                        inst.update_device_count(dev_count, broadcast=False)
                        inst.update_case_count(case_count, broadcast=False)
                        inst.update_report_count(rep_count, broadcast=False)
                    except Exception:
                        pass


def create_console_header(
    icon_emoji: str,
    main_title: str,
    sub_title: str,
    extra_widget: Optional[QWidget] = None,
    on_refresh: Optional[Callable[[], Any]] = None,
    parent: Optional[QWidget] = None,
) -> Tuple[QFrame, TopStatusPillWidget]:
    """
    统一控制台顶部 Header 卡片构造器（供 移动IM / Web测试 / 接口压测 / 设备矩阵 / 报告中心 五页共用）：
    - 统一纯白圆角卡片 (#ffffff + 1px #e2e8f0 + 8px 圆角 + margins(14,8,14,8))，严格用 #id 杜绝 QFrame 污染内部 QLabel；
    - 统一 36×36 浅蓝圆角图标框与透明无边框主/副标题；
    - 右侧统一挂载 TopStatusPillWidget 药丸状态组。
    """
    header_card = QFrame(parent)
    header_card.setObjectName("consolePageHeader")
    header_card.setStyleSheet("""
        QFrame#consolePageHeader {
            background-color: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
        }
    """)
    h_layout = QHBoxLayout(header_card)
    h_layout.setContentsMargins(14, 8, 14, 8)
    h_layout.setSpacing(12)

    icon_box = QFrame(header_card)
    icon_box.setObjectName("consoleHeaderIconBox")
    icon_box.setFixedSize(36, 36)
    icon_box.setStyleSheet("""
        QFrame#consoleHeaderIconBox {
            background-color: #eff6ff;
            border: 1px solid #bfdbfe;
            border-radius: 8px;
        }
    """)
    ib_layout = QVBoxLayout(icon_box)
    ib_layout.setContentsMargins(0, 0, 0, 0)
    ib_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    svg_name = icon_emoji if icon_emoji.endswith(".svg") else _HEADER_EMOJI_TO_SVG.get(icon_emoji, "smartphone.svg")
    lbl_icon = create_lucide_label(svg_name, "#2563EB", size=19, parent=icon_box)
    ib_layout.addWidget(lbl_icon, alignment=Qt.AlignmentFlag.AlignCenter)
    h_layout.addWidget(icon_box)

    title_box = QVBoxLayout()
    title_box.setContentsMargins(0, 0, 0, 0)
    title_box.setSpacing(2)
    lbl_main = QLabel(main_title, header_card)
    lbl_main.setStyleSheet("font-size: 15px; font-weight: 800; color: #0f172a; background: transparent; border: none;")
    lbl_sub = QLabel(sub_title, header_card)
    lbl_sub.setStyleSheet("font-size: 11px; color: #64748b; background: transparent; border: none;")
    title_box.addWidget(lbl_main)
    title_box.addWidget(lbl_sub)
    h_layout.addLayout(title_box)

    if extra_widget is not None:
        h_layout.addWidget(extra_widget)

    h_layout.addStretch()

    status_pill = TopStatusPillWidget(parent=header_card)
    if on_refresh is not None:
        status_pill.refresh_clicked.connect(on_refresh)
    h_layout.addWidget(status_pill)
    return header_card, status_pill


_TRACKED_POPUP_COMBOS: "weakref.WeakSet[QComboBox]" = weakref.WeakSet()
_TRACKED_POPUP_MENUS: "weakref.WeakSet[QMenu]" = weakref.WeakSet()
_POPUP_APP_GUARD_INSTALLED: bool = False
_POPUP_APP_DISMISS_FILTER: Optional["_GlobalPopupDismissFilter"] = None


def _dismiss_all_open_popups(exclude_widget: Optional[QWidget] = None) -> None:
    """安全收起当前所有处于可见状态的下拉框与浮层菜单（仅操作真正展开的实例，杜绝空调用扰动隐藏控件）。"""
    for combo in list(_TRACKED_POPUP_COMBOS):
        try:
            view = combo.view()
            popup = view.window() if view is not None else None
            if popup is None or not popup.isVisible():
                continue
            if exclude_widget is not None:
                if (
                    exclude_widget is combo
                    or combo.isAncestorOf(exclude_widget)
                    or exclude_widget is popup
                    or popup.isAncestorOf(exclude_widget)
                ):
                    continue
            guard = getattr(combo, "_santiao_popup_guard", None)
            if guard is not None:
                guard.reset_intent()
            combo.hidePopup()
        except RuntimeError:
            pass
    for menu in list(_TRACKED_POPUP_MENUS):
        try:
            if not menu.isVisible():
                continue
            if exclude_widget is not None and (exclude_widget is menu or menu.isAncestorOf(exclude_widget)):
                continue
            menu.close()
        except RuntimeError:
            pass


def _on_app_state_changed_dismiss_popups(state: Qt.ApplicationState) -> None:
    """应用失焦/切换到其他软件时立即收起所有展开的下拉框与浮层菜单，杜绝弹窗浮在其他软件顶部。"""
    if state != Qt.ApplicationState.ApplicationActive:
        _dismiss_all_open_popups()


class _GlobalPopupDismissFilter(QObject):
    """全局低开销事件过滤器：点击外部按钮/控件或应用失活时立刻收起残留浮层。"""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        try:
            etype = event.type()
            if etype == QEvent.Type.ApplicationDeactivate:
                _dismiss_all_open_popups()
            elif etype == QEvent.Type.MouseButtonPress and isinstance(watched, QWidget):
                _dismiss_all_open_popups(exclude_widget=watched)
        except RuntimeError:
            pass
        return False


def _ensure_popup_app_guard() -> None:
    """为全局 QApplication 注册一次失焦与外部点击收起监听，兼容全部窗口切换与多屏点击场景。"""
    global _POPUP_APP_GUARD_INSTALLED, _POPUP_APP_DISMISS_FILTER
    if _POPUP_APP_GUARD_INSTALLED:
        return
    app = QApplication.instance()
    if app is not None:
        app.applicationStateChanged.connect(_on_app_state_changed_dismiss_popups)
        _POPUP_APP_DISMISS_FILTER = _GlobalPopupDismissFilter(app)
        app.installEventFilter(_POPUP_APP_DISMISS_FILTER)
        _POPUP_APP_GUARD_INSTALLED = True


_COMBO_GUARD_EVENTS = frozenset((
    QEvent.Type.MouseButtonPress,
    QEvent.Type.KeyPress,
    QEvent.Type.Show,
    QEvent.Type.Hide,
    QEvent.Type.WindowDeactivate,
    QEvent.Type.ApplicationDeactivate,
))


class _ComboPopupGuard(QObject):
    """QComboBox 浮层双态守卫：
    1. 仅放行真实鼠标点击或显式键盘展开触发的下拉展示，彻底拦截点击其他按钮、焦点漂移或 Windows 透明浮层重排引发的误弹；
    2. 浮层失活/隐藏时立即归零展开许可并收起，杜绝残留在其他软件顶部。
    """

    def __init__(self, combo: QComboBox, parent: Optional[QObject] = None) -> None:
        super().__init__(parent or combo)
        self._combo_ref = weakref.ref(combo)
        self._allow_until: float = 0.0
        self._suppressing: bool = False

    def reset_intent(self) -> None:
        self._allow_until = 0.0

    def _grant_intent(self, duration_sec: float = 0.5) -> None:
        self._allow_until = time.monotonic() + duration_sec

    def _is_intent_valid(self) -> bool:
        return time.monotonic() <= self._allow_until

    def _safe_hide_popup(self) -> None:
        combo = self._combo_ref()
        if combo is None:
            return
        try:
            combo.hidePopup()
        except RuntimeError:
            pass

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        etype = event.type()
        if etype not in _COMBO_GUARD_EVENTS:
            return False

        combo = self._combo_ref()
        if combo is None:
            return False

        try:
            # 1. 监听下拉框本体与内嵌输入框：仅真实左键点击下拉框或显式键盘展开快捷键才授权弹出
            if watched == combo:
                if etype == QEvent.Type.MouseButtonPress:
                    if (
                        getattr(event, "button", None)
                        and event.button() == Qt.MouseButton.LeftButton
                        and combo.isEnabled()
                        and combo.isVisible()
                    ):
                        self._grant_intent(0.6)
                elif etype == QEvent.Type.KeyPress:
                    key = getattr(event, "key", lambda: 0)()
                    mods = getattr(event, "modifiers", lambda: Qt.KeyboardModifier.NoModifier)()
                    is_alt_arrow = bool(mods & Qt.KeyboardModifier.AltModifier) and key in (
                        Qt.Key.Key_Down,
                        Qt.Key.Key_Up,
                    )
                    if combo.isEnabled() and (
                        key in (Qt.Key.Key_Space, Qt.Key.Key_F4, Qt.Key.Key_Select) or is_alt_arrow
                    ):
                        self._grant_intent(0.6)
                return False

            if combo.isEditable() and watched == combo.lineEdit():
                if etype == QEvent.Type.KeyPress:
                    key = getattr(event, "key", lambda: 0)()
                    mods = getattr(event, "modifiers", lambda: Qt.KeyboardModifier.NoModifier)()
                    is_alt_arrow = bool(mods & Qt.KeyboardModifier.AltModifier) and key in (
                        Qt.Key.Key_Down,
                        Qt.Key.Key_Up,
                    )
                    if combo.isEnabled() and (key == Qt.Key.Key_F4 or is_alt_arrow):
                        self._grant_intent(0.6)
                return False

            # 2. 监听下拉浮层容器（动态取 C++ 容器对象，避免 PyQt6 临时 Python 包装被回收导致 weakref 失效）
            view = combo.view()
            popup = view.window() if view is not None else None
            if popup is not None and watched == popup:
                if etype == QEvent.Type.Show:
                    app = QApplication.instance()
                    app_active = (app is None) or (app.applicationState() == Qt.ApplicationState.ApplicationActive)
                    if (
                        not self._is_intent_valid()
                        or not combo.isEnabled()
                        or not combo.isVisible()
                        or not app_active
                    ):
                        self._allow_until = 0.0
                        if not self._suppressing:
                            self._suppressing = True
                            try:
                                event.ignore()
                                combo.hidePopup()
                                popup.hide()
                                QTimer.singleShot(0, self._safe_hide_popup)
                            except RuntimeError:
                                pass
                            finally:
                                self._suppressing = False
                        return True
                elif etype == QEvent.Type.Hide:
                    self._allow_until = 0.0
                elif etype in (QEvent.Type.WindowDeactivate, QEvent.Type.ApplicationDeactivate):
                    self._allow_until = 0.0
                    if popup.isVisible() and not self._suppressing:
                        self._suppressing = True
                        try:
                            combo.hidePopup()
                        except RuntimeError:
                            pass
                        finally:
                            self._suppressing = False
        except RuntimeError:
            return False
        return False


class _ComboPopupItemDelegate(QStyledItemDelegate):
    """下拉列表稳定行高委托：防止 Qt6 在父级 QSS 重新生效后按裸字体高度排布导致选项重叠截断"""

    def __init__(self, row_height: int = 32, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._row_height = max(24, int(row_height))

    def sizeHint(self, option, index) -> QSize:
        sh = super().sizeHint(option, index)
        return QSize(sh.width(), max(sh.height(), self._row_height))


def apply_translucent_combo_popup(
    combo: QComboBox,
    accent_color: str = "#2563eb",
    selected_color: str = "#1d4ed8",
    hover_bg: str = "#eff6ff",
    selected_bg: str = "#dbeafe",
    font_size: int = 12,
) -> None:
    """为 QComboBox 统一应用无黑角纯白圆角卡片浮层，杜绝行高坍塌重叠、点击其他按钮误弹与切屏置顶残留"""
    list_view = QListView(combo)
    list_view.setFrameShape(QListView.Shape.NoFrame)
    list_view.setMouseTracking(True)
    list_view.setUniformItemSizes(True)
    list_view.setItemDelegate(_ComboPopupItemDelegate(row_height=32, parent=list_view))
    apply_compact_scrollbars(list_view, min_thumb_len=28, max_thumb_len=56, thickness=5)
    combo.setView(list_view)

    popup = list_view.window()
    if popup is not None and popup != combo.window():
        popup.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        popup.setStyleSheet("background: transparent; border: none;")
        guard = _ComboPopupGuard(combo, parent=combo)
        combo.installEventFilter(guard)
        popup.installEventFilter(guard)
        if combo.isEditable() and combo.lineEdit() is not None:
            combo.lineEdit().installEventFilter(guard)
        setattr(combo, "_santiao_popup_guard", guard)

    _ensure_popup_app_guard()
    _TRACKED_POPUP_COMBOS.add(combo)

    if list_view.viewport() is not None:
        list_view.viewport().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    list_view.setStyleSheet(f"""
        QListView {{
            background-color: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            padding: 4px;
            outline: none;
            color: #0f172a;
            font-size: {font_size}px;
        }}
        QListView::item {{
            min-height: 28px;
            padding: 2px 10px;
            border-radius: 5px;
            background-color: transparent;
            color: #0f172a;
        }}
        QListView::item:hover {{
            background-color: {hover_bg};
            color: {accent_color};
        }}
        QListView::item:selected {{
            background-color: {selected_bg};
            color: {selected_color};
            font-weight: 600;
        }}
    """)


def apply_translucent_menu_style(
    menu: QMenu,
    selected_bg: str = "rgba(224, 242, 254, 225)",
    selected_color: str = "#0284c7",
    font_size: int = 12,
) -> None:
    """为 QMenu 统一应用无黑角圆角 + 白色半透明浮层样式"""
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.setWindowFlags(
        Qt.WindowType.Popup
        | Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.NoDropShadowWindowHint
    )
    _ensure_popup_app_guard()
    _TRACKED_POPUP_MENUS.add(menu)
    menu.setStyleSheet(f"""
        QMenu {{
            background-color: rgba(255, 255, 255, 226);
            color: #0f172a;
            border: 1px solid rgba(203, 213, 225, 220);
            border-radius: 8px;
            padding: 5px;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
            font-size: {font_size}px;
        }}
        QMenu::item {{
            padding: 6px 14px 6px 10px;
            border-radius: 6px;
            background-color: transparent;
            color: #1e293b;
        }}
        QMenu::icon {{
            padding-left: 6px;
        }}
        QMenu::item:selected {{
            background-color: {selected_bg};
            color: {selected_color};
            font-weight: 600;
        }}
        QMenu::item:disabled {{
            color: #94a3b8;
            background-color: transparent;
        }}
        QMenu::separator {{
            height: 1px;
            background: rgba(226, 232, 240, 210);
            margin: 4px 6px;
        }}
    """)


def show_app_message(
    parent: Optional[QWidget],
    kind: str,
    title: str,
    text: str,
    buttons: Optional[List[str]] = None,
) -> bool:
    """
    全应用统一圆角白金提示与确认弹窗入口（复用 ModernMessageBox，异常时安全回退 QMessageBox）。
    kind 支持: 'info' | 'success' | 'warning' | 'critical' | 'question' | 'warning_confirm'
    """
    is_confirm = kind in ("question", "warning_confirm")
    try:
        from desktop_app.ui.inspector.common.dialogs import ModernMessageBox

        icon_map = {
            "info": ModernMessageBox.IconInformation,
            "success": ModernMessageBox.IconSuccess,
            "warning": ModernMessageBox.IconWarning,
            "critical": ModernMessageBox.IconCritical,
            "question": ModernMessageBox.IconQuestion,
            "warning_confirm": ModernMessageBox.IconWarning,
        }
        btn_list = buttons or (["确定", "取消"] if is_confirm else ["确定"])
        dlg = ModernMessageBox(
            title=title,
            text=text,
            icon_type=icon_map.get(kind, ModernMessageBox.IconInformation),
            buttons=btn_list,
            parent=parent,
            center_align=True,
        )
        res = dlg.exec()
        if is_confirm:
            return res == QDialog.DialogCode.Accepted or dlg.clicked_button == btn_list[0]
        return True
    except Exception:
        if is_confirm:
            fn = QMessageBox.warning if kind == "warning_confirm" else QMessageBox.question
            return (
                fn(
                    parent,
                    title,
                    text,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                == QMessageBox.StandardButton.Yes
            )
        if kind == "warning":
            QMessageBox.warning(parent, title, text)
        elif kind == "critical":
            QMessageBox.critical(parent, title, text)
        else:
            QMessageBox.information(parent, title, text)
        return True


class ModernToolTip(QFrame):
    """全应用统一圆角白色半透明悬浮提示框（纯 QPainter 抗锯齿圆角、无 Windows 11 黑角、紧凑自适应换行）"""

    def __init__(self) -> None:
        super().__init__(None)
        self.setObjectName("modernToolTip")
        self.setWindowFlags(
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setStyleSheet("QFrame#modernToolTip { background: transparent; border: none; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(0)

        self._label = QLabel(self)
        self._label.setObjectName("modernToolTipLabel")
        self._label.setStyleSheet("""
            QLabel#modernToolTipLabel {
                background: transparent;
                border: none;
                color: #1e293b;
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif;
                font-size: 12px;
                font-weight: 500;
            }
        """)
        layout.addWidget(self._label)

        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(self.hide)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, float(self.width()) - 1.0, float(self.height()) - 1.0)
        painter.setBrush(QBrush(QColor(255, 255, 255, 234)))
        painter.setPen(QPen(QColor(203, 213, 225, 225), 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)

    def show_tip(self, global_pos: QPoint, text: str) -> None:
        clean_text = (text or "").strip()
        if not clean_text:
            self.hide()
            return

        fm = QFontMetrics(self._label.font())
        max_w = 340
        lines = clean_text.splitlines()
        longest = max((fm.horizontalAdvance(line) for line in lines), default=0)
        if longest > max_w:
            self._label.setWordWrap(True)
            self._label.setFixedWidth(max_w)
        else:
            self._label.setWordWrap(False)
            self._label.setMinimumWidth(0)
            self._label.setMaximumWidth(16777215)

        self._label.setText(clean_text)
        self._label.adjustSize()
        self.adjustSize()

        tip_w = self.width()
        tip_h = self.height()
        x = global_pos.x() + 12
        y = global_pos.y() + 18

        screen = QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()
        if screen is not None:
            avail = screen.availableGeometry()
            if x + tip_w > avail.right() - 6:
                x = max(avail.left() + 6, global_pos.x() - tip_w - 10)
            if y + tip_h > avail.bottom() - 6:
                y = max(avail.top() + 6, global_pos.y() - tip_h - 12)

        self.move(x, y)
        self.show()
        self.raise_()
        self._auto_hide_timer.start(8000)


class _GlobalToolTipFilter(QObject):
    """全局拦截 QEvent.ToolTip，将全应用按钮与列表悬浮提示统一渲染为 ModernToolTip"""

    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self._tip = ModernToolTip()
        self._target_ref: Optional[weakref.ReferenceType[QWidget]] = None

    def _hide_tip(self) -> None:
        if self._tip.isVisible():
            self._tip.hide()
        self._target_ref = None

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        etype = event.type()
        if etype == QEvent.Type.ToolTip:
            if not isinstance(obj, QWidget):
                return False
            tip_text = obj.toolTip()
            if not tip_text:
                parent_view = obj.parent()
                if (
                    isinstance(parent_view, QAbstractItemView)
                    and not isinstance(parent_view, QHeaderView)
                    and parent_view.viewport() is obj
                ):
                    try:
                        idx = parent_view.indexAt(event.pos())
                        if idx.isValid():
                            val = idx.data(Qt.ItemDataRole.ToolTipRole)
                            if isinstance(val, str):
                                tip_text = val
                    except RuntimeError:
                        pass
            if tip_text and tip_text.strip():
                QToolTip.hideText()
                self._target_ref = weakref.ref(obj)
                self._tip.show_tip(event.globalPos(), tip_text)
                event.accept()
                return True
            self._hide_tip()
            return False

        if etype in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.Wheel,
            QEvent.Type.KeyPress,
            QEvent.Type.ApplicationDeactivate,
            QEvent.Type.WindowDeactivate,
        ):
            self._hide_tip()
        elif etype in (
            QEvent.Type.Leave,
            QEvent.Type.HoverLeave,
            QEvent.Type.Hide,
            QEvent.Type.Close,
        ):
            if self._target_ref is not None and self._target_ref() is obj:
                self._hide_tip()

        return False


def install_modern_tooltips(app: Optional[QApplication]) -> None:
    """在 QApplication 上幂等安装全局圆角白色半透明悬浮提示过滤器"""
    if not isinstance(app, QApplication):
        return
    if app.property("_modern_tooltip_filter") is not None:
        return
    flt = _GlobalToolTipFilter(app)
    app.installEventFilter(flt)
    app.setProperty("_modern_tooltip_filter", flt)


_RE_LOG_DIVIDER = re.compile(r"^\s*[-=─━]{6,}\s*$")
_RE_LOG_ZERO_METRIC = re.compile(
    r"(?:❌\s*)?(?:累计|发送|总)?(?:失败|受阻|异常|报错|错误|崩溃)(?:数|量|条数)?\s*[:：=]?\s*(?<![\d.])0(?![\d.])(?:\s*[条个例次])?"
    r"|(?:⚠️?\s*)?(?:拒收)?(?:重发|重试|警告|超时|跳过)(?:数|量|次数)?\s*[:：=]?\s*(?<![\d.])0(?![\d.])(?:\s*[条个例次])?"
    r"|\b0\s+(?:failed|errors?|warnings?|skipped)\b",
    re.IGNORECASE,
)
_RE_LOG_NONZERO_ERROR = re.compile(
    r"(?:发送)?(?:失败|受阻|异常|错误)(?:数|量|条数)?\s*[:：=]?\s*(?<![\d.])[1-9]\d*(?!\d)"
    r"|\b[1-9]\d*\s+(?:failed|errors?)\b",
    re.IGNORECASE,
)
_RE_LOG_NONZERO_WARN = re.compile(
    r"(?:拒收)?(?:重发|重试|跳过|超时)(?:数|量|次数)?\s*[:：=]?\s*(?<![\d.])[1-9]\d*(?!\d)"
    r"|\b[1-9]\d*\s+(?:warnings?|skipped)\b",
    re.IGNORECASE,
)
_RE_LOG_ERROR = re.compile(
    r"(❌|🔴|🟥|🛑|\b(?:FAILED|ERROR|CRITICAL|FATAL|Traceback|AssertionError|[A-Za-z]*Exception)\b"
    r"|^\s*E\s{3,}|失败|报错|异常|崩溃|受阻)",
    re.IGNORECASE,
)
_RE_LOG_WARNING = re.compile(
    r"(⚠️?|🟡|🟠|\b(?:WARNING|WARN|SKIPPED|TIMEOUT)\b|警告|跳过|超时|未检测到|已断开|降级)",
    re.IGNORECASE,
)
_RE_LOG_SUCCESS = re.compile(
    r"(✅|🟢|🏁|\b(?:PASSED|SUCCESS|OK)\b|扫描完成|执行完毕|执行完成|已激活|已就绪|已初始化|已保存|已自动归档|成功|通过)",
    re.IGNORECASE,
)
_RE_LOG_INFO_ACTION = re.compile(r"(🚀|⚡|🔍|▶|📱|🌐|🧪|💾|⏳|⚙️|📦|🔄|\[Bridge\]|进度\s*[:：])")
_RE_LOG_DEBUG = re.compile(r"🔵|\bDEBUG\b|\[DEBUG\]", re.IGNORECASE)


def classify_log_level(text: str) -> str:
    """
    统一判定单行控制台日志语义级别（供全站着色器与「仅看警告/错误」过滤共用）：
    返回值：'divider' | 'error' | 'warning' | 'success' | 'info' | 'debug' | 'normal'。
    判定前自动剔除「失败: 0」「重发: 0」等零值统计片段，彻底避免正常进度/汇总日志被误判为错误。
    """
    if not text or not text.strip():
        return "normal"
    if _RE_LOG_DIVIDER.match(text):
        return "divider"

    if _RE_LOG_NONZERO_ERROR.search(text):
        return "error"

    sanitized = _RE_LOG_ZERO_METRIC.sub(" ", text)

    if _RE_LOG_ERROR.search(sanitized):
        return "error"
    if _RE_LOG_NONZERO_WARN.search(text) or _RE_LOG_WARNING.search(sanitized):
        return "warning"
    if _RE_LOG_DEBUG.search(sanitized):
        return "debug"
    if _RE_LOG_SUCCESS.search(sanitized):
        return "success"
    if _RE_LOG_INFO_ACTION.search(sanitized):
        return "info"
    return "normal"


def apply_monospace_font(widget: QWidget, pixel_size: int = 12) -> None:
    """为日志终端等代码区域强制应用跨平台真等宽字体（macOS SF Mono/Menlo、Windows Consolas）。"""
    font = QFont()
    font.setFamilies(["JetBrains Mono", "SF Mono", "Menlo", "Consolas", "Monaco"])
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    font.setPixelSize(pixel_size)
    widget.setFont(font)


class ConsoleLogHighlighter(QSyntaxHighlighter):
    """纯白终端日志增量语义着色器（错误红 / 警告橙 / 成功绿 / 动作蓝 / 调试灰 / 标签蓝 / 平台紫）"""

    _RE_TIMESTAMP = re.compile(r"\b(?:\d{4}[-/]\d{2}[-/]\d{2}\s+)?\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?\b")
    _RE_PLATFORM_TAG = re.compile(r"\[(iOS|Android|HarmonyOS|USB真机|模拟器|Web)\]", re.IGNORECASE)
    _RE_BRACKET_TAG = re.compile(r"\[[^\]\r\n]{1,36}\]")
    _RE_STATUS_WORD = re.compile(r"\b(PASSED|FAILED|ERROR|WARNING|SKIPPED|INFO|DEBUG)\b")

    def __init__(self, document) -> None:
        super().__init__(document)
        self._fmt_divider = self._make_fmt("#94a3b8")
        self._fmt_error = self._make_fmt("#dc2626", bold=True)
        self._fmt_warning = self._make_fmt("#d97706")
        self._fmt_success = self._make_fmt("#059669")
        self._fmt_info = self._make_fmt("#0284c7")
        self._fmt_debug = self._make_fmt("#64748b")
        self._fmt_timestamp = self._make_fmt("#94a3b8")
        self._fmt_bracket = self._make_fmt("#2563eb", bold=True)
        self._fmt_platform = self._make_fmt("#7c3aed", bold=True)
        self._fmt_word_pass = self._make_fmt("#059669", bold=True)
        self._fmt_word_fail = self._make_fmt("#dc2626", bold=True)
        self._fmt_word_warn = self._make_fmt("#d97706", bold=True)
        self._fmt_word_info = self._make_fmt("#2563eb", bold=True)
        self._fmt_word_debug = self._make_fmt("#64748b", bold=True)

    @staticmethod
    def _make_fmt(hex_color: str, bold: bool = False) -> QTextCharFormat:
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(hex_color))
        if bold:
            fmt.setFontWeight(QFont.Weight.Bold)
        return fmt

    def highlightBlock(self, text: str) -> None:
        if not text:
            return

        # Qt QString 内部使用 UTF-16 码元计位，非 BMP Emoji (ord > 0xFFFF) 占 2 个码元；
        # 必须将 Python 字符下标映射到 UTF-16 偏移，防止 setFormat 劈裂代理对产生乱码
        if any(ord(ch) > 0xFFFF for ch in text):
            utf16_pos = [0] * (len(text) + 1)
            acc = 0
            for idx, ch in enumerate(text):
                acc += 2 if ord(ch) > 0xFFFF else 1
                utf16_pos[idx + 1] = acc
            total_len = acc

            def _apply_fmt(start: int, end: int, fmt: QTextCharFormat) -> None:
                u_start = utf16_pos[start]
                self.setFormat(u_start, utf16_pos[end] - u_start, fmt)
        else:
            total_len = len(text)

            def _apply_fmt(start: int, end: int, fmt: QTextCharFormat) -> None:
                self.setFormat(start, end - start, fmt)

        level = classify_log_level(text)
        if level == "divider":
            self.setFormat(0, total_len, self._fmt_divider)
            return

        # 1. 整行基础语义色
        level_fmt_map = {
            "error": self._fmt_error,
            "warning": self._fmt_warning,
            "success": self._fmt_success,
            "info": self._fmt_info,
            "debug": self._fmt_debug,
        }
        base_fmt = level_fmt_map.get(level)
        if base_fmt is not None:
            self.setFormat(0, total_len, base_fmt)

        # 2. 行内关键字段增强着色（方括号标签、平台标识、时间戳、级别词）
        for m in self._RE_BRACKET_TAG.finditer(text):
            _apply_fmt(m.start(), m.end(), self._fmt_bracket)

        for m in self._RE_PLATFORM_TAG.finditer(text):
            _apply_fmt(m.start(), m.end(), self._fmt_platform)

        for m in self._RE_TIMESTAMP.finditer(text):
            _apply_fmt(m.start(), m.end(), self._fmt_timestamp)

        for m in self._RE_STATUS_WORD.finditer(text):
            w = m.group(1)
            if w == "PASSED":
                _apply_fmt(m.start(), m.end(), self._fmt_word_pass)
            elif w in ("FAILED", "ERROR"):
                _apply_fmt(m.start(), m.end(), self._fmt_word_fail)
            elif w in ("WARNING", "SKIPPED"):
                _apply_fmt(m.start(), m.end(), self._fmt_word_warn)
            elif w == "DEBUG":
                _apply_fmt(m.start(), m.end(), self._fmt_word_debug)
            else:
                _apply_fmt(m.start(), m.end(), self._fmt_word_info)


class CompactScrollBar(QScrollBar):
    """
    全站统一精致限长胶囊滚动条：
    1. 自动约束滑块长度在 [min_thumb_len, max_thumb_len]，彻底解决内容较少时滑块拉成半屏巨型灰条的问题；
    2. 全圆角抗锯齿胶囊样式，平时淡灰、悬停加深、拖动呈现品牌蓝 #2563EB，与整套桌面端 UI 高度统一；
    3. 精准映射滑块拖拽与轨道点击坐标，保持原生滚轮与键盘滚动体验。
    """

    def __init__(
        self,
        orientation: Qt.Orientation = Qt.Orientation.Vertical,
        parent: Optional[QWidget] = None,
        min_thumb_len: int = 28,
        max_thumb_len: int = 64,
        thickness: int = 5,
    ) -> None:
        super().__init__(orientation, parent)
        self.min_thumb_len = max(18, int(min_thumb_len))
        self.max_thumb_len = max(self.min_thumb_len, int(max_thumb_len))
        self.thickness = max(4, int(thickness))
        self._hovered: bool = False
        self._dragging: bool = False
        self._drag_offset: float = 0.0

        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet("QScrollBar { background: transparent; border: none; margin: 0px; }")
        if orientation == Qt.Orientation.Vertical:
            self.setFixedWidth(self.thickness + 4)
        else:
            self.setFixedHeight(self.thickness + 4)

    def _track_geometry(self) -> Tuple[float, float]:
        """返回 (首尾内边距, 轨道有效长度)"""
        pad = 3.0
        total = float(self.height() if self.orientation() == Qt.Orientation.Vertical else self.width())
        return pad, max(1.0, total - 2.0 * pad)

    def _thumb_rect(self) -> QRectF:
        """计算当前视觉胶囊滑块的精确绘制矩形"""
        span = self.maximum() - self.minimum()
        if span <= 0:
            return QRectF()

        pad, track_len = self._track_geometry()
        page = max(1, self.pageStep())
        raw_len = track_len * (float(page) / float(span + page))
        thumb_len = max(float(self.min_thumb_len), min(float(self.max_thumb_len), raw_len))
        thumb_len = min(thumb_len, track_len)

        avail = max(0.0, track_len - thumb_len)
        ratio = float(self.value() - self.minimum()) / float(span)
        pos = pad + ratio * avail

        if self.orientation() == Qt.Orientation.Vertical:
            x = (float(self.width()) - float(self.thickness)) / 2.0
            return QRectF(x, pos, float(self.thickness), thumb_len)
        y = (float(self.height()) - float(self.thickness)) / 2.0
        return QRectF(pos, y, thumb_len, float(self.thickness))

    def _value_for_thumb_start(self, thumb_start: float) -> int:
        span = self.maximum() - self.minimum()
        if span <= 0:
            return self.minimum()
        pad, track_len = self._track_geometry()
        rect = self._thumb_rect()
        thumb_len = rect.height() if self.orientation() == Qt.Orientation.Vertical else rect.width()
        avail = max(1.0, track_len - thumb_len)
        ratio = (thumb_start - pad) / avail
        ratio = max(0.0, min(1.0, ratio))
        return self.minimum() + int(round(ratio * span))

    def paintEvent(self, event) -> None:
        rect = self._thumb_rect()
        if rect.isEmpty():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)

        if self._dragging:
            color = QColor("#2563eb")
        elif self._hovered:
            color = QColor("#94a3b8")
        else:
            color = QColor(148, 163, 184, 130)

        painter.setBrush(QBrush(color))
        radius = float(self.thickness) / 2.0
        painter.drawRoundedRect(rect, radius, radius)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        rect = self._thumb_rect()
        if rect.isEmpty():
            return
        pos_pt = event.position()
        axis_pos = pos_pt.y() if self.orientation() == Qt.Orientation.Vertical else pos_pt.x()
        hit_rect = rect.adjusted(-3.0, -3.0, 3.0, 3.0)
        if hit_rect.contains(pos_pt):
            self._dragging = True
            thumb_start = rect.y() if self.orientation() == Qt.Orientation.Vertical else rect.x()
            self._drag_offset = axis_pos - thumb_start
            self.setSliderDown(True)
            self.update()
        else:
            thumb_len = rect.height() if self.orientation() == Qt.Orientation.Vertical else rect.width()
            target_val = self._value_for_thumb_start(axis_pos - thumb_len / 2.0)
            self.setValue(target_val)
            self._dragging = True
            self._drag_offset = thumb_len / 2.0
            self.setSliderDown(True)
            self.update()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos_pt = event.position()
        if self._dragging:
            axis_pos = pos_pt.y() if self.orientation() == Qt.Orientation.Vertical else pos_pt.x()
            self.setValue(self._value_for_thumb_start(axis_pos - self._drag_offset))
            event.accept()
            return

        rect = self._thumb_rect()
        now_hover = (not rect.isEmpty()) and rect.adjusted(-3.0, -3.0, 3.0, 3.0).contains(pos_pt)
        if now_hover != self._hovered:
            self._hovered = now_hover
            self.setCursor(Qt.CursorShape.PointingHandCursor if now_hover else Qt.CursorShape.ArrowCursor)
            self.update()
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self.setSliderDown(False)
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event) -> None:
        if self._hovered:
            self._hovered = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.update()
        super().leaveEvent(event)


def apply_compact_scrollbars(
    scroll_area: QAbstractScrollArea,
    min_thumb_len: int = 28,
    max_thumb_len: int = 64,
    thickness: int = 5,
) -> None:
    """为树/列表/文本框绑定统一限长胶囊滚动条，消除超长灰条与风格割裂"""
    v_bar = CompactScrollBar(
        Qt.Orientation.Vertical,
        parent=scroll_area,
        min_thumb_len=min_thumb_len,
        max_thumb_len=max_thumb_len,
        thickness=thickness,
    )
    h_bar = CompactScrollBar(
        Qt.Orientation.Horizontal,
        parent=scroll_area,
        min_thumb_len=min_thumb_len,
        max_thumb_len=max_thumb_len,
        thickness=thickness,
    )
    scroll_area.setVerticalScrollBar(v_bar)
    scroll_area.setHorizontalScrollBar(h_bar)
