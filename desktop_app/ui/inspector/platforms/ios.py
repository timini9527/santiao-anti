# -*- coding: utf-8 -*-
"""
iOS 布局解析、WKWebView 可见性自愈、DOM 抓取与截图标准化引擎：
1. 逻辑分辨率提取与 DVT 对齐黑边裁剪 (extract_ios_logical_size / crop_ios_dvt_image / normalize_ios_screenshot_file)；
2. WDA XML/JSON 节点解析与 WKWebView 容器/纯 CSS 控件可见性自愈 (parse_ios_node / parse_ios_json_node / parse_ios_layout)；
3. 多通道 iOS DOM 抓取 (Appium 2.x/1.x 活跃会话 + WDA 会话/根路径/新建会话)；
4. 离线静态截屏兜底 (支持打包态 --internal-pmd3 与 WDA /screenshot)。
"""
import base64
import json
import logging
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtGui import QImage

from desktop_app.ui.inspector.platforms.base import fetch_active_appium_source, parse_bounds_wh
from desktop_app.ui.inspector.platforms.ios_service import IosWdaManager

logger = logging.getLogger("Inspector")

_IOS_WRAPPER_TYPES = frozenset({
    "Other", "XCUIElementTypeOther",
    "WebView", "XCUIElementTypeWebView",
    "ScrollView", "XCUIElementTypeScrollView",
    "CollectionView", "XCUIElementTypeCollectionView",
    "Table", "XCUIElementTypeTable",
    "Cell", "XCUIElementTypeCell",
    "Group", "XCUIElementTypeGroup",
    "NavigationBar", "XCUIElementTypeNavigationBar",
    "TabBar", "XCUIElementTypeTabBar",
    "Toolbar", "XCUIElementTypeToolbar",
    "Sheet", "XCUIElementTypeSheet",
    "Alert", "XCUIElementTypeAlert",
    "Popover", "XCUIElementTypePopover",
    "Keyboard", "XCUIElementTypeKeyboard",
    "Window", "XCUIElementTypeWindow",
    "Application", "XCUIElementTypeApplication",
})


def extract_ios_logical_size(layout_file: str) -> Optional[Tuple[int, int]]:
    """从 iOS WDA 布局文件提取应用原生逻辑点尺寸（如 390x844）"""
    if not layout_file or not os.path.exists(layout_file):
        return None
    try:
        with open(layout_file, "r", encoding="utf-8", errors="ignore") as f_lay:
            head_txt = f_lay.read(8192)
        m_app = re.search(r'<XCUIElementTypeApplication[^>]*width=\\?"(\d+)\\?"[^>]*height=\\?"(\d+)\\?"', head_txt)
        if m_app:
            app_w, app_h = int(m_app.group(1)), int(m_app.group(2))
            if app_w > 100 and app_h > 100:
                return app_w, app_h
        if len(head_txt) >= 8192:
            with open(layout_file, "r", encoding="utf-8", errors="ignore") as f_full:
                full_txt = f_full.read()
        else:
            full_txt = head_txt
        data = json.loads(full_txt)
        val = data.get("value", data) if isinstance(data, dict) else None
        if isinstance(val, dict):
            rect = val.get("rect", {})
            app_w, app_h = int(float(rect.get("width", 0))), int(float(rect.get("height", 0)))
            if app_w > 100 and app_h > 100:
                return app_w, app_h
    except Exception:
        pass
    return None


# 常见 iPhone 真机原生屏幕物理分辨率表（用于无 WDA 逻辑尺寸时精准剥离 DVT 帧缓冲内存对齐黑边）
_KNOWN_IPHONE_PHYSICAL_SIZES: Tuple[Tuple[int, int], ...] = (
    (1170, 2532),  # iPhone 12 / 12 Pro / 13 / 13 Pro / 14 / 16e
    (1179, 2556),  # iPhone 14 Pro / 15 / 15 Pro / 16
    (1206, 2622),  # iPhone 16 Pro / 17 / 17 Pro
    (1284, 2778),  # iPhone 12 Pro Max / 13 Pro Max / 14 Plus
    (1290, 2796),  # iPhone 14 Pro Max / 15 Plus / 15 Pro Max / 16 Plus
    (1320, 2868),  # iPhone 16 Pro Max / 17 Pro Max
    (1125, 2436),  # iPhone X / XS / 11 Pro
    (1242, 2688),  # iPhone XS Max / 11 Pro Max
    (1080, 2340),  # iPhone 12 mini / 13 mini
    (828, 1792),   # iPhone XR / 11
    (750, 1334),   # iPhone 6 / 7 / 8 / SE 2 / SE 3
    (1242, 2208),  # iPhone 6+/7+/8+
)


def _is_dvt_padding_black(img: QImage, real_w: int, real_h: int) -> bool:
    """校验 (real_w, real_h) 右侧/底部多出的区域是否为 DVT 帧缓冲对齐纯黑填充带"""
    w, h = img.width(), img.height()

    def _is_near_black(px: int, py: int) -> bool:
        c = img.pixelColor(px, py)
        return c.red() <= 15 and c.green() <= 15 and c.blue() <= 15

    if w > real_w:
        xs = (real_w, w - 1)
        ys = (real_h // 5, real_h // 2, (real_h * 4) // 5)
        if not all(_is_near_black(x, y) for x in xs for y in ys):
            return False
    if h > real_h:
        xs = (real_w // 5, real_w // 2, (real_w * 4) // 5)
        ys = (real_h, h - 1)
        if not all(_is_near_black(x, y) for x in xs for y in ys):
            return False
    return True


def _detect_dvt_padding_rect(img: QImage) -> Optional[Tuple[int, int]]:
    """无逻辑尺寸时，按已知 iPhone 物理分辨率优先 + <=64px 纯黑边扫描兜底，识别真实有效画面宽高"""
    w, h = img.width(), img.height()
    if w < 300 or h < 300:
        return None

    # 0. 若图像本身已是标准原生分辨率，说明不含 DVT 对齐黑边，直接跳过（防止误裁暗黑模式页面）
    for rw, rh in _KNOWN_IPHONE_PHYSICAL_SIZES:
        if (w, h) == (rw, rh) or (w, h) == (rh, rw):
            return None

    # 1. 优先匹配标准 iPhone 物理分辨率（支持竖屏与横屏，即使暗黑模式页面也能 100% 精准裁剪）
    max_pad = 64
    for rw, rh in _KNOWN_IPHONE_PHYSICAL_SIZES:
        for cand_w, cand_h in ((rw, rh), (rh, rw)):
            dw = w - cand_w
            dh = h - cand_h
            if 0 <= dw <= max_pad and 0 <= dh <= max_pad and (dw > 0 or dh > 0):
                if _is_dvt_padding_black(img, cand_w, cand_h):
                    return cand_w, cand_h

    # 2. 通用兜底：仅扫描右侧/底部最多 64px 的连续纯黑填充带（若超过 64px 仍全黑则判定为暗黑界面，绝不误裁）
    scan_limit = 64

    def _is_near_black(px: int, py: int) -> bool:
        c = img.pixelColor(px, py)
        return c.red() <= 15 and c.green() <= 15 and c.blue() <= 15

    sample_ys = [max(0, min(h - 1, int(h * r))) for r in (0.15, 0.32, 0.5, 0.68, 0.85)]
    right_pad = 0
    for dx in range(1, min(scan_limit + 2, w)):
        x = w - dx
        if all(_is_near_black(x, y) for y in sample_ys):
            right_pad = dx
        else:
            break
    if right_pad > scan_limit:
        right_pad = 0

    eff_w = w - right_pad
    sample_xs = [max(0, min(eff_w - 1, int(eff_w * r))) for r in (0.15, 0.32, 0.5, 0.68, 0.85)]
    bottom_pad = 0
    for dy in range(1, min(scan_limit + 2, h)):
        y = h - dy
        if all(_is_near_black(x, y) for x in sample_xs):
            bottom_pad = dy
        else:
            break
    if bottom_pad > scan_limit:
        bottom_pad = 0

    if right_pad > 0 or bottom_pad > 0:
        return w - right_pad, h - bottom_pad
    return None


def crop_ios_dvt_image(img: QImage, logical_size: Optional[Tuple[int, int]] = None) -> QImage:
    """裁剪 iOS DVT/CoreDevice 帧缓冲内存对齐产生的右侧/底部纯黑填充区"""
    if img.isNull():
        return img

    if logical_size:
        app_w, app_h = logical_size
        if app_w > 100 and app_h > 100:
            retina = round(min(img.width() / app_w, img.height() / app_h))
            real_w, real_h = app_w * retina, app_h * retina
            if retina in (2, 3) and img.width() >= real_w and img.height() >= real_h:
                if img.width() == real_w and img.height() == real_h:
                    return img
                if _is_dvt_padding_black(img, real_w, real_h):
                    return img.copy(0, 0, real_w, real_h)

    detected = _detect_dvt_padding_rect(img)
    if detected is not None:
        real_w, real_h = detected
        if 0 < real_w <= img.width() and 0 < real_h <= img.height() and (real_w < img.width() or real_h < img.height()):
            return img.copy(0, 0, real_w, real_h)
    return img


def normalize_ios_screenshot_file(img_path: str, layout_file: str = "") -> Optional[Tuple[int, int]]:
    """标准化 iOS 静态截图底图并裁剪 DVT 对齐黑边（无 WDA 布局时自动按物理分辨率兜底），返回应用原生逻辑尺寸"""
    logical_size = extract_ios_logical_size(layout_file) if layout_file else None
    if img_path and os.path.exists(img_path):
        img = QImage(img_path)
        cropped = crop_ios_dvt_image(img, logical_size)
        if not cropped.isNull() and (cropped.width() != img.width() or cropped.height() != img.height()):
            cropped.save(img_path, "PNG")
    return logical_size


def parse_ios_node(elem: ET.Element, scale_x: float = 1.0, scale_y: float = 1.0) -> Dict[str, Any]:
    """将 iOS WDA XML 节点转换为通用 DOM 结构"""
    attrs = elem.attrib.copy()
    tag = elem.tag
    short_type = tag.replace("XCUIElementType", "") if tag.startswith("XCUIElementType") else tag
    c_id = attrs.get("name", "")
    c_text = attrs.get("label", "") or attrs.get("value", "")
    try:
        x = float(attrs.get("x", 0))
        y = float(attrs.get("y", 0))
        w = float(attrs.get("width", 0))
        h = float(attrs.get("height", 0))
        sx = int(round(x * scale_x))
        sy = int(round(y * scale_y))
        sw = int(round(w * scale_x))
        sh = int(round(h * scale_y))
        bounds = f"[{sx},{sy}][{sx + sw},{sy + sh}]"
    except Exception:
        bounds = attrs.get("bounds", "[0,0][0,0]")

    return {
        "attributes": {
            "type": short_type,
            "full_type": tag,
            "id": c_id,
            "text": c_text,
            "bounds": bounds,
            "name": c_id,
            "label": attrs.get("label", ""),
            "value": attrs.get("value", ""),
            "enabled": attrs.get("enabled", "true"),
            "visible": attrs.get("visible", "true"),
        },
        "children": [parse_ios_node(child, scale_x, scale_y) for child in elem],
    }


def parse_ios_json_node(data: Dict[str, Any], scale_x: float = 1.0, scale_y: float = 1.0) -> Dict[str, Any]:
    """将 iOS WDA JSON 节点转换为通用 DOM 结构"""
    if not isinstance(data, dict):
        return {
            "attributes": {"type": "Element", "full_type": "XCUIElementTypeElement", "bounds": "[0,0][0,0]"},
            "children": [],
        }
    raw_type = data.get("type", "Element")
    short_type = raw_type.replace("XCUIElementType", "") if raw_type.startswith("XCUIElementType") else raw_type
    c_id = data.get("name") or data.get("id") or ""
    c_text = data.get("label") or data.get("value") or ""
    rect = data.get("rect", {})
    x = float(rect.get("x", 0))
    y = float(rect.get("y", 0))
    w = float(rect.get("width", 0))
    h = float(rect.get("height", 0))
    sx = int(round(x * scale_x))
    sy = int(round(y * scale_y))
    sw = int(round(w * scale_x))
    sh = int(round(h * scale_y))
    bounds = f"[{sx},{sy}][{sx + sw},{sy + sh}]"

    return {
        "attributes": {
            "type": short_type,
            "full_type": raw_type if raw_type.startswith("XCUIElementType") else f"XCUIElementType{raw_type}",
            "id": c_id,
            "text": c_text,
            "bounds": bounds,
            "name": c_id,
            "label": str(data.get("label", "")),
            "value": str(data.get("value", "")),
            "enabled": str(data.get("enabled", "true")),
            "visible": str(data.get("visible", "true")),
        },
        "children": [
            parse_ios_json_node(child, scale_x, scale_y)
            for child in data.get("children", [])
            if isinstance(child, dict)
        ],
    }


def _promote_webview_css_leaf_widgets(node: Any) -> None:
    """将活跃 iOS WebView 展示容器内实体小尺寸纯 CSS <div> 节点从误报 visible="false" 校正为 visible="true" """
    if not isinstance(node, dict):
        return
    attrs = node.get("attributes")
    if isinstance(attrs, dict):
        node_type = str(attrs.get("type") or attrs.get("full_type") or "")
        raw_vis = str(attrs.get("visible", "")).strip().lower()
        raw_en = str(attrs.get("enabled", "true")).strip().lower()
        left, top, w, h = parse_bounds_wh(str(attrs.get("bounds", "")))
        if (
            node_type in ("Other", "XCUIElementTypeOther")
            and raw_vis in ("false", "0")
            and raw_en not in ("false", "0")
            and left >= 0
            and top >= 0
            and 8 <= w <= 260
            and 8 <= h <= 260
        ):
            attrs["visible"] = "true"
    for ch in node.get("children") or []:
        _promote_webview_css_leaf_widgets(ch)


def heal_ios_container_visibility(node: Any, in_webview: bool = False) -> bool:
    """
    修复 iOS WKWebView / UIKit 纯包装容器误报 visible="false" 导致子树连坐隐藏的问题，
    并校正活跃 WebView 容器下纯 CSS 小控件的可见性误判。
    """
    if not isinstance(node, dict):
        return False
    attrs = node.get("attributes")
    children = node.get("children") or []
    node_type = str(attrs.get("type") or attrs.get("full_type") or "") if isinstance(attrs, dict) else ""
    cur_in_webview = in_webview or node_type in ("WebView", "XCUIElementTypeWebView")

    has_visible_child = False
    has_direct_visible_sibling = False
    for ch in children:
        ch_vis = heal_ios_container_visibility(ch, in_webview=cur_in_webview)
        if ch_vis:
            has_visible_child = True
            if isinstance(ch, dict):
                ch_attrs = ch.get("attributes") or {}
                if str(ch_attrs.get("visible", "")).strip().lower() in ("true", "1"):
                    has_direct_visible_sibling = True

    if cur_in_webview and has_direct_visible_sibling:
        for ch in children:
            if isinstance(ch, dict):
                ch_attrs = ch.get("attributes") or {}
                if str(ch_attrs.get("visible", "")).strip().lower() in ("false", "0"):
                    _promote_webview_css_leaf_widgets(ch)

    if not isinstance(attrs, dict):
        return has_visible_child

    raw_vis = str(attrs.get("visible", "")).strip().lower()
    if raw_vis in ("false", "0") and has_visible_child and node_type in _IOS_WRAPPER_TYPES:
        attrs["visible"] = "true"
        return True

    return raw_vis in ("true", "1") or has_visible_child


def parse_ios_layout(layout_path: str, root_bounds: str) -> Dict[str, Any]:
    """解析 iOS 布局文件 (XML / JSON) 并执行 WKWebView 可见性自愈"""
    try:
        if not layout_path or not os.path.exists(layout_path):
            return {"attributes": {"type": "Screen", "bounds": root_bounds}, "children": []}
        with open(layout_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read().strip()
        if not content:
            return {"attributes": {"type": "Screen", "bounds": root_bounds}, "children": []}

        xml_content = ""
        json_data = None
        if content.startswith("<"):
            xml_content = content
        else:
            try:
                raw_json = json.loads(content)
                val = raw_json.get("value", raw_json)
                if isinstance(val, str) and (
                    "<XCUIElementType" in val or "<AppiumAUT" in val or val.strip().startswith("<")
                ):
                    xml_content = val.strip()
                elif isinstance(val, dict):
                    json_data = val
            except Exception:
                if "<" in content:
                    xml_content = content[content.find("<") :]

        parsed: Optional[Dict[str, Any]] = None
        if xml_content:
            root = ET.fromstring(xml_content)
            app_node = root.find(".//XCUIElementTypeApplication")
            target_node = app_node if app_node is not None else root
            parsed = parse_ios_node(target_node, 1.0, 1.0)
        elif json_data:
            parsed = parse_ios_json_node(json_data, 1.0, 1.0)

        if parsed is not None:
            heal_ios_container_visibility(parsed)
            return parsed
    except Exception as e:
        logger.warning(f"[iOS布局解析] 异常降级: {e}")
    return {"attributes": {"type": "Screen", "bounds": root_bounds}, "children": []}


_WDA_SETTINGS_TTL_SEC = 120.0
_WDA_TUNED_SESSIONS: Dict[Tuple[str, str], float] = {}


def _is_timeout_error(err: BaseException) -> bool:
    """判断是否为网络/WDA 响应超时"""
    if isinstance(err, (TimeoutError, socket.timeout)):
        return True
    reason = getattr(err, "reason", None)
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return True
    return "timed out" in str(err).lower()


def _is_valid_ios_xml(raw_bytes: bytes) -> bool:
    """校验 WDA 返回的原始字节是否为有效 iOS XML 页面源码"""
    return bool(
        raw_bytes
        and len(raw_bytes) > 100
        and (b"<XCUIElementType" in raw_bytes or b"<AppiumAUT" in raw_bytes)
    )


def _resolve_wda_candidates(wda_url: str) -> Tuple[str, ...]:
    """按优先级去重构造待探测 WDA 地址列表"""
    candidates: List[str] = []
    for url in (
        wda_url,
        IosWdaManager._active_wda_url,
        "http://127.0.0.1:8100",
        "http://127.0.0.1:8200",
    ):
        clean = (url or "").strip().rstrip("/")
        if clean and clean not in candidates:
            candidates.append(clean)
    return tuple(candidates)


def _probe_wda_status_and_sid(wda_url: str, timeout: float = 1.2) -> Tuple[bool, str]:
    """
    单次探测 WDA 在线状态并同步提取活跃 sessionId：
    先做 80ms TCP 端口预检（未监听端口瞬间返回），再执行单次 GET /status。
    """
    try:
        parsed = urllib.parse.urlparse(wda_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        with socket.create_connection((host, port), timeout=0.08):
            pass
    except Exception:
        return False, ""

    try:
        st_req = urllib.request.Request(f"{wda_url}/status")
        with urllib.request.urlopen(st_req, timeout=timeout) as st_resp:
            if st_resp.status != 200:
                return False, ""
            raw = st_resp.read().decode("utf-8", errors="ignore")
        st_data = json.loads(raw)
        if not isinstance(st_data, dict):
            return False, ""
        val = st_data.get("value")
        sid = str(
            st_data.get("sessionId")
            or (val.get("sessionId") if isinstance(val, dict) else "")
            or ""
        )
        return True, sid
    except Exception:
        return False, ""


def _post_wda_settings(wda_url: str, target_sid: str, settings: Dict[str, Any], timeout: float = 1.5) -> bool:
    """轻量更新 WDA 会话参数，返回 False 时明确记录 HTTP 状态码与原因，绝不静默吞错"""
    if not wda_url or not target_sid:
        return False
    try:
        req = urllib.request.Request(
            f"{wda_url}/session/{target_sid}/appium/settings",
            data=json.dumps({"settings": settings}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status) == 200
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:200].strip()
        except Exception:
            pass
        logger.warning(f"[iOS DOM抓取] WDA settings 下发被拒绝 (HTTP {e.code}): {err_body or e.reason}")
        return False
    except Exception as e:
        logger.warning(f"[iOS DOM抓取] WDA settings 下发异常: {e}")
        return False


def dump_ios_hierarchy(
    udid: str,
    layout_file: str,
    wda_url: str = "",
    screencast_active: bool = False,
) -> bool:
    """
    iOS 实时 DOM 树多通道抓取引擎：
    1. 通道 1（首选）：直连本地 WDA 8100/8200（单次 /status 复用活跃 session + 合法设置缓存 + 单枪直达防主线程排队堵死，超时后下次自动切极速档）；
    2. 通道 2（兜底）：仅当本地 WDA 不可直连时，探测本地活跃 Appium Server (兼容 Appium 2.x 与 1.x)。
    """
    norm_layout = os.path.normpath(os.path.abspath(layout_file))
    os.makedirs(os.path.dirname(norm_layout), exist_ok=True)
    if os.path.exists(norm_layout):
        try:
            os.remove(norm_layout)
        except Exception:
            pass

    # 通道 1：优先直连 WDA，避免每次抓取先盲扫 5 个 Appium 端口 × 4 路径
    active_wda_url = ""
    sid = ""
    for cand_url in _resolve_wda_candidates(wda_url):
        ok, probed_sid = _probe_wda_status_and_sid(cand_url, timeout=1.2)
        if ok:
            active_wda_url = cand_url
            sid = probed_sid
            IosWdaManager._active_wda_url = cand_url
            break

    if active_wda_url:
        throttled_sid = ""
        now_mono = time.monotonic()
        try:
            # 优先确保拥有带免静止等待参数的轻量 WDA 会话
            if not sid:
                try:
                    init_data = json.dumps({
                        "capabilities": {
                            "alwaysMatch": {
                                "shouldWaitForQuiescence": False,
                                "waitForQuiescence": False,
                                "shouldUseTestManagerForVisibilityDetection": False,
                            },
                            "firstMatch": [{}],
                        }
                    }).encode("utf-8")
                    init_req = urllib.request.Request(
                        f"{active_wda_url}/session",
                        data=init_data,
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(init_req, timeout=4.0) as init_resp:
                        init_res = json.loads(init_resp.read().decode("utf-8", errors="ignore"))
                        sid = str(
                            init_res.get("sessionId")
                            or (init_res.get("value") or {}).get("sessionId")
                            or ""
                        )
                except Exception as e:
                    logger.debug(f"[iOS DOM抓取] 创建轻量 WDA 会话失败，降级根 /source: {e}")

            if sid:
                cache_key = (active_wda_url, sid)
                need_base_tune = (now_mono - _WDA_TUNED_SESSIONS.get(cache_key, 0.0)) >= _WDA_SETTINGS_TTL_SEC
                # 严格只下发真机 WDA 已验证 100% 合法的 settings（禁止混入 capability 级键导致整包 400 拒收）
                # 极速通道已跳过逐节点 visible 碰撞计算，放宽 snapshotMaxChildren 至 500 以防长列表裁掉末尾挂载的侧滑菜单等节点
                base_settings: Dict[str, Any] = {
                    "waitForIdleTimeout": 0,
                    "animationCoolOffTimeout": 0,
                    "useFirstMatch": True,
                    "snapshotMaxDepth": 20,
                    "snapshotMaxChildren": 500,
                    "boundElementsByIndex": True,
                }
                if screencast_active:
                    # 仅在实时投屏活跃时临时限流 MJPEG 并短暂让出快照锁，避免 20fps 视频流与 /source 互锁
                    throttle_payload = dict(base_settings) if need_base_tune else {}
                    throttle_payload["mjpegServerFramerate"] = 1
                    if _post_wda_settings(active_wda_url, sid, throttle_payload, timeout=1.5):
                        throttled_sid = sid
                        if need_base_tune:
                            _WDA_TUNED_SESSIONS[cache_key] = now_mono
                        time.sleep(0.12)
                elif need_base_tune:
                    if _post_wda_settings(active_wda_url, sid, base_settings, timeout=1.5):
                        _WDA_TUNED_SESSIONS[cache_key] = now_mono

                # 默认直走极速通道（跳过耗时的逐节点 visible 碰撞计算，由本地遮挡引擎负责全屏页面栈与屏外过滤；约 0.5s 返回）
                excluded = "accessible,focused,index,traits,enabled,visible"
                req_timeout = 10.0
                src_url = f"{active_wda_url}/session/{sid}/source?format=xml&excluded_attributes={excluded}"
                t_req = time.monotonic()
                try:
                    with urllib.request.urlopen(urllib.request.Request(src_url), timeout=req_timeout) as src_resp:
                        raw_bytes = src_resp.read()
                    if _is_valid_ios_xml(raw_bytes):
                        with open(norm_layout, "wb") as f_out:
                            f_out.write(raw_bytes)
                        elapsed = time.monotonic() - t_req
                        logger.info(
                            f"[iOS DOM抓取] 成功通过 WDA 会话 {sid[:8]} 提取组件树 "
                            f"(极速通道, 大小: {len(raw_bytes)} 字节, 耗时: {elapsed:.2f}s)"
                        )
                        return True
                except Exception as e:
                    if _is_timeout_error(e):
                        _WDA_TUNED_SESSIONS.pop(cache_key, None)
                        logger.warning(
                            f"[iOS DOM抓取] WDA /source 超时 ({req_timeout:.0f}s): {e}，"
                            "已中止本轮以避免堵死 WDA 主线程"
                        )
                        return False
                    logger.warning(f"[iOS DOM抓取] WDA /source 异常，降级尝试无参 XML 接口: {e}")
                    try:
                        fallback_url = f"{active_wda_url}/session/{sid}/source?format=xml"
                        t_fb = time.monotonic()
                        with urllib.request.urlopen(urllib.request.Request(fallback_url), timeout=10.0) as fb_resp:
                            fb_bytes = fb_resp.read()
                        if _is_valid_ios_xml(fb_bytes):
                            with open(norm_layout, "wb") as f_out:
                                f_out.write(fb_bytes)
                            logger.info(
                                f"[iOS DOM抓取] 成功通过 WDA 会话 {sid[:8]} 兼容接口提取组件树 "
                                f"(大小: {len(fb_bytes)} 字节, 耗时: {time.monotonic() - t_fb:.2f}s)"
                            )
                            return True
                    except Exception as fb_err:
                        if _is_timeout_error(fb_err):
                            logger.warning(f"[iOS DOM抓取] WDA 会话兼容接口超时，中止本轮: {fb_err}")
                            return False
                        logger.debug(f"[iOS DOM抓取] WDA 会话兼容接口失败，降级根 /source: {fb_err}")

            # 兜底尝试根 /source（无 session 场景，同样单枪极速直达防堵死）
            root_excluded = "accessible,focused,index,traits,enabled,visible"
            root_timeout = 10.0
            try:
                t_root = time.monotonic()
                req = urllib.request.Request(
                    f"{active_wda_url}/source?format=xml&excluded_attributes={root_excluded}"
                )
                with urllib.request.urlopen(req, timeout=root_timeout) as resp:
                    raw_bytes = resp.read()
                if _is_valid_ios_xml(raw_bytes):
                    with open(norm_layout, "wb") as f_out:
                        f_out.write(raw_bytes)
                    logger.info(
                        f"[iOS DOM抓取] 成功通过 WDA 根 /source 提取组件树 "
                        f"(大小: {len(raw_bytes)} 字节, 耗时: {time.monotonic() - t_root:.2f}s)"
                    )
                    return True
            except Exception as e:
                if _is_timeout_error(e):
                    logger.warning(f"[iOS DOM抓取] WDA 根 /source 超时 ({root_timeout:.0f}s)，中止本轮: {e}")
                    return False
                logger.debug(f"[iOS DOM抓取] WDA 根 /source 失败: {e}")
        finally:
            if throttled_sid:
                # 仅在投屏活跃期间做过降频时异步恢复帧率，避免阻塞主抓取返回路径
                restore_url = active_wda_url
                restore_sid = throttled_sid
                threading.Thread(
                    target=_post_wda_settings,
                    args=(restore_url, restore_sid, {"mjpegServerFramerate": 20}, 1.2),
                    daemon=True,
                ).start()
        return False

    # 通道 2（兜底）：本地 WDA 未直连在线时，探测本地活跃 Appium Server 会话
    hit = fetch_active_appium_source(
        ports=(4724, 4723, 4725, 4726, 4728),
        udid=udid,
        platform_filter="ios",
        source_validator=lambda s: ("<XCUIElementType" in s or "<AppiumAUT" in s),
        source_timeout=4.5,
    )
    if hit is not None:
        xml_str, port, appium_sid = hit
        with open(norm_layout, "w", encoding="utf-8") as f_xml:
            f_xml.write(xml_str)
        logger.info(f"[iOS DOM抓取] 成功命中 Appium 活跃会话 (端口 {port}, Session {appium_sid[:8]})")
        return True

    return False


def capture_ios_fallback_screen(
    udid: str,
    local_png: str,
    allow_dvt_cli: bool = True,
    wda_url: str = "",
) -> bool:
    """iOS 静态截图兜底（支持复用已探测 WDA /screenshot 与打包态内置 --internal-pmd3 DVT 截图）"""
    def _capture_via_wda(target_url: str) -> bool:
        clean_url = (target_url or "").strip().rstrip("/")
        if not clean_url:
            return False
        try:
            req = urllib.request.Request(f"{clean_url}/screenshot")
            with urllib.request.urlopen(req, timeout=4.0) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    b64_img = data.get("value", "")
                    if b64_img:
                        with open(local_png, "wb") as f_out:
                            f_out.write(base64.b64decode(b64_img))
                        return True
        except Exception:
            pass
        return False

    # 调用方已传入活跃 WDA 地址时直接截屏（~0.2s），避免重复探测 /status 或启动耗时的 DVT CLI
    if wda_url and _capture_via_wda(wda_url):
        return True

    if allow_dvt_cli:
        try:
            creationflags = 0x08000000 if sys.platform == "win32" else 0
            if getattr(sys, "frozen", False):
                pmd_cmd = [sys.executable, "--internal-pmd3", "developer", "dvt", "screenshot", local_png]
            else:
                pmd_cmd = ["pymobiledevice3", "developer", "dvt", "screenshot", local_png]
            if udid and not udid.startswith("wda_localhost"):
                pmd_cmd.extend(["--udid", udid])
            subprocess.run(pmd_cmd, timeout=8, capture_output=True, creationflags=creationflags)
            if os.path.exists(local_png) and os.path.getsize(local_png) > 1000:
                return True
        except Exception:
            pass

    if not wda_url:
        probed_url, _ = IosWdaManager.get_wda_url(udid, allow_spawn=False)
        return _capture_via_wda(probed_url or "http://127.0.0.1:8100")
    return False
