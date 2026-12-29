# -*- coding: utf-8 -*-
"""
需求文档解析与标准化测试用例导出引擎：
1. 支持导入 .md / .txt / .docx / .pdf 需求文档及多模态原型截图；
2. 构造符合项目 gen-testcases 规范的生成 Prompt；
3. 解析 AI 生成的 8 列 Markdown 用例表格，一键导出 Markdown 或美化格式 Excel (.xlsx)。
"""
from __future__ import annotations

import csv
import os
import re
from typing import Dict, List, Tuple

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


def read_requirement_file(file_path: str) -> Tuple[str, str]:
    """
    读取本地需求文档（支持 .md / .txt / .docx / .pdf），返回 (提取文本, 状态提示文案)。
    """
    if not file_path or not os.path.isfile(file_path):
        raise FileNotFoundError(f"需求文档不存在：{file_path}")

    ext = os.path.splitext(file_path)[1].lower()
    raw_text = ""

    if ext in (".md", ".markdown", ".txt", ".json", ".yaml", ".yml"):
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            raw_text = f.read()
    elif ext == ".docx":
        try:
            import docx  # type: ignore
        except ImportError as exc:
            raise RuntimeError("当前环境未安装 python-docx，请先将 Word 文档另存为 Markdown 或 TXT 后导入。") from exc
        doc = docx.Document(file_path)
        blocks: List[str] = []
        for p in doc.paragraphs:
            if p.text.strip():
                blocks.append(p.text.strip())
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                if any(cells):
                    blocks.append(" | ".join(cells))
        raw_text = "\n".join(blocks)
    elif ext == ".pdf":
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            try:
                import fitz  # type: ignore
            except ImportError as exc:
                raise RuntimeError("当前环境未安装 PyMuPDF，请先导出 PDF 文本或截图后导入。") from exc
        pages_text: List[str] = []
        with fitz.open(file_path) as pdf_doc:
            for page_idx, page in enumerate(pdf_doc, start=1):
                txt = (page.get_text("text") or "").strip()
                if txt:
                    pages_text.append(f"--- 第 {page_idx} 页 ---\n{txt}")
        raw_text = "\n\n".join(pages_text)
    else:
        raise RuntimeError(f"暂不支持该文件格式：{ext}（支持 .md / .txt / .docx / .pdf）")

    raw_text = raw_text.strip()
    if len(raw_text) > MAX_REQUIREMENT_CHARS:
        note = f"文档共 {len(raw_text)} 字，已自动截取前 {MAX_REQUIREMENT_CHARS} 字以防超出模型上下文上限。"
        raw_text = raw_text[:MAX_REQUIREMENT_CHARS] + "\n\n[...后续内容已截断...]"
    else:
        note = f"已导入 {os.path.basename(file_path)}（共 {len(raw_text)} 字）"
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

