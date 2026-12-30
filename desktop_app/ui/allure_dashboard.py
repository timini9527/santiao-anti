# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - Allure 现代纯白数据看板
=======================================================
零 WebView、纯原生 PyQt6 + QPainter 抗锯齿矢量自绘：
1. 动态报告解析引擎 (AllureReportParser)：
   - 自动解析 Allure HTML 报告 (widgets/*.json + data/test-cases/*.json) 与原始结果 (allure_results/*-result.json)
   - 提取精确毫秒耗时 (duration_ms) 与失败/异常摘要 (error_msg)
2. 顶部极简下划线 Tab 导航 (总览 / 缺陷分析 / 多维图表 / 测试套件)，彻底告别内嵌竖栏套娃
3. 现代纯白数据可视化：
   - 紧凑 4 指标 KPI 卡片条
   - 多色分段矢量环形图 (AllureDonutWidget) + 四态占比进度条
   - 耗时区间矢量柱状图 (DurationBarChartWidget) + 均值/极值统计
   - Top 耗时与异常用例横向条形排行 (TopCasesBarChartWidget)
"""
from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPen
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from desktop_app.core.paths import REPORTS_DIR


def _format_duration_ms(dur_ms: int) -> str:
    """将毫秒耗时格式化为简洁可读字符串"""
    ms = max(0, int(dur_ms or 0))
    if ms < 1000:
        return f"{ms}ms"
    if ms < 60_000:
        return f"{ms / 1000.0:.2f}s"
    mins = ms // 60_000
    secs = (ms % 60_000) / 1000.0
    return f"{mins}m {secs:.1f}s"


def _extract_error_summary(raw_msg: str) -> str:
    """将冗长异常堆栈提炼为单行可读失败摘要"""
    if not raw_msg:
        return ""
    for line in str(raw_msg).splitlines():
        cleaned = line.strip()
        if cleaned:
            return cleaned[:160] + ("..." if len(cleaned) > 160 else "")
    return ""


class AllureReportParser:
    """Allure 测试报告与原始结果多源动态解析引擎"""

    @staticmethod
    def find_latest_report_dir() -> Optional[str]:
        """智能扫描 reports 目录中最新生成的 Allure HTML 报告目录 (优先展示有测试记录的最新报告)"""
        if not os.path.exists(REPORTS_DIR):
            return None

        candidates = []
        for name in os.listdir(REPORTS_DIR):
            p = os.path.join(REPORTS_DIR, name)
            if not os.path.isdir(p):
                continue

            sum_f = os.path.join(p, "widgets", "summary.json")
            if os.path.exists(sum_f):
                try:
                    with open(sum_f, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    total = d.get("statistic", {}).get("total", 0)
                    candidates.append((os.path.getmtime(p), p, total))
                except Exception:
                    pass
            elif name in ("allure_reports", "allure-reports", "reports"):
                try:
                    for sub in os.listdir(p):
                        sp = os.path.join(p, sub)
                        sum_sub = os.path.join(sp, "widgets", "summary.json")
                        if os.path.isdir(sp) and os.path.exists(sum_sub):
                            try:
                                with open(sum_sub, "r", encoding="utf-8") as f:
                                    d = json.load(f)
                                total = d.get("statistic", {}).get("total", 0)
                                candidates.append((os.path.getmtime(sp), sp, total))
                            except Exception:
                                pass
                except Exception:
                    pass

        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            for _mtime, p_dir, tot in candidates:
                if tot > 0:
                    return p_dir
            return candidates[0][1]
        return None

    @staticmethod
    def find_latest_results_dir() -> Optional[str]:
        """智能扫描 reports 目录中最新生成的原始结果目录 (含 *-result.json)"""
        if not os.path.exists(REPORTS_DIR):
            return None

        candidates = []
        for name in os.listdir(REPORTS_DIR):
            p = os.path.join(REPORTS_DIR, name)
            if not os.path.isdir(p):
                continue
            if name.startswith("tmp_task_") or name.startswith("allure_results") or name.startswith("allure-results"):
                json_hits = glob.glob(os.path.join(p, "*-result.json"))
                if json_hits:
                    candidates.append((max(os.path.getmtime(jf) for jf in json_hits), p))
                elif name in ("allure_results", "allure-results"):
                    try:
                        for sub in os.listdir(p):
                            sp = os.path.join(p, sub)
                            sub_hits = glob.glob(os.path.join(sp, "*-result.json")) if os.path.isdir(sp) else []
                            if sub_hits:
                                candidates.append((max(os.path.getmtime(jf) for jf in sub_hits), sp))
                    except Exception:
                        pass

        if candidates:
            candidates.sort(key=lambda x: x[0], reverse=True)
            return candidates[0][1]
        return None

    @classmethod
    def parse_report(
        cls,
        report_dir: Optional[str] = None,
        results_dir: Optional[str] = None,
        allow_fallback: bool = False,
    ) -> Dict[str, Any]:
        """全动态解析 Allure 报告或结果目录"""
        target_report = None
        target_results = None

        if report_dir and os.path.exists(report_dir):
            target_report = report_dir
        elif allow_fallback:
            target_report = cls.find_latest_report_dir()

        if results_dir and os.path.exists(results_dir):
            target_results = results_dir
        elif allow_fallback:
            target_results = cls.find_latest_results_dir()

        data: Dict[str, Any] = {
            "task_id": "就绪",
            "report_path": target_report or target_results or "",
            "total": 0,
            "passed": 0,
            "failed": 0,
            "broken": 0,
            "skipped": 0,
            "percent": 0,
            "duration_ms": 0,
            "duration_str": "0ms",
            "time_range": "等待启动测试任务",
            "suites": [],
            "categories": [],
            "cases": [],
            "env": [
                {"name": "Appium Server", "value": "127.0.0.1:4723 (主设备)"},
                {"name": "Python Version", "value": "3.13 (Native 64-bit)"},
                {"name": "Framework", "value": "Pytest + Appium + Allure"},
                {"name": "OS Platform", "value": "Windows (原生桌面版)"},
            ],
        }

        if target_report and os.path.exists(os.path.join(target_report, "widgets", "summary.json")):
            data["task_id"] = os.path.basename(target_report)
            cls._parse_html_widgets(target_report, data)
            return data

        if target_results and os.path.isdir(target_results):
            data["task_id"] = os.path.basename(target_results)
            cls._parse_raw_results(target_results, data)
            return data

        return data

    @staticmethod
    def _parse_html_widgets(report_dir: str, data: Dict[str, Any]) -> None:
        """从 Allure HTML widgets 目录提取全量统计"""
        summary_f = os.path.join(report_dir, "widgets", "summary.json")
        try:
            with open(summary_f, "r", encoding="utf-8") as f:
                s_data = json.load(f)
            stat = s_data.get("statistic", {})
            data["total"] = stat.get("total", 0)
            data["passed"] = stat.get("passed", 0)
            data["failed"] = stat.get("failed", 0)
            data["broken"] = stat.get("broken", 0)
            data["skipped"] = stat.get("skipped", 0)

            if data["total"] > 0:
                data["percent"] = int(round((data["passed"] / data["total"]) * 100))

            t_info = s_data.get("time", {})
            dur = int(t_info.get("duration", 0) or 0)
            data["duration_ms"] = dur
            data["duration_str"] = _format_duration_ms(dur)

            st = t_info.get("start", 0)
            sp = t_info.get("stop", 0)
            if st and sp:
                t1 = datetime.fromtimestamp(st / 1000.0).strftime("%Y/%m/%d %H:%M:%S")
                t2 = datetime.fromtimestamp(sp / 1000.0).strftime("%H:%M:%S")
                data["time_range"] = f"{t1} - {t2}"
        except Exception:
            pass

        suites_f = os.path.join(report_dir, "widgets", "suites.json")
        if os.path.exists(suites_f):
            try:
                with open(suites_f, "r", encoding="utf-8") as f:
                    s_list = json.load(f).get("items", [])
                for s in s_list:
                    s_st = s.get("statistic", {})
                    data["suites"].append({
                        "name": s.get("name", "tests"),
                        "total": s_st.get("total", 0),
                        "passed": s_st.get("passed", 0),
                        "failed": s_st.get("failed", 0) + s_st.get("broken", 0),
                    })
            except Exception:
                pass

        cat_f = os.path.join(report_dir, "widgets", "categories.json")
        if os.path.exists(cat_f):
            try:
                with open(cat_f, "r", encoding="utf-8") as f:
                    c_list = json.load(f).get("items", [])
                for c in c_list:
                    c_st = c.get("statistic", {})
                    data["categories"].append({
                        "name": c.get("name", "Test defects"),
                        "count": c_st.get("total", 0),
                    })
            except Exception:
                pass

        tc_dir = os.path.join(report_dir, "data", "test-cases")
        if os.path.exists(tc_dir):
            for cf in glob.glob(os.path.join(tc_dir, "*.json")):
                try:
                    with open(cf, "r", encoding="utf-8") as f:
                        cd = json.load(f)
                    dur = int(cd.get("time", {}).get("duration", 0) or 0)
                    stop_ts = cd.get("time", {}).get("stop", 0)
                    finish_time = datetime.fromtimestamp(stop_ts / 1000.0).strftime("%H:%M:%S") if stop_ts else ""
                    raw_err = cd.get("statusMessage") or cd.get("statusDetails", {}).get("message", "")
                    data["cases"].append({
                        "name": cd.get("name", "未命名用例"),
                        "fullName": cd.get("fullName", ""),
                        "status": str(cd.get("status", "unknown")).lower(),
                        "duration": _format_duration_ms(dur),
                        "duration_ms": dur,
                        "finish_time": finish_time,
                        "stop": stop_ts,
                        "error_msg": _extract_error_summary(raw_err),
                        "labels": cd.get("labels", []),
                        "parameters": cd.get("parameters", []),
                    })
                except Exception:
                    pass

    @staticmethod
    def _parse_raw_results(results_dir: str, data: Dict[str, Any]) -> None:
        """从 raw results 目录直接解析 *-result.json，全动态提取真实套件与类别"""
        res_files = glob.glob(os.path.join(results_dir, "*-result.json"))
        min_start = None
        max_stop = None
        suites_map: Dict[str, Dict[str, int]] = {}
        cat_map: Dict[str, int] = {}

        for rf in res_files:
            try:
                with open(rf, "r", encoding="utf-8") as f:
                    cd = json.load(f)
                status = str(cd.get("status", "unknown")).lower()
                data["total"] += 1
                if status == "passed":
                    data["passed"] += 1
                elif status == "failed":
                    data["failed"] += 1
                elif status == "broken":
                    data["broken"] += 1
                elif status == "skipped":
                    data["skipped"] += 1

                suite_name = "tests"
                for lbl in cd.get("labels", []):
                    ln = lbl.get("name")
                    lv = lbl.get("value")
                    if ln == "parentSuite" and lv:
                        suite_name = lv
                        break
                    elif ln == "suite" and lv and suite_name == "tests":
                        suite_name = lv

                if suite_name not in suites_map:
                    suites_map[suite_name] = {"total": 0, "passed": 0, "failed": 0}
                suites_map[suite_name]["total"] += 1
                if status == "passed":
                    suites_map[suite_name]["passed"] += 1
                elif status in ("failed", "broken"):
                    suites_map[suite_name]["failed"] += 1

                raw_err = cd.get("statusDetails", {}).get("message", "")
                if status in ("failed", "broken"):
                    cat_name = "Test defects"
                    if "ConnectionError" in raw_err or "urlopen" in raw_err:
                        cat_name = "Device connection error"
                    elif "AssertionError" in raw_err:
                        cat_name = "Assertion error"
                    cat_map[cat_name] = cat_map.get(cat_name, 0) + 1

                st = cd.get("start", 0)
                sp = cd.get("stop", 0)
                if st:
                    min_start = min(min_start, st) if min_start else st
                if sp:
                    max_stop = max(max_stop, sp) if max_stop else sp

                dur = int(sp - st) if (sp and st and sp >= st) else 0
                finish_time = datetime.fromtimestamp(sp / 1000.0).strftime("%H:%M:%S") if sp else ""

                data["cases"].append({
                    "name": cd.get("name", "未命名用例"),
                    "fullName": cd.get("fullName", ""),
                    "status": status,
                    "duration": _format_duration_ms(dur),
                    "duration_ms": dur,
                    "finish_time": finish_time,
                    "stop": sp,
                    "error_msg": _extract_error_summary(raw_err),
                    "labels": cd.get("labels", []),
                    "parameters": cd.get("parameters", []),
                })
            except Exception:
                pass

        if data["total"] > 0:
            data["percent"] = int(round((data["passed"] / data["total"]) * 100))

        if min_start and max_stop and max_stop >= min_start:
            dur = int(max_stop - min_start)
            data["duration_ms"] = dur
            data["duration_str"] = _format_duration_ms(dur)
            t1 = datetime.fromtimestamp(min_start / 1000.0).strftime("%Y/%m/%d %H:%M:%S")
            t2 = datetime.fromtimestamp(max_stop / 1000.0).strftime("%H:%M:%S")
            data["time_range"] = f"{t1} - {t2}"

        for s_name, s_stat in suites_map.items():
            data["suites"].append({
                "name": s_name,
                "total": s_stat["total"],
                "passed": s_stat["passed"],
                "failed": s_stat["failed"],
            })

        for c_name, c_cnt in cat_map.items():
            data["categories"].append({
                "name": c_name,
                "count": c_cnt,
            })


class TestCatalogIndex:
    """用例元数据目录索引缓存，用于执行结果名称与左侧树 1:1 精准对齐"""

    _loaded = False
    _func_map: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_info(cls, func_name: str, class_name: str = "") -> Optional[Dict[str, Any]]:
        cls._ensure_loaded()
        if class_name:
            key = f"{class_name}::{func_name}"
            if key in cls._func_map:
                return cls._func_map[key]
        return cls._func_map.get(func_name)

    @classmethod
    def _ensure_loaded(cls) -> None:
        if cls._loaded:
            return
        cls._loaded = True
        try:
            cat_file = None
            try:
                from desktop_app.core.paths import PROJECT_ROOT
                cand = os.path.join(PROJECT_ROOT, "tests", "tests_catalog.json")
                if os.path.exists(cand):
                    cat_file = cand
            except Exception:
                pass

            if not cat_file or not os.path.exists(cat_file):
                cur_dir = os.path.dirname(os.path.abspath(__file__))
                alt_root = os.path.abspath(os.path.join(cur_dir, "..", ".."))
                cand2 = os.path.join(alt_root, "tests", "tests_catalog.json")
                if os.path.exists(cand2):
                    cat_file = cand2

            if not cat_file or not os.path.exists(cat_file):
                return
            with open(cat_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for file_obj in data:
                for cls_obj in file_obj.get("classes", []):
                    c_name = cls_obj.get("name", "")
                    c_pri = cls_obj.get("priority", "P2")
                    for t in cls_obj.get("tests", []):
                        f_name = t.get("name", "")
                        t_pri = t.get("priority", c_pri)
                        info = {
                            "display_name": t.get("display_name", f_name),
                            "priority": t_pri,
                            "params": t.get("params", []),
                        }
                        cls._func_map[f"{c_name}::{f_name}"] = info
                        if f_name not in cls._func_map:
                            cls._func_map[f_name] = info
                for t in file_obj.get("tests", []):
                    f_name = t.get("name", "")
                    info = {
                        "display_name": t.get("display_name", f_name),
                        "priority": t.get("priority", "P2"),
                        "params": t.get("params", []),
                    }
                    cls._func_map[f_name] = info
        except Exception:
            pass

    @classmethod
    def get_case_level3_title(cls, case_dict: Dict[str, Any]) -> str:
        """获取当前用例对应的三级标题（业务用例名称），保证与左侧用例树 1:1 对齐"""
        cls._ensure_loaded()
        full_name = case_dict.get("fullName", "")
        func_name = ""
        class_name = ""
        if "#" in full_name:
            left_part, func_name = full_name.split("#", 1)
            parts = left_part.split(".")
            if parts:
                class_name = parts[-1]
        elif "::" in full_name:
            parts = full_name.split("::")
            func_name = parts[-1]
            if len(parts) >= 2 and parts[-2].startswith("Test"):
                class_name = parts[-2]

        cat_info = cls.get_info(func_name, class_name)
        if cat_info and cat_info.get("display_name"):
            disp_name = re.sub(r"^\[P[0-4]\]\s*", "", cat_info["display_name"].strip()).strip()
            if disp_name:
                return disp_name

        labels = case_dict.get("labels", [])
        stories = [lbl.get("value", "") for lbl in labels if lbl.get("name") == "story" and lbl.get("value")]
        if stories:
            return str(stories[0]).strip()

        raw_name = case_dict.get("name", "")
        clean_name = re.sub(r"^\[P[0-4]\]\s*", "", raw_name).strip()
        clean_name = re.sub(r"\s*\[[\d\w,\s\'-_]+\]$", "", clean_name).strip()
        if clean_name and clean_name != raw_name:
            return clean_name

        if func_name:
            return func_name.replace("test_", "").replace("_", " ")
        return raw_name

    @classmethod
    def match_case_to_param(cls, func_name: str, class_name: str, case_dict: Dict[str, Any]) -> Tuple[Optional[str], str]:
        """将 Allure 测试用例与用例树中的参数化子项进行 1:1 对齐"""
        cat_info = cls.get_info(func_name, class_name)
        priority = "P2"
        if not cat_info:
            return None, priority

        priority = cat_info.get("priority", "P2")
        params_list = cat_info.get("params", [])
        if not params_list:
            return None, priority

        raw_name = case_dict.get("name", "")
        m = re.search(r"\[([^\]]+)\](?:\s*$)?", raw_name)
        if m:
            candidate = m.group(1).strip()
            if candidate in params_list:
                return candidate, priority

        for p_item in params_list:
            if p_item in raw_name:
                return p_item, priority

        case_params = case_dict.get("parameters", [])
        if case_params:
            param_vals = [str(p.get("value", "")).strip().strip("'\"") for p in case_params if p.get("value") is not None]
            combined_vals = " ".join(param_vals)
            for p_item in params_list:
                sub_parts = [sp.strip() for sp in p_item.split("-") if sp.strip()]
                if sub_parts and all(sp in combined_vals or sp in raw_name for sp in sub_parts):
                    return p_item, priority

        if len(params_list) == 1:
            return params_list[0], priority

        return None, priority


# ==============================================================================
# 原生 QPainter 抗锯齿矢量图表组件
# ==============================================================================
class AllureDonutWidget(QWidget):
    """高精度多色分段矢量环形仪表盘（支持自定义尺寸、中心通过率与副标）"""

    def __init__(self, size: int = 136, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.total = 0
        self.passed = 0
        self.failed = 0
        self.broken = 0
        self.skipped = 0
        self.percent = 0
        self.setFixedSize(size, size)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setStyleSheet("background: transparent; border: none;")

    def set_stats(self, total: int, passed: int, failed: int, broken: int = 0, skipped: int = 0) -> None:
        self.total = max(int(total or 0), 0)
        self.passed = max(int(passed or 0), 0)
        self.failed = max(int(failed or 0), 0)
        self.broken = max(int(broken or 0), 0)
        self.skipped = max(int(skipped or 0), 0)
        self.percent = int(round((self.passed / self.total) * 100)) if self.total > 0 else 0
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w = float(self.width())
        h = float(self.height())
        pen_width = max(11.0, min(w, h) * 0.105)
        side = min(w, h) - pen_width - 8.0
        cx, cy = w / 2.0, h / 2.0
        rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        # 底环轨道
        bg_pen = QPen(QColor("#f1f5f9"), pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        painter.setPen(bg_pen)
        painter.drawEllipse(rect)

        if self.total > 0:
            segments = [
                (self.passed, QColor("#10b981")),
                (self.failed, QColor("#ef4444")),
                (self.broken, QColor("#f59e0b")),
                (self.skipped, QColor("#94a3b8")),
            ]
            active_segs = [(c, col) for c, col in segments if c > 0]
            gap_deg = 2.0 if len(active_segs) > 1 else 0.0
            curr_angle = 90.0 * 16.0
            for count, color in active_segs:
                raw_span = (count / float(self.total)) * 360.0
                draw_span = max(2.0, raw_span - gap_deg)
                pen = QPen(color, pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawArc(rect, int(round(curr_angle)), -int(round(draw_span * 16.0)))
                curr_angle -= raw_span * 16.0
        else:
            empty_pen = QPen(QColor("#e2e8f0"), pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            painter.setPen(empty_pen)
            painter.drawEllipse(rect)

        # 中心主数字 + 副标
        painter.setPen(QColor("#0f172a"))
        f_pct = QFont(self.font())
        f_pct.setPixelSize(max(18, int(w * 0.18)))
        f_pct.setWeight(QFont.Weight.Bold)
        painter.setFont(f_pct)
        painter.drawText(QRectF(cx - 46.0, cy - 20.0, 92.0, 26.0), Qt.AlignmentFlag.AlignCenter, f"{self.percent}%")

        painter.setPen(QColor("#64748b"))
        f_sub = QFont(self.font())
        f_sub.setPixelSize(11)
        f_sub.setWeight(QFont.Weight.Medium)
        painter.setFont(f_sub)
        sub_txt = f"{self.total} 条用例" if self.total > 0 else "待执行"
        painter.drawText(QRectF(cx - 46.0, cy + 6.0, 92.0, 18.0), Qt.AlignmentFlag.AlignCenter, sub_txt)


class DurationBarChartWidget(QWidget):
    """原生矢量耗时区间柱状图（虚线网格 + 渐变圆角柱体 + 柱顶数值标注）"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._buckets: List[Tuple[str, int, str]] = [
            ("< 1s", 0, "#10b981"),
            ("1 - 5s", 0, "#2563eb"),
            ("5 - 10s", 0, "#f59e0b"),
            ("> 10s", 0, "#ef4444"),
        ]
        self.setMinimumHeight(148)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setStyleSheet("background: transparent; border: none;")

    def set_buckets(self, fast: int, norm: int, slow: int, warn: int) -> None:
        self._buckets = [
            ("极速 <1s", max(0, fast), "#10b981"),
            ("常规 1-5s", max(0, norm), "#2563eb"),
            ("较慢 5-10s", max(0, slow), "#f59e0b"),
            ("超时 >10s", max(0, warn), "#ef4444"),
        ]
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w = float(self.width())
        h = float(self.height())
        pad_l, pad_r, pad_t, pad_b = 14.0, 14.0, 22.0, 28.0
        chart_w = max(40.0, w - pad_l - pad_r)
        chart_h = max(40.0, h - pad_t - pad_b)
        base_y = pad_t + chart_h

        # 3 条轻量化水平虚线网格
        grid_pen = QPen(QColor("#e2e8f0"), 1.0, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        for ratio in (0.0, 0.5):
            gy = pad_t + chart_h * ratio
            painter.drawLine(int(pad_l), int(gy), int(w - pad_r), int(gy))

        # 底部实线基轴
        axis_pen = QPen(QColor("#cbd5e1"), 1.0, Qt.PenStyle.SolidLine)
        painter.setPen(axis_pen)
        painter.drawLine(int(pad_l), int(base_y), int(w - pad_r), int(base_y))

        max_val = max((cnt for _, cnt, _ in self._buckets), default=0)
        scale_max = max(max_val, 1)
        count = len(self._buckets)
        col_w = chart_w / float(count)
        bar_w = min(44.0, max(20.0, col_w * 0.42))

        f_val = QFont(self.font())
        f_val.setPixelSize(12)
        f_val.setWeight(QFont.Weight.Bold)
        f_lbl = QFont(self.font())
        f_lbl.setPixelSize(11)
        f_lbl.setWeight(QFont.Weight.Medium)

        for idx, (label, val, hex_col) in enumerate(self._buckets):
            cx = pad_l + col_w * (idx + 0.5)
            bx = cx - bar_w / 2.0

            if val > 0:
                bh = max(8.0, (val / float(scale_max)) * (chart_h - 4.0))
                by = base_y - bh
                grad = QLinearGradient(bx, by, bx, base_y)
                c_top = QColor(hex_col)
                c_bot = QColor(hex_col)
                c_bot.setAlpha(185)
                grad.setColorAt(0.0, c_top)
                grad.setColorAt(1.0, c_bot)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(grad))
                painter.drawRoundedRect(QRectF(bx, by, bar_w, bh), 5.0, 5.0)
                val_color = QColor(hex_col)
                val_y = by - 18.0
            else:
                # 零值微弱基座线，视觉平衡不空洞
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#f1f5f9"))
                painter.drawRoundedRect(QRectF(bx, base_y - 4.0, bar_w, 4.0), 2.0, 2.0)
                val_color = QColor("#94a3b8")
                val_y = base_y - 22.0

            painter.setFont(f_val)
            painter.setPen(val_color)
            painter.drawText(QRectF(cx - col_w / 2.0, val_y, col_w, 16.0), Qt.AlignmentFlag.AlignCenter, str(val))

            painter.setFont(f_lbl)
            painter.setPen(QColor("#64748b"))
            painter.drawText(QRectF(cx - col_w / 2.0, base_y + 6.0, col_w, 18.0), Qt.AlignmentFlag.AlignCenter, label)


class TopCasesBarChartWidget(QWidget):
    """原生矢量 Top 用例耗时/异常横向条形排行图"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: List[Tuple[str, int, str, str]] = []  # (title, duration_ms, duration_str, status)
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet("background: transparent; border: none;")

    def set_items(self, items: List[Tuple[str, int, str, str]]) -> None:
        self._items = items[:6]
        row_h = 30
        target_h = max(84, len(self._items) * row_h + 12) if self._items else 84
        self.setFixedHeight(target_h)
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        w = float(self.width())
        h = float(self.height())

        if not self._items:
            painter.setPen(QColor("#94a3b8"))
            f_empty = QFont(self.font())
            f_empty.setPixelSize(12)
            painter.setFont(f_empty)
            painter.drawText(
                QRectF(0.0, 0.0, w, h),
                Qt.AlignmentFlag.AlignCenter,
                "暂无执行用例排行数据，运行测试用例后将自动展示耗时与异常 Top 榜单",
            )
            return

        status_colors = {
            "passed": "#10b981",
            "failed": "#ef4444",
            "broken": "#f59e0b",
            "skipped": "#94a3b8",
        }
        max_ms = max((max(ms, 1) for _, ms, _, _ in self._items), default=1)

        title_w = min(280.0, max(140.0, w * 0.42))
        dur_w = 68.0
        gap = 12.0
        bar_x = 18.0 + title_w + gap
        bar_max_w = max(60.0, w - bar_x - dur_w - 14.0)

        f_title = QFont(self.font())
        f_title.setPixelSize(12)
        f_dur = QFont()
        f_dur.setFamilies(["JetBrains Mono", "SF Mono", "Menlo", "Consolas", "Monaco"])
        f_dur.setStyleHint(QFont.StyleHint.Monospace)
        f_dur.setFixedPitch(True)
        f_dur.setPixelSize(11)
        f_dur.setWeight(QFont.Weight.Bold)
        fm_title = QFontMetrics(f_title)

        row_h = 30.0
        for idx, (title, dur_ms, dur_str, status) in enumerate(self._items):
            y = 6.0 + idx * row_h
            cy = y + row_h / 2.0
            col_hex = status_colors.get(status, "#64748b")

            # 状态圆点
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(col_hex))
            painter.drawEllipse(QRectF(4.0, cy - 3.5, 7.0, 7.0))

            # 截断标题
            painter.setFont(f_title)
            painter.setPen(QColor("#1e293b"))
            elided = fm_title.elidedText(title, Qt.TextElideMode.ElideRight, int(title_w))
            painter.drawText(QRectF(18.0, y, title_w, row_h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

            # 条形轨道
            track_rect = QRectF(bar_x, cy - 5.0, bar_max_w, 10.0)
            painter.setBrush(QColor("#f1f5f9"))
            painter.drawRoundedRect(track_rect, 5.0, 5.0)

            # 条形填充
            ratio = max(0.04, min(1.0, max(dur_ms, 1) / float(max_ms)))
            fill_w = max(8.0, bar_max_w * ratio)
            painter.setBrush(QColor(col_hex))
            painter.drawRoundedRect(QRectF(bar_x, cy - 5.0, fill_w, 10.0), 5.0, 5.0)

            # 右侧耗时文本
            painter.setFont(f_dur)
            painter.setPen(QColor(col_hex if status in ("failed", "broken") else "#475569"))
            painter.drawText(
                QRectF(bar_x + bar_max_w + 8.0, y, dur_w, row_h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                dur_str,
            )


# ==============================================================================
# 现代纯白 Allure 可视化测试报告主看板
# ==============================================================================
class AllureDashboardWidget(QFrame):
    """
    现代纯白 Allure 可视化测试报告看板：
    - 顶部极简下划线 Tab 栏（总览 / 缺陷分析 / 多维图表 / 测试套件），取代局促的内嵌侧边栏
    - 纯白卡片 + 精致细灰边框 + 真矢量环形图/柱状图/Top 条形图
    - 100% 兼容现有移动 IM 控制台与报告中心调用契约
    """

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.current_role: str = "business"
        self.current_data: Dict[str, Any] = {}
        self.nav_btns: List[QPushButton] = []
        self._init_ui()
        self.reset_to_ready_state()

    def _init_ui(self) -> None:
        self.setObjectName("allureDashboardWidget")
        self.setMinimumHeight(50)
        self.setStyleSheet("""
            AllureDashboardWidget#allureDashboardWidget {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
            AllureDashboardWidget#allureDashboardWidget QStackedWidget#allureStack,
            AllureDashboardWidget#allureDashboardWidget QWidget#allureWrap {
                background-color: transparent;
                border: none;
            }
        """)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ================= 1. 顶部极简下划线 Tab 导航栏 =================
        self.top_nav_bar = QFrame()
        self.top_nav_bar.setObjectName("allureTopNav")
        self.top_nav_bar.setFixedHeight(40)
        self.top_nav_bar.setStyleSheet("""
            QFrame#allureTopNav {
                background-color: #ffffff;
                border: none;
                border-bottom: 1px solid #e2e8f0;
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
        """)
        nav_layout = QHBoxLayout(self.top_nav_bar)
        nav_layout.setContentsMargins(14, 0, 14, 0)
        nav_layout.setSpacing(6)

        self._tab_defs = [
            ("总览", 0),
            ("缺陷分析", 1),
            ("多维图表", 2),
            ("测试套件", 3),
        ]
        for label, idx in self._tab_defs:
            btn = QPushButton(label)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedHeight(39)
            btn.clicked.connect(lambda _ch=False, i=idx: self.switch_nav_page(i))
            nav_layout.addWidget(btn)
            self.nav_btns.append(btn)

        nav_layout.addStretch()

        # 右侧紧凑元信息：时间 + 任务编号 + 视角徽章
        self.lbl_time_range = QLabel("等待启动测试任务")
        self.lbl_time_range.setStyleSheet("color: #64748b; font-size: 11px; background: transparent; border: none;")
        nav_layout.addWidget(self.lbl_time_range)

        self.lbl_task_badge = QLabel("等待执行")
        self.lbl_task_badge.setStyleSheet(
            "background-color: #ffffff; color: #475569; font-size: 11px; font-weight: 600; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;"
        )
        nav_layout.addWidget(self.lbl_task_badge)

        self.lbl_role_badge = QLabel("业务精简视角")
        self.lbl_role_badge.setStyleSheet(
            "background-color: #eff6ff; color: #2563eb; font-size: 11px; font-weight: 700; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;"
        )
        nav_layout.addWidget(self.lbl_role_badge)

        root_layout.addWidget(self.top_nav_bar)

        # 兼容历史属性访问（无外部破坏风险）
        self.sidebar = self.top_nav_bar

        # ================= 2. 多视图堆栈内容区 =================
        self.stack = QStackedWidget()
        self.stack.setObjectName("allureStack")
        self.stack.setMinimumHeight(40)

        self.page_overview = self._create_overview_page()
        self.page_categories = self._create_categories_page()
        self.page_charts = self._create_charts_page()
        self.page_suites = self._create_suites_page()

        self.stack.addWidget(self.page_overview)    # 0
        self.stack.addWidget(self.page_categories)  # 1
        self.stack.addWidget(self.page_charts)      # 2
        self.stack.addWidget(self.page_suites)      # 3

        root_layout.addWidget(self.stack, stretch=1)
        self._update_nav_styles(0)

    def switch_nav_page(self, index: int) -> None:
        """切换顶部 Tab 对应的报告视图"""
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
            self._update_nav_styles(index)

    def _update_nav_styles(self, active_index: int) -> None:
        for idx, btn in enumerate(self.nav_btns):
            if idx == active_index:
                btn.setStyleSheet("""
                    QPushButton {
                        background: transparent;
                        border: none;
                        border-bottom: 2px solid #2563eb;
                        color: #2563eb;
                        font-size: 12px;
                        font-weight: 700;
                        padding: 0 10px;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background: transparent;
                        border: none;
                        border-bottom: 2px solid transparent;
                        color: #64748b;
                        font-size: 12px;
                        font-weight: 600;
                        padding: 0 10px;
                    }
                    QPushButton:hover {
                        color: #0f172a;
                    }
                """)

    # ------------------------------------------------------------------
    # 公共卡片构造辅件
    # ------------------------------------------------------------------
    @staticmethod
    def _create_kpi_tile(title: str, val: str, sub: str, accent: str) -> Tuple[QFrame, QLabel, QLabel]:
        card = QFrame()
        card.setObjectName("allureKpiTile")
        card.setFixedHeight(64)
        card.setStyleSheet(f"""
            QFrame#allureKpiTile {{
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-left: 3px solid {accent};
                border-radius: 8px;
            }}
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(12, 7, 12, 7)
        lay.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        lbl_t = QLabel(title)
        lbl_t.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600;")
        top.addWidget(lbl_t)
        top.addStretch()
        lay.addLayout(top)

        bot = QHBoxLayout()
        bot.setContentsMargins(0, 0, 0, 0)
        bot.setSpacing(8)
        lbl_v = QLabel(val)
        lbl_v.setStyleSheet(f"color: {accent}; font-size: 18px; font-weight: 800;")
        lbl_s = QLabel(sub)
        lbl_s.setStyleSheet("color: #94a3b8; font-size: 11px;")
        bot.addWidget(lbl_v)
        bot.addWidget(lbl_s, 1, Qt.AlignmentFlag.AlignBottom)
        lay.addLayout(bot)
        return card, lbl_v, lbl_s

    @staticmethod
    def _create_status_bar_row(name: str, color: str) -> Tuple[QWidget, QFrame, QLabel]:
        """构建单条四态占比进度行（圆点 + 名称 + 比例条 + 数值）"""
        row_w = QWidget()
        row_w.setObjectName("allureWrap")
        lay = QHBoxLayout(row_w)
        lay.setContentsMargins(0, 2, 0, 2)
        lay.setSpacing(8)

        dot = QFrame()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background-color: {color}; border-radius: 4px; border: none;")
        lay.addWidget(dot)

        lbl_name = QLabel(name)
        lbl_name.setFixedWidth(32)
        lbl_name.setStyleSheet("color: #334155; font-size: 12px; font-weight: 600;")
        lay.addWidget(lbl_name)

        track = QFrame()
        track.setObjectName("statusBarTrack")
        track.setFixedHeight(6)
        track.setStyleSheet("QFrame#statusBarTrack { background-color: #f1f5f9; border-radius: 3px; border: none; }")
        t_lay = QHBoxLayout(track)
        t_lay.setContentsMargins(0, 0, 0, 0)
        t_lay.setSpacing(0)

        fill = QFrame()
        fill.setFixedHeight(6)
        fill.setStyleSheet(f"background-color: {color}; border-radius: 3px; border: none;")
        fill.setFixedWidth(0)
        t_lay.addWidget(fill)
        t_lay.addStretch(1)
        lay.addWidget(track, stretch=1)

        lbl_val = QLabel("0 (0%)")
        lbl_val.setFixedWidth(68)
        lbl_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lbl_val.setStyleSheet(
            "color: #475569; font-size: 11px; font-weight: 600; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;"
        )
        lay.addWidget(lbl_val)
        return row_w, fill, lbl_val

    @staticmethod
    def _update_status_bar_row(fill: QFrame, lbl_val: QLabel, count: int, total: int) -> None:
        pct = int(round((count / total) * 100)) if total > 0 else 0
        lbl_val.setText(f"{count} ({pct}%)")
        track = fill.parentWidget()
        track_w = track.width() if (track and track.width() > 20) else 100
        fill_w = max(4, int(round(track_w * (count / float(total))))) if (total > 0 and count > 0) else 0
        fill.setFixedWidth(fill_w)

    # ------------------------------------------------------------------
    # 页面 0: 总览 (Overview)
    # ------------------------------------------------------------------
    def _create_overview_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("allureWrap")
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        self.overview_scroll = QScrollArea()
        self.overview_scroll.setWidgetResizable(True)
        self.overview_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.overview_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        content_area = QWidget()
        content_area.setObjectName("allureWrap")
        root = QVBoxLayout(content_area)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(12)

        # Row 1: 4 张紧凑 KPI 卡片
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(10)
        kpi_total_c, self.kpi_total_val, self.kpi_total_sub = self._create_kpi_tile("总用例数", "0", "等待执行", "#2563eb")
        kpi_rate_c, self.kpi_rate_val, self.kpi_rate_sub = self._create_kpi_tile("通过率", "0%", "通过 0 / 0", "#10b981")
        kpi_fail_c, self.kpi_fail_val, self.kpi_fail_sub = self._create_kpi_tile("失败与异常", "0", "失败 0 · 异常 0", "#ef4444")
        kpi_dur_c, self.kpi_dur_val, self.kpi_dur_sub = self._create_kpi_tile("总执行耗时", "0ms", "均耗 0ms", "#7c3aed")
        kpi_row.addWidget(kpi_total_c)
        kpi_row.addWidget(kpi_rate_c)
        kpi_row.addWidget(kpi_fail_c)
        kpi_row.addWidget(kpi_dur_c)
        root.addLayout(kpi_row)

        # Row 2: 左 36% 环形图+四态进度 | 右 64% 用例明细清单
        split_row = QHBoxLayout()
        split_row.setSpacing(12)

        # 左卡：结果概览
        left_card = QFrame()
        left_card.setObjectName("allureOverviewLeft")
        left_card.setMinimumWidth(250)
        left_card.setStyleSheet("""
            QFrame#allureOverviewLeft {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        l_lay = QVBoxLayout(left_card)
        l_lay.setContentsMargins(14, 12, 14, 12)
        l_lay.setSpacing(10)

        lbl_l_head = QLabel("结果概览")
        lbl_l_head.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 700;")
        l_lay.addWidget(lbl_l_head)

        self.donut = AllureDonutWidget(size=132)
        l_lay.addWidget(self.donut, alignment=Qt.AlignmentFlag.AlignCenter)

        bars_box = QVBoxLayout()
        bars_box.setSpacing(5)
        w_p, self.ov_fill_passed, self.ov_lbl_passed = self._create_status_bar_row("通过", "#10b981")
        w_f, self.ov_fill_failed, self.ov_lbl_failed = self._create_status_bar_row("失败", "#ef4444")
        w_b, self.ov_fill_broken, self.ov_lbl_broken = self._create_status_bar_row("异常", "#f59e0b")
        w_s, self.ov_fill_skipped, self.ov_lbl_skipped = self._create_status_bar_row("跳过", "#94a3b8")
        for rw in (w_p, w_f, w_b, w_s):
            bars_box.addWidget(rw)
        l_lay.addLayout(bars_box)
        l_lay.addStretch()

        split_row.addWidget(left_card, stretch=4)

        # 右卡：用例执行明细
        right_card = QFrame()
        right_card.setObjectName("allureOverviewRight")
        right_card.setStyleSheet("""
            QFrame#allureOverviewRight {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        r_lay = QVBoxLayout(right_card)
        r_lay.setContentsMargins(14, 12, 14, 12)
        r_lay.setSpacing(8)

        r_head = QHBoxLayout()
        r_head.setContentsMargins(0, 0, 0, 0)
        self.lbl_cases_header = QLabel("用例执行明细")
        self.lbl_cases_header.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 700;")
        r_head.addWidget(self.lbl_cases_header)
        r_head.addStretch()

        self.lbl_cases_summary_pill = QLabel("等待执行")
        self.lbl_cases_summary_pill.setStyleSheet(
            "background-color: #ffffff; color: #64748b; font-size: 11px; font-weight: 600; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;"
        )
        r_head.addWidget(self.lbl_cases_summary_pill)
        r_lay.addLayout(r_head)

        self.cases_scroll = QScrollArea()
        self.cases_scroll.setMinimumHeight(170)
        self.cases_scroll.setWidgetResizable(True)
        self.cases_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.cases_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.cases_container = QWidget()
        self.cases_container.setObjectName("allureWrap")
        self.cases_list_layout = QVBoxLayout(self.cases_container)
        self.cases_list_layout.setContentsMargins(0, 0, 4, 0)
        self.cases_list_layout.setSpacing(6)
        self.cases_scroll.setWidget(self.cases_container)
        r_lay.addWidget(self.cases_scroll, stretch=1)

        split_row.addWidget(right_card, stretch=7)
        root.addLayout(split_row, stretch=1)

        self.overview_scroll.setWidget(content_area)
        page_layout.addWidget(self.overview_scroll)
        return page

    # ------------------------------------------------------------------
    # 页面 1: 缺陷分析 (Categories)
    # ------------------------------------------------------------------
    def _create_categories_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("allureWrap")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        head_box = QHBoxLayout()
        lbl_title = QLabel("缺陷分类与报错追踪")
        lbl_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a;")
        head_box.addWidget(lbl_title)

        self.lbl_cat_page_badge = QLabel("0 项缺陷")
        self.lbl_cat_page_badge.setStyleSheet(
            "background-color: #ffffff; color: #64748b; font-size: 11px; font-weight: 600; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;"
        )
        head_box.addWidget(self.lbl_cat_page_badge)
        head_box.addStretch()
        layout.addLayout(head_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.cat_page_container = QWidget()
        self.cat_page_container.setObjectName("allureWrap")
        self.cat_page_layout = QVBoxLayout(self.cat_page_container)
        self.cat_page_layout.setContentsMargins(0, 0, 4, 0)
        self.cat_page_layout.setSpacing(10)

        scroll.setWidget(self.cat_page_container)
        layout.addWidget(scroll, stretch=1)
        return page

    # ------------------------------------------------------------------
    # 页面 2: 多维图表 (Charts & Metrics)
    # ------------------------------------------------------------------
    def _create_charts_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("allureWrap")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        container = QWidget()
        container.setObjectName("allureWrap")
        root = QVBoxLayout(container)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(12)

        # 上排：左 环形状态分布卡 | 右 耗时区间柱状图卡
        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        # 左卡：状态分布环形图 + 明细条
        dist_card = QFrame()
        dist_card.setObjectName("allureChartDistCard")
        dist_card.setStyleSheet("""
            QFrame#allureChartDistCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        d_lay = QVBoxLayout(dist_card)
        d_lay.setContentsMargins(14, 12, 14, 12)
        d_lay.setSpacing(10)

        lbl_d_title = QLabel("执行状态分布")
        lbl_d_title.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 700;")
        d_lay.addWidget(lbl_d_title)

        d_body = QHBoxLayout()
        d_body.setSpacing(16)
        self.chart_donut = AllureDonutWidget(size=126)
        d_body.addWidget(self.chart_donut, alignment=Qt.AlignmentFlag.AlignVCenter)

        d_bars = QVBoxLayout()
        d_bars.setSpacing(8)
        d_bars.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        cw_p, self.ch_fill_passed, self.ch_lbl_passed = self._create_status_bar_row("通过", "#10b981")
        cw_f, self.ch_fill_failed, self.ch_lbl_failed = self._create_status_bar_row("失败", "#ef4444")
        cw_b, self.ch_fill_broken, self.ch_lbl_broken = self._create_status_bar_row("异常", "#f59e0b")
        cw_s, self.ch_fill_skipped, self.ch_lbl_skipped = self._create_status_bar_row("跳过", "#94a3b8")
        for rw in (cw_p, cw_f, cw_b, cw_s):
            d_bars.addWidget(rw)
        d_body.addLayout(d_bars, stretch=1)
        d_lay.addLayout(d_body, stretch=1)
        top_row.addWidget(dist_card, stretch=5)

        # 右卡：耗时区间柱状图 + 极值统计
        dur_card = QFrame()
        dur_card.setObjectName("allureChartDurCard")
        dur_card.setStyleSheet("""
            QFrame#allureChartDurCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        u_lay = QVBoxLayout(dur_card)
        u_lay.setContentsMargins(14, 12, 14, 12)
        u_lay.setSpacing(6)

        u_head = QHBoxLayout()
        u_head.setContentsMargins(0, 0, 0, 0)
        lbl_u_title = QLabel("用例耗时区间分布")
        lbl_u_title.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 700;")
        u_head.addWidget(lbl_u_title)
        u_head.addStretch()

        self.lbl_dur_metrics = QLabel("均耗 0ms · 最慢 0ms")
        self.lbl_dur_metrics.setStyleSheet(
            "color: #64748b; font-size: 11px; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;"
        )
        u_head.addWidget(self.lbl_dur_metrics)
        u_lay.addLayout(u_head)

        self.dur_bar_chart = DurationBarChartWidget()
        u_lay.addWidget(self.dur_bar_chart, stretch=1)
        top_row.addWidget(dur_card, stretch=5)

        root.addLayout(top_row)

        # 下排：Top 耗时与异常用例横向排行卡
        top_cases_card = QFrame()
        top_cases_card.setObjectName("allureTopCasesCard")
        top_cases_card.setStyleSheet("""
            QFrame#allureTopCasesCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        tc_lay = QVBoxLayout(top_cases_card)
        tc_lay.setContentsMargins(14, 12, 14, 12)
        tc_lay.setSpacing(8)

        tc_head = QHBoxLayout()
        tc_head.setContentsMargins(0, 0, 0, 0)
        lbl_tc_title = QLabel("用例耗时与异常排行 (Top 6)")
        lbl_tc_title.setStyleSheet("color: #0f172a; font-size: 13px; font-weight: 700;")
        tc_head.addWidget(lbl_tc_title)
        tc_head.addStretch()

        lbl_tc_sub = QLabel("优先置顶失败/异常用例，其次按耗时降序")
        lbl_tc_sub.setStyleSheet("color: #94a3b8; font-size: 11px;")
        tc_head.addWidget(lbl_tc_sub)
        tc_lay.addLayout(tc_head)

        self.top_cases_chart = TopCasesBarChartWidget()
        tc_lay.addWidget(self.top_cases_chart)
        root.addWidget(top_cases_card)

        root.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll, stretch=1)
        return page

    # ------------------------------------------------------------------
    # 页面 3: 测试套件 (Suites)
    # ------------------------------------------------------------------
    def _create_suites_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("allureWrap")
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        head_box = QHBoxLayout()
        lbl_title = QLabel("功能测试套件层级")
        lbl_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a;")
        head_box.addWidget(lbl_title)

        self.lbl_suites_page_badge = QLabel("0 个测试套")
        self.lbl_suites_page_badge.setStyleSheet(
            "background-color: #eff6ff; color: #2563eb; font-size: 11px; font-weight: 700; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;"
        )
        head_box.addWidget(self.lbl_suites_page_badge)
        head_box.addStretch()
        layout.addLayout(head_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        self.suites_page_container = QWidget()
        self.suites_page_container.setObjectName("allureWrap")
        self.suites_page_layout = QVBoxLayout(self.suites_page_container)
        self.suites_page_layout.setContentsMargins(0, 0, 4, 0)
        self.suites_page_layout.setSpacing(10)

        scroll.setWidget(self.suites_page_container)
        layout.addWidget(scroll, stretch=1)
        return page

    # ------------------------------------------------------------------
    # 状态与视角切换接口
    # ------------------------------------------------------------------
    def reset_to_ready_state(self) -> None:
        """重置为干净的初始就绪状态"""
        self.current_data = {
            "task_id": "等待执行",
            "report_path": "",
            "total": 0,
            "passed": 0,
            "failed": 0,
            "broken": 0,
            "skipped": 0,
            "percent": 0,
            "duration_ms": 0,
            "duration_str": "0ms",
            "time_range": "尚未执行测试",
            "suites": [],
            "categories": [],
            "cases": [],
            "env": [],
        }
        self.apply_report_data(self.current_data)

    def set_running_state(self, display_name: str = "当前用例") -> None:
        """测试执行中状态呈现"""
        self.lbl_task_badge.setText("运行中...")
        self.lbl_task_badge.setStyleSheet(
            "background-color: #eff6ff; color: #2563eb; font-size: 11px; font-weight: 700; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;"
        )
        self.lbl_time_range.setText(f"正在执行: {display_name}")
        self.lbl_cases_summary_pill.setText("实时执行中")
        self.lbl_cases_summary_pill.setStyleSheet(
            "background-color: #eff6ff; color: #2563eb; font-size: 11px; font-weight: 700; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;"
        )

        self._clear_layout(self.cases_list_layout)
        lbl_run = QLabel(f"正在执行测试任务 [{display_name}]，下方日志终端实时输出中，完成后自动生成报告。")
        lbl_run.setWordWrap(True)
        lbl_run.setStyleSheet("color: #2563eb; font-size: 12px; padding: 12px 4px;")
        self.cases_list_layout.addWidget(lbl_run)
        self.cases_list_layout.addStretch()

    def set_role_view(self, role: str) -> None:
        """切换业务精简视角 / 开发完整视角"""
        role_key = "tech" if role in ("tech", "完整视角") else "business"
        self.current_role = role_key

        if len(self.nav_btns) > 3:
            is_tech = role_key == "tech"
            self.nav_btns[3].setVisible(is_tech)
            if not is_tech and self.stack.currentIndex() == 3:
                self.switch_nav_page(0)

        if role_key == "tech":
            self.lbl_role_badge.setText("开发完整视角")
            self.lbl_role_badge.setStyleSheet(
                "background-color: #f5f3ff; color: #7c3aed; font-size: 11px; font-weight: 700; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #ddd6fe;"
            )
        else:
            self.lbl_role_badge.setText("业务精简视角")
            self.lbl_role_badge.setStyleSheet(
                "background-color: #eff6ff; color: #2563eb; font-size: 11px; font-weight: 700; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;"
            )

        self._render_cases_detail_list(self.current_data)

    # ------------------------------------------------------------------
    # 动态数据加载与渲染
    # ------------------------------------------------------------------
    def load_latest_report(self) -> None:
        data = AllureReportParser.parse_report(allow_fallback=True)
        self.apply_report_data(data)

    def load_report_from_path(self, report_dir: Optional[str] = None, results_dir: Optional[str] = None) -> None:
        data = AllureReportParser.parse_report(report_dir=report_dir, results_dir=results_dir, allow_fallback=False)
        self.apply_report_data(data)

    def apply_report_data(self, data: Dict[str, Any]) -> None:
        """将解析出的真实动态数据渲染到全部 4 个视图"""
        self.current_data = data
        total = int(data.get("total", 0) or 0)
        passed = int(data.get("passed", 0) or 0)
        failed = int(data.get("failed", 0) or 0)
        broken = int(data.get("broken", 0) or 0)
        skipped = int(data.get("skipped", 0) or 0)
        percent = int(round((passed / total) * 100)) if total > 0 else 0
        dur_ms = int(data.get("duration_ms", 0) or 0)
        dur_str = data.get("duration_str") or _format_duration_ms(dur_ms)

        # 1. 顶部元信息
        task_id = str(data.get("task_id", "等待执行"))
        short_id = task_id if len(task_id) <= 24 else (task_id[:22] + "...")
        self.lbl_task_badge.setText(short_id)
        self.lbl_task_badge.setStyleSheet(
            "background-color: #ffffff; color: #475569; font-size: 11px; font-weight: 600; "
            "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
            "padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;"
        )
        self.lbl_time_range.setText(data.get("time_range") or "尚未执行测试")

        # 2. 顶部 4 KPI
        self.kpi_total_val.setText(str(total))
        self.kpi_total_sub.setText(f"套件 {len(data.get('suites', []))} 个" if total > 0 else "等待执行")

        self.kpi_rate_val.setText(f"{percent}%")
        self.kpi_rate_sub.setText(f"通过 {passed} / {total}")

        bad_cnt = failed + broken
        self.kpi_fail_val.setText(str(bad_cnt))
        self.kpi_fail_sub.setText(f"失败 {failed} · 异常 {broken}")
        fail_col = "#ef4444" if bad_cnt > 0 else "#10b981"
        self.kpi_fail_val.setStyleSheet(f"color: {fail_col}; font-size: 18px; font-weight: 800;")

        avg_ms = int(round(dur_ms / total)) if total > 0 else 0
        self.kpi_dur_val.setText(dur_str)
        self.kpi_dur_sub.setText(f"均耗 {_format_duration_ms(avg_ms)}")

        # 3. 环形图 + 四态比例条（总览 & 图表页同步）
        self.donut.set_stats(total, passed, failed, broken, skipped)
        self.chart_donut.set_stats(total, passed, failed, broken, skipped)
        for fill, lbl, cnt in (
            (self.ov_fill_passed, self.ov_lbl_passed, passed),
            (self.ov_fill_failed, self.ov_lbl_failed, failed),
            (self.ov_fill_broken, self.ov_lbl_broken, broken),
            (self.ov_fill_skipped, self.ov_lbl_skipped, skipped),
            (self.ch_fill_passed, self.ch_lbl_passed, passed),
            (self.ch_fill_failed, self.ch_lbl_failed, failed),
            (self.ch_fill_broken, self.ch_lbl_broken, broken),
            (self.ch_fill_skipped, self.ch_lbl_skipped, skipped),
        ):
            self._update_status_bar_row(fill, lbl, cnt, total)

        # 4. 刷新各子视图
        self._render_cases_detail_list(data)
        self._render_categories_page(data)
        self._render_charts_page(data)
        self._render_suites_page(data)

    @staticmethod
    def _clear_layout(layout) -> None:
        while layout.count() > 0:
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    @staticmethod
    def _format_case_time(c: Dict[str, Any]) -> str:
        finish_time = c.get("finish_time", "")
        duration = c.get("duration", "")
        if finish_time and duration:
            return f"{finish_time} · {duration}"
        if finish_time:
            return finish_time
        return str(duration or "")

    @staticmethod
    def _format_case_full_title(c: Dict[str, Any]) -> str:
        """格式化执行用例标题，与左侧用例树 100% 保持一致"""
        raw_name = c.get("name", "未命名用例")
        if re.match(r"^\[P[0-4]\]\s+", raw_name):
            return raw_name

        priority = "P2"
        labels = c.get("labels", [])
        for lbl in labels:
            ln = lbl.get("name")
            lv = str(lbl.get("value", "")).lower()
            if ln == "tag" and lv in ("p0", "p1", "p2", "p3", "p4"):
                priority = lv.upper()
                break
        if priority == "P2":
            for lbl in labels:
                if lbl.get("name") == "severity":
                    sev = str(lbl.get("value", "")).upper()
                    sev_map = {"BLOCKER": "P0", "CRITICAL": "P1", "NORMAL": "P2", "MINOR": "P3", "TRIVIAL": "P4"}
                    for k, v in sev_map.items():
                        if k in sev:
                            priority = v
                            break

        full_name = c.get("fullName", "")
        func_name = ""
        class_name = ""
        if "#" in full_name:
            left_part, func_name = full_name.split("#", 1)
            parts = left_part.split(".")
            if parts:
                class_name = parts[-1]
        elif "::" in full_name:
            parts = full_name.split("::")
            func_name = parts[-1]
            if len(parts) >= 2 and parts[-2].startswith("Test"):
                class_name = parts[-2]

        m_param_in_raw = re.search(r"\[([^\]]+)\]$", raw_name)
        if m_param_in_raw:
            return f"[{priority}] [{m_param_in_raw.group(1).strip()}]"

        matched_param, p_from_cat = TestCatalogIndex.match_case_to_param(func_name, class_name, c)
        if p_from_cat:
            priority = p_from_cat
        if matched_param:
            return f"[{priority}] [{matched_param}]"

        cat_info = TestCatalogIndex.get_info(func_name, class_name)
        if cat_info:
            priority = cat_info.get("priority", priority)
            disp_name = cat_info.get("display_name", "")
            if disp_name:
                disp_name = re.sub(r"^\[P[0-4]\]\s*", "", disp_name).strip()
                return f"[{priority}] {disp_name}"

        clean_name = re.sub(r"^\[P[0-4]\]\s*", "", raw_name).strip()
        clean_name = re.sub(r"\s*\[[\d\w,\s\'-_]+\]$", "", clean_name).strip()
        return f"[{priority}] {clean_name}"

    @staticmethod
    def _get_summary_level3_title(cases: List[Dict[str, Any]]) -> str:
        if not cases:
            return ""
        titles: List[str] = []
        seen = set()
        for c in cases:
            t = TestCatalogIndex.get_case_level3_title(c)
            if t and t not in seen:
                seen.add(t)
                titles.append(t)
        if not titles:
            return ""
        if len(titles) == 1:
            return titles[0]
        if len(titles) == 2:
            return f"{titles[0]} / {titles[1]}"
        return f"{titles[0]} 等 {len(titles)} 项"

    def _build_case_row_card(self, c: Dict[str, Any], is_tech: bool) -> QFrame:
        """构建精致的纯白单条用例明细行（失败/异常时直接内嵌单行报错摘要）"""
        st = str(c.get("status", "unknown")).lower()
        palette = {
            "passed": ("#10b981", "#ecfdf5", "#059669", "#a7f3d0", "通过"),
            "failed": ("#ef4444", "#fef2f2", "#dc2626", "#fecdd3", "失败"),
            "broken": ("#f59e0b", "#fffbeb", "#d97706", "#fde68a", "异常"),
            "skipped": ("#94a3b8", "#ffffff", "#64748b", "#e2e8f0", "跳过"),
        }
        dot_col, badge_bg, badge_fg, badge_bd, badge_txt = palette.get(
            st, ("#94a3b8", "#ffffff", "#64748b", "#e2e8f0", st)
        )

        row_card = QFrame()
        row_card.setObjectName("allureCaseRow")
        border_col = "#fecdd3" if st == "failed" else ("#fde68a" if st == "broken" else "#f1f5f9")
        row_card.setStyleSheet(f"""
            QFrame#allureCaseRow {{
                background-color: #ffffff;
                border: 1px solid {border_col};
                border-radius: 6px;
            }}
            QFrame#allureCaseRow:hover {{
                border-color: #cbd5e1;
            }}
        """)
        v_lay = QVBoxLayout(row_card)
        v_lay.setContentsMargins(10, 7, 10, 7)
        v_lay.setSpacing(4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)

        dot = QFrame()
        dot.setFixedSize(7, 7)
        dot.setStyleSheet(f"background-color: {dot_col}; border-radius: 3.5px; border: none;")
        top.addWidget(dot)

        title = self._format_case_full_title(c)
        lbl_name = QLabel(title)
        lbl_name.setWordWrap(False)
        font_fam = "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;" if is_tech else ""
        weight = "700" if st in ("failed", "broken") else "600"
        name_col = badge_fg if st in ("failed", "broken") else "#1e293b"
        lbl_name.setStyleSheet(f"color: {name_col}; font-size: 12px; font-weight: {weight}; {font_fam}")
        lbl_name.setToolTip(title)
        top.addWidget(lbl_name, stretch=1)

        t_str = self._format_case_time(c)
        if t_str:
            lbl_time = QLabel(t_str)
            lbl_time.setStyleSheet(
                "color: #94a3b8; font-size: 11px; "
                "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace;"
            )
            top.addWidget(lbl_time)

        lbl_badge = QLabel(badge_txt)
        lbl_badge.setStyleSheet(
            f"background-color: {badge_bg}; color: {badge_fg}; border: 1px solid {badge_bd}; "
            "border-radius: 4px; padding: 1px 7px; font-size: 11px; font-weight: 700;"
        )
        top.addWidget(lbl_badge)
        v_lay.addLayout(top)

        err_msg = c.get("error_msg", "")
        if err_msg and st in ("failed", "broken"):
            lbl_err = QLabel(err_msg)
            lbl_err.setWordWrap(True)
            lbl_err.setToolTip(err_msg)
            lbl_err.setStyleSheet(
                f"color: {badge_fg}; font-size: 11px; "
                "font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; "
                "padding-left: 15px;"
            )
            v_lay.addWidget(lbl_err)

        return row_card

    def _render_cases_detail_list(self, data: Optional[Dict[str, Any]] = None) -> None:
        target_data = data if data is not None else self.current_data
        cases = target_data.get("cases", [])
        self._clear_layout(self.cases_list_layout)

        if not cases:
            self.lbl_cases_header.setText("用例执行明细")
            self.lbl_cases_summary_pill.setText("等待执行")
            self.lbl_cases_summary_pill.setStyleSheet(
                "background-color: #ffffff; color: #64748b; font-size: 11px; font-weight: 600; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;"
            )
            lbl_empty = QLabel("暂无测试执行数据，请在左侧选择测试用例并点击运行，测试完成后结果将实时呈现在此。")
            lbl_empty.setWordWrap(True)
            lbl_empty.setStyleSheet("color: #94a3b8; font-size: 12px; padding: 16px 4px;")
            self.cases_list_layout.addWidget(lbl_empty)
            self.cases_list_layout.addStretch()
            return

        is_tech = self.current_role == "tech"
        defects = [c for c in cases if c.get("status") in ("failed", "broken")]
        others = [c for c in cases if c.get("status") not in ("failed", "broken")]
        lvl3 = self._get_summary_level3_title(cases)
        self.lbl_cases_header.setText(f"用例执行明细 · {lvl3}" if lvl3 else "用例执行明细")

        if defects:
            self.lbl_cases_summary_pill.setText(f"{len(defects)} 项异常需关注")
            self.lbl_cases_summary_pill.setStyleSheet(
                "background-color: #fef2f2; color: #dc2626; font-size: 11px; font-weight: 700; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #fecdd3;"
            )
        else:
            self.lbl_cases_summary_pill.setText(f"全部通过 ({len(cases)} 项)")
            self.lbl_cases_summary_pill.setStyleSheet(
                "background-color: #ecfdf5; color: #059669; font-size: 11px; font-weight: 700; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #a7f3d0;"
            )

        ordered = defects + others
        for c in ordered:
            self.cases_list_layout.addWidget(self._build_case_row_card(c, is_tech=is_tech))
        self.cases_list_layout.addStretch()

    def _render_categories_page(self, data: Dict[str, Any]) -> None:
        self._clear_layout(self.cat_page_layout)
        cats = data.get("categories", [])
        failed_cases = [tc for tc in data.get("cases", []) if tc.get("status") in ("failed", "broken")]

        if cats or failed_cases:
            badge_cnt = len(cats) if cats else 1
            self.lbl_cat_page_badge.setText(f"{badge_cnt} 类 · {len(failed_cases)} 条异常")
            self.lbl_cat_page_badge.setStyleSheet(
                "background-color: #fef2f2; color: #dc2626; font-size: 11px; font-weight: 700; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #fecdd3;"
            )
            render_cats = cats or [{"name": "测试执行异常", "count": len(failed_cases)}]
            for c in render_cats:
                card = QFrame()
                card.setObjectName("allureCatItemCard")
                card.setStyleSheet("""
                    QFrame#allureCatItemCard {
                        background-color: #ffffff;
                        border: 1px solid #e2e8f0;
                        border-left: 3px solid #ef4444;
                        border-radius: 8px;
                    }
                """)
                c_lay = QVBoxLayout(card)
                c_lay.setContentsMargins(14, 10, 14, 10)
                c_lay.setSpacing(8)

                head = QHBoxLayout()
                lbl_n = QLabel(str(c.get("name", "Test defects")))
                lbl_n.setStyleSheet("font-weight: 700; color: #0f172a; font-size: 13px;")
                head.addWidget(lbl_n)
                head.addStretch()

                lbl_cnt = QLabel(f"影响 {c.get('count', 0)} 条")
                lbl_cnt.setStyleSheet(
                    "background: #fef2f2; color: #dc2626; font-weight: 700; font-size: 11px; "
                    "padding: 2px 8px; border-radius: 4px; border: 1px solid #fecdd3;"
                )
                head.addWidget(lbl_cnt)
                c_lay.addLayout(head)

                for tc in failed_cases:
                    c_lay.addWidget(self._build_case_row_card(tc, is_tech=True))
                self.cat_page_layout.addWidget(card)
        else:
            self.lbl_cat_page_badge.setText("0 项缺陷")
            self.lbl_cat_page_badge.setStyleSheet(
                "background-color: #ecfdf5; color: #059669; font-size: 11px; font-weight: 700; "
                "padding: 2px 8px; border-radius: 4px; border: 1px solid #a7f3d0;"
            )
            card = QFrame()
            card.setObjectName("allureCatEmptyCard")
            card.setStyleSheet("""
                QFrame#allureCatEmptyCard {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 8px;
                }
            """)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(20, 28, 20, 28)
            c_lay.setSpacing(6)
            lbl_ok = QLabel("当前无缺陷分类")
            lbl_ok.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_ok.setStyleSheet("font-size: 14px; font-weight: 700; color: #059669;")
            lbl_sub = QLabel("所有已执行用例均验证通过，或尚未运行测试任务。")
            lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_sub.setStyleSheet("color: #94a3b8; font-size: 12px;")
            c_lay.addWidget(lbl_ok)
            c_lay.addWidget(lbl_sub)
            self.cat_page_layout.addWidget(card)

        self.cat_page_layout.addStretch()

    def _render_charts_page(self, data: Dict[str, Any]) -> None:
        cases = data.get("cases", [])
        dur_fast = dur_norm = dur_slow = dur_warn = 0
        durations: List[int] = []
        ranked: List[Tuple[str, int, str, str]] = []

        for tc in cases:
            ms = int(tc.get("duration_ms", 0) or 0)
            if ms <= 0:
                d_str = str(tc.get("duration", ""))
                if "ms" in d_str:
                    try:
                        ms = int(float(d_str.replace("ms", "").strip()))
                    except Exception:
                        ms = 0
                elif "s" in d_str:
                    try:
                        ms = int(float(d_str.replace("s", "").strip()) * 1000)
                    except Exception:
                        ms = 0
            durations.append(ms)
            if ms < 1000:
                dur_fast += 1
            elif ms <= 5000:
                dur_norm += 1
            elif ms <= 10000:
                dur_slow += 1
            else:
                dur_warn += 1

            ranked.append((
                self._format_case_full_title(tc),
                ms,
                tc.get("duration") or _format_duration_ms(ms),
                str(tc.get("status", "unknown")).lower(),
            ))

        self.dur_bar_chart.set_buckets(dur_fast, dur_norm, dur_slow, dur_warn)

        if durations:
            avg_ms = int(round(sum(durations) / len(durations)))
            max_ms = max(durations)
            min_ms = min(durations)
            self.lbl_dur_metrics.setText(
                f"均耗 {_format_duration_ms(avg_ms)} · 最慢 {_format_duration_ms(max_ms)} · 最快 {_format_duration_ms(min_ms)}"
            )
        else:
            self.lbl_dur_metrics.setText("均耗 0ms · 最慢 0ms")

        # 失败/异常置顶，其余按耗时降序
        ranked.sort(key=lambda item: (0 if item[3] in ("failed", "broken") else 1, -item[1]))
        self.top_cases_chart.set_items(ranked[:6])

    def _render_suites_page(self, data: Dict[str, Any]) -> None:
        self._clear_layout(self.suites_page_layout)
        suites = data.get("suites", [])
        self.lbl_suites_page_badge.setText(f"{len(suites)} 个测试套")

        if suites:
            cases = data.get("cases", [])
            for s in suites:
                card = QFrame()
                card.setObjectName("allureSuiteCard")
                card.setStyleSheet("""
                    QFrame#allureSuiteCard {
                        background-color: #ffffff;
                        border: 1px solid #e2e8f0;
                        border-radius: 8px;
                    }
                """)
                s_lay = QVBoxLayout(card)
                s_lay.setContentsMargins(14, 10, 14, 10)
                s_lay.setSpacing(8)

                head = QHBoxLayout()
                lbl_name = QLabel(str(s.get("name", "tests")))
                lbl_name.setStyleSheet("font-weight: 700; color: #0f172a; font-size: 13px;")
                head.addWidget(lbl_name)
                head.addStretch()

                s_tot = int(s.get("total", 0) or 0)
                s_bad = int(s.get("failed", 0) or 0)
                bg_col = "#fef2f2" if s_bad > 0 else "#ecfdf5"
                fg_col = "#dc2626" if s_bad > 0 else "#059669"
                bd_col = "#fecdd3" if s_bad > 0 else "#a7f3d0"
                lbl_badge = QLabel(f"共 {s_tot} 项 · 异常 {s_bad}")
                lbl_badge.setStyleSheet(
                    f"background-color: {bg_col}; color: {fg_col}; border: 1px solid {bd_col}; "
                    "font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px;"
                )
                head.addWidget(lbl_badge)
                s_lay.addLayout(head)

                for c in cases:
                    s_lay.addWidget(self._build_case_row_card(c, is_tech=True))
                self.suites_page_layout.addWidget(card)
        else:
            card = QFrame()
            card.setObjectName("allureSuiteEmptyCard")
            card.setStyleSheet("""
                QFrame#allureSuiteEmptyCard {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 8px;
                }
            """)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(20, 28, 20, 28)
            c_lay.setSpacing(6)
            lbl_empty = QLabel("暂无测试套件数据")
            lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty.setStyleSheet("font-size: 14px; font-weight: 700; color: #475569;")
            lbl_tip = QLabel("请在左侧选择测试用例并点击运行，测试完成后套件层级与结果将自动呈现。")
            lbl_tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_tip.setStyleSheet("color: #94a3b8; font-size: 12px;")
            c_lay.addWidget(lbl_empty)
            c_lay.addWidget(lbl_tip)
            self.suites_page_layout.addWidget(card)

        self.suites_page_layout.addStretch()
