# -*- coding: utf-8 -*-
"""
面向 PyQt6 QTextBrowser 的高保真 Markdown -> HTML 渲染引擎：
彻底解决 Qt6 原生 QTextDocument.setMarkdown() 在 GFM 表格单元格含 <br> 时
出现空行错位、列塌陷与文字裁切的问题。
"""
from __future__ import annotations

import html
import re
from typing import List

_BR_PLACEHOLDER = "__AI_MD_BR_TOKEN__"


def _escape_and_inline(text: str) -> str:
    """对单行/单元格文本执行安全 HTML 转义，保留 <br> 换行并渲染加粗/行内代码/斜体。"""
    s = re.sub(r"<br\s*/?>", _BR_PLACEHOLDER, text or "", flags=re.IGNORECASE)
    s = html.escape(s)

    # 行内代码 `code`
    code_tokens: List[str] = []

    def _replace_code(match: re.Match[str]) -> str:
        code_tokens.append(
            f'<code style="background:#f1f5f9; color:#0f172a; padding:1px 4px; '
            f'border-radius:3px; font-family:\'JetBrains Mono\',\'SF Mono\',\'Menlo\',\'Consolas\',\'Monaco\',monospace; '
            f'font-size:12px;">{match.group(1)}</code>'
        )
        return f"__CODE_TOK_{len(code_tokens) - 1}__"

    s = re.sub(r"`([^`]+)`", _replace_code, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*(?!\s|\.)([^*]+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", s)

    for idx, token_html in enumerate(code_tokens):
        s = s.replace(f"__CODE_TOK_{idx}__", token_html)

    return s.replace(_BR_PLACEHOLDER, "<br/>")


def _split_table_row(line: str) -> List[str]:
    """拆分 Markdown 表格行并保护转义管道符 \\|。"""
    raw = line.strip().replace(r"\|", "__ESC_PIPE__")
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|"):
        raw = raw[:-1]
    return [cell.strip().replace("__ESC_PIPE__", "|") for cell in raw.split("|")]


def _is_table_separator(line: str) -> bool:
    if "|" not in line:
        return False
    cells = _split_table_row(line)
    non_empty = [c for c in cells if c]
    if not non_empty:
        return False
    return all(bool(re.match(r"^:?-{2,}:?$", c.replace(" ", ""))) for c in non_empty)


def _render_table_html(header_line: str, body_lines: List[str]) -> str:
    """将 GFM 表格渲染为带清晰边框、浅蓝表头与斑马纹的 HTML 表格。"""
    headers = _split_table_row(header_line)
    col_count = max(1, len(headers))

    ths = "".join(
        f'<th style="background:#eff6ff; color:#1d4ed8; font-weight:700; text-align:left; '
        f'padding:7px 9px; border:1px solid #cbd5e1; white-space:nowrap;">{_escape_and_inline(h)}</th>'
        for h in headers
    )

    trs: List[str] = []
    for r_idx, row_line in enumerate(body_lines):
        cells = _split_table_row(row_line)
        if not any(cells):
            continue
        if len(cells) < col_count:
            cells.extend([""] * (col_count - len(cells)))
        elif len(cells) > col_count:
            # 防止异常行多出竖线破坏列对齐：合并多余列到最后一列
            cells = cells[: col_count - 1] + [" | ".join(cells[col_count - 1 :])]

        bg = "#ffffff" if r_idx % 2 == 0 else "#f8fafc"
        tds = "".join(
            f'<td style="background:{bg}; color:#0f172a; padding:6px 9px; '
            f'border:1px solid #cbd5e1; vertical-align:top;">{_escape_and_inline(c)}</td>'
            for c in cells
        )
        trs.append(f"<tr>{tds}</tr>")

    return (
        '<table width="100%" cellspacing="0" cellpadding="0" '
        'style="border-collapse:collapse; margin:10px 0 14px 0; font-size:12px;">'
        f"<thead><tr>{ths}</tr></thead>"
        f"<tbody>{''.join(trs)}</tbody>"
        "</table>"
    )


def unwrap_outer_markdown_fence(md_text: str) -> str:
    """
    自动剥离大模型偶尔套在整篇回复最外层的 ```markdown ... ``` 代码围栏，
    避免整篇文档被渲染为代码块或导出 Word / CSV / XMind 时残余围栏标记（不影响正文内部的合法代码块）。
    """
    normalized = (md_text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")

    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    end = len(lines) - 1
    while end >= start and not lines[end].strip():
        end -= 1
    if end - start < 2:
        return normalized

    first = lines[start].strip()
    last = lines[end].strip()
    open_m = re.match(r"^(?P<fence>`{3,})(?P<lang>markdown|md)?\s*$", first, flags=re.IGNORECASE)
    if not open_m:
        return normalized
    fence = open_m.group("fence")
    if not re.match(rf"^{re.escape(fence)}\s*$", last):
        return normalized

    inner_lines = lines[start + 1 : end]
    inner_fence_count = sum(1 for ln in inner_lines if ln.strip().startswith("```"))
    lang = (open_m.group("lang") or "").lower()
    if lang in ("markdown", "md"):
        if inner_fence_count % 2 == 0:
            return "\n".join(inner_lines)
        return normalized

    # 无语言标注的裸围栏：仅当内部不含其他围栏且明显包含 Markdown 标题或表格时才剥离
    if inner_fence_count == 0:
        inner_text = "\n".join(inner_lines)
        if re.search(r"(?m)^#{1,6}\s+", inner_text) or any(
            _is_table_separator(ln) for ln in inner_lines
        ):
            return inner_text
    return normalized


def render_markdown_to_html_fragment(md_text: str) -> str:
    """将完整 Markdown 文本转换为不含外层 <html>/<body> 包裹的 HTML 片段，供网页导出与 QTextBrowser 共用。"""
    lines = unwrap_outer_markdown_fence(md_text).split("\n")
    blocks: List[str] = []
    i = 0
    total = len(lines)

    while i < total:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # 1. 代码块 ```
        if stripped.startswith("```"):
            code_lines: List[str] = []
            i += 1
            while i < total and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            if i < total and lines[i].strip().startswith("```"):
                i += 1
            code_escaped = html.escape("\n".join(code_lines))
            blocks.append(
                '<pre style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px; '
                'padding:10px; font-family:\'JetBrains Mono\',\'SF Mono\',\'Menlo\',\'Consolas\',\'Monaco\',monospace; '
                'font-size:12px; color:#1e293b; '
                f'white-space:pre-wrap; margin:8px 0 12px 0;">{code_escaped}</pre>'
            )
            continue

        # 2. GFM 表格（表头行 + 分隔行 + 数据行）
        if "|" in stripped and i + 1 < total and _is_table_separator(lines[i + 1]):
            header_line = line
            i += 2
            body_lines: List[str] = []
            while i < total:
                cur = lines[i].strip()
                if not cur or "|" not in cur:
                    break
                if _is_table_separator(cur):
                    i += 1
                    continue
                body_lines.append(lines[i])
                i += 1
            blocks.append(_render_table_html(header_line, body_lines))
            continue

        # 3. 标题 # ~ ######
        heading_m = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading_m:
            level = len(heading_m.group(1))
            text = _escape_and_inline(heading_m.group(2).strip())
            size_map = {1: 16, 2: 14, 3: 13, 4: 12, 5: 12, 6: 12}
            margin_map = {
                1: "6px 0 10px 0",
                2: "14px 0 8px 0",
                3: "10px 0 6px 0",
                4: "8px 0 4px 0",
                5: "6px 0 4px 0",
                6: "6px 0 4px 0",
            }
            border_b = "border-bottom:1px solid #e2e8f0; padding-bottom:4px;" if level <= 2 else ""
            blocks.append(
                f'<div style="font-size:{size_map.get(level, 12)}px; font-weight:800; color:#0f172a; '
                f'margin:{margin_map.get(level, "6px 0 4px 0")}; {border_b}">{text}</div>'
            )
            i += 1
            continue

        # 4. 分割线 --- / ***
        if re.match(r"^[-*_]{3,}$", stripped):
            blocks.append('<hr style="border:none; border-top:1px solid #e2e8f0; margin:12px 0;"/>')
            i += 1
            continue

        # 5. 引用块 >
        if stripped.startswith(">"):
            quote_lines: List[str] = []
            while i < total and lines[i].strip().startswith(">"):
                quote_lines.append(_escape_and_inline(lines[i].strip().lstrip(">").strip()))
                i += 1
            blocks.append(
                '<div style="background:#f8fafc; border-left:3px solid #3b82f6; padding:6px 10px; '
                f'margin:6px 0 10px 0; color:#475569; font-size:12px;">{"<br/>".join(quote_lines)}</div>'
            )
            continue

        # 6. 无序列表 - / * / •
        if re.match(r"^[-*•]\s+", stripped):
            li_items: List[str] = []
            while i < total and re.match(r"^\s*[-*•]\s+", lines[i]):
                item_txt = re.sub(r"^\s*[-*•]\s+", "", lines[i]).strip()
                li_items.append(f'<li style="margin:3px 0;">{_escape_and_inline(item_txt)}</li>')
                i += 1
            blocks.append(f'<ul style="margin:4px 0 10px 0; padding-left:20px;">{"".join(li_items)}</ul>')
            continue

        # 7. 有序列表 1. / 2.
        if re.match(r"^\d+\.\s+", stripped):
            li_items = []
            while i < total and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_txt = re.sub(r"^\s*\d+\.\s+", "", lines[i]).strip()
                li_items.append(f'<li style="margin:3px 0;">{_escape_and_inline(item_txt)}</li>')
                i += 1
            blocks.append(f'<ol style="margin:4px 0 10px 0; padding-left:22px;">{"".join(li_items)}</ol>')
            continue

        # 8. 普通段落
        para_lines: List[str] = []
        while i < total:
            cur = lines[i].strip()
            if (
                not cur
                or cur.startswith(("```", "#", ">"))
                or re.match(r"^[-*•]\s+", cur)
                or re.match(r"^\d+\.\s+", cur)
                or re.match(r"^[-*_]{3,}$", cur)
                or ("|" in cur and i + 1 < total and _is_table_separator(lines[i + 1]))
            ):
                break
            para_lines.append(_escape_and_inline(cur))
            i += 1
        blocks.append(f'<p style="margin:4px 0 8px 0;">{"<br/>".join(para_lines)}</p>')

    return "\n".join(blocks)


def render_markdown_to_html(md_text: str) -> str:
    """将完整 Markdown 文本转换为适合 PyQt6 QTextBrowser 稳定展示的完整 HTML 文档。"""
    body_html = render_markdown_to_html_fragment(md_text)
    return (
        "<html><body style=\"font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,'PingFang SC','Microsoft YaHei',sans-serif; "
        "font-size:12px; color:#0f172a; line-height:160%; margin:0; padding:2px;\">"
        f"{body_html}"
        "</body></html>"
    )

