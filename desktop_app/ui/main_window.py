# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 主窗口
=======================================================
1:1 像素级复刻图 2 高定纯白侧边栏导航：
1. 宽度 68px，高雅纯白底色 #ffffff，右侧边缘 1px solid #e2e8f0 精致浅灰分割线
2. 顶部图 2 品牌 Logo：艺术字 SanT + 字母 a 正上方鲜翠灵动翡翠绿呼吸光球 (● #22c55e)
3. 5 大高级科技线框矢量按键 (未激活冷灰石板色、悬停微灰、激活浅天蓝柔光底)
4. 右上角精确贴合的微型彩色胶囊 Badge (Core 蓝、UI 天蓝、IM 翡翠绿、Grid 极客紫、Allure 琥珀金)
5. 底部白底高质感浅灰边框状态药丸 (● 8000)
"""
import os
import sys
import time
from typing import Dict, List

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QLabel, QStackedWidget, QFrame, QToolTip
)
from PyQt6.QtCore import Qt, QEvent, pyqtSignal, QRectF, QPointF, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QRadialGradient,
    QFont, QPalette, QMouseEvent, QPixmap, QIcon, QKeySequence, QShortcut
)

from ..config import desktop_config
from .mobile_page import MobilePage
from .web_page import WebPage
from .api_page import ApiPage
from .devices_page import DevicesPage
from .reports_page import ReportsPage
from .inspector_page import InspectorPage
from .ai_page import AiPage
from .widgets import install_modern_tooltips, get_lucide_pixmap

class BrandLogoWidget(QWidget):
    """
    1:1 精确呈现图 2 品牌 Logo：
    1. 艺术品牌字 SanT (S大写、a小写、n小写、T大写)，高定曜石墨黑 #0f172a
    2. 字母 a 正上方悬浮一颗鲜明灵动的翡翠绿呼吸光球 (● #22c55e)
    3. 支持高保真无损 Pixmap 绘制，并在缺失时支持纯原生 QPainter 矢量抗锯齿平滑兜底
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(68, 48)
        self.pixmap = None
        self._load_logo()

    def _load_logo(self):
        # 探测内置提取的高保真图 2 Logo 图片 (兼容源码运行与 PyInstaller 打包环境)
        base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        candidates = [
            os.path.join(base_dir, "desktop_app", "resources", "sant_logo_hd.png"),
            os.path.join(os.path.dirname(__file__), "..", "resources", "sant_logo_hd.png"),
        ]
        for path in candidates:
            abs_p = os.path.abspath(path)
            if os.path.exists(abs_p):
                pm = QPixmap(abs_p)
                if not pm.isNull():
                    self.pixmap = pm
                    break

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        w = float(self.width())
        h = float(self.height())

        # 1. 优先使用提取的高保真无损图 2 样式
        if self.pixmap and not self.pixmap.isNull():
            # 居中等比绘制图 2 Logo，呈现极简轻奢质感
            target_size = 38.0
            x = (w - target_size) / 2.0
            y = (h - target_size) / 2.0 + 1.0
            target_rect = QRectF(x, y, target_size, target_size)
            painter.drawPixmap(target_rect.toRect(), self.pixmap)
            return

        # 2. 兜底高精度矢量自绘图 2：SanT + 字母 a 顶部翡翠绿呼吸光球
        font = QFont(self.font())
        font.setPointSize(13)
        font.setWeight(QFont.Weight.Black)
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -0.6)
        painter.setFont(font)
        painter.setPen(QColor("#0f172a"))

        # 居中绘制艺术字 SanT
        text = "SanT"
        text_rect = QRectF(0, 14.0, w, 22.0)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, text)

        # 绘制字母 a 顶部的翡翠绿灵动光球
        dot_x = w / 2.0 - 2.8
        dot_y = 12.0
        dot_r = 3.2

        rad_grad = QRadialGradient(dot_x - 0.8, dot_y - 0.8, dot_r)
        rad_grad.setColorAt(0.0, QColor("#4ade80"))
        rad_grad.setColorAt(0.7, QColor("#22c55e"))
        rad_grad.setColorAt(1.0, QColor("#16a34a"))

        painter.setBrush(QBrush(rad_grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPointF(dot_x, dot_y), dot_r, dot_r)


class HighEndNavButton(QWidget):
    """
    1:1 纯原生 QPainter 矢量自绘科技导航按键 (白底高定版)：
    精致矢量线框 + 悬浮贴合微型胶囊 Badge，完美适配纯白底色
    """
    clicked = pyqtSignal(int)

    def __init__(self, index: int, icon_type: str, title: str, tag: str, parent=None):
        super().__init__(parent)
        self.index = index
        self.icon_type = icon_type  # 'core', 'ui', 'im', 'grid', 'allure'
        self.title = title
        self.tag = tag
        self.is_active = False
        self.is_hovered = False

        self.setFixedSize(58, 62)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_active(self, active: bool):
        if self.is_active != active:
            self.is_active = active
            self.update()

    def enterEvent(self, event):
        self.is_hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.is_hovered = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.index)
        super().mousePressEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w = float(self.width())
        cx = w / 2.0

        # 1. 绘制标准圆角正方形图标容器 (Squircle Icon Tile: 38x38, border-radius: 9px)
        tile_size = 38.0
        tile_x = (w - tile_size) / 2.0
        tile_y = 3.0
        tile_rect = QRectF(tile_x, tile_y, tile_size, tile_size)
        cy_icon = tile_y + tile_size / 2.0  # 22.0

        if self.is_active:
            # 激活态：圆角正方形高饱和科技蓝底色 + 纯白 Lucide 矢量图标
            painter.setBrush(QColor("#2563eb"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(tile_rect, 9.0, 9.0)
            icon_hex = "#ffffff"
            text_color = QColor("#2563eb")
        elif self.is_hovered:
            # 悬停态：浅淡高级冷灰底色 + 细描边
            painter.setBrush(QColor("#f1f5f9"))
            painter.setPen(QPen(QColor("#cbd5e1"), 1.0))
            painter.drawRoundedRect(tile_rect, 9.0, 9.0)
            icon_hex = "#1e293b"
            text_color = QColor("#0f172a")
        else:
            # 未激活态：纯白底色 + 精致极细浅灰边框
            painter.setBrush(QColor("#ffffff"))
            painter.setPen(QPen(QColor("#e2e8f0"), 1.0))
            painter.drawRoundedRect(tile_rect, 9.0, 9.0)
            icon_hex = "#475569"
            text_color = QColor("#334155")

        # 2. 在圆角正方形容器内居中绘制官方 Lucide 纯线性 SVG 图标（与全站 UI 完全一致）
        nav_svg_map = {
            "core": "smartphone.svg",
            "ui": "monitor.svg",
            "im": "link_2.svg",
            "grid": "cpu.svg",
            "allure": "bar_chart_3.svg",
            "tool": "scan_search.svg",
            "ai": "sparkles.svg",
        }
        icon_dim = 19
        pix = get_lucide_pixmap(nav_svg_map.get(self.icon_type, "smartphone.svg"), icon_hex, size=icon_dim)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(
            QRectF(cx - icon_dim / 2.0, cy_icon - icon_dim / 2.0, float(icon_dim), float(icon_dim)),
            pix,
            QRectF(pix.rect()),
        )

        # 3. 绘制依附在圆角正方形右上角边缘的微型胶囊 Badge
        self._draw_badge(painter, tile_x + tile_size, tile_y)

        # 4. 绘制下方中文标题（继承应用原生清晰字体，消除 CSS 字符串回退发虚问题）
        font_text = QFont(self.font())
        font_text.setPixelSize(11)
        font_text.setWeight(QFont.Weight.Bold if self.is_active else QFont.Weight.DemiBold)
        painter.setFont(font_text)
        painter.setPen(text_color)
        text_rect = QRectF(0, 44.0, w, 17.0)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, self.title)

    def _draw_badge(self, painter: QPainter, anchor_x: float, anchor_y: float):
        """精准贴合在圆角正方形右上角的彩色微型胶囊 Badge (白底高清晰版)"""
        tag_text = self.tag
        tag_lower = tag_text.lower()

        # 根据 tag 赋予辨识度极佳的科技点缀色
        if tag_lower == "core":
            bg_color = QColor("#2563eb")     # 皇家科技蓝
            badge_w = 21.0
        elif tag_lower == "ui":
            bg_color = QColor("#0284c7")     # 亮天蓝
            badge_w = 14.0
        elif tag_lower == "im":
            bg_color = QColor("#059669")     # 翡翠绿
            badge_w = 15.0
        elif tag_lower == "grid":
            bg_color = QColor("#7c3aed")     # 极客紫
            badge_w = 20.0
        elif tag_lower == "tool":
            bg_color = QColor("#0284c7")     # 科技亮天蓝
            badge_w = 20.0
        elif tag_lower == "ai":
            bg_color = QColor("#7c3aed")     # 智能紫
            badge_w = 15.0
        else:
            bg_color = QColor("#d97706")     # 琥珀金
            badge_w = 23.0

        badge_h = 10.5
        badge_x = anchor_x - badge_w + 3.0
        badge_y = anchor_y - 2.5
        badge_rect = QRectF(badge_x, badge_y, badge_w, badge_h)

        if self.is_active:
            painter.setPen(QPen(QColor("#ffffff"), 1.0))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg_color))
        painter.drawRoundedRect(badge_rect, 3.2, 3.2)

        # 徽标纯白文字
        font_badge = QFont(self.font())
        font_badge.setPixelSize(8)
        font_badge.setBold(True)
        painter.setFont(font_badge)
        painter.setPen(QColor("#ffffff"))
        painter.drawText(badge_rect, Qt.AlignmentFlag.AlignCenter, tag_text)


class ModernSidebar(QFrame):
    """
    纯白高定奢华侧边栏导航：
    1. 纯白底色 #ffffff，右侧边缘 1px solid #e2e8f0 精致分割线
    2. 顶部图 2 品牌 Logo (SanT 艺术字 + 字母 a 顶部翡翠绿呼吸光球)
    3. 6 大高定圆角正方形线框按键 (未激活冷灰石板色、悬停微灰、激活高亮科技蓝底)
    4. 底部精致浅灰边框端口胶囊 (● 8000)
    """
    page_changed = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(68)
        self.setObjectName("modernSidebar")
        self.current_index = 0
        self.items: List[HighEndNavButton] = []

        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 14, 0, 16)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        # 1. 顶部品牌标识：全面升级为图 2 样式 (SanT 艺术字 + 翡翠绿光球)
        self.brand_logo = BrandLogoWidget(self)
        layout.addWidget(self.brand_logo, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(6)

        # 2. 导航按键组 (严格对齐：移动 IM, Web 测试, 接口压测, 设备矩阵, 报告中心, UI 审查, AI 助手)
        nav_defs = [
            {"title": "移动 IM", "tag": "Core", "icon": "core", "index": 0},
            {"title": "Web 测试", "tag": "UI", "icon": "ui", "index": 1},
            {"title": "接口压测", "tag": "IM", "icon": "im", "index": 2},
            {"title": "设备矩阵", "tag": "Grid", "icon": "grid", "index": 3},
            {"title": "报告中心", "tag": "Allure", "icon": "allure", "index": 4},
            {"title": "UI 审查", "tag": "Tool", "icon": "tool", "index": 5},
            {"title": "AI 助手", "tag": "AI", "icon": "ai", "index": 6},
        ]

        for item in nav_defs:
            btn = HighEndNavButton(item["index"], item["icon"], item["title"], item["tag"])
            btn.clicked.connect(self._on_item_clicked)
            if item["index"] == 0:
                btn.set_active(True)
            self.items.append(btn)
            layout.addWidget(btn, alignment=Qt.AlignmentFlag.AlignCenter)

        layout.addStretch()

        # 3. 底部状态指示药丸 (白底专属精致胶囊 ● 8000)
        footer_pill = QFrame()
        footer_pill.setFixedSize(54, 22)
        footer_pill.setStyleSheet("""
            QFrame {
                background: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 11px;
            }
            QFrame:hover {
                background: #eff6ff;
                border-color: #bfdbfe;
            }
        """)
        f_layout = QHBoxLayout(footer_pill)
        f_layout.setContentsMargins(6, 0, 6, 0)
        f_layout.setSpacing(4)
        f_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        dot = QLabel("●")
        dot.setStyleSheet("color: #10b981; font-size: 10px;")
        f_layout.addWidget(dot)

        port_lbl = QLabel("8000")
        port_lbl.setStyleSheet(
            "color: #475569; font-size: 11px; font-weight: 700; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;"
        )
        f_layout.addWidget(port_lbl)

        layout.addWidget(footer_pill, alignment=Qt.AlignmentFlag.AlignCenter)

    def paintEvent(self, event):
        # 绘制纯白底色与右边缘极细浅灰分割线
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())

        # 纯净白底背景
        painter.fillRect(QRectF(0, 0, w, h), QColor("#ffffff"))

        # 右边缘极细浅灰分割线
        painter.setPen(QPen(QColor("#e2e8f0"), 1.0))
        painter.drawLine(QPointF(w - 1.0, 0), QPointF(w - 1.0, h))

    def _on_item_clicked(self, index: int):
        self.current_index = index
        for item in self.items:
            item.set_active(item.index == index)
        self.page_changed.emit(index)


class MainWindow(QMainWindow):
    """原生 Windows 独立桌面端主窗体"""

    def __init__(self):
        super().__init__()
        # 强制切换至 Fusion 渲染引擎、安装全应用圆角半透明悬浮提示，并校正 QToolTip 兜低调色板
        app_inst = QApplication.instance()
        if isinstance(app_inst, QApplication):
            if app_inst.style().objectName().lower() != "fusion":
                app_inst.setStyle("Fusion")
            tip_pal = QToolTip.palette()
            tip_pal.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
            tip_pal.setColor(QPalette.ColorRole.ToolTipText, QColor("#0f172a"))
            QToolTip.setPalette(tip_pal)
            install_modern_tooltips(app_inst)
        # 优化主窗口标题：简洁大气、专业高端
        self.setWindowTitle("三条 IM 自动化测试控制台")

        # 绑定专属高清品牌窗口图标 (优先选择 Windows 原生多分辨率 .ico 格式)
        base_dir = getattr(sys, '_MEIPASS', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        icon_candidates = [
            os.path.join(base_dir, "desktop_app", "resources", "app_icon.ico"),
            os.path.join(base_dir, "resources", "app_icon.ico"),
            os.path.join(os.path.dirname(__file__), "..", "resources", "app_icon.ico"),
            os.path.join(base_dir, "desktop_app", "resources", "app_icon.png"),
            os.path.join(base_dir, "resources", "app_icon.png"),
            os.path.join(os.path.dirname(__file__), "..", "resources", "app_icon.png"),
            os.path.join(base_dir, "desktop_app", "resources", "sant_logo_hd.png"),
        ]
        self._app_ico_path = None
        for ic_p in icon_candidates:
            if os.path.exists(ic_p):
                self.setWindowIcon(QIcon(ic_p))
                self._app_ico_path = ic_p
                break

        # 恢复窗口尺寸与位置记忆
        width = desktop_config.get("window", "width", 1440)
        height = desktop_config.get("window", "height", 920)
        self.resize(int(width), int(height))

        # 精准恢复非最大化状态下的窗口坐标位置 (x, y)，同时防止沉底/越界坐标导致窗口掉在屏幕边缘
        x = desktop_config.get("window", "x", None)
        y = desktop_config.get("window", "y", None)
        if x is not None and y is not None:
            try:
                from PyQt6.QtGui import QGuiApplication
                screens = QGuiApplication.screens()
                ix, iy = int(x), int(y)
                matched_screen = next((s for s in screens if s.geometry().contains(ix, iy)), None)
                if matched_screen is not None:
                    avail = matched_screen.availableGeometry()
                    if (
                        iy >= avail.top()
                        and iy + self.height() <= avail.bottom() + 40
                        and ix >= avail.left() - 40
                        and ix <= avail.right() - 260
                    ):
                        self.move(ix, iy)
                    else:
                        cx = avail.x() + max(0, (avail.width() - self.width()) // 2)
                        cy = avail.y() + max(0, (avail.height() - self.height()) // 2)
                        self.move(cx, cy)
            except Exception:
                pass

        self._start_maximized = bool(desktop_config.get("window", "maximized", False))
        self._pending_page_index: int = 0
        self._page_last_refresh_ts: Dict[int, float] = {}
        self._page_refresh_timer = QTimer(self)
        self._page_refresh_timer.setSingleShot(True)
        self._page_refresh_timer.timeout.connect(self._dispatch_page_refresh)
        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. 纯白高雅主侧边栏导航 (严格对齐图 2 与白色底色)
        self.sidebar = ModernSidebar(self)
        self.sidebar.page_changed.connect(self._switch_page)
        root_layout.addWidget(self.sidebar)

        # 2. 右侧主体工作区 (Platform Workspace)，纯白底色且严禁裸属性级联污染子控件
        self.stacked_widget = QStackedWidget()
        self.stacked_widget.setObjectName("mainWorkspaceStack")
        self.stacked_widget.setStyleSheet("QStackedWidget#mainWorkspaceStack { background-color: #ffffff; }")

        self.page_mobile = MobilePage()
        self.page_web = WebPage()
        self.page_api = ApiPage()
        self.page_devices = DevicesPage()
        self.page_reports = ReportsPage()
        self.page_inspector = InspectorPage()
        self.page_ai = AiPage()
        self.page_reports.ai_analyze_requested.connect(self._open_ai_report_analysis)

        self.stacked_widget.addWidget(self.page_mobile)     # index 0
        self.stacked_widget.addWidget(self.page_web)        # index 1
        self.stacked_widget.addWidget(self.page_api)        # index 2
        self.stacked_widget.addWidget(self.page_devices)    # index 3
        self.stacked_widget.addWidget(self.page_reports)    # index 4
        self.stacked_widget.addWidget(self.page_inspector)  # index 5
        self.stacked_widget.addWidget(self.page_ai)         # index 6

        root_layout.addWidget(self.stacked_widget, stretch=1)

        # 3. 注册全局热键：F5 (全量热同步与刷新) / Ctrl+R (0.3秒极速热重启应用，全局唯一接管不与子页面冲突)
        self._shortcut_f5 = QShortcut(QKeySequence("F5"), self)
        self._shortcut_f5.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self._shortcut_f5.activated.connect(self._on_hotkey_f5)

        self._shortcut_ctrl_r = QShortcut(QKeySequence("Ctrl+R"), self)
        self._shortcut_ctrl_r.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self._shortcut_ctrl_r.activated.connect(self._on_hotkey_restart)

    def _on_hotkey_f5(self):
        """F5 快捷键：触发当前页与全量测试用例实时热同步"""
        if hasattr(self, "page_mobile") and hasattr(self.page_mobile, "_trigger_live_sync"):
            self.page_mobile._trigger_live_sync()
        if hasattr(self, "page_devices") and hasattr(self.page_devices, "refresh_devices"):
            self.page_devices.refresh_devices()

    def _on_hotkey_restart(self):
        """Ctrl+R 快捷键：极速热重启当前桌面应用进程 (0.3 秒无缝重载全量 UI 源码)"""
        try:
            import ctypes
            from PyQt6.QtCore import QProcess
            from PyQt6.QtWidgets import QApplication
            if hasattr(self, "page_mobile") and hasattr(self.page_mobile, "save_layout_state"):
                self.page_mobile.save_layout_state()
            if hasattr(self, "page_inspector") and getattr(self.page_inspector, "inspector", None) is not None:
                try:
                    self.page_inspector.inspector.stop_screencast()
                except Exception:
                    pass
            if hasattr(self, "page_ai") and hasattr(self.page_ai, "shutdown"):
                try:
                    self.page_ai.shutdown()
                except Exception:
                    pass
            desktop_config.save()

            # 1. 显式释放并关闭当前进程持有的单实例互斥锁句柄
            import desktop_app.main as main_mod
            if getattr(main_mod, "_MUTEX_HANDLE", None) and sys.platform == "win32":
                try:
                    ctypes.windll.kernel32.CloseHandle(main_mod._MUTEX_HANDLE)
                    main_mod._MUTEX_HANDLE = None
                except Exception:
                    pass

            # 2. 构造干净的命令行参数，附带旧 PID 便于新进程优雅等待握手
            is_frozen = getattr(sys, "frozen", False)
            if is_frozen:
                program = sys.executable
                raw_args = sys.argv[1:]
            else:
                program = sys.executable
                raw_args = sys.argv

            restart_args = [arg for arg in raw_args if not arg.startswith("--restart-from-pid=")]
            restart_args.append(f"--restart-from-pid={os.getpid()}")

            # 3. 独立拉起新进程并退出当前应用
            from desktop_app.core.operation_logger import log_user_op
            log_user_op("主控制台", "热重启应用", f"program={os.path.basename(str(program))}")
            QProcess.startDetached(program, restart_args)
            QApplication.quit()
        except Exception:
            pass

    def _switch_page(self, index: int):
        prev_index = self.stacked_widget.currentIndex()
        if index == prev_index:
            return

        _page_names = {
            0: "移动端自动化",
            1: "Web自动化",
            2: "接口自动化",
            3: "设备中心",
            4: "测试报告",
            5: "UI审查器",
            6: "AI助手",
        }
        from desktop_app.core.operation_logger import log_user_op
        log_user_op("主控制台", "切换页面", f"{index}:{_page_names.get(index, '未知页')}")

        if prev_index == 5 and hasattr(self.page_inspector, "on_page_deactivated"):
            try:
                self.page_inspector.on_page_deactivated()
            except Exception:
                pass

        # 界面切换永远 0 阻塞即时完成，后台数据刷新统一由 150ms 防抖异步派发
        self.stacked_widget.setCurrentIndex(index)
        self._pending_page_index = index
        self._page_refresh_timer.start(150)

    def _dispatch_page_refresh(self) -> None:
        """切页防抖落地：仅对最终停留的板块异步刷新数据，3 秒冷却内不重复扫硬件与磁盘"""
        index = self._pending_page_index
        if index != self.stacked_widget.currentIndex():
            return

        now = time.monotonic()
        last_ts = self._page_last_refresh_ts.get(index, 0.0)
        # UI 审查器首次激活必须立即挂载实例，其余刷新遵循 3 秒冷却防频繁重扫
        if index == 5:
            if hasattr(self.page_inspector, "on_page_activated"):
                if not getattr(self.page_inspector, "is_loaded", False) or (now - last_ts >= 3.0):
                    self._page_last_refresh_ts[index] = now
                    self.page_inspector.on_page_activated()
            return

        if (now - last_ts) < 3.0:
            return
        self._page_last_refresh_ts[index] = now

        if index == 0:
            if hasattr(self.page_mobile, "top_status_pill"):
                pill = self.page_mobile.top_status_pill
                if hasattr(pill, "refresh_all_async"):
                    pill.refresh_all_async(broadcast=True)
                else:
                    pill.refresh_all()
            elif hasattr(self.page_mobile, "_refresh_report_pill_count"):
                self.page_mobile._refresh_report_pill_count()
        elif index == 3:
            if hasattr(self.page_devices, "refresh_devices_async"):
                self.page_devices.refresh_devices_async(show_toast=False)
            elif hasattr(self.page_devices, "refresh_devices"):
                self.page_devices.refresh_devices(show_toast=False)
        elif index == 4:
            if hasattr(self.page_reports, "top_status_pill"):
                pill = self.page_reports.top_status_pill
                if hasattr(pill, "refresh_all_async"):
                    pill.refresh_all_async(broadcast=True)
                else:
                    pill.refresh_all()
            if hasattr(self.page_reports, "refresh_reports"):
                self.page_reports.refresh_reports(force=False)
        elif index == 6:
            if hasattr(self.page_ai, "top_status_pill"):
                pill = self.page_ai.top_status_pill
                if hasattr(pill, "refresh_all_async"):
                    pill.refresh_all_async(broadcast=False)
            if hasattr(self.page_ai, "refresh_reports_async"):
                self.page_ai.refresh_reports_async()

    def _open_ai_report_analysis(self, task_data: Dict[str, object]) -> None:
        """从报告中心一键跳转至 AI 助手失败报告分析页并自动定位该批次报告"""
        self.sidebar._on_item_clicked(6)
        if hasattr(self, "page_ai") and hasattr(self.page_ai, "open_report_for_analysis"):
            self.page_ai.open_report_for_analysis(dict(task_data), auto_batch=False)

    def show(self) -> None:
        """上屏前一步写入最大化状态，避免先按普通尺寸弹出再二次跳变"""
        if getattr(self, "_start_maximized", False):
            self._start_maximized = False
            self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)
        super().show()

    def showEvent(self, event):
        super().showEvent(event)
        # Windows 原生任务栏图标强化注入 (确保任务栏 100% 呈现专属高清图标)
        if sys.platform == "win32" and getattr(self, "_app_ico_path", None) and self._app_ico_path.endswith(".ico"):
            try:
                import ctypes
                user32 = ctypes.windll.user32
                WM_SETICON = 0x0080
                ICON_SMALL = 0
                ICON_BIG = 1
                IMAGE_ICON = 1
                LR_LOADFROMFILE = 0x00000010
                LR_DEFAULTSIZE = 0x00000040

                h_icon_big = user32.LoadImageW(
                    None, self._app_ico_path, IMAGE_ICON,
                    0, 0, LR_LOADFROMFILE | LR_DEFAULTSIZE
                )
                h_icon_small = user32.LoadImageW(
                    None, self._app_ico_path, IMAGE_ICON,
                    16, 16, LR_LOADFROMFILE
                )
                hwnd = int(self.winId())
                if h_icon_big:
                    user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_icon_big)
                if h_icon_small:
                    user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_icon_small)
            except Exception:
                pass

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            page_insp = getattr(self, "page_inspector", None)
            insp = getattr(page_insp, "inspector", None)
            dlg = getattr(insp, "search_dialog", None)
            if page_insp is not None and not getattr(page_insp, "is_undocked", False) and dlg is not None and dlg.isVisible():
                dlg.sync_owner_minimized(self.isMinimized())

    def closeEvent(self, event):
        from desktop_app.core.operation_logger import log_user_op
        log_user_op("主控制台", "关闭主窗口")
        is_max = self.isMaximized()
        desktop_config.set("window", "maximized", is_max)
        if is_max:
            # 当窗口当前为最大化状态时，通过 normalGeometry 记录最大化前的常规位置与尺寸
            norm = self.normalGeometry()
            desktop_config.set("window", "x", norm.x())
            desktop_config.set("window", "y", norm.y())
            desktop_config.set("window", "width", norm.width())
            desktop_config.set("window", "height", norm.height())
        else:
            # 常规窗口状态直接记录当前左上角坐标与大小
            desktop_config.set("window", "x", self.x())
            desktop_config.set("window", "y", self.y())
            desktop_config.set("window", "width", self.width())
            desktop_config.set("window", "height", self.height())

        # 触发移动端控制台等子页面的分割器与布局记忆持久化
        if hasattr(self, "page_mobile") and hasattr(self.page_mobile, "save_layout_state"):
            self.page_mobile.save_layout_state()

        desktop_config.save()

        # 主窗口关闭前主动回收内嵌子页面的后台 QThread，避免退出瞬间触发 Qt6 0xc0000409 强退
        insp = getattr(getattr(self, "page_inspector", None), "inspector", None)
        if insp is not None and hasattr(insp, "shutdown"):
            try:
                insp.shutdown()
            except Exception:
                pass

        api_pg = getattr(self, "page_api", None)
        if api_pg is not None and hasattr(api_pg, "shutdown"):
            try:
                api_pg.shutdown()
            except Exception:
                pass

        ai_pg = getattr(self, "page_ai", None)
        if ai_pg is not None and hasattr(ai_pg, "shutdown"):
            try:
                ai_pg.shutdown()
            except Exception:
                pass

        pm = getattr(self, "page_mobile", None)
        if pm is not None:
            if hasattr(pm, "_cancel_live_sync"):
                try:
                    pm._cancel_live_sync()
                except Exception:
                    pass
            for attr in (
                "worker", "_env_installer_thread", "_wda_thread",
                "_svc_action_thread", "_svc_probe_thread",
                "_sync_thread", "_top_refresh_dev_thread",
            ):
                th = getattr(pm, attr, None)
                if th is not None:
                    try:
                        if th.isRunning():
                            if hasattr(th, "stop"):
                                th.stop()
                            else:
                                th.quit()
                            th.wait(1500)
                    except Exception:
                        pass

        # 回收设备页、报告页及各页顶栏异步刷新线程
        for page_obj in (
            getattr(self, "page_mobile", None),
            getattr(self, "page_web", None),
            getattr(self, "page_api", None),
            getattr(self, "page_devices", None),
            getattr(self, "page_reports", None),
            getattr(self, "page_ai", None),
        ):
            if page_obj is None:
                continue
            for th in (
                getattr(page_obj, "_scan_thread", None),
                getattr(getattr(page_obj, "top_status_pill", None), "_refresh_thread", None),
            ):
                if th is not None:
                    try:
                        if th.isRunning():
                            th.quit()
                            th.wait(1200)
                    except Exception:
                        pass

        # 主窗口关闭时，确保彻底清理所有残留顶层窗口 (如未退出的启动闪屏、浮动模态等)
        from PyQt6.QtWidgets import QApplication
        for widget in QApplication.topLevelWidgets():
            if widget is not self:
                try:
                    widget.close()
                    widget.deleteLater()
                except Exception:
                    pass

        super().closeEvent(event)
