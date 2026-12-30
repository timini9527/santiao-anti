# -*- coding: utf-8 -*-
"""
Allure 测试报告失败用例提取与 AI 归因分析数据构造引擎：
兼容已编译 Allure HTML 报告目录 (data/test-cases/*.json + data/attachments/*)
与原始结果目录 (allure_results/*-result.json + 同目录截图附件)。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from desktop_app.core.paths import REPORTS_DIR


@dataclass
class FailedCaseRecord:
    """单条失败/异常测试用例的结构化诊断载荷"""

    case_id: str
    name: str
    full_name: str
    status: str  # failed / broken
    duration_ms: int = 0
    suite: str = ""
    error_message: str = ""
    error_trace: str = ""
    steps_summary: str = ""
    screenshot_paths: List[str] = field(default_factory=list)
    source_file: str = ""

    @property
    def short_error(self) -> str:
        """提炼单行简短错误摘要用于列表展示。"""
        raw = self.error_message or self.error_trace
        for line in raw.splitlines():
            clean = line.strip()
            if clean:
                return clean[:120] + ("..." if len(clean) > 120 else "")
        return "无异常堆栈信息"


def _resolve_report_and_results_dirs(task_data: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """根据报告扫描项元数据，精准推导 HTML 编译报告目录与原始 JSON 结果目录。"""
    task_id = str(task_data.get("task_id") or "").strip()
    task_path = str(task_data.get("path") or "").strip()

    report_dir: Optional[str] = None
    results_dir: Optional[str] = None

    if task_path and os.path.isdir(task_path):
        if os.path.isdir(os.path.join(task_path, "data", "test-cases")) or os.path.exists(
            os.path.join(task_path, "widgets", "summary.json")
        ):
            report_dir = task_path
        else:
            results_dir = task_path

    if not report_dir and task_id:
        for cand in (
            os.path.join(REPORTS_DIR, "allure_reports", task_id),
            os.path.join(REPORTS_DIR, f"html_{task_id}"),
        ):
            if os.path.isdir(os.path.join(cand, "data", "test-cases")):
                report_dir = cand
                break

    if not results_dir and task_id:
        for cand in (
            os.path.join(REPORTS_DIR, "allure_results", task_id),
            os.path.join(REPORTS_DIR, f"tmp_{task_id}"),
        ):
            if os.path.isdir(cand):
                results_dir = cand
                break

    return report_dir, results_dir


def _collect_steps_and_attachments(
    node: Dict[str, Any],
    attachment_base_dir: str,
    steps_out: List[str],
    images_out: List[str],
    depth: int = 0,
) -> None:
    """递归提取 Allure 测试步骤树与图片附件路径。"""
    for att in node.get("attachments") or []:
        if not isinstance(att, dict):
            continue
        source = str(att.get("source") or "").strip()
        mime = str(att.get("type") or "").lower()
        if not source:
            continue
        is_image = mime.startswith("image/") or source.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))
        if is_image:
            abs_p = os.path.join(attachment_base_dir, source)
            if os.path.isfile(abs_p) and abs_p not in images_out:
                images_out.append(abs_p)

    for step in node.get("steps") or []:
        if not isinstance(step, dict):
            continue
        s_name = str(step.get("name") or "").strip()
        s_status = str(step.get("status") or "").strip()
        indent = "  " * min(depth, 4)
        if s_name:
            steps_out.append(f"{indent}- [{s_status or 'step'}] {s_name}")
        _collect_steps_and_attachments(step, attachment_base_dir, steps_out, images_out, depth + 1)


def _extract_suite_label(data: Dict[str, Any]) -> str:
    """从 Allure labels 中提取可读的 Feature/Story/Suite 分组。"""
    labels = data.get("labels") or []
    wanted: Dict[str, str] = {}
    for lb in labels:
        if isinstance(lb, dict):
            k = str(lb.get("name") or "")
            v = str(lb.get("value") or "")
            if k in ("feature", "story", "suite", "parentSuite") and v:
                wanted.setdefault(k, v)
    parts = [wanted[k] for k in ("feature", "story", "suite") if k in wanted]
    return " / ".join(parts)


def _parse_single_case_json(json_path: str, attachment_base_dir: str) -> Optional[FailedCaseRecord]:
    """解析单个 Allure 用例 JSON 文件，仅保留 failed / broken 状态。"""
    try:
        with open(json_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None

    status = str(data.get("status") or "").strip().lower()
    if status not in ("failed", "broken"):
        return None

    name = str(data.get("name") or os.path.basename(json_path)).strip()
    full_name = str(data.get("fullName") or name).strip()
    case_id = str(data.get("uid") or data.get("uuid") or data.get("historyId") or full_name)

    time_obj = data.get("time")
    if isinstance(time_obj, dict) and "duration" in time_obj:
        duration_ms = int(time_obj.get("duration") or 0)
    else:
        start_ts = int(data.get("start") or 0)
        stop_ts = int(data.get("stop") or 0)
        duration_ms = max(0, stop_ts - start_ts)

    details = data.get("statusDetails") or {}
    err_msg = str(details.get("message") or data.get("statusMessage") or "").strip()
    err_trace = str(details.get("trace") or data.get("statusTrace") or "").strip()

    steps_out: List[str] = []
    images_out: List[str] = []

    # 兼容 Allure HTML (testStage) 与原始 result.json (顶层 steps / attachments)
    stage_nodes: List[Dict[str, Any]] = []
    for stage_key in ("beforeStages", "afterStages"):
        stages = data.get(stage_key)
        if isinstance(stages, list):
            stage_nodes.extend(s for s in stages if isinstance(s, dict))
    if isinstance(data.get("testStage"), dict):
        stage_nodes.append(data["testStage"])
    stage_nodes.append(data)

    for node in stage_nodes:
        _collect_steps_and_attachments(node, attachment_base_dir, steps_out, images_out, depth=0)

    # 仅保留最后 35 步，确保关键失败现场完整且不撑爆上下文
    if len(steps_out) > 35:
        steps_summary = "...（前序步骤已省略）\n" + "\n".join(steps_out[-35:])
    else:
        steps_summary = "\n".join(steps_out)

    return FailedCaseRecord(
        case_id=case_id,
        name=name,
        full_name=full_name,
        status=status,
        duration_ms=duration_ms,
        suite=_extract_suite_label(data),
        error_message=err_msg,
        error_trace=err_trace,
        steps_summary=steps_summary,
        screenshot_paths=images_out[-3:],  # 优先保留最靠近失败时刻的最多 3 张截图
        source_file=json_path,
    )


def load_failed_cases_from_report(task_data: Dict[str, Any]) -> List[FailedCaseRecord]:
    """
    扫描指定测试报告中所有失败/异常（failed / broken）用例详情与截图附件。
    优先读取原始 allure_results（完整保留原始堆栈与附件），缺失时回退读取编译报告 data/test-cases。
    """
    report_dir, results_dir = _resolve_report_and_results_dirs(task_data)
    records: List[FailedCaseRecord] = []
    seen_keys = set()

    scan_targets: List[Tuple[str, str, str]] = []
    if results_dir and os.path.isdir(results_dir):
        scan_targets.append((results_dir, results_dir, "-result.json"))
    if report_dir and os.path.isdir(os.path.join(report_dir, "data", "test-cases")):
        scan_targets.append((
            os.path.join(report_dir, "data", "test-cases"),
            os.path.join(report_dir, "data", "attachments"),
            ".json",
        ))

    for json_dir, attach_dir, suffix in scan_targets:
        if records:
            break
        try:
            filenames = sorted(os.listdir(json_dir))
        except Exception:
            continue
        for fname in filenames:
            if not fname.endswith(suffix):
                continue
            fpath = os.path.join(json_dir, fname)
            if not os.path.isfile(fpath):
                continue
            rec = _parse_single_case_json(fpath, attach_dir)
            if rec is None:
                continue
            dedup_key = (rec.full_name, rec.name, rec.status, rec.short_error)
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)
            records.append(rec)

    # failed 排在 broken 前面，同状态按名称排序
    records.sort(key=lambda r: (0 if r.status == "failed" else 1, r.name))
    return records


def _is_within_reports_dir(path: str) -> bool:
    """校验待删文件严格位于 REPORTS_DIR 内部，防止路径越界。"""
    try:
        abs_root = os.path.abspath(REPORTS_DIR)
        abs_path = os.path.abspath(path)
        return abs_path != abs_root and os.path.commonpath([abs_root, abs_path]) == abs_root
    except Exception:
        return False


def _json_matches_case(json_path: str, case: FailedCaseRecord) -> bool:
    """判断指定 Allure 用例 JSON 是否对应目标失败用例。"""
    try:
        with open(json_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
    except Exception:
        return False
    if not isinstance(data, dict):
        return False
    cid = str(data.get("uid") or data.get("uuid") or data.get("historyId") or "")
    if cid and cid == case.case_id:
        return True
    name = str(data.get("name") or "").strip()
    full_name = str(data.get("fullName") or name).strip()
    status = str(data.get("status") or "").strip().lower()
    return full_name == case.full_name and name == case.name and status == case.status


def delete_failed_case_record(task_data: Dict[str, Any], case: FailedCaseRecord) -> bool:
    """
    从指定测试报告批次中删除单条失败/异常用例记录及其未被引用的专属截图附件。
    若同批次同时存在原始 results 与编译 test-cases 目录，则同步清理两侧对应 JSON，防止刷新回弹。
    """
    deleted_any = False
    removed_files = set()

    # 1. 删除主记录 JSON 文件
    if case.source_file and os.path.isfile(case.source_file) and _is_within_reports_dir(case.source_file):
        try:
            os.remove(case.source_file)
            removed_files.add(os.path.abspath(case.source_file))
            deleted_any = True
        except OSError:
            pass

    # 2. 若同批次存在另一侧目录（原始 results / 编译 test-cases），同步清理匹配 JSON
    report_dir, results_dir = _resolve_report_and_results_dirs(task_data)
    sibling_scans: List[Tuple[str, str]] = []
    if results_dir and os.path.isdir(results_dir):
        sibling_scans.append((results_dir, "-result.json"))
    if report_dir and os.path.isdir(os.path.join(report_dir, "data", "test-cases")):
        sibling_scans.append((os.path.join(report_dir, "data", "test-cases"), ".json"))

    for json_dir, suffix in sibling_scans:
        try:
            entries = os.listdir(json_dir)
        except OSError:
            continue
        for fname in entries:
            if not fname.endswith(suffix):
                continue
            fpath = os.path.abspath(os.path.join(json_dir, fname))
            if fpath in removed_files or not os.path.isfile(fpath) or not _is_within_reports_dir(fpath):
                continue
            if _json_matches_case(fpath, case):
                try:
                    os.remove(fpath)
                    removed_files.add(fpath)
                    deleted_any = True
                except OSError:
                    pass

    # 3. 清理仅属于该用例且不再被同目录其他 JSON 引用的截图附件
    for img_path in case.screenshot_paths:
        if not img_path or not os.path.isfile(img_path) or not _is_within_reports_dir(img_path):
            continue
        img_dir = os.path.dirname(os.path.abspath(img_path))
        img_name = os.path.basename(img_path)
        still_referenced = False
        try:
            for fname in os.listdir(img_dir):
                if not fname.endswith(".json"):
                    continue
                jf = os.path.join(img_dir, fname)
                if not os.path.isfile(jf):
                    continue
                try:
                    with open(jf, "r", encoding="utf-8", errors="ignore") as f:
                        if img_name in f.read():
                            still_referenced = True
                            break
                except OSError:
                    continue
        except OSError:
            still_referenced = True
        if not still_referenced:
            try:
                os.remove(img_path)
            except OSError:
                pass

    return deleted_any


def build_single_case_prompt(
    task_data: Dict[str, Any],
    case: FailedCaseRecord,
    extra_context: str = "",
) -> Tuple[str, List[str]]:
    """构造单条失败用例深度分析的文本 Prompt 及关联截图路径列表。"""
    trace_text = case.error_trace
    if len(trace_text) > 5500:
        trace_text = trace_text[:2000] + "\n...（中间堆栈已截断）...\n" + trace_text[-3200:]

    lines = [
        f"## 报告任务信息",
        f"- 任务编号：{task_data.get('task_id', '未知')}",
        f"- 生成时间：{task_data.get('time', '未知')}",
        f"- 用例名称：{case.name}",
        f"- 所属模块：{case.suite or '未标注'}",
        f"- 完整标识：{case.full_name}",
        f"- 执行状态：{case.status.upper()}（耗时 {case.duration_ms / 1000.0:.2f}s）",
        f"- 附带失败截图数：{len(case.screenshot_paths)} 张",
        "",
        "## 异常摘要 (statusDetails.message)",
        "```text",
        case.error_message or "(空)",
        "```",
        "",
        "## 关键堆栈 (statusDetails.trace)",
        "```text",
        trace_text or "(空)",
        "```",
    ]
    if case.steps_summary:
        lines.extend([
            "",
            "## Allure 执行步骤轨迹",
            "```text",
            case.steps_summary,
            "```",
        ])
    if extra_context.strip():
        lines.extend([
            "",
            "## 测试人员补充说明",
            extra_context.strip(),
        ])

    return "\n".join(lines), list(case.screenshot_paths)


def build_batch_summary_prompt(
    task_data: Dict[str, Any],
    failed_cases: List[FailedCaseRecord],
    extra_context: str = "",
) -> str:
    """构造整份测试报告全部失败用例的聚类分析 Prompt。"""
    lines = [
        f"## 报告批次信息",
        f"- 任务编号：{task_data.get('task_id', '未知')}",
        f"- 生成时间：{task_data.get('time', '未知')}",
        f"- 报告总用例数：{task_data.get('cases', '未知')}",
        f"- 失败/异常用例数：{len(failed_cases)}",
        "",
        "## 失败/异常用例明细（最多汇总前 40 条）",
    ]
    for idx, rec in enumerate(failed_cases[:40], start=1):
        lines.append(
            f"{idx}. [{rec.status.upper()}] {rec.name} | 模块: {rec.suite or '-'} | "
            f"耗时: {rec.duration_ms / 1000.0:.1f}s | 报错: {rec.short_error}"
        )
    if len(failed_cases) > 40:
        lines.append(f"... 其余 {len(failed_cases) - 40} 条已省略。")
    if extra_context.strip():
        lines.extend(["", "## 测试人员补充说明", extra_context.strip()])
    return "\n".join(lines)

