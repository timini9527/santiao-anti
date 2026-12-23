# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 通用高级 UI 组件库
=======================================================
提供白金轻奢现代科技风格的专属矢量 UI 控件：
1. RedTrashButton: 高定纯原生矢量红色垃圾桶删除按键 (彻底杜绝系统 Emoji 灰色铁丝网问题)
2. create_red_trash_icon: 矢量红色垃圾桶 QIcon 生成器
"""
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import re
import weakref

from PyQt6.QtWidgets import (
    QApplication, QAbstractItemView, QPushButton, QWidget, QFrame,
    QHBoxLayout, QVBoxLayout, QLabel, QComboBox, QListView, QMenu,
    QDialog, QMessageBox, QToolTip
)
from PyQt6.QtCore import Qt, QRectF, QPointF, QPoint, QObject, QEvent, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont,
    QPainterPath, QPixmap, QIcon, QMouseEvent, QGuiApplication, QFontMetrics,
    QSyntaxHighlighter, QTextCharFormat
)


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
    """
    生成高精度抗锯齿矢量纯正红色垃圾桶 QIcon。
    """
    scale = 2  # 2x 超采样
    px_size = size * scale
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    c = QColor(color)
    pen = QPen(c, 1.2 * scale, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    brush = QBrush(c)

    w = float(px_size)
    h = float(px_size)

    # 1. 把手
    hw = w * 0.28
    hh = h * 0.10
    hx = (w - hw) / 2.0
    hy = h * 0.12
    h_path = QPainterPath()
    h_path.addRoundedRect(QRectF(hx, hy, hw, hh), 1.0 * scale, 1.0 * scale)
    painter.strokePath(h_path, pen)

    # 2. 盖子
    lw = w * 0.72
    lh = h * 0.08
    lx = (w - lw) / 2.0
    ly = hy + hh + 1.0 * scale
    l_path = QPainterPath()
    l_path.addRoundedRect(QRectF(lx, ly, lw, lh), 1.0 * scale, 1.0 * scale)
    painter.fillPath(l_path, brush)

    # 3. 桶身
    bw_top = w * 0.58
    bw_bot = w * 0.46
    by1 = ly + lh + 1.2 * scale
    by2 = h * 0.88

    b_path = QPainterPath()
    b_path.moveTo(QPointF((w - bw_top) / 2.0, by1))
    b_path.lineTo(QPointF((w + bw_top) / 2.0, by1))
    b_path.lineTo(QPointF((w + bw_bot) / 2.0, by2))
    b_path.lineTo(QPointF((w - bw_bot) / 2.0, by2))
    b_path.closeSubpath()
    painter.strokePath(b_path, pen)

    # 4. 桶身竖条纹
    ly1 = by1 + h * 0.12
    ly2 = by2 - h * 0.12
    sp = w * 0.12
    painter.drawLine(QPointF(w / 2.0 - sp / 2.0, ly1), QPointF(w / 2.0 - sp / 2.0, ly2))
    painter.drawLine(QPointF(w / 2.0 + sp / 2.0, ly1), QPointF(w / 2.0 + sp / 2.0, ly2))

    painter.end()
    return QIcon(pixmap)


class RedTrashButton(QPushButton):
    """
    高定纯原生矢量红色垃圾桶删除按钮：
    1. 彻底摆脱 Windows Segoe UI Emoji 默认灰色铁丝网限制
    2. 无论 16px、22px 还是 30px，高分屏下始终纯正鲜艳、锐利平滑
    3. 支持 Normal/Hover/Pressed 三态柔和交互与高质感淡粉红微光圆角底槽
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

        w = float(self.width())
        h = float(self.height())
        rect = QRectF(1.0, 1.0, w - 2.0, h - 2.0)

        # 1. 动态配色状态机
        if self.is_pressed:
            bg_color = QColor("#fecdd3")       # 按下：深粉底
            border_color = QColor("#f87171")   # 按下：鲜红细边
            trash_color = QColor("#b91c1c")    # 按下：暗宝红
        elif self.is_hovered:
            bg_color = QColor("#fee2e2")       # 悬停：柔光淡粉
            border_color = QColor("#fca5a5")   # 悬停：珊瑚粉红边
            trash_color = QColor("#dc2626")    # 悬停：绯红加深
        else:
            bg_color = QColor("#fef2f2")       # 常态：高定轻透极浅粉
            border_color = QColor("#fecdd3")   # 常态：精致极浅边
            trash_color = QColor("#ef4444")    # 常态：鲜明珊瑚红

        # 2. 绘制背景圆角/圆形底槽
        painter.setBrush(QBrush(bg_color))
        painter.setPen(QPen(border_color, 1.0))
        if self.is_circle:
            radius = min(w, h) / 2.0 - 1.0
            painter.drawRoundedRect(rect, radius, radius)
        else:
            painter.drawRoundedRect(rect, 6.0, 6.0)

        # 3. 居中绘制高保真红色垃圾桶矢量图标
        # 图标参考尺寸约为按钮自身短边的 50%~55%
        icon_dim = max(10.0, min(w, h) * 0.52)
        cx = w / 2.0
        cy = h / 2.0

        pen_width = max(1.1, icon_dim * 0.08)
        pen = QPen(trash_color, pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        brush = QBrush(trash_color)
        painter.setPen(pen)

        # 3.1 垃圾桶顶盖把手
        hw = icon_dim * 0.32
        hh = icon_dim * 0.12
        hx = cx - hw / 2.0
        hy = cy - icon_dim / 2.0 + 1.0
        h_path = QPainterPath()
        h_path.addRoundedRect(QRectF(hx, hy, hw, hh), 1.0, 1.0)
        painter.strokePath(h_path, pen)

        # 3.2 垃圾桶顶盖横板 (实心填色)
        lw = icon_dim * 0.86
        lh = max(1.5, icon_dim * 0.10)
        lx = cx - lw / 2.0
        ly = hy + hh + 0.8
        l_path = QPainterPath()
        l_path.addRoundedRect(QRectF(lx, ly, lw, lh), 1.0, 1.0)
        painter.fillPath(l_path, brush)

        # 3.3 桶身外轮廓 (微收梯形线框)
        bw_top = icon_dim * 0.70
        bw_bot = icon_dim * 0.56
        by1 = ly + lh + 1.2
        by2 = cy + icon_dim / 2.0 - 0.5

        b_path = QPainterPath()
        b_path.moveTo(QPointF(cx - bw_top / 2.0, by1))
        b_path.lineTo(QPointF(cx + bw_top / 2.0, by1))
        b_path.lineTo(QPointF(cx + bw_bot / 2.0, by2))
        b_path.lineTo(QPointF(cx - bw_bot / 2.0, by2))
        b_path.closeSubpath()
        painter.strokePath(b_path, pen)

        # 3.4 桶身内部 2 条垂直镂空竖肋线
        ly1 = by1 + icon_dim * 0.10
        ly2 = by2 - icon_dim * 0.10
        spacing = icon_dim * 0.18
        painter.drawLine(QPointF(cx - spacing / 2.0, ly1), QPointF(cx - spacing / 2.0, ly2))
        painter.drawLine(QPointF(cx + spacing / 2.0, ly1), QPointF(cx + spacing / 2.0, ly2))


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
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(10)

        # 药丸 1: 设备在线状态 (支持绿/灰双态与设备数量实时展现)
        self.lbl_device = QLabel("🟢 设备: 1 台在线")
        self.lbl_device.setStyleSheet("color: #059669; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        layout.addWidget(self.lbl_device)

        sep1 = QLabel("|")
        sep1.setStyleSheet("color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(sep1)

        # 药丸 2: 用例总数
        self.lbl_case = QLabel("✏️ 用例: 1383 条")
        self.lbl_case.setStyleSheet("color: #0284c7; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        layout.addWidget(self.lbl_case)

        sep2 = QLabel("|")
        sep2.setStyleSheet("color: #cbd5e1; background: transparent; border: none;")
        layout.addWidget(sep2)

        # 药丸 3: 报告总数 (实时动态读取报告中心真实份数)
        self.lbl_report = QLabel("📑 报告: 0 份")
        self.lbl_report.setStyleSheet("color: #7c3aed; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        layout.addWidget(self.lbl_report)

        # 药丸 4: 刷新按键 (纯净现代高定浅蓝圆角交互按钮)
        self.btn_refresh = QPushButton("🔄")
        self.btn_refresh.setToolTip("一键扫描在线设备、重新收集用例与统计最新报告")
        self.btn_refresh.setFixedSize(24, 24)
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setStyleSheet("""
            QPushButton {
                background-color: #eff6ff;
                border: 1px solid #bfdbfe;
                border-radius: 6px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #dbeafe;
                border-color: #93c5fd;
            }
            QPushButton:pressed {
                background-color: #bfdbfe;
            }
        """)
        self.btn_refresh.clicked.connect(self._on_btn_refresh_clicked)
        layout.addWidget(self.btn_refresh)

        # 注册当前实例至弱引用集合，用于跨页面全局广播同步
        TopStatusPillWidget._instances.add(self)

        if TopStatusPillWidget._cached_counts is not None:
            dev_c, case_c, rep_c = TopStatusPillWidget._cached_counts
            self.update_device_count(dev_c, broadcast=False)
            self.update_case_count(case_c, broadcast=False)
            self.update_report_count(rep_c, broadcast=False)
        elif auto_refresh:
            self.refresh_all(broadcast=False)

    def _on_btn_refresh_clicked(self):
        """点击刷新时，自刷新并跨页面同步，随后发射信号触发页面特有刷新"""
        self.refresh_all(broadcast=True)
        self.refresh_clicked.emit()

    def update_device_count(self, count: int, broadcast: bool = True):
        """更新在线设备显示状态"""
        if count > 0:
            self.lbl_device.setText(f"🟢 设备: {count} 台在线")
            self.lbl_device.setStyleSheet("color: #059669; font-weight: 700; font-size: 12px; background: transparent; border: none;")
        else:
            self.lbl_device.setText("⚪ 设备: 0 台在线")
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
        self.lbl_case.setText(f"✏️ 用例: {count} 条")
        if broadcast:
            for inst in list(TopStatusPillWidget._instances):
                if inst is not self:
                    try:
                        inst.update_case_count(count, broadcast=False)
                    except Exception:
                        pass

    def update_report_count(self, count: int, broadcast: bool = True):
        """更新报告份数显示"""
        self.lbl_report.setText(f"📑 报告: {count} 份")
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
    lbl_icon = QLabel(icon_emoji, icon_box)
    lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl_icon.setStyleSheet("font-size: 18px; background: transparent; border: none;")
    ib_layout.addWidget(lbl_icon)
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


def apply_translucent_combo_popup(
    combo: QComboBox,
    accent_color: str = "#2563eb",
    selected_color: str = "#1d4ed8",
    hover_bg: str = "rgba(239, 246, 255, 215)",
    selected_bg: str = "rgba(219, 234, 254, 225)",
    font_size: int = 12,
) -> None:
    """为 QComboBox 统一应用无黑角圆角 + 白色半透明浮层样式，消除全局灰底污染"""
    list_view = QListView(combo)
    list_view.setFrameShape(QListView.Shape.NoFrame)
    list_view.setMouseTracking(True)
    combo.setView(list_view)

    popup = list_view.window()
    if popup is not None:
        popup.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.NoDropShadowWindowHint
        )
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        popup.setStyleSheet("background: transparent; border: none;")

    if list_view.viewport() is not None:
        list_view.viewport().setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    list_view.setStyleSheet(f"""
        QListView {{
            background-color: rgba(255, 255, 255, 226);
            border: 1px solid rgba(203, 213, 225, 220);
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
    menu.setStyleSheet(f"""
        QMenu {{
            background-color: rgba(255, 255, 255, 226);
            color: #0f172a;
            border: 1px solid rgba(203, 213, 225, 220);
            border-radius: 8px;
            padding: 5px;
            font-family: 'Segoe UI', -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif;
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
    kind 支持: 'info' | 'warning' | 'critical' | 'question' | 'warning_confirm'
    """
    is_confirm = kind in ("question", "warning_confirm")
    try:
        from desktop_app.ui.inspector.common.dialogs import ModernMessageBox

        icon_map = {
            "info": ModernMessageBox.IconInformation,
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
                font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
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
                if isinstance(parent_view, QAbstractItemView):
                    idx = parent_view.indexAt(event.pos())
                    if idx.isValid():
                        val = idx.data(Qt.ItemDataRole.ToolTipRole)
                        if isinstance(val, str):
                            tip_text = val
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


class ConsoleLogHighlighter(QSyntaxHighlighter):
    """纯白终端日志增量语义着色器（成功绿 / 失败红 / 警告橙 / 标签蓝 / 平台紫 / 时间浅灰）"""

    _RE_DIVIDER = re.compile(r"^\s*[-=─━]{6,}\s*$")
    _RE_ERROR = re.compile(
        r"(❌|🔴|\b(?:FAILED|ERROR|CRITICAL|FATAL|Traceback|AssertionError|Exception)\b|失败|报错|异常|崩溃)",
        re.IGNORECASE,
    )
    _RE_WARNING = re.compile(
        r"(⚠️?|🟠|\b(?:WARNING|WARN|SKIPPED|TIMEOUT)\b|警告|跳过|超时|未检测到)",
        re.IGNORECASE,
    )
    _RE_SUCCESS = re.compile(
        r"(✅|🟢|🏁|\b(?:PASSED|SUCCESS|OK)\b|扫描完成|执行完毕|已就绪|已初始化|已保存|成功|通过)",
        re.IGNORECASE,
    )
    _RE_INFO_ACTION = re.compile(r"(🚀|🔍|▶|📱|🌐|🧪|💾|⏳|⚙️)")
    _RE_TIMESTAMP = re.compile(r"\b(?:\d{4}[-/]\d{2}[-/]\d{2}\s+)?\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?\b")
    _RE_PLATFORM_TAG = re.compile(r"\[(iOS|Android|HarmonyOS|USB真机|模拟器|Web)\]", re.IGNORECASE)
    _RE_BRACKET_TAG = re.compile(r"\[[^\]\r\n]{1,28}\]")
    _RE_STATUS_WORD = re.compile(r"\b(PASSED|FAILED|ERROR|WARNING|SKIPPED|INFO|DEBUG)\b")

    def __init__(self, document) -> None:
        super().__init__(document)
        self._fmt_divider = self._make_fmt("#94a3b8")
        self._fmt_error = self._make_fmt("#dc2626", bold=True)
        self._fmt_warning = self._make_fmt("#d97706")
        self._fmt_success = self._make_fmt("#059669")
        self._fmt_info = self._make_fmt("#0284c7")
        self._fmt_timestamp = self._make_fmt("#94a3b8")
        self._fmt_bracket = self._make_fmt("#2563eb", bold=True)
        self._fmt_platform = self._make_fmt("#7c3aed", bold=True)
        self._fmt_word_pass = self._make_fmt("#059669", bold=True)
        self._fmt_word_fail = self._make_fmt("#dc2626", bold=True)
        self._fmt_word_warn = self._make_fmt("#d97706", bold=True)
        self._fmt_word_info = self._make_fmt("#2563eb", bold=True)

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

        if self._RE_DIVIDER.match(text):
            self.setFormat(0, total_len, self._fmt_divider)
            return

        # 1. 整行基础语义色
        if self._RE_ERROR.search(text):
            self.setFormat(0, total_len, self._fmt_error)
        elif self._RE_WARNING.search(text):
            self.setFormat(0, total_len, self._fmt_warning)
        elif self._RE_SUCCESS.search(text):
            self.setFormat(0, total_len, self._fmt_success)
        elif self._RE_INFO_ACTION.search(text):
            self.setFormat(0, total_len, self._fmt_info)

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
            else:
                _apply_fmt(m.start(), m.end(), self._fmt_word_info)
