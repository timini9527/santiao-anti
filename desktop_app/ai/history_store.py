# -*- coding: utf-8 -*-
"""
AI 需求生成测试用例历史记录本地持久化管理：
1. 独立保存于本机用户目录 ~/SantiaoAutoTest/ai_tc_history.json，不写入项目仓库；
2. 支持按时间倒序查询、自动归档、单条删除与一键清空全部。
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import List

from desktop_app.ai.config_store import AI_SECRET_DIR

AI_TC_HISTORY_FILE = os.path.join(AI_SECRET_DIR, "ai_tc_history.json")
AI_TC_FILES_DIR = os.path.join(AI_SECRET_DIR, "testcases")
AI_REPORT_HISTORY_FILE = os.path.join(AI_SECRET_DIR, "ai_report_history.json")
AI_REPORT_FILES_DIR = os.path.join(AI_SECRET_DIR, "report_analyses")
MAX_HISTORY_ITEMS = 100


@dataclass
class TestcaseHistoryItem:
    """单次 AI 生成测试用例的历史归档条目"""

    record_id: str
    created_at: str
    module_name: str
    template_name: str
    case_count: int
    markdown: str
    requirement_preview: str = ""
    file_path: str = ""


def ensure_tc_files_dir() -> str:
    """确保本地测试用例归档目录存在并返回其绝对路径。"""
    os.makedirs(AI_TC_FILES_DIR, exist_ok=True)
    return AI_TC_FILES_DIR


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", (name or "").strip()).strip("_")
    return (cleaned or "测试用例")[:36]


def _infer_module_name(module_name: str, md_text: str) -> str:
    clean = (module_name or "").strip()
    if clean:
        return clean
    for line in (md_text or "").splitlines():
        m = re.match(r"^#\s+(.+)$", line.strip())
        if m:
            title = m.group(1).strip().strip("《》")
            return title[:28] if title else "未命名模块"
    return "未命名模块"


def _load_raw_history() -> List[TestcaseHistoryItem]:
    if not os.path.isfile(AI_TC_HISTORY_FILE):
        return []
    try:
        with open(AI_TC_HISTORY_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, list):
            return []
        items: List[TestcaseHistoryItem] = []
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            rid = str(entry.get("record_id") or "").strip()
            md = str(entry.get("markdown") or "")
            if not rid or not md.strip():
                continue
            try:
                cnt = int(entry.get("case_count") or 0)
            except Exception:
                cnt = 0
            items.append(
                TestcaseHistoryItem(
                    record_id=rid,
                    created_at=str(entry.get("created_at") or ""),
                    module_name=str(entry.get("module_name") or "未命名模块"),
                    template_name=str(entry.get("template_name") or ""),
                    case_count=cnt,
                    markdown=md,
                    requirement_preview=str(entry.get("requirement_preview") or ""),
                    file_path=str(entry.get("file_path") or ""),
                )
            )
        return items
    except Exception:
        return []


def _save_raw_history(items: List[TestcaseHistoryItem]) -> None:
    os.makedirs(AI_SECRET_DIR, exist_ok=True)
    trimmed = items[:MAX_HISTORY_ITEMS]
    for dropped in items[MAX_HISTORY_ITEMS:]:
        _remove_archived_file(dropped.file_path)
    with open(AI_TC_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump([asdict(x) for x in trimmed], f, ensure_ascii=False, indent=2)


def list_tc_history() -> List[TestcaseHistoryItem]:
    """返回全部测试用例生成历史（最新生成的排在最前）。"""
    return _load_raw_history()


def add_tc_history(
    markdown: str,
    module_name: str = "",
    template_name: str = "",
    case_count: int = 0,
    requirement_text: str = "",
) -> TestcaseHistoryItem:
    """将本次生成的测试用例归档至历史记录顶部并持久化落盘。"""
    now = datetime.now()
    rid = f"tc_{now.strftime('%Y%m%d_%H%M%S')}_{int(time.time() * 1000) % 1000:03d}"
    preview = re.sub(r"\s+", " ", (requirement_text or "").strip())[:90]
    mod_name = _infer_module_name(module_name, markdown)
    safe_cnt = max(0, int(case_count))

    # 同步在本地归档目录落盘一份独立可读 .md 文件，方便点击【打开目录】直接查看或分享
    files_dir = ensure_tc_files_dir()
    md_filename = f"{now.strftime('%Y%m%d_%H%M%S')}_{_safe_filename(mod_name)}_{safe_cnt}例.md"
    md_path = os.path.join(files_dir, md_filename)
    try:
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown)
    except Exception:
        md_path = ""

    item = TestcaseHistoryItem(
        record_id=rid,
        created_at=now.strftime("%Y-%m-%d %H:%M:%S"),
        module_name=mod_name,
        template_name=(template_name or "").strip(),
        case_count=safe_cnt,
        markdown=markdown,
        requirement_preview=preview,
        file_path=md_path,
    )
    items = _load_raw_history()
    items.insert(0, item)
    _save_raw_history(items)
    return item


def _remove_archived_file(file_path: str) -> None:
    if not file_path:
        return
    try:
        abs_p = os.path.abspath(file_path)
        abs_dir = os.path.abspath(AI_TC_FILES_DIR)
        if os.path.commonpath([abs_p, abs_dir]) == abs_dir and os.path.isfile(abs_p):
            os.remove(abs_p)
    except Exception:
        pass


def delete_tc_history_item(record_id: str) -> bool:
    """按 record_id 删除单条历史生成记录及其对应归档 .md 文件。"""
    if not record_id:
        return False
    items = _load_raw_history()
    removed = [x for x in items if x.record_id == record_id]
    if not removed:
        return False
    for r in removed:
        _remove_archived_file(r.file_path)
    filtered = [x for x in items if x.record_id != record_id]
    _save_raw_history(filtered)
    return True


def clear_tc_history() -> None:
    """清空本机保存的全部测试用例生成历史记录及其自动归档文件。"""
    for item in _load_raw_history():
        _remove_archived_file(item.file_path)
    _save_raw_history([])


# ==============================================================================
# 失败报告 AI 归因分析历史记录持久化（与测试用例历史对称隔离存储）
# ==============================================================================
def ensure_report_files_dir() -> str:
    """确保本地失败报告归因归档目录存在并返回其绝对路径。"""
    os.makedirs(AI_REPORT_FILES_DIR, exist_ok=True)
    return AI_REPORT_FILES_DIR


def _load_raw_report_history() -> List[TestcaseHistoryItem]:
    if not os.path.isfile(AI_REPORT_HISTORY_FILE):
        return []
    try:
        with open(AI_REPORT_HISTORY_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, list):
            return []
        items: List[TestcaseHistoryItem] = []
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            rid = str(entry.get("record_id") or "").strip()
            md = str(entry.get("markdown") or "")
            if not rid or not md.strip():
                continue
            try:
                cnt = int(entry.get("case_count") or 0)
            except Exception:
                cnt = 0
            items.append(
                TestcaseHistoryItem(
                    record_id=rid,
                    created_at=str(entry.get("created_at") or ""),
                    module_name=str(entry.get("module_name") or "报告分析"),
                    template_name=str(entry.get("template_name") or ""),
                    case_count=cnt,
                    markdown=md,
                    requirement_preview=str(entry.get("requirement_preview") or ""),
                    file_path=str(entry.get("file_path") or ""),
                )
            )
        return items
    except Exception:
        return []


def _save_raw_report_history(items: List[TestcaseHistoryItem]) -> None:
    os.makedirs(AI_SECRET_DIR, exist_ok=True)
    trimmed = items[:MAX_HISTORY_ITEMS]
    for dropped in items[MAX_HISTORY_ITEMS:]:
        _remove_report_archived_file(dropped.file_path)
    with open(AI_REPORT_HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump([asdict(x) for x in trimmed], f, ensure_ascii=False, indent=2)


def _remove_report_archived_file(file_path: str) -> None:
    if not file_path:
        return
    try:
        abs_p = os.path.abspath(file_path)
        abs_dir = os.path.abspath(AI_REPORT_FILES_DIR)
        if os.path.commonpath([abs_p, abs_dir]) == abs_dir and os.path.isfile(abs_p):
            os.remove(abs_p)
    except Exception:
        pass


def list_report_history() -> List[TestcaseHistoryItem]:
    """返回全部失败报告归因分析历史（最新生成的排在最前）。"""
    return _load_raw_report_history()


def add_report_history(
    markdown: str,
    title: str = "",
    template_name: str = "",
    case_count: int = 1,
    summary_preview: str = "",
) -> TestcaseHistoryItem:
    """将本次失败报告归因分析归档至历史记录顶部并落盘独立 .md 文件。"""
    now = datetime.now()
    rid = f"rep_{now.strftime('%Y%m%d_%H%M%S')}_{int(time.time() * 1000) % 1000:03d}"
    clean_title = (title or "").strip()[:32] or "失败报告分析"
    safe_cnt = max(1, int(case_count))
    preview = re.sub(r"\s+", " ", (summary_preview or "").strip())[:90]

    files_dir = ensure_report_files_dir()
    md_filename = f"{now.strftime('%Y%m%d_%H%M%S')}_{_safe_filename(clean_title)}.md"
    md_path = os.path.join(files_dir, md_filename)
    try:
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(markdown)
    except Exception:
        md_path = ""

    item = TestcaseHistoryItem(
        record_id=rid,
        created_at=now.strftime("%Y-%m-%d %H:%M:%S"),
        module_name=clean_title,
        template_name=(template_name or "").strip(),
        case_count=safe_cnt,
        markdown=markdown,
        requirement_preview=preview,
        file_path=md_path,
    )
    items = _load_raw_report_history()
    items.insert(0, item)
    _save_raw_report_history(items)
    return item


def delete_report_history_item(record_id: str) -> bool:
    """按 record_id 删除单条失败报告分析历史及其归档文件。"""
    if not record_id:
        return False
    items = _load_raw_report_history()
    removed = [x for x in items if x.record_id == record_id]
    if not removed:
        return False
    for r in removed:
        _remove_report_archived_file(r.file_path)
    filtered = [x for x in items if x.record_id != record_id]
    _save_raw_report_history(filtered)
    return True


def clear_report_history() -> None:
    """清空本机保存的全部失败报告归因分析历史及归档文件。"""
    for item in _load_raw_report_history():
        _remove_report_archived_file(item.file_path)
    _save_raw_report_history([])

