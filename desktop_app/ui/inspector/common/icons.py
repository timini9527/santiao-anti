# -*- coding: utf-8 -*-
"""
UI 审查器通用图标引擎与 DOM 标签配色中心：
1. 多分辨率矢量级 Retina 应用图标生成 (create_modern_app_icon)；
2. 本地 SVG / PNG 与网络 URL 图标加载缓存 (get_tech_icon / import_network_icon)；
3. DOM 元素标签低饱和度语义配色方案 (get_dom_tag_color)。
"""
import logging
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap

try:
    from PyQt6.QtSvg import QSvgRenderer

    _HAS_QTSVG = True
except (ImportError, ModuleNotFoundError):
    QSvgRenderer = None
    _HAS_QTSVG = False

from desktop_app.core.path_resolver import SmartPathResolver
from desktop_app.core.paths import WRITABLE_ROOT

logger = logging.getLogger("Inspector")


def create_modern_app_icon() -> QIcon:
    """
    获取审查器应用窗口图标：优先使用应用内置官方图标，缺失时以官方 Lucide 矢量图标兜底。
    """
    local_custom_candidates = [
        SmartPathResolver.get_asset_path("desktop_app/resources/app_icon.png"),
        SmartPathResolver.get_asset_path("desktop_app/assets/icons/app_logo.svg"),
        SmartPathResolver.get_asset_path("desktop_app/assets/icons/app_logo.png"),
    ]
    for cand in local_custom_candidates:
        if cand and os.path.exists(cand):
            custom_icon = QIcon(cand)
            if not custom_icon.isNull():
                return custom_icon

    return get_tech_icon("target", "#2563eb", size=32)


def _resolve_local_icon_dir() -> str:
    """解析本地图标目录：优先定位内置资产目录，无写权限（只读安装卷）时回退至可写工作区目录。"""
    builtin_dir = SmartPathResolver.get_asset_path("desktop_app/assets/icons")
    default_dir = os.path.normpath(
        os.path.join(SmartPathResolver.get_project_root(), "desktop_app", "assets", "icons")
    )
    fallback_dir = os.path.normpath(os.path.join(WRITABLE_ROOT, "logs", "inspector_icons"))

    if builtin_dir and os.path.isdir(builtin_dir):
        if SmartPathResolver.is_packaged_internal_root(builtin_dir):
            return builtin_dir
        try:
            probe = os.path.join(builtin_dir, ".icon_probe")
            with open(probe, "w", encoding="utf-8") as _f:
                _f.write("ok")
            os.remove(probe)
            return builtin_dir
        except Exception:
            if any(fn.endswith(".svg") for fn in os.listdir(builtin_dir)):
                return builtin_dir

    for cand in (default_dir, fallback_dir):
        try:
            os.makedirs(cand, exist_ok=True)
            probe = os.path.join(cand, ".icon_probe")
            with open(probe, "w", encoding="utf-8") as _f:
                _f.write("ok")
            os.remove(probe)
            return cand
        except Exception:
            continue

    return builtin_dir or fallback_dir


LOCAL_ICON_DIR: str = _resolve_local_icon_dir()

_OFFICIAL_SVG_TEMPLATES: Dict[str, str] = {
    "refresh": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><path d="M3 12a9 9 0 0 1 9-9a9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5m5 4a9 9 0 0 1-9 9a9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></g></svg>""",
    "target": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M22 12h-4M6 12H2m10-6V2m0 20v-4"/></g></svg>""",
    "tap": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14 4.1L12 6M5.1 8l-2.9-.8M6 12l-1.9 2M7.2 2.2L8 5.1m1.037 4.59a.498.498 0 0 1 .653-.653l11 4.5a.5.5 0 0 1-.074.949l-4.349 1.041a1 1 0 0 0-.74.739l-1.04 4.35a.5.5 0 0 1-.95.074z"/></svg>""",
    "search": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><path d="m21 21l-4.34-4.34"/><circle cx="11" cy="11" r="8"/></g></svg>""",
    "cast": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><path d="M15.033 9.44a.647.647 0 0 1 0 1.12l-4.065 2.352a.645.645 0 0 1-.968-.56V7.648a.645.645 0 0 1 .967-.56zM12 17v4m-4 0h8"/><rect width="20" height="14" x="2" y="3" rx="2"/></g></svg>""",
    "sync": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 3L4 7l4 4M4 7h16m-4 14l4-4l-4-4m4 4H4"/></svg>""",
    "copy": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><rect width="14" height="14" x="8" y="8" rx="2" ry="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/></g></svg>""",
    "save": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><g fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"><path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7M7 3v4a1 1 0 0 0 1 1h7"/></g></svg>""",
    "expand": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="m7 15l5 5l5-5M7 9l5-5l5 5"/></svg>""",
    "collapse": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="m7 20l5-5l5 5M7 4l5 5l5-5"/></svg>""",
    "send": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.03 15.76a3 3 0 0 0-1.8-1.8l-5.71-2.08a1 1 0 0 1 .1-1.8l17-7a1 1 0 0 1 1.3 1.3l-7 17a1 1 0 0 1-1.86-.04zM20.7 3.3L9.34 14.66"/></svg>""",
    "clear": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 11v6m4-6v6m5-11v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>""",
    "play": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"/></svg>""",
    "stop": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" rx="2"/></svg>""",
    "check": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M20 6L9 17l-5-5"/></svg>""",
    "spinner": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 2v4m4.2 1.8l2.9-2.9M18 12h4m-5.8 4.2l2.9 2.9M12 18v4m-7.1-2.9l2.9-2.9M2 12h4M4.9 4.9l2.9 2.9"/></svg>""",
    "loader": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 2v4m4.2 1.8l2.9-2.9M18 12h4m-5.8 4.2l2.9 2.9M12 18v4m-7.1-2.9l2.9-2.9M2 12h4M4.9 4.9l2.9 2.9"/></svg>""",
    "chevron_up": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="m18 15l-6-6l-6 6"/></svg>""",
    "chevron_down": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="m6 9l6 6l6-6"/></svg>""",
    "x": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><path fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M18 6L6 18M6 6l12 12"/></svg>""",
}

# 仅在源码开发态/可写目录缺失本地图标时补齐落盘，绝不向只读打包安装目录写入文件
if not SmartPathResolver.is_packaged_internal_root(LOCAL_ICON_DIR):
    for _icon_name, _raw_svg in _OFFICIAL_SVG_TEMPLATES.items():
        _svg_file = os.path.join(LOCAL_ICON_DIR, f"{_icon_name}.svg")
        if not os.path.exists(_svg_file):
            try:
                with open(_svg_file, "w", encoding="utf-8") as _f:
                    _f.write(_raw_svg.replace("{color}", "currentColor"))
            except Exception:
                pass


def import_network_icon(url: str, save_name: str = "") -> Optional[str]:
    """从网络 URL 下载图标并缓存到本地可写图标目录"""
    try:
        if not save_name:
            parsed = urllib.parse.urlparse(url)
            save_name = os.path.basename(parsed.path) or f"icon_{int(time.time())}.svg"
        if not save_name.endswith((".svg", ".png", ".jpg", ".webp")):
            save_name += ".svg"
        save_dir = (
            os.path.normpath(os.path.join(WRITABLE_ROOT, "logs", "inspector_icons"))
            if SmartPathResolver.is_packaged_internal_root(LOCAL_ICON_DIR)
            else LOCAL_ICON_DIR
        )
        os.makedirs(save_dir, exist_ok=True)
        dest_path = os.path.join(save_dir, save_name)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            data = resp.read()
            with open(dest_path, "wb") as f:
                f.write(data)
        return dest_path
    except Exception as e:
        logger.warning(f"下载网络图标失败: {url}, 异常: {e}")
        return None


_TECH_ICON_CACHE: Dict[Tuple[str, str, int, int], QIcon] = {}
_SVG_SOURCE_CACHE: Dict[str, str] = {}

_ICON_NAME_ALIASES: Dict[str, str] = {
    "reload": "refresh",
    "select": "target",
    "inspect": "target",
    "pointer": "tap",
    "touch": "tap",
    "find": "search",
    "screen": "cast",
    "live": "cast",
    "lightning": "sync",
    "clone": "copy",
    "export": "save",
    "plus": "expand",
    "minus": "collapse",
    "trash": "clear",
    "clean": "clear",
    "loading": "spinner",
    "spin": "spinner",
    "loader": "spinner",
}


def _resolve_svg_search_dirs() -> List[Path]:
    """按热重载优先级返回图标检索目录（源码目录优先，打包内置目录兜底）"""
    dirs: List[Path] = []
    app_root = Path(__file__).resolve().parents[3]
    for rel in (("assets", "icons"), ("resources", "ui_icons")):
        cand = app_root.joinpath(*rel)
        if cand.is_dir():
            dirs.append(cand)
    local_dir = Path(LOCAL_ICON_DIR)
    if local_dir.is_dir() and local_dir not in dirs:
        dirs.append(local_dir)
    return dirs


def _load_svg_source(name: str, alias: str) -> str:
    """加载官方 Lucide SVG 源码（优先本地文件，兜底内置模板）"""
    cache_key = f"{name}:{alias}"
    cached = _SVG_SOURCE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    svg_content = ""
    candidates = [name] if name == alias else [name, alias]
    for base_dir in _resolve_svg_search_dirs():
        for cand_name in candidates:
            svg_path = base_dir / f"{cand_name}.svg"
            if svg_path.is_file():
                try:
                    svg_content = svg_path.read_text(encoding="utf-8")
                    break
                except OSError:
                    pass
        if svg_content:
            break

    if not svg_content:
        svg_content = _OFFICIAL_SVG_TEMPLATES.get(alias, "")

    _SVG_SOURCE_CACHE[cache_key] = svg_content
    return svg_content


def _render_svg_pixmap(svg_content: str, color: str, logical_size: int, rot_int: int) -> QPixmap:
    """将 Lucide SVG 以 @2x Retina 居中无畸变渲染为 QPixmap"""
    dpr = 2.0
    px = max(1, int(round(logical_size * dpr)))
    pix = QPixmap(px, px)
    pix.setDevicePixelRatio(dpr)
    pix.fill(Qt.GlobalColor.transparent)

    if not (_HAS_QTSVG and QSvgRenderer is not None and svg_content):
        return pix

    colored_svg = svg_content.replace("{color}", color).replace("currentColor", color)
    renderer = QSvgRenderer(QByteArray(colored_svg.encode("utf-8")))
    if not renderer.isValid():
        return pix

    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    half = float(logical_size) / 2.0
    if rot_int != 0:
        p.translate(half, half)
        p.rotate(float(rot_int))
        p.translate(-half, -half)
    renderer.render(p, QRectF(0.0, 0.0, float(logical_size), float(logical_size)))
    p.end()
    return pix


def get_tech_icon(
    name: str,
    color: str = "#2563eb",
    size: int = 16,
    rotation: float = 0.0,
    keep_color_on_disabled: bool = False,
) -> QIcon:
    """
    官方 Lucide 线性矢量图标加载器（@2x Retina 居中渲染，支持 Normal/Disabled 双态与旋转动画缓存）。
    """
    rot_int = int(round(rotation)) % 360
    keep_dis = bool(keep_color_on_disabled or rot_int != 0 or name in ("spinner", "loader", "loading"))
    cache_key = (name, color.upper(), int(size), rot_int if not keep_dis else (rot_int + 1000))
    cached = _TECH_ICON_CACHE.get(cache_key)
    if cached is not None:
        return cached

    if name.startswith(("http://", "https://")):
        cached_file = import_network_icon(name)
        if cached_file and os.path.exists(cached_file):
            name = os.path.splitext(os.path.basename(cached_file))[0]

    name_alias = _ICON_NAME_ALIASES.get(name, name)
    svg_content = _load_svg_source(name, name_alias)

    if _HAS_QTSVG and QSvgRenderer is not None and svg_content:
        icon = QIcon()
        render_sizes = sorted({14, 16, 20, 24, max(12, int(size))})
        disabled_color = color if keep_dis else ("#CBD5E1" if color.lower() == "#ffffff" else "#94A3B8")
        for s in render_sizes:
            normal_pix = _render_svg_pixmap(svg_content, color, s, rot_int)
            icon.addPixmap(normal_pix, QIcon.Mode.Normal, QIcon.State.Off)
            if disabled_color == color:
                icon.addPixmap(normal_pix, QIcon.Mode.Disabled, QIcon.State.Off)
            else:
                icon.addPixmap(
                    _render_svg_pixmap(svg_content, disabled_color, s, rot_int),
                    QIcon.Mode.Disabled,
                    QIcon.State.Off,
                )
        _TECH_ICON_CACHE[cache_key] = icon
        return icon

    local_png = os.path.join(LOCAL_ICON_DIR, f"{name}.png")
    if os.path.exists(local_png):
        src_pix = QPixmap(local_png)
        icon = QIcon()
        for s in (16, 20, 24, 32):
            pix = QPixmap(s * 2, s * 2)
            pix.setDevicePixelRatio(2.0)
            pix.fill(Qt.GlobalColor.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            if rot_int != 0:
                p.translate(s / 2.0, s / 2.0)
                p.rotate(float(rot_int))
                p.translate(-s / 2.0, -s / 2.0)
            p.drawPixmap(0, 0, s, s, src_pix)
            p.end()
            icon.addPixmap(pix)
        _TECH_ICON_CACHE[cache_key] = icon
        return icon

    icon = QIcon()
    _TECH_ICON_CACHE[cache_key] = icon
    return icon


def get_dom_tag_color(c_type: str) -> Dict[str, Any]:
    """
    统一 DOM 元素标签低饱和度语义配色方案（兼容鸿蒙/安卓/iOS 原生与 WebView 节点）。
    """
    ct = (c_type or "").strip()

    if ct in (
        "Text", "Span", "StaticText", "label", "TextClock", "Marquee",
        "XCUIElementTypeStaticText", "staticText", "labelText", "heading",
    ):
        return {
            "bg": "#fef3c7",
            "border": "#d97706",
            "text": "#78350f",
            "box_border": "#d97706",
            "box_bg": QColor(217, 119, 6, 35),
        }

    if ct in (
        "Button", "Toggle", "Checkbox", "Radio", "Switch", "LoadingProgress",
        "Select", "MenuItem", "XCUIElementTypeButton", "button", "link",
        "checkBox", "radioButton",
    ):
        return {
            "bg": "#e0f2fe",
            "border": "#0284c7",
            "text": "#075985",
            "box_border": "#0284c7",
            "box_bg": QColor(2, 132, 199, 35),
        }

    if ct in (
        "TextInput", "TextArea", "Search", "SearchField", "RichEditor",
        "RichEditorContent", "TextField", "EditText", "XCUIElementTypeTextField",
        "XCUIElementTypeSecureTextField", "textField", "searchBox",
    ):
        return {
            "bg": "#dcfce7",
            "border": "#16a34a",
            "text": "#14532d",
            "box_border": "#16a34a",
            "box_bg": QColor(22, 163, 74, 35),
        }

    if ct in (
        "Image", "QRCode", "Icon", "SymbolGlyph", "Badge", "Video", "ImageView",
        "Divider", "XCUIElementTypeImage", "XCUIElementTypeIcon", "image",
    ):
        return {
            "bg": "#ffe4e6",
            "border": "#e11d48",
            "text": "#881337",
            "box_border": "#e11d48",
            "box_bg": QColor(225, 29, 72, 35),
        }

    if ct in (
        "List", "ListItem", "Scroll", "Refresh", "Swiper", "Grid", "GridItem",
        "XCUIElementTypeScrollView",
    ):
        return {
            "bg": "#ede9fe",
            "border": "#7c3aed",
            "text": "#581c87",
            "box_border": "#7c3aed",
            "box_bg": QColor(124, 58, 237, 35),
        }

    if ct in (
        "Column", "Row", "Stack", "Flex", "RelativeContainer", "ViewGroup",
        "FrameLayout", "LinearLayout", "RelativeLayout", "XCUIElementTypeOther",
        "genericContainer", "rootWebArea", "Web",
    ):
        return {
            "bg": "#f1f5f9",
            "border": "#64748b",
            "text": "#334155",
            "box_border": "#64748b",
            "box_bg": QColor(100, 116, 139, 30),
        }

    if ct in (
        "Hierarchy", "root", "Navigation", "NavBar", "NavBarContent",
        "NavigationContent", "NavDestination", "NavDestinationContent",
        "WindowScene", "XCUIElementTypeWindow",
    ):
        return {
            "bg": "#f3e8ff",
            "border": "#9333ea",
            "text": "#6b21a8",
            "box_border": "#9333ea",
            "box_bg": QColor(147, 51, 234, 35),
        }

    return {
        "bg": "#f8fafc",
        "border": "#94a3b8",
        "text": "#1e293b",
        "box_border": "#0284c7",
        "box_bg": QColor(2, 132, 199, 30),
    }
