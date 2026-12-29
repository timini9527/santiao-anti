# -*- coding: utf-8 -*-
"""
需求文档解析与标准化测试用例导出引擎：
1. 支持导入 .md / .txt / .docx / .pdf 需求文档及多模态原型截图；
2. 构造符合项目 gen-testcases 规范的生成 Prompt；
3. 解析 AI 生成的 8 列 Markdown 用例表格，一键导出 Markdown 或美化格式 Excel (.xlsx)。
"""
from __future__ import annotations

import base64
import csv
import hashlib
from html.parser import HTMLParser
import io
import os
import re
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse
import uuid
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as _xml_escape
import zipfile

STANDARD_COLUMNS = [
    "所属模块",
    "用例编号",
    "场景类型",
    "优先级",
    "用例标题",
    "前置条件",
    "执行步骤",
    "期待结果",
    "实际结果",
]

MAX_REQUIREMENT_CHARS = 24000
MAX_REQUIREMENT_IMAGES: Optional[int] = None

_W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
_V_NS = "urn:schemas-microsoft-com:vml"
_PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"


def get_ai_attachment_cache_dir() -> str:
    """返回可写的 AI 需求附件（文档内嵌图/剪贴板粘贴图）本地缓存目录。"""
    cache_dir = os.path.join(tempfile.gettempdir(), "santiao_ai_attachments")
    os.makedirs(cache_dir, exist_ok=True)
    return cache_dir


def save_image_bytes_to_cache(
    raw_bytes: bytes,
    prefix: str = "img",
    min_edge_px: int = 24,
) -> Optional[str]:
    """校验图片字节并标准化保存为 PNG 缓存文件（按内容哈希去重，自动过滤过小装饰图标）。"""
    if not raw_bytes or len(raw_bytes) < 128:
        return None
    try:
        from PIL import Image

        with Image.open(io.BytesIO(raw_bytes)) as img:
            w, h = img.size
            if w < min_edge_px and h < min_edge_px:
                return None
            out_img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
            buf = io.BytesIO()
            out_img.save(buf, format="PNG", optimize=True)
            png_bytes = buf.getvalue()
    except Exception:
        return None

    digest = hashlib.sha1(png_bytes).hexdigest()[:12]
    safe_prefix = re.sub(r"[^a-zA-Z0-9_\-]", "_", prefix or "img")[:24]
    dst = os.path.join(get_ai_attachment_cache_dir(), f"{safe_prefix}_{digest}.png")
    if not os.path.isfile(dst):
        with open(dst, "wb") as fh:
            fh.write(png_bytes)
    return dst


def format_markdown_table(rows: List[List[str]]) -> str:
    """将二维单元格数组格式化为标准 Markdown 表格。"""
    cleaned: List[List[str]] = []
    for row in rows:
        norm = [
            re.sub(r"\s*\n+\s*", "<br>", (cell or "").strip()).replace("|", "\\|")
            for cell in row
        ]
        if any(norm):
            cleaned.append(norm)
    if not cleaned:
        return ""

    col_cnt = max(len(r) for r in cleaned)
    if col_cnt == 0:
        return ""
    padded = [r + [""] * (col_cnt - len(r)) for r in cleaned]
    lines = [
        "| " + " | ".join(padded[0]) + " |",
        "| " + " | ".join(["---"] * col_cnt) + " |",
    ]
    for r in padded[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def convert_tsv_to_markdown(plain_text: str) -> Optional[str]:
    """检测从 Excel / WPS / 表格工具复制的 Tab 分隔文本，并自动转为 Markdown 表格。"""
    raw_lines = [ln.rstrip("\r") for ln in (plain_text or "").splitlines()]
    non_empty = [ln for ln in raw_lines if ln.strip()]
    if len(non_empty) < 2:
        return None
    tab_lines = [ln for ln in non_empty if "\t" in ln]
    if len(tab_lines) < 2 or len(tab_lines) < int(len(non_empty) * 0.7):
        return None

    rows = [[cell.strip() for cell in ln.split("\t")] for ln in non_empty]
    if max(len(r) for r in rows) < 2:
        return None
    md_tbl = format_markdown_table(rows)
    return md_tbl or None


def _heading_level_from_style(style_val: str) -> int:
    s = (style_val or "").strip().lower()
    if not s:
        return 0
    m = re.match(r"^(?:heading|标题|title)\s*([1-6])$", s)
    if m:
        return int(m.group(1))
    if s in ("1", "2", "3", "4", "5", "6"):
        return int(s)
    return 0


def _read_docx_stdlib(
    file_path: str,
    max_images: Optional[int] = None,
) -> Tuple[str, List[str]]:
    """
    纯 Python 标准库零依赖解析 .docx 文档：
    严格按原文顺序提取标题、正文、标准 Markdown 表格及内嵌原型图片（无需安装 python-docx）。
    """
    extracted_images: List[str] = []
    seen_img_paths: set[str] = set()
    rel_map: Dict[str, str] = {}

    def _can_add_image() -> bool:
        return max_images is None or len(extracted_images) < max_images

    with zipfile.ZipFile(file_path, "r") as zf:
        names_set = set(zf.namelist())
        if "word/document.xml" not in names_set:
            raise RuntimeError("Word 文档结构不完整（缺少 word/document.xml），请确认文件未加密且未损坏。")

        # 1. 解析关系映射表，用于按阅读顺序定位正文/表格内嵌图片
        if "word/_rels/document.xml.rels" in names_set:
            try:
                rels_root = ET.fromstring(zf.read("word/_rels/document.xml.rels"))
                for rel in rels_root.findall(f"{{{_PKG_REL_NS}}}Relationship"):
                    rid = (rel.attrib.get("Id") or "").strip()
                    target = (rel.attrib.get("Target") or "").strip().lstrip("/")
                    if rid and target:
                        if not target.startswith("word/"):
                            target = f"word/{target}"
                        rel_map[rid] = target
            except Exception:
                pass

        def _extract_rel_image(rid: str) -> Optional[int]:
            if not rid or not _can_add_image():
                return None
            zip_target = rel_map.get(rid, "")
            if not zip_target or zip_target not in names_set:
                return None
            ext_img = os.path.splitext(zip_target)[1].lower()
            if ext_img in (".emf", ".wmf", ".svg"):
                return None
            saved = save_image_bytes_to_cache(zf.read(zip_target), prefix="docx", min_edge_px=36)
            if not saved:
                return None
            if saved in seen_img_paths:
                return extracted_images.index(saved) + 1
            seen_img_paths.add(saved)
            extracted_images.append(saved)
            return len(extracted_images)

        def _extract_paragraph(p_elem: ET.Element, in_table: bool = False) -> str:
            parts: List[str] = []
            for node in p_elem.iter():
                tag = node.tag
                if tag == f"{{{_W_NS}}}t" and node.text:
                    parts.append(node.text)
                elif tag == f"{{{_W_NS}}}tab":
                    parts.append(" " if in_table else "\t")
                elif tag in (f"{{{_W_NS}}}br", f"{{{_W_NS}}}cr"):
                    parts.append("\n")
                elif tag == f"{{{_A_NS}}}blip":
                    rid = node.attrib.get(f"{{{_R_NS}}}embed") or node.attrib.get(f"{{{_R_NS}}}link") or ""
                    img_idx = _extract_rel_image(rid)
                    if img_idx is not None:
                        parts.append(f"[原型图 {img_idx}]")
                elif tag == f"{{{_V_NS}}}imagedata":
                    rid = node.attrib.get(f"{{{_R_NS}}}id") or ""
                    img_idx = _extract_rel_image(rid)
                    if img_idx is not None:
                        parts.append(f"[原型图 {img_idx}]")

            text = "".join(parts).strip()
            if not text or in_table:
                return text

            ppr = p_elem.find(f"{{{_W_NS}}}pPr")
            if ppr is not None:
                pstyle = ppr.find(f"{{{_W_NS}}}pStyle")
                if pstyle is not None:
                    lvl = _heading_level_from_style(pstyle.attrib.get(f"{{{_W_NS}}}val", ""))
                    if lvl > 0:
                        return f"{'#' * lvl} {text}"
                if ppr.find(f"{{{_W_NS}}}numPr") is not None:
                    return f"- {text}"
            return text

        def _extract_table(tbl_elem: ET.Element) -> str:
            table_rows: List[List[str]] = []
            for tr in tbl_elem.findall(f"{{{_W_NS}}}tr"):
                row_cells: List[str] = []
                for tc in tr.findall(f"{{{_W_NS}}}tc"):
                    cell_lines: List[str] = []
                    for child in list(tc):
                        if child.tag == f"{{{_W_NS}}}p":
                            p_txt = _extract_paragraph(child, in_table=True)
                            if p_txt:
                                cell_lines.append(p_txt)
                        elif child.tag == f"{{{_W_NS}}}tbl":
                            nested_txt = _extract_table(child)
                            if nested_txt:
                                cell_lines.append(nested_txt.replace("\n", " "))
                    cell_text = "\n".join(cell_lines).strip()
                    row_cells.append(cell_text)
                    tc_pr = tc.find(f"{{{_W_NS}}}tcPr")
                    if tc_pr is not None:
                        grid_span = tc_pr.find(f"{{{_W_NS}}}gridSpan")
                        if grid_span is not None:
                            try:
                                span_n = int(grid_span.attrib.get(f"{{{_W_NS}}}val", "1"))
                                if span_n > 1:
                                    row_cells.extend([""] * (span_n - 1))
                            except ValueError:
                                pass
                if any(row_cells):
                    table_rows.append(row_cells)
            return format_markdown_table(table_rows)

        doc_root = ET.fromstring(zf.read("word/document.xml"))
        body = doc_root.find(f"{{{_W_NS}}}body")
        if body is None:
            return "", []

        blocks: List[str] = []
        for child in list(body):
            if child.tag == f"{{{_W_NS}}}p":
                p_txt = _extract_paragraph(child, in_table=False)
                if p_txt:
                    blocks.append(p_txt)
            elif child.tag == f"{{{_W_NS}}}tbl":
                t_md = _extract_table(child)
                if t_md:
                    blocks.append(t_md)

        # 兜底：若文档含未通过常规 blip 引用的媒体图片，按文件名补充提取
        if _can_add_image():
            media_entries = sorted(
                n for n in names_set
                if n.startswith("word/media/")
                and os.path.splitext(n)[1].lower() in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
            )
            for m_entry in media_entries:
                if not _can_add_image():
                    break
                saved = save_image_bytes_to_cache(zf.read(m_entry), prefix="docx", min_edge_px=36)
                if saved and saved not in seen_img_paths:
                    seen_img_paths.add(saved)
                    extracted_images.append(saved)

    return "\n\n".join(blocks).strip(), extracted_images


def _resolve_clipboard_img_src(src: str) -> Optional[str]:
    """将 HTML 剪贴板中的 data:/file:/http(s) 图片源落盘到本地缓存并返回路径。"""
    s = (src or "").strip()
    if not s:
        return None

    # 1. Base64 Data URL（飞书/Notion/网页富文本常见）
    if s.lower().startswith("data:image/"):
        comma_idx = s.find(",")
        if comma_idx > 0 and ";base64" in s[:comma_idx].lower():
            try:
                raw = base64.b64decode(s[comma_idx + 1:].strip())
                return save_image_bytes_to_cache(raw, prefix="paste_b64", min_edge_px=24)
            except Exception:
                return None
        return None

    # 2. file:// 本地临时图片（Microsoft Word / WPS 复制图文时自动写入临时目录）
    if s.lower().startswith("file://") or os.path.isfile(s):
        local_path = s
        if s.lower().startswith("file://"):
            parsed = urlparse(s)
            path_part = unquote(parsed.path or "")
            if parsed.netloc and parsed.netloc.lower() != "localhost":
                local_path = f"//{parsed.netloc}{path_part}"
            else:
                local_path = path_part
            if sys.platform == "win32" and re.match(r"^/[A-Za-z]:/", local_path):
                local_path = local_path[1:]
        if os.path.isfile(local_path):
            try:
                with open(local_path, "rb") as fh:
                    return save_image_bytes_to_cache(fh.read(), prefix="paste_doc", min_edge_px=24)
            except Exception:
                return None
        return None

    # 3. 公开 HTTP(S) 图片链接（短超时限时拉取，遇鉴权/内网失败静默跳过，绝不卡顿界面）
    if s.lower().startswith(("http://", "https://")):
        try:
            import requests

            with requests.get(s, timeout=(3, 5), stream=True) as resp:
                if resp.status_code != 200:
                    return None
                chunks: List[bytes] = []
                total = 0
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > 10 * 1024 * 1024:
                        return None
                    chunks.append(chunk)
                return save_image_bytes_to_cache(b"".join(chunks), prefix="paste_web", min_edge_px=24)
        except Exception:
            return None
    return None


class _ClipboardHtmlParser(HTMLParser):
    """纯标准库 HTML 转 Markdown + 图片提取器（专用于 Word / 飞书 / 钉钉 / Excel / 网页复制粘贴）。"""

    _SKIP_TAGS = frozenset(("head", "style", "script", "title", "xml", "noscript", "meta", "link"))
    _BLOCK_TAGS = frozenset(("p", "div", "section", "article", "blockquote", "pre", "hr"))

    def __init__(self, max_images: Optional[int] = None) -> None:
        super().__init__(convert_charrefs=True)
        self._max_images = max_images
        self._skip_depth = 0
        self._out: List[str] = []
        self._in_heading = 0
        self._in_table = 0
        self._table_rows: List[List[str]] = []
        self._cur_row: Optional[List[str]] = None
        self._cur_cell_parts: Optional[List[str]] = None
        self._cur_cell_colspan = 1
        self.has_table = False
        self.images: List[str] = []
        self._seen_images: set[str] = set()

    def _emit_text(self, text: str) -> None:
        if not text:
            return
        if self._cur_cell_parts is not None:
            self._cur_cell_parts.append(text)
        else:
            self._out.append(text)

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t == "table":
            if self._in_table == 0:
                self._table_rows = []
                self._out.append("\n\n")
            self._in_table += 1
            self.has_table = True
            return

        if t == "tr" and self._in_table > 0:
            self._cur_row = []
            return

        if t in ("td", "th") and self._in_table > 0:
            if self._cur_row is None:
                self._cur_row = []
            self._cur_cell_parts = []
            try:
                self._cur_cell_colspan = max(1, int(attr_map.get("colspan") or "1"))
            except ValueError:
                self._cur_cell_colspan = 1
            return

        if t == "br":
            self._emit_text("\n")
            return

        if t == "img":
            if self._max_images is None or len(self.images) < self._max_images:
                src = attr_map.get("src") or attr_map.get("data-src") or ""
                saved = _resolve_clipboard_img_src(src)
                if saved:
                    if saved in self._seen_images:
                        img_idx = self.images.index(saved) + 1
                    else:
                        self._seen_images.add(saved)
                        self.images.append(saved)
                        img_idx = len(self.images)
                    self._emit_text(f"[原型图 {img_idx}]")
            return

        if self._cur_cell_parts is not None:
            if t in ("p", "div", "li") and self._cur_cell_parts and not self._cur_cell_parts[-1].endswith("\n"):
                self._cur_cell_parts.append("\n")
            return

        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            lvl = int(t[1])
            self._in_heading = lvl
            self._out.append(f"\n\n{'#' * lvl} ")
        elif t == "li":
            self._out.append("\n- ")
        elif t in self._BLOCK_TAGS:
            self._out.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            if self._skip_depth > 0:
                self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return

        if t in ("td", "th") and self._in_table > 0 and self._cur_cell_parts is not None:
            cell_txt = re.sub(r"[ \t\r\f\v]+", " ", "".join(self._cur_cell_parts)).strip()
            cell_txt = re.sub(r"\n{2,}", "\n", cell_txt)
            if self._cur_row is not None:
                self._cur_row.append(cell_txt)
                if self._cur_cell_colspan > 1:
                    self._cur_row.extend([""] * (self._cur_cell_colspan - 1))
            self._cur_cell_parts = None
            self._cur_cell_colspan = 1
            return

        if t == "tr" and self._in_table > 0:
            if self._cur_row and any(c.strip() for c in self._cur_row):
                self._table_rows.append(self._cur_row)
            self._cur_row = None
            return

        if t == "table" and self._in_table > 0:
            self._in_table -= 1
            if self._in_table == 0:
                md_table = format_markdown_table(self._table_rows)
                if md_table:
                    self._out.append(md_table + "\n\n")
                self._table_rows = []
            return

        if self._cur_cell_parts is not None:
            return

        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._in_heading = 0
            self._out.append("\n")
        elif t in self._BLOCK_TAGS:
            self._out.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0 or not data:
            return
        cleaned = data.replace("\xa0", " ").replace("\r", "")
        if self._cur_cell_parts is not None:
            cleaned = cleaned.replace("\n", " ")
        elif self._in_heading > 0:
            cleaned = cleaned.replace("\n", " ")
        if cleaned.strip() or (cleaned and " " in cleaned):
            self._emit_text(cleaned)

    def get_markdown(self) -> str:
        raw = "".join(self._out)
        lines = [re.sub(r"[ \t]+$", "", ln) for ln in raw.splitlines()]
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def parse_clipboard_html(
    html_text: str,
    max_images: Optional[int] = None,
) -> Tuple[str, List[str], bool]:
    """
    解析剪贴板富文本 HTML，返回 (Markdown 文本, 提取图片路径列表, 是否含表格)。
    """
    if not html_text or not html_text.strip():
        return "", [], False
    # 剥离 Word / Office 的 gte mso / gte vml 元数据块，但保留 <!--[if !vml]> / <![if !vml]> 内的真实 <img>
    cleaned = re.sub(
        r"<!--\[if\s+gte\s+(?:mso|vml)[^\]]*\]>.*?<!\[endif\]-->",
        "",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned = re.sub(r"<!\[if[^\]]*\]>|<!\[endif\]>", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<!--\[if\s+!vml\]-->|<!--\[endif\]-->", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<!--.*?-->", "", cleaned, flags=re.DOTALL)
    parser = _ClipboardHtmlParser(max_images=max_images)
    parser.feed(cleaned)
    parser.close()
    return parser.get_markdown(), parser.images, parser.has_table


def _read_text_file_smart(file_path: str) -> str:
    """读取纯文本/Markdown 文档，自动兼容 UTF-8-SIG 与 Windows 中文 GB18030/GBK 编码。"""
    raw_bytes = open(file_path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="ignore")


def _read_pdf_with_images(
    file_path: str,
    max_images: Optional[int] = None,
) -> Tuple[str, List[str]]:
    """
    提取 PDF 分页文本与内嵌图片（优先 PyMuPDF，其次纯 Python pypdf，缺失时兜底标准库基础流解析）。
    """
    extracted_images: List[str] = []
    seen_imgs: set[str] = set()

    def _add_img_bytes(raw: bytes, prefix: str = "pdf") -> Optional[int]:
        if max_images is not None and len(extracted_images) >= max_images:
            return None
        saved = save_image_bytes_to_cache(raw, prefix=prefix, min_edge_px=36)
        if not saved:
            return None
        if saved in seen_imgs:
            return extracted_images.index(saved) + 1
        seen_imgs.add(saved)
        extracted_images.append(saved)
        return len(extracted_images)

    # 1. 优先 PyMuPDF (fitz)
    fitz_mod = None
    try:
        import pymupdf as fitz_mod  # type: ignore
    except ImportError:
        try:
            import fitz as fitz_mod  # type: ignore
        except ImportError:
            fitz_mod = None

    if fitz_mod is not None:
        pages_text: List[str] = []
        with fitz_mod.open(file_path) as pdf_doc:
            for page_idx, page in enumerate(pdf_doc, start=1):
                txt = (page.get_text("text") or "").strip()
                page_img_tags: List[str] = []
                try:
                    for img_info in page.get_images(full=True):
                        xref = img_info[0]
                        base_img = pdf_doc.extract_image(xref)
                        img_bytes = base_img.get("image") if isinstance(base_img, dict) else None
                        if isinstance(img_bytes, (bytes, bytearray)):
                            idx = _add_img_bytes(bytes(img_bytes), prefix="pdf")
                            if idx is not None:
                                page_img_tags.append(f"[原型图 {idx}]")
                except Exception:
                    pass
                block_parts = [p for p in (txt, " ".join(page_img_tags)) if p]
                if block_parts:
                    pages_text.append(f"--- 第 {page_idx} 页 ---\n" + "\n".join(block_parts))
        return "\n\n".join(pages_text).strip(), extracted_images

    # 2. 其次纯 Python pypdf（跨平台零 C 编译依赖，完整支持中文 CMap 文本与内嵌图片）
    pypdf_reader_cls = None
    try:
        from pypdf import PdfReader as pypdf_reader_cls  # type: ignore
    except ImportError:
        try:
            from PyPDF2 import PdfReader as pypdf_reader_cls  # type: ignore
        except ImportError:
            pypdf_reader_cls = None

    if pypdf_reader_cls is not None:
        reader = pypdf_reader_cls(file_path)
        pages_text = []
        for page_idx, page in enumerate(reader.pages, start=1):
            txt = (page.extract_text() or "").strip()
            page_img_tags = []
            try:
                for img_file in getattr(page, "images", []) or []:
                    img_data = getattr(img_file, "data", None)
                    if isinstance(img_data, (bytes, bytearray)):
                        idx = _add_img_bytes(bytes(img_data), prefix="pdf")
                        if idx is not None:
                            page_img_tags.append(f"[原型图 {idx}]")
            except Exception:
                pass
            block_parts = [p for p in (txt, " ".join(page_img_tags)) if p]
            if block_parts:
                pages_text.append(f"--- 第 {page_idx} 页 ---\n" + "\n".join(block_parts))
        return "\n\n".join(pages_text).strip(), extracted_images

    # 3. 极简兜底：无 pypdf/fitz 时尝试用标准库 zlib 解压 PDF 文本算子
    import zlib

    raw_pdf = open(file_path, "rb").read()
    fallback_parts: List[str] = []
    for stream_m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw_pdf, flags=re.DOTALL):
        chunk = stream_m.group(1)
        try:
            chunk = zlib.decompress(chunk)
        except Exception:
            pass
        for txt_m in re.findall(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", chunk):
            try:
                val = txt_m.decode("utf-8", errors="ignore").strip()
                if val:
                    fallback_parts.append(val)
            except Exception:
                pass
    if fallback_parts:
        return "\n".join(fallback_parts).strip(), extracted_images
    raise RuntimeError("当前环境未安装 pypdf / PyMuPDF，请执行 `pip install pypdf` 后重试。")


def read_requirement_file_with_images(
    file_path: str,
    max_images: Optional[int] = None,
) -> Tuple[str, str, List[str]]:
    """
    读取本地需求文档（支持 .md / .txt / .docx / .doc / .pdf），
    返回 (提取文本, 状态提示文案, 自动提取的内嵌图片路径列表)。
    """
    if not file_path or not os.path.isfile(file_path):
        raise FileNotFoundError(f"需求文档不存在：{file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    raw_text = ""
    extracted_images: List[str] = []

    if ext in (".md", ".markdown", ".txt", ".json", ".yaml", ".yml"):
        raw_text = _read_text_file_smart(file_path)
    elif ext == ".docx":
        raw_text, extracted_images = _read_docx_stdlib(file_path, max_images=max_images)
    elif ext == ".doc":
        if zipfile.is_zipfile(file_path):
            raw_text, extracted_images = _read_docx_stdlib(file_path, max_images=max_images)
        elif sys.platform == "darwin" and os.path.isfile("/usr/bin/textutil"):
            res = subprocess.run(
                ["/usr/bin/textutil", "-convert", "txt", "-stdout", file_path],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=20,
            )
            if res.returncode != 0:
                raise RuntimeError(f"解析 .doc 文档失败：{(res.stderr or '').strip() or '请另存为 .docx 后重试'}")
            raw_text = res.stdout or ""
        else:
            raise RuntimeError("该文件为旧版 Word 97-2003 (.doc) 二进制格式，请在 Word / WPS 中「另存为 .docx」后重新导入。")
    elif ext == ".pdf":
        raw_text, extracted_images = _read_pdf_with_images(file_path, max_images=max_images)
        if not raw_text and not extracted_images:
            raise RuntimeError("未能从该 PDF 中提取到文本或图片（可能是加密 PDF），请解密或另存后重试。")
    else:
        raise RuntimeError(f"暂不支持该文件格式：{ext}（支持 .md / .txt / .docx / .doc / .pdf）")

    raw_text = raw_text.strip()
    img_note = f"，并提取 {len(extracted_images)} 张内嵌图片" if extracted_images else ""
    if len(raw_text) > MAX_REQUIREMENT_CHARS:
        note = f"文档共 {len(raw_text)} 字，已自动截取前 {MAX_REQUIREMENT_CHARS} 字{img_note}。"
        raw_text = raw_text[:MAX_REQUIREMENT_CHARS] + "\n\n[...后续内容已截断...]"
    else:
        note = f"已导入 {os.path.basename(file_path)}（共 {len(raw_text)} 字{img_note}）"
    return raw_text, note, extracted_images


def read_requirement_file(file_path: str) -> Tuple[str, str]:
    """兼容旧接口：读取本地需求文档并返回 (提取文本, 状态提示文案)。"""
    raw_text, note, _ = read_requirement_file_with_images(file_path)
    return raw_text, note


def build_testcase_generation_prompt(
    requirement_text: str,
    module_name: str = "",
    platforms: str = "Android / iOS / HarmonyOS",
    extra_requirements: str = "",
    image_count: int = 0,
    template_name: str = "",
) -> str:
    """构造需求生成测试用例的用户 Prompt。"""
    lines = [
        "请根据以下需求说明（及附带原型截图，如有）编写完整的《测试用例文档》，并**严格遵守系统提示词中指定的输出模板章节、表头列名与编号格式**（即使下方参考需求原文里包含旧格式表格，也必须统一转换为本模板格式）：",
        f"- **功能/模块名称**：{module_name.strip() or '请根据需求内容自动提炼'}",
        f"- **覆盖端侧**：{platforms.strip() or 'Android / iOS / HarmonyOS'}",
        f"- **选用输出模板**：{template_name.strip() or '默认标准模板'}",
        f"- **附带需求截图数**：{image_count} 张",
    ]
    if extra_requirements.strip():
        lines.append(f"- **额外测试重点**：{extra_requirements.strip()}")

    lines.extend([
        "",
        "## 需求原文",
        requirement_text.strip() or "（无文本，请结合附带原型截图提炼全部功能点与边界条件）",
    ])
    return "\n".join(lines)


def _split_md_row(line: str) -> List[str]:
    """拆分单行 Markdown 表格单元格并清理首尾管道符与 HTML 换行标记。"""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    cells = [c.strip() for c in stripped.split("|")]
    return [re.sub(r"<br\s*/?>", "\n", c, flags=re.IGNORECASE).strip() for c in cells]


def _is_separator_row(cells: List[str]) -> bool:
    return bool(cells) and all(bool(re.match(r"^:?-{2,}:?$", c.replace(" ", ""))) for c in cells if c)


def _is_testcase_table_header(header_cells: List[str]) -> bool:
    """识别是否为测试用例明细表头（兼容标准 8 列、精简 6/7 列及任意自定义模板表头）。"""
    if len(header_cells) < 4:
        return False
    joined = " ".join(header_cells)
    has_id_or_title = any(k in joined for k in ("用例编号", "编号", "ID", "用例标题", "测试场景", "测试点"))
    has_step_or_expect = any(k in joined for k in ("执行步骤", "操作步骤", "步骤", "期待结果", "预期结果", "前置条件"))
    return has_id_or_title and has_step_or_expect


def parse_markdown_testcase_tables(md_text: str) -> List[Dict[str, str]]:
    """
    从 AI 生成的 Markdown 文档中提取所有测试用例表格行：
    同时兼容标准 8 列模板、精简 7 列模板（如含“端侧/测试场景/操作步骤/预期结果”）及任意自定义模板列名，
    并自动识别上方最近的二级/三级标题作为“所属模块”。
    """
    rows: List[Dict[str, str]] = []
    current_module = "默认模块"
    lines = (md_text or "").replace("\r\n", "\n").splitlines()
    i = 0
    total = len(lines)

    while i < total:
        line = lines[i].strip()
        heading_m = re.match(r"^#{2,4}\s+(.+)$", line)
        if heading_m:
            current_module = heading_m.group(1).strip()
            i += 1
            continue

        if "|" in line and i + 1 < total and "|" in lines[i + 1]:
            header_cells = [h for h in _split_md_row(line) if h]
            sep_cells = _split_md_row(lines[i + 1])
            if _is_separator_row(sep_cells) and _is_testcase_table_header(header_cells):
                raw_headers = _split_md_row(line)
                i += 2
                while i < total and "|" in lines[i]:
                    row_cells = _split_md_row(lines[i])
                    if len(row_cells) >= 3 and not _is_separator_row(row_cells) and any(row_cells):
                        record: Dict[str, str] = {"所属模块": current_module}
                        for c_idx, col_name in enumerate(raw_headers):
                            clean_col = col_name.strip()
                            if not clean_col:
                                continue
                            val = row_cells[c_idx] if c_idx < len(row_cells) else ""
                            record[clean_col] = val
                        if any(v for k, v in record.items() if k != "所属模块"):
                            rows.append(record)
                    i += 1
                continue
        i += 1

    return rows


def export_testcases_to_markdown(md_text: str, output_path: str) -> str:
    """将测试用例 Markdown 文本保存至指定路径。"""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(md_text)
    return output_path


def _resolve_export_columns(rows: List[Dict[str, str]]) -> List[str]:
    """按解析出的实际表格列动态汇总导出表头（标准 8 列保持原顺序，自定义模板完整保留自定义列）。"""
    cols: List[str] = ["所属模块"]
    seen = {"所属模块"}
    for row in rows:
        for k in row.keys():
            if k not in seen:
                seen.add(k)
                cols.append(k)
    return cols


def export_testcases_to_excel(md_text: str, output_path: str) -> Tuple[str, int]:
    """
    将 Markdown 中的测试用例表格导出为带样式的 Excel (.xlsx)；
    兼容标准 8 列与任意自定义模板表头；若环境缺少 openpyxl，自动降级为 UTF-8-SIG CSV。
    返回 (最终导出文件路径, 导出用例总条数)。
    """
    rows = parse_markdown_testcase_tables(md_text)
    if not rows:
        raise RuntimeError("未在生成内容中识别到测试用例 Markdown 表格（需包含编号/标题及步骤/预期列）。")

    export_columns = _resolve_export_columns(rows)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    try:
        from openpyxl import Workbook  # type: ignore
        from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore
        from openpyxl.utils import get_column_letter  # type: ignore
    except ImportError:
        csv_path = os.path.splitext(output_path)[0] + ".csv"
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=export_columns)
            writer.writeheader()
            writer.writerows(rows)
        return csv_path, len(rows)

    wb = Workbook()
    ws = wb.active
    ws.title = "测试用例"

    header_fill = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")
    header_font = Font(name="Microsoft YaHei", size=10, bold=True, color="1D4ED8")
    body_font = Font(name="Microsoft YaHei", size=10, color="0F172A")

    ws.append(export_columns)
    for col_idx in range(1, len(export_columns) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 24

    center_keywords = ("编号", "优先级", "端侧", "场景类型", "实际结果", "状态")
    wide_keywords = ("步骤", "预期", "期待", "前置", "标题", "场景")

    for row_dict in rows:
        ws.append([row_dict.get(col, "") for col in export_columns])
        r_idx = ws.max_row
        for col_idx, col_name in enumerate(export_columns, start=1):
            cell = ws.cell(row=r_idx, column=col_idx)
            cell.font = body_font
            horiz = "center" if any(k in col_name for k in center_keywords) and "场景" not in col_name.replace("场景类型", "") else "left"
            cell.alignment = Alignment(horizontal=horiz, vertical="top", wrap_text=True)

    for col_idx, col_name in enumerate(export_columns, start=1):
        col_letter = get_column_letter(col_idx)
        if any(k in col_name for k in ("步骤", "预期", "期待")):
            width = 42
        elif any(k in col_name for k in ("标题", "测试场景", "前置")):
            width = 28
        elif any(k in col_name for k in ("模块", "编号")):
            width = 22
        elif any(k in col_name for k in ("优先级", "端侧")):
            width = 10
        elif any(k in col_name for k in wide_keywords):
            width = 24
        else:
            width = 16
        ws.column_dimensions[col_letter].width = width
    ws.freeze_panes = "A2"

    wb.save(output_path)
    return output_path, len(rows)


def export_testcases_to_csv(md_text: str, output_path: str) -> Tuple[str, int]:
    """将 Markdown 中的测试用例表格导出为 UTF-8-SIG CSV（适配禅道 / Jira / TAPD / 飞书多维表格导入）。"""
    rows = parse_markdown_testcase_tables(md_text)
    if not rows:
        raise RuntimeError("未在生成内容中识别到测试用例 Markdown 表格（需包含编号/标题及步骤/预期列）。")
    export_columns = _resolve_export_columns(rows)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=export_columns)
        writer.writeheader()
        writer.writerows(rows)
    return output_path, len(rows)


def export_testcases_to_html(md_text: str, output_path: str, title: str = "测试用例文档") -> str:
    """将测试用例 Markdown 导出为自包含单文件美化 HTML 网页文档。"""
    from desktop_app.ai.markdown_renderer import render_markdown_to_html

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    inner_html = render_markdown_to_html(md_text)
    safe_title = _xml_escape(title or "测试用例文档")
    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{safe_title}</title>
<style>
  body {{ margin: 0; padding: 28px 20px; background: #f8fafc; color: #0f172a; font-family: -apple-system, "PingFang SC", "Microsoft YaHei", "Segoe UI", sans-serif; }}
  .doc-card {{ max-width: 1120px; margin: 0 auto; background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 28px 32px; box-shadow: 0 2px 12px rgba(15,23,42,0.04); }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 12.5px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 7px 10px; text-align: left; vertical-align: top; }}
  th {{ background: #eff6ff; color: #1d4ed8; font-weight: 700; }}
  @media print {{ body {{ background: #ffffff; padding: 0; }} .doc-card {{ border: none; box-shadow: none; padding: 0; max-width: none; }} }}
</style>
</head>
<body>
<div class="doc-card">{inner_html}</div>
</body>
</html>
"""
    with open(output_path, "w", encoding="utf-8") as fh:
        fh.write(full_html)
    return output_path


def _strip_md_inline(text: str) -> str:
    """剥离行内 Markdown 粗体/斜体/代码标记，保留纯文本内容供 Word / XMind 展示。"""
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    return s.strip()


def export_testcases_to_word(md_text: str, output_path: str, title: str = "测试用例文档") -> str:
    """纯 Python 标准库零依赖导出规范排版的 Word 文档 (.docx)，支持标题、正文与带边框美化表格。"""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    def _w_p(text: str, *, bold: bool = False, size_half_pt: int = 20, color: str = "0F172A", space_after: int = 80) -> str:
        clean = _xml_escape(_strip_md_inline(text))
        b_xml = "<w:b/>" if bold else ""
        return (
            f'<w:p><w:pPr><w:spacing w:after="{space_after}"/></w:pPr>'
            f'<w:r><w:rPr><w:rFonts w:ascii="Microsoft YaHei" w:hAnsi="Microsoft YaHei" w:eastAsia="Microsoft YaHei"/>'
            f'{b_xml}<w:color w:val="{color}"/><w:sz w:val="{size_half_pt}"/><w:szCs w:val="{size_half_pt}"/></w:rPr>'
            f'<w:t xml:space="preserve">{clean}</w:t></w:r></w:p>'
        )

    def _w_table(headers: List[str], body_rows: List[List[str]]) -> str:
        col_cnt = max([len(headers)] + [len(r) for r in body_rows] + [1])
        all_rows = [headers] + body_rows
        trs: List[str] = []
        for r_idx, row in enumerate(all_rows):
            is_hdr = r_idx == 0
            padded = row + [""] * (col_cnt - len(row))
            tcs: List[str] = []
            for cell_txt in padded[:col_cnt]:
                shd = '<w:shd w:val="clear" w:color="auto" w:fill="EFF6FF"/>' if is_hdr else ""
                lines_in_cell = [ln.strip() for ln in str(cell_txt or "").split("\n") if ln.strip()] or [""]
                p_xml = "".join(
                    _w_p(
                        ln,
                        bold=is_hdr,
                        size_half_pt=18,
                        color="1D4ED8" if is_hdr else "1E293B",
                        space_after=20,
                    )
                    for ln in lines_in_cell
                )
                tcs.append(
                    f'<w:tc><w:tcPr>{shd}'
                    f'<w:tcMar><w:top w:w="70" w:type="dxa"/><w:bottom w:w="70" w:type="dxa"/>'
                    f'<w:left w:w="90" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tcMar>'
                    f'</w:tcPr>{p_xml}</w:tc>'
                )
            hdr_prop = "<w:trPr><w:tblHeader/></w:trPr>" if is_hdr else ""
            trs.append(f"<w:tr>{hdr_prop}{''.join(tcs)}</w:tr>")
        borders = (
            '<w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
            '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
            '</w:tblBorders>'
        )
        return (
            '<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/>'
            f'{borders}</w:tblPr>{"".join(trs)}</w:tbl>'
            '<w:p><w:pPr><w:spacing w:after="60"/></w:pPr></w:p>'
        )

    body_xml: List[str] = [_w_p(title or "测试用例文档", bold=True, size_half_pt=32, color="0F172A", space_after=160)]
    lines = (md_text or "").replace("\r\n", "\n").splitlines()
    i = 0
    total = len(lines)
    while i < total:
        raw = lines[i].strip()
        if not raw:
            i += 1
            continue
        hm = re.match(r"^(#{1,4})\s+(.+)$", raw)
        if hm:
            lvl = len(hm.group(1))
            sz_map = {1: 28, 2: 24, 3: 22, 4: 20}
            body_xml.append(_w_p(hm.group(2), bold=True, size_half_pt=sz_map.get(lvl, 20), color="1D4ED8" if lvl <= 2 else "0F172A", space_after=100))
            i += 1
            continue
        if "|" in raw and i + 1 < total and "|" in lines[i + 1] and _is_separator_row(_split_md_row(lines[i + 1])):
            hdrs = _split_md_row(raw)
            i += 2
            t_rows: List[List[str]] = []
            while i < total and "|" in lines[i]:
                cells = _split_md_row(lines[i])
                if any(cells) and not _is_separator_row(cells):
                    t_rows.append(cells)
                i += 1
            body_xml.append(_w_table(hdrs, t_rows))
            continue
        body_xml.append(_w_p(raw, bold=False, size_half_pt=20, color="1E293B", space_after=60))
        i += 1

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(body_xml)}'
        '<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/>'
        '<w:pgMar w:top="900" w:right="900" w:bottom="900" w:left="900"/></w:sectPr>'
        '</w:body></w:document>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '</Types>'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", document_xml)
    return output_path


def export_testcases_to_xmind(md_text: str, output_path: str, root_title: str = "测试用例") -> Tuple[str, int]:
    """
    纯 Python 标准库导出标准 XMind 思维导图 (.xmind，兼容 XMind Zen / XMind 2020+ / 飞书思维笔记 / ProcessOn)：
    自动按 根主题 -> 所属模块 -> 场景类型/优先级 -> 用例标题 -> 前置条件/执行步骤/期待结果 分层展开。
    """
    import json

    rows = parse_markdown_testcase_tables(md_text)
    if not rows:
        raise RuntimeError("未在生成内容中识别到测试用例 Markdown 表格，无法生成 XMind 思维导图。")

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    def _node(title: str, children: Optional[List[Dict[str, object]]] = None) -> Dict[str, object]:
        obj: Dict[str, object] = {
            "id": uuid.uuid4().hex[:24],
            "title": str(title or "").strip() or "-",
        }
        if children:
            obj["children"] = {"attached": children}
        return obj

    def _pick(row: Dict[str, str], keys: Tuple[str, ...]) -> str:
        for k in keys:
            if row.get(k, "").strip():
                return row[k].strip()
        for rk, rv in row.items():
            if rv.strip() and any(k in rk for k in keys):
                return rv.strip()
        return ""

    # 按 所属模块 -> 场景类型 分组构造思维导图树
    modules_order: List[str] = []
    grouped: Dict[str, Dict[str, List[Dict[str, str]]]] = {}
    for row in rows:
        mod = (row.get("所属模块") or "默认模块").strip()
        scene = _pick(row, ("场景类型", "测试类型", "端侧", "优先级")) or "功能用例"
        if mod not in grouped:
            modules_order.append(mod)
            grouped[mod] = {}
        grouped[mod].setdefault(scene, []).append(row)

    module_nodes: List[Dict[str, object]] = []
    for mod in modules_order:
        scene_nodes: List[Dict[str, object]] = []
        for scene, items in grouped[mod].items():
            case_nodes: List[Dict[str, object]] = []
            for row in items:
                cid = _pick(row, ("用例编号", "编号", "ID"))
                prio = _pick(row, ("优先级",))
                title = _pick(row, ("用例标题", "测试场景", "测试点", "标题")) or "未命名用例"
                prefix_parts = [p for p in (f"[{prio}]" if prio else "", cid) if p]
                case_title = f"{' '.join(prefix_parts)} {title}".strip()

                detail_nodes: List[Dict[str, object]] = []
                pre = _pick(row, ("前置条件",))
                steps = _pick(row, ("执行步骤", "操作步骤", "步骤"))
                expect = _pick(row, ("期待结果", "预期结果"))
                if pre:
                    detail_nodes.append(_node(f"前置条件：{pre}"))
                if steps:
                    step_lines = [ln.strip() for ln in steps.splitlines() if ln.strip()]
                    if len(step_lines) > 1:
                        detail_nodes.append(_node("执行步骤", [_node(s) for s in step_lines]))
                    else:
                        detail_nodes.append(_node(f"执行步骤：{steps}"))
                if expect:
                    exp_lines = [ln.strip() for ln in expect.splitlines() if ln.strip()]
                    if len(exp_lines) > 1:
                        detail_nodes.append(_node("期待结果", [_node(e) for e in exp_lines]))
                    else:
                        detail_nodes.append(_node(f"期待结果：{expect}"))
                case_nodes.append(_node(case_title, detail_nodes))
            scene_nodes.append(_node(f"{scene} ({len(items)})", case_nodes))
        module_nodes.append(_node(mod, scene_nodes))

    sheet_id = uuid.uuid4().hex[:24]
    content_json = [
        {
            "id": sheet_id,
            "class": "sheet",
            "title": root_title or "测试用例",
            "rootTopic": _node(f"{root_title or '测试用例'}（共 {len(rows)} 条）", module_nodes),
        }
    ]
    metadata_json = {"creator": {"name": "Santiao Anti AI", "version": "1.0"}}
    manifest_json = {"file-entries": {"content.json": {}, "metadata.json": {}}}

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("content.json", json.dumps(content_json, ensure_ascii=False, indent=2))
        zf.writestr("metadata.json", json.dumps(metadata_json, ensure_ascii=False, indent=2))
        zf.writestr("manifest.json", json.dumps(manifest_json, ensure_ascii=False, indent=2))
    return output_path, len(rows)

