# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - Allure 原生看板
=======================================================
零 WebView、纯原生 PyQt6 极速自绘 1:1 像素级复刻 Allure 看板：
1. 强大的动态报告解析引擎 (AllureReportParser)：
   - 自动扫描并解析最新 Allure HTML 报告 (widgets/*.json + data/test-cases/*.json)
   - 自动回退解析原始结果文件 (allure_results/*-result.json)
   - 彻底告别任何硬编码假数据，每次测试执行完成后毫秒级动态实时加载
2. 环形进度仪表盘 (多状态彩段圆环 + 动态大字总数 + 动态通过率)
3. 环形图右侧核心空白区优化：
   - 4 大状态细分胶囊 (通过/失败/异常/跳过)
   - 执行耗时与套件元信息
   - 本次测试执行用例的动态明细滚动清单 (名称、状态图标、耗时)
4. 动态测试套列表、动态缺陷类别卡片与真实运行环境卡片
"""
from __future__ import annotations
import os
import re
import glob
import json
from datetime import datetime
from typing import Optional, Dict, Any, List, Tuple

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QScrollArea, QSizePolicy,
    QStackedWidget
)
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont

from desktop_app.core.paths import REPORTS_DIR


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

            # 直接是报告目录且包含 widgets/summary.json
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
                # 扫描子目录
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
            # 排序：时间降序
            candidates.sort(key=lambda x: x[0], reverse=True)
            # 优先选择有执行数据的最新报告
            for mtime, p_dir, tot in candidates:
                if tot > 0:
                    return p_dir
            # 若均为 0 则返回最新的报告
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
    def parse_report(cls, report_dir: Optional[str] = None, results_dir: Optional[str] = None, allow_fallback: bool = False) -> Dict[str, Any]:
        """
        全动态解析 Allure 报告或结果目录：
        优先解析指定任务的 HTML 报告 widgets/*.json，若未生成则快速解析 results_dir/*.json
        当未传入指定路径时，仅在 allow_fallback=True 时才扫描历史旧报告
        """
        # 确定目标报告与结果路径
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
            "duration_str": "0s",
            "time_range": "等待启动测试任务",
            "suites": [],
            "categories": [],
            "cases": [],
            "env": [
                {"name": "Appium Server", "value": "127.0.0.1:4723 (主设备)"},
                {"name": "Python Version", "value": "3.13 (Native 64-bit)"},
                {"name": "Framework", "value": "Pytest + Appium + Allure"},
                {"name": "OS Platform", "value": "Windows (原生桌面版)"}
            ]
        }

        # 1. 优先读取编译好的 HTML 报告
        if target_report and os.path.exists(os.path.join(target_report, "widgets", "summary.json")):
            data["task_id"] = os.path.basename(target_report)
            cls._parse_html_widgets(target_report, data)
            return data

        # 2. 回退直接解析原始结果目录
        if target_results and os.path.isdir(target_results):
            data["task_id"] = os.path.basename(target_results)
            cls._parse_raw_results(target_results, data)
            return data

        return data

    @staticmethod
    def _parse_html_widgets(report_dir: str, data: Dict[str, Any]):
        """从 Allure HTML widgets 目录提取全量统计"""
        # 1. summary.json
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
            dur = t_info.get("duration", 0)
            data["duration_ms"] = dur
            if dur < 1000:
                data["duration_str"] = f"{dur}ms"
            else:
                data["duration_str"] = f"{dur / 1000.0:.2f}s"

            st = t_info.get("start", 0)
            sp = t_info.get("stop", 0)
            if st and sp:
                t1 = datetime.fromtimestamp(st / 1000.0).strftime("%Y/%m/%d %H:%M:%S")
                t2 = datetime.fromtimestamp(sp / 1000.0).strftime("%H:%M:%S")
                data["time_range"] = f"{t1} - {t2} ({data['duration_str']})"
        except Exception:
            pass

        # 2. suites.json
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
                        "failed": s_st.get("failed", 0) + s_st.get("broken", 0)
                    })
            except Exception:
                pass

        # 3. categories.json
        cat_f = os.path.join(report_dir, "widgets", "categories.json")
        if os.path.exists(cat_f):
            try:
                with open(cat_f, "r", encoding="utf-8") as f:
                    c_list = json.load(f).get("items", [])
                for c in c_list:
                    c_st = c.get("statistic", {})
                    data["categories"].append({
                        "name": c.get("name", "Test defects"),
                        "count": c_st.get("total", 0)
                    })
            except Exception:
                pass

        # 4. individual cases from data/test-cases
        tc_dir = os.path.join(report_dir, "data", "test-cases")
        if os.path.exists(tc_dir):
            for cf in glob.glob(os.path.join(tc_dir, "*.json")):
                try:
                    with open(cf, "r", encoding="utf-8") as f:
                        cd = json.load(f)
                    dur = cd.get("time", {}).get("duration", 0)
                    dur_str = f"{dur}ms" if dur < 1000 else f"{dur/1000.0:.1f}s"
                    stop_ts = cd.get("time", {}).get("stop", 0)
                    finish_time = datetime.fromtimestamp(stop_ts / 1000.0).strftime("%H:%M:%S") if stop_ts else ""
                    data["cases"].append({
                        "name": cd.get("name", "未命名用例"),
                        "fullName": cd.get("fullName", ""),
                        "status": cd.get("status", "unknown"),
                        "duration": dur_str,
                        "finish_time": finish_time,
                        "stop": stop_ts,
                        "labels": cd.get("labels", []),
                        "parameters": cd.get("parameters", [])
                    })
                except Exception:
                    pass

    @staticmethod
    def _parse_raw_results(results_dir: str, data: Dict[str, Any]):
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
                status = cd.get("status", "unknown").lower()
                data["total"] += 1
                if status == "passed":
                    data["passed"] += 1
                elif status == "failed":
                    data["failed"] += 1
                elif status == "broken":
                    data["broken"] += 1
                elif status == "skipped":
                    data["skipped"] += 1

                # 动态提取真实所属套件名称 (支持 parentSuite, suite, package 或 fullName)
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

                # 动态聚合缺陷类别
                if status in ("failed", "broken"):
                    err_msg = cd.get("statusDetails", {}).get("message", "")
                    cat_name = "Test defects"
                    if "ConnectionError" in err_msg or "urlopen" in err_msg:
                        cat_name = "Device connection error"
                    elif "AssertionError" in err_msg:
                        cat_name = "Assertion error"
                    cat_map[cat_name] = cat_map.get(cat_name, 0) + 1

                st = cd.get("start", 0)
                sp = cd.get("stop", 0)
                if st:
                    min_start = min(min_start, st) if min_start else st
                if sp:
                    max_stop = max(max_stop, sp) if max_stop else sp

                dur = (sp - st) if (sp and st and sp >= st) else 0
                dur_str = f"{dur}ms" if dur < 1000 else f"{dur/1000.0:.1f}s"
                finish_time = datetime.fromtimestamp(sp / 1000.0).strftime("%H:%M:%S") if sp else ""

                data["cases"].append({
                    "name": cd.get("name", "未命名用例"),
                    "fullName": cd.get("fullName", ""),
                    "status": status,
                    "duration": dur_str,
                    "finish_time": finish_time,
                    "stop": sp,
                    "labels": cd.get("labels", []),
                    "parameters": cd.get("parameters", [])
                })
            except Exception:
                pass

        if data["total"] > 0:
            data["percent"] = int(round((data["passed"] / data["total"]) * 100))

        if min_start and max_stop and max_stop >= min_start:
            dur = max_stop - min_start
            data["duration_ms"] = dur
            data["duration_str"] = f"{dur}ms" if dur < 1000 else f"{dur/1000.0:.2f}s"
            t1 = datetime.fromtimestamp(min_start / 1000.0).strftime("%Y/%m/%d %H:%M:%S")
            t2 = datetime.fromtimestamp(max_stop / 1000.0).strftime("%H:%M:%S")
            data["time_range"] = f"{t1} - {t2} ({data['duration_str']})"

        # 动态套件填入
        for s_name, s_stat in suites_map.items():
            data["suites"].append({
                "name": s_name,
                "total": s_stat["total"],
                "passed": s_stat["passed"],
                "failed": s_stat["failed"]
            })

        for c_name, c_cnt in cat_map.items():
            data["categories"].append({
                "name": c_name,
                "count": c_cnt
            })


class AllureDonutWidget(QWidget):
    """
    原生自绘高保真 Allure 环形进度仪表盘 (多状态多色段圆环)：
    - 绿色 passed、红色 failed、橙黄 broken、浅灰 skipped
    - 中心大字展示实际通过率百分比
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.total = 0
        self.passed = 0
        self.failed = 0
        self.broken = 0
        self.skipped = 0
        self.percent = 0
        self.setFixedSize(140, 140)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_stats(self, total: int, passed: int, failed: int, broken: int = 0, skipped: int = 0):
        self.total = max(total, 0)
        self.passed = max(passed, 0)
        self.failed = max(failed, 0)
        self.broken = max(broken, 0)
        self.skipped = max(skipped, 0)
        if self.total > 0:
            self.percent = int(round((self.passed / self.total) * 100))
        else:
            self.percent = 0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w = float(self.width())
        h = float(self.height())
        side = min(w, h) - 18.0
        cx = w / 2.0
        cy = h / 2.0
        rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        pen_width = 13.0
        # 1. 底色灰圆环
        bg_pen = QPen(QColor("#f1f5f9"), pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        painter.setPen(bg_pen)
        painter.drawEllipse(rect)

        # 2. 多色分段弧线绘制
        if self.total > 0:
            start_angle = 90 * 16  # 从正上方 12 点钟开始

            segments = [
                (self.passed, QColor("#10b981")),   # 绿色 passed
                (self.failed, QColor("#ef4444")),   # 红色 failed
                (self.broken, QColor("#f59e0b")),   # 橙黄色 broken
                (self.skipped, QColor("#94a3b8")),  # 灰色 skipped
            ]

            curr_angle = start_angle
            for count, color in segments:
                if count <= 0:
                    continue
                span = int(round((count / float(self.total)) * 360.0 * 16.0))
                # 顺时针绘制 (负跨度)
                pen = QPen(color, pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
                painter.setPen(pen)
                painter.drawArc(rect, curr_angle, -span)
                curr_angle -= span
        else:
            # 空状态：淡灰整圈
            empty_pen = QPen(QColor("#e2e8f0"), pen_width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
            painter.setPen(empty_pen)
            painter.drawArc(rect, 0, 360 * 16)

        # 3. 绘制中心大字百分比
        painter.setPen(QColor("#0f172a"))
        font_pct = QFont("-apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', sans-serif", 18, QFont.Weight.Bold)
        painter.setFont(font_pct)
        pct_text = f"{self.percent}%"
        painter.drawText(QRectF(cx - 45.0, cy - 18.0, 90.0, 36.0), Qt.AlignmentFlag.AlignCenter, pct_text)


class TestCatalogIndex:
    """用例元数据目录索引缓存，用于执行结果名称与左侧树1:1精准对齐"""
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
    def _ensure_loaded(cls):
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
                            "params": t.get("params", [])
                        }
                        cls._func_map[f"{c_name}::{f_name}"] = info
                        if f_name not in cls._func_map:
                            cls._func_map[f_name] = info
                for t in file_obj.get("tests", []):
                    f_name = t.get("name", "")
                    info = {
                        "display_name": t.get("display_name", f_name),
                        "priority": t.get("priority", "P2"),
                        "params": t.get("params", [])
                    }
                    cls._func_map[f_name] = info
        except Exception:
            pass

    @classmethod
    def get_case_level3_title(cls, case_dict: Dict[str, Any]) -> str:
        """
        获取当前用例对应的三级标题（业务用例名称），保证与左侧用例树 1:1 完全对齐。
        优先级：
        1. tests_catalog.json 中的 display_name (例如：文本内容检索 - 消息存在-状态：已完成)
        2. Allure 中的 story 标签 (方法级别业务说明)
        3. Allure 中的 description 或清洗后的用例名
        """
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

        # 1. 优先从用例目录元数据库中获取三级标题
        cat_info = cls.get_info(func_name, class_name)
        if cat_info and cat_info.get("display_name"):
            disp_name = cat_info["display_name"].strip()
            disp_name = re.sub(r"^\[P[0-4]\]\s*", "", disp_name).strip()
            if disp_name:
                return disp_name

        # 2. 从 Allure 结果中的 labels 提取 story
        labels = case_dict.get("labels", [])
        stories = [lbl.get("value", "") for lbl in labels if lbl.get("name") == "story" and lbl.get("value")]
        if stories:
            return str(stories[0]).strip()

        # 3. 兜底清洗 raw_name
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
        """
        1:1 标准精准映射：
        将 Allure 测试用例直接与用例树中的参数化子项进行 1:1 对齐，杜绝任何画蛇添足的模糊猜测。
        """
        import re
        cat_info = cls.get_info(func_name, class_name)
        priority = "P2"
        if not cat_info:
            return None, priority

        priority = cat_info.get("priority", "P2")
        params_list = cat_info.get("params", [])
        if not params_list:
            return None, priority

        raw_name = case_dict.get("name", "")

        # 1. 直接命中规范标题或携带 [参数名] 的名称 (例如 [P2] [私聊模式-...] 或 test_xxx[私聊模式-...])
        m = re.search(r"\[([^\]]+)\](?:\s*$)?", raw_name)
        if m:
            candidate = m.group(1).strip()
            if candidate in params_list:
                return candidate, priority

        # 2. 检查名称是否直接完全包含参数项字面量
        for p_item in params_list:
            if p_item in raw_name:
                return p_item, priority

        # 3. 提取 case_dict 实际参数并拼接对比
        case_params = case_dict.get("parameters", [])
        if case_params:
            param_vals = [str(p.get("value", "")).strip().strip("'\"") for p in case_params if p.get("value") is not None]
            combined_vals = " ".join(param_vals)
            for p_item in params_list:
                # 若参数项的所有拆分子段都在实际入参中出现，则 1:1 命中
                sub_parts = [sp.strip() for sp in p_item.split("-") if sp.strip()]
                if sub_parts and all(sp in combined_vals or sp in raw_name for sp in sub_parts):
                    return p_item, priority

        # 4. 若参数列表只有 1 项，直接返回
        if len(params_list) == 1:
            return params_list[0], priority

        return None, priority


class AllureDashboardWidget(QFrame):
    """
    1:1 原生复刻的 Allure 可视化测试报告仪表盘卡片：
    - 绝无写死假数据，完全动态绑定最新一次实际执行的报告/结果
    - 彻底填满红框区域，提供 4 状态明细胶囊与用例执行明细清单
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_role: str = "business"
        self.current_data: Dict[str, Any] = {}
        self.init_ui()
        self.reset_to_ready_state()

    def reset_to_ready_state(self):
        """重置为干净、专业的初始就绪状态（用例数 0，圆环就绪，提示等待运行测试用例）"""
        self.current_data = {
            "task_id": "就绪",
            "report_path": "",
            "total": 0,
            "passed": 0,
            "failed": 0,
            "broken": 0,
            "skipped": 0,
            "percent": 0,
            "duration_ms": 0,
            "duration_str": "0s",
            "time_range": "等待启动测试任务",
            "suites": [],
            "categories": [],
            "cases": [],
            "env": [
                {"name": "Appium Server", "value": "127.0.0.1:4723 (主设备)"},
                {"name": "Python Version", "value": "3.13 (Native 64-bit)"},
                {"name": "Framework", "value": "Pytest + Appium + Allure"},
                {"name": "OS Platform", "value": "Windows (原生桌面版)"}
            ]
        }
        self.apply_report_data(self.current_data)
        self.lbl_task_badge.setText("等待执行")
        self.lbl_task_badge.setStyleSheet("""
            background-color: #f1f5f9;
            color: #475569;
            font-size: 10px;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 4px;
            border: 1px solid #e2e8f0;
        """)
        self.lbl_time_range.setText("尚未执行测试 (请在左侧选择测试用例并点击运行)")

    def init_ui(self):
        self.setStyleSheet("""
            AllureDashboardWidget {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # 侧边栏与语言状态
        self._is_sidebar_folded = False
        self._is_english_mode = False
        self.nav_btns: List[QPushButton] = []
        self.nav_items = [
            ("🏠", "总览", "Overview"),
            ("🗂️", "类别", "Categories"),
            ("📊", "图表", "Charts"),
            ("📦", "功能", "Suites"),
        ]

        # ================= 1. 左侧深色导航条 (Allure 经典 Sidebar) =================
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(52)
        self.sidebar.setStyleSheet("""
            QFrame {
                background-color: #2c323f;
                border-top-left-radius: 8px;
                border-bottom-left-radius: 8px;
            }
        """)
        side_layout = QVBoxLayout(self.sidebar)
        side_layout.setContentsMargins(0, 12, 0, 12)
        side_layout.setSpacing(8)

        logo_lbl = QLabel("🌈")
        logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_lbl.setStyleSheet("font-size: 20px; margin-bottom: 6px;")
        side_layout.addWidget(logo_lbl)

        # 动态创建 4 大导航按钮
        for idx in range(len(self.nav_items)):
            btn = QPushButton()
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda ch, i=idx: self.switch_nav_page(i))
            side_layout.addWidget(btn)
            self.nav_btns.append(btn)

        side_layout.addStretch()

        self.btn_lang = QPushButton("Zh")
        self.btn_lang.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_lang.setStyleSheet("color: #64748b; font-size: 10px; font-weight: bold; background: #1e2430; border-radius: 4px; padding: 2px 4px; margin: 0 8px; border: none;")
        self.btn_lang.clicked.connect(self.toggle_language)
        side_layout.addWidget(self.btn_lang)

        self.btn_fold = QPushButton("‹ 折叠")
        self.btn_fold.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_fold.setStyleSheet("background: transparent; border: none; color: #94a3b8; font-size: 10px; padding: 6px 0;")
        self.btn_fold.clicked.connect(self.toggle_sidebar_fold)
        side_layout.addWidget(self.btn_fold)

        main_layout.addWidget(self.sidebar)

        # ================= 2. 中间多视图堆栈区 (QStackedWidget) =================
        self.stack = QStackedWidget()
        self.setMinimumHeight(50)
        self.stack.setMinimumHeight(50)
        
        # 页面 0: 总览
        self.page_overview = self._create_overview_page()
        self.stack.addWidget(self.page_overview)

        # 页面 1: 类别
        self.page_categories = self._create_categories_page()
        self.stack.addWidget(self.page_categories)

        # 页面 2: 图表
        self.page_charts = self._create_charts_page()
        self.stack.addWidget(self.page_charts)

        # 页面 3: 功能/套件
        self.page_suites = self._create_suites_page()
        self.stack.addWidget(self.page_suites)

        main_layout.addWidget(self.stack, stretch=1)
        self._update_nav_styles(0)

    # ================= 导航切换与折叠交互 =================
    def switch_nav_page(self, index: int):
        """点击侧边栏平滑切换右侧 Allure 视图"""
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)
            self._update_nav_styles(index)

    def _update_nav_styles(self, active_index: int):
        """刷新侧边栏 4 大按键文本与激活高亮态"""
        for idx, btn in enumerate(self.nav_btns):
            is_active = (idx == active_index)
            icon, cn_name, en_name = self.nav_items[idx]
            name = en_name if self._is_english_mode else cn_name
            text = icon if self._is_sidebar_folded else f"{icon}\n{name}"
            btn.setText(text)
            if is_active:
                btn.setStyleSheet("""
                    QPushButton {
                        background-color: #1e2430;
                        color: #38bdf8;
                        border: none;
                        border-left: 3px solid #38bdf8;
                        font-size: 11px;
                        font-weight: 700;
                        padding: 8px 0px;
                        text-align: center;
                    }
                """)
            else:
                btn.setStyleSheet("""
                    QPushButton {
                        background: transparent;
                        border: none;
                        color: #94a3b8;
                        font-size: 11px;
                        padding: 8px 0px;
                        text-align: center;
                    }
                    QPushButton:hover {
                        background-color: #1e2430;
                        color: #ffffff;
                    }
                """)

    def toggle_sidebar_fold(self):
        """侧边栏折叠与展开无缝切换"""
        self._is_sidebar_folded = not self._is_sidebar_folded
        target_w = 38 if self._is_sidebar_folded else 54
        self.sidebar.setFixedWidth(target_w)
        fold_text = "›" if self._is_sidebar_folded else ("‹ Fold" if self._is_english_mode else "‹ 折叠")
        self.btn_fold.setText(fold_text)
        self._update_nav_styles(self.stack.currentIndex())

    def toggle_language(self):
        """切换中英文显示"""
        self._is_english_mode = not self._is_english_mode
        self.btn_lang.setText("En" if self._is_english_mode else "Zh")
        fold_text = "›" if self._is_sidebar_folded else ("‹ Fold" if self._is_english_mode else "‹ 折叠")
        self.btn_fold.setText(fold_text)
        self._update_nav_styles(self.stack.currentIndex())

    # ================= 视图构建：页面 0 (总览) =================
    def _create_overview_page(self) -> QWidget:
        page = QWidget()
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        # 内部使用 QScrollArea 容器包裹，彻底解决 QSplitter 向上拖动时的死锁硬限制
        self.overview_scroll = QScrollArea()
        self.overview_scroll.setWidgetResizable(True)
        self.overview_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.overview_scroll.setStyleSheet("background: transparent;")

        content_area = QWidget()
        content_layout = QHBoxLayout(content_area)
        content_layout.setContentsMargins(16, 12, 16, 12)
        content_layout.setSpacing(16)

        # 2.1 中间主要展示列 (标题 + 环形图 & 红框用例明细 + 测试套 + 环境)
        mid_col = QVBoxLayout()
        mid_col.setSpacing(12)

        # 标题行与动态执行时间
        title_box = QHBoxLayout()
        self.lbl_title = QLabel("ALLURE REPORT")
        self.lbl_title.setStyleSheet("font-size: 15px; font-weight: 800; color: #0f172a; letter-spacing: 0.5px;")
        title_box.addWidget(self.lbl_title)

        self.lbl_task_badge = QLabel("就绪")
        self.lbl_task_badge.setStyleSheet("""
            background-color: #f1f5f9;
            color: #475569;
            font-size: 10px;
            font-weight: 600;
            padding: 2px 8px;
            border-radius: 4px;
            border: 1px solid #e2e8f0;
        """)
        title_box.addWidget(self.lbl_task_badge)

        self.lbl_role_badge = QLabel("💼 业务精简视角")
        self.lbl_role_badge.setStyleSheet("""
            background-color: #eff6ff;
            color: #2563eb;
            font-size: 10px;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 4px;
            border: 1px solid #bfdbfe;
        """)
        title_box.addWidget(self.lbl_role_badge)
        title_box.addStretch()
        mid_col.addLayout(title_box)

        self.lbl_time_range = QLabel("2026/09/29 18:37:48 - 18:37:53 (5s 170ms)")
        self.lbl_time_range.setStyleSheet("color: #64748b; font-size: 11px;")
        mid_col.addWidget(self.lbl_time_range)

        # 环形图与红框核心区域
        chart_and_detail_card = QFrame()
        chart_and_detail_card.setStyleSheet("""
            QFrame {
                background-color: #ffffff;
                border: 1px solid #f1f5f9;
                border-radius: 8px;
            }
        """)
        cad_layout = QHBoxLayout(chart_and_detail_card)
        cad_layout.setContentsMargins(10, 8, 10, 8)
        cad_layout.setSpacing(16)

        # 左区：环形图 + 用例数量 (上下居中排列，紧凑优雅，为右侧测试结果框释放更多横向空间)
        left_stat_box = QVBoxLayout()
        left_stat_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        left_stat_box.setSpacing(6)
        left_stat_box.setContentsMargins(4, 4, 4, 4)

        # 1. 环形图 (中心自绘 100% 通过率大字)
        self.donut = AllureDonutWidget()
        left_stat_box.addWidget(self.donut, alignment=Qt.AlignmentFlag.AlignCenter)

        # 2. 用例数量容器 (大字数字 + 测试用例说明，居中放置在 100% 环形图正下方)
        num_box = QVBoxLayout()
        num_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        num_box.setSpacing(1)

        self.lbl_case_number = QLabel("0")
        self.lbl_case_number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_case_number.setStyleSheet("font-size: 26px; font-weight: 800; color: #0f172a;")
        self.lbl_case_desc = QLabel("测试用例")
        self.lbl_case_desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_case_desc.setStyleSheet("color: #64748b; font-size: 12px; font-weight: 600;")

        num_box.addWidget(self.lbl_case_number)
        num_box.addWidget(self.lbl_case_desc)
        left_stat_box.addLayout(num_box)

        cad_layout.addLayout(left_stat_box)

        # 右区：4 状态明细 + 用例清单 (更宽敞舒展的测试结果框)
        detail_panel = QFrame()
        detail_panel.setStyleSheet("""
            QFrame {
                background-color: #f8fafc;
                border: 1px solid #e2e8f0;
                border-radius: 6px;
                padding: 6px 10px;
            }
        """)
        dp_layout = QVBoxLayout(detail_panel)
        dp_layout.setContentsMargins(6, 6, 6, 6)
        dp_layout.setSpacing(6)

        status_row = QHBoxLayout()
        status_row.setSpacing(8)

        self.pill_passed = QLabel("🟢 通过: 0")
        self.pill_passed.setStyleSheet("background: #ecfdf5; color: #059669; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px; border: 1px solid #a7f3d0;")
        status_row.addWidget(self.pill_passed)

        self.pill_failed = QLabel("🔴 失败: 0")
        self.pill_failed.setStyleSheet("background: #fef2f2; color: #e11d48; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px; border: 1px solid #fecdd3;")
        status_row.addWidget(self.pill_failed)

        self.pill_broken = QLabel("🟠 异常: 0")
        self.pill_broken.setStyleSheet("background: #fffbeb; color: #d97706; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px; border: 1px solid #fde68a;")
        status_row.addWidget(self.pill_broken)

        self.pill_skipped = QLabel("⚪ 跳过: 0")
        self.pill_skipped.setStyleSheet("background: #f1f5f9; color: #64748b; font-weight: 600; font-size: 11px; padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;")
        status_row.addWidget(self.pill_skipped)
        status_row.addStretch()

        dp_layout.addLayout(status_row)

        self.cases_scroll = QScrollArea()
        self.cases_scroll.setMinimumHeight(150)
        self.cases_scroll.setWidgetResizable(True)
        self.cases_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.cases_scroll.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:horizontal {
                border: none;
                background: transparent;
                height: 6px;
                margin: 0px;
            }
            QScrollBar::handle:horizontal {
                background: #cbd5e1;
                min-width: 24px;
                border-radius: 3px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #94a3b8;
            }
            QScrollBar::handle:horizontal:pressed {
                background: #64748b;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
                height: 0px;
                background: transparent;
            }
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
                background: transparent;
            }
            QScrollBar:vertical {
                border: none;
                background: transparent;
                width: 6px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: #cbd5e1;
                min-height: 24px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical:hover {
                background: #94a3b8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
                width: 0px;
                background: transparent;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent;
            }
        """)

        self.cases_container = QWidget()
        self.cases_list_layout = QVBoxLayout(self.cases_container)
        self.cases_list_layout.setContentsMargins(0, 0, 0, 0)
        self.cases_list_layout.setSpacing(4)

        self.cases_scroll.setWidget(self.cases_container)
        dp_layout.addWidget(self.cases_scroll, stretch=1)

        cad_layout.addWidget(detail_panel, stretch=1)
        mid_col.addWidget(chart_and_detail_card, stretch=1)
        mid_col.addStretch()

        content_layout.addLayout(mid_col, stretch=8)

        # 右侧列 (趋势卡片 + 类别卡片)
        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        trend_box = QFrame()
        trend_box.setStyleSheet("background-color: #fafafa; border: 1px solid #f1f5f9; border-radius: 6px; padding: 12px 14px;")
        trend_layout = QVBoxLayout(trend_box)
        trend_layout.setContentsMargins(4, 4, 4, 4)

        lbl_trend_title = QLabel("趋势")
        lbl_trend_title.setStyleSheet("font-weight: 700; color: #334155; font-size: 12px;")
        trend_layout.addWidget(lbl_trend_title)

        lbl_no_info = QLabel("历史趋势持续记录中")
        lbl_no_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_no_info.setStyleSheet("color: #94a3b8; font-size: 11px; margin: 24px 0;")
        trend_layout.addWidget(lbl_no_info)
        right_col.addWidget(trend_box)

        self.cat_box = QFrame()
        self.cat_box.setStyleSheet("background-color: #fafafa; border: 1px solid #f1f5f9; border-radius: 6px; padding: 12px 14px;")
        self.cat_layout = QVBoxLayout(self.cat_box)
        self.cat_layout.setContentsMargins(4, 4, 4, 4)
        self.cat_layout.setSpacing(6)

        self.lbl_cat_title = QLabel("类别")
        self.lbl_cat_title.setStyleSheet("font-weight: 700; color: #334155; font-size: 12px;")
        self.cat_layout.addWidget(self.lbl_cat_title)

        self.cat_items_layout = QVBoxLayout()
        self.cat_items_layout.setSpacing(4)
        self.cat_layout.addLayout(self.cat_items_layout)

        right_col.addWidget(self.cat_box)
        right_col.addStretch()

        content_layout.addLayout(right_col, stretch=2)

        self.overview_scroll.setWidget(content_area)
        page_layout.addWidget(self.overview_scroll)
        return page

    # ================= 视图构建：页面 1 (类别 Defect Categories) =================
    def _create_categories_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # 标题栏
        head_box = QHBoxLayout()
        lbl_title = QLabel("🗂️ 缺陷类别分析 (Categories Defect Breakdown)")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: 800; color: #0f172a;")
        head_box.addWidget(lbl_title)

        self.lbl_cat_page_badge = QLabel("0 项缺陷分类")
        self.lbl_cat_page_badge.setStyleSheet("background-color: #fef3c7; color: #d97706; font-size: 11px; font-weight: 700; padding: 2px 10px; border-radius: 4px; border: 1px solid #fde68a;")
        head_box.addWidget(self.lbl_cat_page_badge)
        head_box.addStretch()
        layout.addLayout(head_box)

        # 滚动内容区
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self.cat_page_container = QWidget()
        self.cat_page_layout = QVBoxLayout(self.cat_page_container)
        self.cat_page_layout.setContentsMargins(0, 0, 0, 0)
        self.cat_page_layout.setSpacing(10)

        scroll.setWidget(self.cat_page_container)
        layout.addWidget(scroll, stretch=1)
        return page

    # ================= 视图构建：页面 2 (图表 Charts & Metrics) =================
    def _create_charts_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        head_box = QHBoxLayout()
        lbl_title = QLabel("📊 测试多维图表 (Analytics & Metrics)")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: 800; color: #0f172a;")
        head_box.addWidget(lbl_title)
        head_box.addStretch()
        layout.addLayout(head_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self.charts_page_container = QWidget()
        self.charts_page_layout = QVBoxLayout(self.charts_page_container)
        self.charts_page_layout.setContentsMargins(0, 0, 0, 0)
        self.charts_page_layout.setSpacing(12)

        scroll.setWidget(self.charts_page_container)
        layout.addWidget(scroll, stretch=1)
        return page

    # ================= 视图构建：页面 3 (功能 Suites & Behaviors) =================
    def _create_suites_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        head_box = QHBoxLayout()
        lbl_title = QLabel("📦 功能测试套件层级 (Suites & Behaviors)")
        lbl_title.setStyleSheet("font-size: 15px; font-weight: 800; color: #0f172a;")
        head_box.addWidget(lbl_title)

        self.lbl_suites_page_badge = QLabel("0 个测试套")
        self.lbl_suites_page_badge.setStyleSheet("background-color: #eff6ff; color: #2563eb; font-size: 11px; font-weight: 700; padding: 2px 10px; border-radius: 4px; border: 1px solid #bfdbfe;")
        head_box.addWidget(self.lbl_suites_page_badge)
        head_box.addStretch()
        layout.addLayout(head_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("background: transparent;")

        self.suites_page_container = QWidget()
        self.suites_page_layout = QVBoxLayout(self.suites_page_container)
        self.suites_page_layout.setContentsMargins(0, 0, 0, 0)
        self.suites_page_layout.setSpacing(10)

        scroll.setWidget(self.suites_page_container)
        layout.addWidget(scroll, stretch=1)
        return page

    # ================= 视角切换与精细化渲染 =================
    def set_role_view(self, role: str):
        """
        切换看板角色视角：
        - business: 业务精简视角 (面向产品/交付，聚焦业务验收概览与缺陷结论，隐藏底层开发 Suites 套件)
        - tech: 开发完整视角 (面向测试开发，全量开放 4 大导航与所有用例节点耗时明细)
        """
        role_key = "tech" if role in ("tech", "完整视角") else "business"
        self.current_role = role_key

        # 1. 侧边栏 Suites 导航显隐控制 (精简视角隐藏底层功能 Suites 套件)
        if len(self.nav_btns) > 3:
            is_tech = (role_key == "tech")
            self.nav_btns[3].setVisible(is_tech)
            # 若切到精简视角且当前停留在 Suites 视图，平滑切回总览页
            if not is_tech and self.stack.currentIndex() == 3:
                self.switch_nav_page(0)

        # 2. 标题角色徽章更新
        if hasattr(self, "lbl_role_badge"):
            if role_key == "tech":
                self.lbl_role_badge.setText("🛠️ 开发完整视角")
                self.lbl_role_badge.setStyleSheet("""
                    background-color: #f5f3ff;
                    color: #7c3aed;
                    font-size: 10px;
                    font-weight: 700;
                    padding: 2px 8px;
                    border-radius: 4px;
                    border: 1px solid #ddd6fe;
                """)
            else:
                self.lbl_role_badge.setText("💼 业务精简视角")
                self.lbl_role_badge.setStyleSheet("""
                    background-color: #eff6ff;
                    color: #2563eb;
                    font-size: 10px;
                    font-weight: 700;
                    padding: 2px 8px;
                    border-radius: 4px;
                    border: 1px solid #bfdbfe;
                """)

        # 3. 动态按新视角重绘当前用例明细列表
        self._render_cases_detail_list(self.current_data)



    @staticmethod
    def _format_case_time(c: Dict[str, Any]) -> str:
        """格式化用例执行完成后的时间信息 (包含完成时刻与执行耗时)"""
        finish_time = c.get("finish_time", "")
        duration = c.get("duration", "")
        if finish_time and duration:
            return f"{finish_time} ({duration})"
        elif finish_time:
            return finish_time
        elif duration:
            return f"耗时 {duration}"
        return ""

    @staticmethod
    def _format_case_full_title(c: Dict[str, Any]) -> str:
        """
        格式化执行用例标题，确保与左侧用例树 100% 保持完全一致：
        - 参数化子项：[优先级] [参数名称]，例如 [P2] [私聊模式-合并转发-1-选100个边界-全量消息类型]
        - 普通用例项：[优先级] 用例显示名称，例如 [P0] 【名片发送】发送好友名片-状态：已完成
        """
        raw_name = c.get("name", "未命名用例")

        # 1. 如果标题已经具备规范的 [P0]/[P1]/[P2]/[P3]/[P4] 前缀，直接使用
        if re.match(r"^\[P[0-4]\]\s+", raw_name):
            return raw_name

        # 2. 提取优先级标签 (优先读取 labels 中的 tag/severity)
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
                    sev_map = {'BLOCKER': 'P0', 'CRITICAL': 'P1', 'NORMAL': 'P2', 'MINOR': 'P3', 'TRIVIAL': 'P4'}
                    for k, v in sev_map.items():
                        if k in sev:
                            priority = v
                            break

        # 3. 提取 fullName 中的类名与函数名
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

        # 4. 如果 raw_name 中自带 [xxx] 参数项后缀，如 test_xxx[私聊模式-合并转发-1-选100个边界-全量消息类型]
        m_param_in_raw = re.search(r"\[([^\]]+)\]$", raw_name)
        if m_param_in_raw:
            param_part = m_param_in_raw.group(1).strip()
            return f"[{priority}] [{param_part}]"

        # 5. 查询测试用例元数据索引库进行 1:1 高精度正交特征与互斥消解匹配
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

        # 6. 安全兜底格式化
        clean_name = re.sub(r"^\[P[0-4]\]\s*", "", raw_name).strip()
        clean_name = re.sub(r"\s*\[[\d\w,\s\'-_]+\]$", "", clean_name).strip()
        return f"[{priority}] {clean_name}"

    @staticmethod
    def _get_summary_level3_title(cases: List[Dict[str, Any]]) -> str:
        """从当前批次测试用例集合中智能提炼三级标题（业务用例名称）"""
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
        elif len(titles) == 2:
            return f"{titles[0]} / {titles[1]}"
        else:
            return f"{titles[0]} 等 {len(titles)} 项测试用例"

    def _render_cases_detail_list(self, data: Optional[Dict[str, Any]] = None):
        """根据当前激活视角 (业务精简视角 / 开发完整视角) 动态精细化渲染用例明细清单"""
        target_data = data if data is not None else self.current_data
        cases = target_data.get("cases", [])

        while self.cases_list_layout.count() > 0:
            item = self.cases_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not cases:
            lbl_empty = QLabel("💡 暂无测试执行数据，请在左侧选择测试用例并点击运行，测试完成后将实时在此呈现")
            lbl_empty.setStyleSheet("color: #94a3b8; font-size: 11px; padding: 4px;")
            self.cases_list_layout.addWidget(lbl_empty)
            return

        is_business = (self.current_role == "business")

        if is_business:
            # ================= 业务精简视角 =================
            # 智能聚焦：业务验收结论，优先高亮失败/异常缺陷，弱化底层琐碎耗时
            defects = [c for c in cases if c.get("status") in ("failed", "broken")]
            passed_cases = [c for c in cases if c.get("status") == "passed"]
            skipped_cases = [c for c in cases if c.get("status") == "skipped"]
            level3_title = self._get_summary_level3_title(cases)

            if defects:
                # 顶部警示条
                warn_card = QFrame()
                warn_card.setStyleSheet("background-color: #fef2f2; border: 1px solid #fecdd3; border-radius: 6px; padding: 8px 12px;")
                warn_l = QVBoxLayout(warn_card)
                warn_l.setContentsMargins(0, 0, 0, 0)
                warn_l.setSpacing(4)

                if level3_title:
                    lbl_lvl3 = QLabel(level3_title)
                    lbl_lvl3.setStyleSheet("color: #9f1239; font-size: 13px; font-weight: 800;")
                    warn_l.addWidget(lbl_lvl3)

                lbl_warn = QLabel(f"⚠️ 发现 {len(defects)} 项业务阻断/异常缺陷，请优先验收排查：")
                lbl_warn.setStyleSheet("color: #e11d48; font-size: 11px; font-weight: 700;")
                warn_l.addWidget(lbl_warn)
                self.cases_list_layout.addWidget(warn_card)

                # 优先罗列缺陷用例 (展示完整的子用例/参数信息)
                for c in defects:
                    row = QHBoxLayout()
                    row.setSpacing(6)
                    st = c.get("status", "failed")
                    dot = "🔴" if st == "failed" else "🟠"
                    case_title = self._format_case_full_title(c)
                    lbl_c_name = QLabel(f"{dot} 【缺陷】{case_title}")
                    lbl_c_name.setStyleSheet("color: #e11d48; font-size: 11px; font-weight: 700;")
                    row.addWidget(lbl_c_name)
                    row.addStretch()

                    # 渲染用例执行完成后的时间
                    time_str = self._format_case_time(c)
                    if time_str:
                        lbl_c_time = QLabel(time_str)
                        lbl_c_time.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 500; margin-right: 4px;")
                        row.addWidget(lbl_c_time)

                    lbl_tag = QLabel("需修复" if st == "failed" else "异常中断")
                    lbl_tag.setStyleSheet("background: #fee2e2; color: #b91c1c; font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 3px;")
                    row.addWidget(lbl_tag)

                    container = QWidget()
                    container.setLayout(row)
                    self.cases_list_layout.addWidget(container)

                # 其余通过用例
                if passed_cases:
                    lbl_other = QLabel(f"✅ 其余 {len(passed_cases)} 项常规业务用例均验证通过：")
                    lbl_other.setStyleSheet("color: #059669; font-size: 11px; font-weight: 600; margin-top: 4px;")
                    self.cases_list_layout.addWidget(lbl_other)
                    for c in passed_cases:
                        row = QHBoxLayout()
                        row.setSpacing(6)
                        case_title = self._format_case_full_title(c)
                        lbl_c_name = QLabel(f"🟢 {case_title}")
                        lbl_c_name.setStyleSheet("color: #334155; font-size: 11px;")
                        row.addWidget(lbl_c_name)
                        row.addStretch()

                        # 渲染用例执行完成后的时间
                        time_str = self._format_case_time(c)
                        if time_str:
                            lbl_c_time = QLabel(time_str)
                            lbl_c_time.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 500; margin-right: 4px;")
                            row.addWidget(lbl_c_time)

                        lbl_st = QLabel("通过")
                        lbl_st.setStyleSheet("color: #059669; font-size: 10px; font-weight: 600;")
                        row.addWidget(lbl_st)
                        container = QWidget()
                        container.setLayout(row)
                        self.cases_list_layout.addWidget(container)
            else:
                # 全部通过的大横幅卡片
                ok_card = QFrame()
                ok_card.setStyleSheet("background-color: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 6px; padding: 8px 12px;")
                ok_l = QVBoxLayout(ok_card)
                ok_l.setContentsMargins(0, 0, 0, 0)
                ok_l.setSpacing(4)

                if level3_title:
                    lbl_lvl3 = QLabel(level3_title)
                    lbl_lvl3.setStyleSheet("color: #065f46; font-size: 13px; font-weight: 800;")
                    ok_l.addWidget(lbl_lvl3)

                lbl_ok = QLabel(f"🎉 业务验收全部通过！共验证 {len(cases)} 项核心业务功能")
                lbl_ok.setStyleSheet("color: #059669; font-size: 11px; font-weight: 600;")
                ok_l.addWidget(lbl_ok)
                self.cases_list_layout.addWidget(ok_card)

                for c in cases:
                    row = QHBoxLayout()
                    row.setSpacing(6)
                    status = c.get("status", "unknown").lower()
                    dot = "🟢" if status == "passed" else "⚪"
                    case_title = self._format_case_full_title(c)
                    lbl_c_name = QLabel(f"{dot} {case_title}")
                    lbl_c_name.setStyleSheet("color: #0f172a; font-size: 11px;")
                    row.addWidget(lbl_c_name)
                    row.addStretch()

                    # 渲染用例执行完成后的时间
                    time_str = self._format_case_time(c)
                    if time_str:
                        lbl_c_time = QLabel(time_str)
                        lbl_c_time.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 500; margin-right: 4px;")
                        row.addWidget(lbl_c_time)

                    lbl_st = QLabel("已验证" if status == "passed" else "跳过")
                    st_col = "#059669" if status == "passed" else "#94a3b8"
                    lbl_st.setStyleSheet(f"color: {st_col}; font-size: 10px; font-weight: 600;")
                    row.addWidget(lbl_st)
                    container = QWidget()
                    container.setLayout(row)
                    self.cases_list_layout.addWidget(container)
        else:
            # ================= 开发完整视角 =================
            # 面向测试开发：全量用例节点、毫秒级执行耗时、底层状态全开
            level3_title = self._get_summary_level3_title(cases)
            title_prefix = f"【{level3_title}】 " if level3_title else ""
            top_tech = QLabel(f"🧪 {title_prefix}全量用例节点清单 ({len(cases)} items | 毫秒级耗时追踪)")
            top_tech.setStyleSheet("color: #475569; font-size: 11px; font-weight: 700; margin-bottom: 2px;")
            self.cases_list_layout.addWidget(top_tech)

            for c in cases:
                row = QHBoxLayout()
                row.setSpacing(6)
                status = c.get("status", "unknown").lower()
                if status == "passed":
                    dot = "🟢"
                    st_color = "#059669"
                elif status == "failed":
                    dot = "🔴"
                    st_color = "#e11d48"
                elif status == "broken":
                    dot = "🟠"
                    st_color = "#d97706"
                else:
                    dot = "⚪"
                    st_color = "#64748b"

                case_title = self._format_case_full_title(c)
                lbl_c_name = QLabel(f"{dot} {case_title}")
                lbl_c_name.setStyleSheet("color: #0f172a; font-size: 11px; font-family: monospace;")
                row.addWidget(lbl_c_name)
                row.addStretch()

                # 渲染用例执行完成后的时间 (优先展示 完成时刻 + 耗时)
                time_str = self._format_case_time(c)
                if time_str:
                    lbl_c_time = QLabel(time_str)
                    lbl_c_time.setStyleSheet(f"color: {st_color}; font-size: 10px; font-weight: 700;")
                    row.addWidget(lbl_c_time)
                else:
                    lbl_c_dur = QLabel(f"{c.get('duration', '')}")
                    lbl_c_dur.setStyleSheet(f"color: {st_color}; font-size: 10px; font-weight: 700;")
                    row.addWidget(lbl_c_dur)

                container = QWidget()
                container.setLayout(row)
                self.cases_list_layout.addWidget(container)

    # ================= 动态数据加载接口 =================
    def load_latest_report(self):
        """扫描本地最新的测试报告并动态渲染 (仅限主动刷新或显式调用)"""
        data = AllureReportParser.parse_report(allow_fallback=True)
        self.apply_report_data(data)

    def load_report_from_path(self, report_dir: Optional[str] = None, results_dir: Optional[str] = None):
        """精准加载单次测试任务产生的最新报告或原始结果，绝不偷换历史旧报告"""
        data = AllureReportParser.parse_report(report_dir=report_dir, results_dir=results_dir, allow_fallback=False)
        self.apply_report_data(data)

    def set_running_state(self, display_name: str = "当前用例"):
        """当正在执行测试时，展示优雅的实时运行中状态"""
        self.lbl_task_badge.setText("🚀 正在运行中...")
        self.lbl_task_badge.setStyleSheet("background-color: #eff6ff; color: #2563eb; font-size: 10px; font-weight: 700; padding: 2px 8px; border-radius: 4px; border: 1px solid #bfdbfe;")
        self.lbl_time_range.setText(f"正在实时执行: {display_name}，报告将在测试结束后自动动态呈现...")

        # 清空用例列表，呈现运行中状态
        while self.cases_list_layout.count() > 0:
            item = self.cases_list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        lbl_running_cases = QLabel(f"⏳ 正在执行测试任务 [{display_name}]，测试日志正在下方终端实时输出...")
        lbl_running_cases.setStyleSheet("color: #2563eb; font-size: 11px; padding: 4px;")
        self.cases_list_layout.addWidget(lbl_running_cases)

        # 清理结束，保持运行中状态展示

    def apply_report_data(self, data: Dict[str, Any]):
        """将解析出的真实动态数据完整渲染到 UI"""
        self.current_data = data
        total = data.get("total", 0)
        passed = data.get("passed", 0)
        failed = data.get("failed", 0)
        broken = data.get("broken", 0)
        skipped = data.get("skipped", 0)
        percent = data.get("percent", 0)

        # 1. 顶部标题与时间
        task_id = data.get("task_id", "")
        short_id = task_id if len(task_id) <= 24 else (task_id[:22] + "...")
        self.lbl_task_badge.setText(short_id)
        self.lbl_task_badge.setStyleSheet("background-color: #f1f5f9; color: #475569; font-size: 10px; font-weight: 600; padding: 2px 8px; border-radius: 4px; border: 1px solid #e2e8f0;")

        self.lbl_time_range.setText(data.get("time_range") or "等待启动测试任务")

        # 2. 环形图与大字用例数
        self.donut.set_stats(total=total, passed=passed, failed=failed, broken=broken, skipped=skipped)
        self.lbl_case_number.setText(str(total))

        # 3. 红框区域：4 大状态药丸胶囊
        p_pct = int(round((passed / total) * 100)) if total > 0 else 0
        f_pct = int(round((failed / total) * 100)) if total > 0 else 0
        b_pct = int(round((broken / total) * 100)) if total > 0 else 0
        s_pct = int(round((skipped / total) * 100)) if total > 0 else 0

        self.pill_passed.setText(f"🟢 通过: {passed} ({p_pct}%)")
        self.pill_failed.setText(f"🔴 失败: {failed} ({f_pct}%)")
        self.pill_broken.setText(f"🟠 异常: {broken} ({b_pct}%)")
        self.pill_skipped.setText(f"⚪ 跳过: {skipped} ({s_pct}%)")

        # 4. 红框区域：根据当前视角 (精简/完整) 动态精细化渲染用例明细列表
        self._render_cases_detail_list(data)

        # 5. 动态渲染类别缺陷卡片
        while self.cat_items_layout.count() > 0:
            item = self.cat_items_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cats = data.get("categories", [])
        self.lbl_cat_title.setText(f"类别  总共 {len(cats)} 项" if cats else "类别")
        if cats:
            for c in cats:
                lbl_cat = QLabel(f"{c.get('name')}  {c.get('count')}")
                lbl_cat.setStyleSheet("background-color: #fef3c7; color: #d97706; font-weight: 700; font-size: 11px; padding: 4px 10px; border-radius: 4px; border: 1px solid #fde68a;")
                self.cat_items_layout.addWidget(lbl_cat)
        else:
            lbl_pass_cat = QLabel("All passed (无缺陷分类)")
            lbl_pass_cat.setStyleSheet("background-color: #ecfdf5; color: #059669; font-weight: 700; font-size: 11px; padding: 4px 10px; border-radius: 4px; border: 1px solid #a7f3d0;")
            self.cat_items_layout.addWidget(lbl_pass_cat)

        # 8. 同步全量渲染其他 3 个视图页面
        self._render_categories_page(data)
        self._render_charts_page(data)
        self._render_suites_page(data)

    def _render_categories_page(self, data: Dict[str, Any]):
        """动态渲染【类别】视图页面"""
        while self.cat_page_layout.count() > 0:
            item = self.cat_page_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        cats = data.get("categories", [])
        self.lbl_cat_page_badge.setText(f"{len(cats)} 项缺陷分类")

        if cats:
            for c in cats:
                card = QFrame()
                card.setStyleSheet("background-color: #ffffff; border: 1px solid #fecdd3; border-radius: 8px; padding: 12px;")
                c_layout = QVBoxLayout(card)
                c_layout.setContentsMargins(4, 4, 4, 4)
                c_layout.setSpacing(8)

                head = QHBoxLayout()
                lbl_n = QLabel(f"⚠️ {c.get('name', 'Test defects')}")
                lbl_n.setStyleSheet("font-weight: 800; color: #e11d48; font-size: 13px;")
                head.addWidget(lbl_n)
                head.addStretch()

                lbl_cnt = QLabel(f"影响用例: {c.get('count', 0)} 条")
                lbl_cnt.setStyleSheet("background: #fef2f2; color: #e11d48; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px; border: 1px solid #fecdd3;")
                head.addWidget(lbl_cnt)
                c_layout.addLayout(head)

                # 罗列失败用例
                cases = [tc for tc in data.get("cases", []) if tc.get("status") in ("failed", "broken")]
                if cases:
                    for tc in cases:
                        row = QHBoxLayout()
                        lbl_tcn = QLabel(f"🔴 {tc.get('name')}")
                        lbl_tcn.setStyleSheet("color: #334155; font-size: 11px;")
                        lbl_tcd = QLabel(f"{tc.get('duration', '')}")
                        lbl_tcd.setStyleSheet("color: #e11d48; font-size: 10px; font-weight: 700;")
                        row.addWidget(lbl_tcn)
                        row.addStretch()
                        row.addWidget(lbl_tcd)
                        w = QWidget()
                        w.setLayout(row)
                        c_layout.addWidget(w)
                self.cat_page_layout.addWidget(card)
        else:
            card = QFrame()
            card.setStyleSheet("background-color: #ffffff; border: 1px solid #a7f3d0; border-radius: 8px; padding: 24px;")
            c_layout = QVBoxLayout(card)
            lbl_ok = QLabel("🎉 暂无缺陷分类")
            lbl_ok.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_ok.setStyleSheet("font-size: 16px; font-weight: 800; color: #059669;")
            lbl_sub = QLabel("当前所有用例执行全部通过，或尚未执行测试任务。")
            lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_sub.setStyleSheet("color: #64748b; font-size: 12px; margin-top: 6px;")
            c_layout.addWidget(lbl_ok)
            c_layout.addWidget(lbl_sub)
            self.cat_page_layout.addWidget(card)

        self.cat_page_layout.addStretch()

    def _render_charts_page(self, data: Dict[str, Any]):
        """动态渲染【图表】多维统计分析视图"""
        while self.charts_page_layout.count() > 0:
            item = self.charts_page_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        total = data.get("total", 0)
        passed = data.get("passed", 0)
        failed = data.get("failed", 0)
        broken = data.get("broken", 0)
        skipped = data.get("skipped", 0)

        # 1. 状态分布横向占比卡片
        card_dist = QFrame()
        card_dist.setStyleSheet("background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px;")
        dist_layout = QVBoxLayout(card_dist)
        dist_layout.setContentsMargins(4, 4, 4, 4)
        dist_layout.setSpacing(10)

        lbl_dist_title = QLabel("📈 测试执行结果多色状态分布")
        lbl_dist_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a;")
        dist_layout.addWidget(lbl_dist_title)

        # 多状态分段条
        bar_box = QHBoxLayout()
        bar_box.setSpacing(3)
        if total > 0:
            segs = [
                (passed, "#10b981", "通过"),
                (failed, "#ef4444", "失败"),
                (broken, "#f59e0b", "异常"),
                (skipped, "#94a3b8", "跳过"),
            ]
            for cnt, col, name in segs:
                if cnt > 0:
                    pct = int(round((cnt / total) * 100))
                    seg_bar = QFrame()
                    seg_bar.setFixedHeight(14)
                    seg_bar.setStyleSheet(f"background-color: {col}; border-radius: 3px;")
                    seg_bar.setToolTip(f"{name}: {cnt} ({pct}%)")
                    bar_box.addWidget(seg_bar, stretch=cnt)
        else:
            empty_bar = QFrame()
            empty_bar.setFixedHeight(14)
            empty_bar.setStyleSheet("background-color: #f1f5f9; border-radius: 3px;")
            bar_box.addWidget(empty_bar, stretch=1)
        dist_layout.addLayout(bar_box)

        # 图例
        legend_row = QHBoxLayout()
        legend_row.setSpacing(16)
        legend_row.addWidget(QLabel(f"🟢 通过: {passed}"))
        legend_row.addWidget(QLabel(f"🔴 失败: {failed}"))
        legend_row.addWidget(QLabel(f"🟠 异常: {broken}"))
        legend_row.addWidget(QLabel(f"⚪ 跳过: {skipped}"))
        legend_row.addStretch()
        dist_layout.addLayout(legend_row)
        self.charts_page_layout.addWidget(card_dist)

        # 2. 执行耗时区间矩阵卡片
        card_dur = QFrame()
        card_dur.setStyleSheet("background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 14px;")
        dur_layout = QVBoxLayout(card_dur)
        dur_layout.setContentsMargins(4, 4, 4, 4)
        dur_layout.setSpacing(10)

        lbl_dur_title = QLabel("⏱️ 用例执行耗时区间分布")
        lbl_dur_title.setStyleSheet("font-size: 13px; font-weight: 700; color: #0f172a;")
        dur_layout.addWidget(lbl_dur_title)

        # 计算耗时分布
        dur_fast = 0   # <1s
        dur_norm = 0   # 1-5s
        dur_slow = 0   # 5-10s
        dur_warn = 0   # >10s

        for tc in data.get("cases", []):
            d_str = tc.get("duration", "")
            if "ms" in d_str:
                dur_fast += 1
            elif "s" in d_str:
                try:
                    s_val = float(d_str.replace("s", "").strip())
                    if s_val < 1.0:
                        dur_fast += 1
                    elif s_val <= 5.0:
                        dur_norm += 1
                    elif s_val <= 10.0:
                        dur_slow += 1
                    else:
                        dur_warn += 1
                except Exception:
                    dur_norm += 1

        boxes_row = QHBoxLayout()
        boxes_row.setSpacing(12)

        def make_dur_chip(icon: str, title: str, count: int, col: str):
            f = QFrame()
            f.setStyleSheet(f"background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 10px;")
            fl = QVBoxLayout(f)
            fl.setContentsMargins(2, 2, 2, 2)
            t = QLabel(f"{icon} {title}")
            t.setStyleSheet("font-size: 11px; color: #64748b; font-weight: 600;")
            v = QLabel(str(count))
            v.setStyleSheet(f"font-size: 22px; font-weight: 800; color: {col}; margin-top: 4px;")
            fl.addWidget(t)
            fl.addWidget(v)
            return f

        boxes_row.addWidget(make_dur_chip("⚡", "极速 (<1s)", dur_fast, "#059669"))
        boxes_row.addWidget(make_dur_chip("⏱️", "常规 (1-5s)", dur_norm, "#2563eb"))
        boxes_row.addWidget(make_dur_chip("⏳", "较慢 (5-10s)", dur_slow, "#d97706"))
        boxes_row.addWidget(make_dur_chip("⚠️", "超时 (>10s)", dur_warn, "#e11d48"))
        dur_layout.addLayout(boxes_row)
        self.charts_page_layout.addWidget(card_dur)

        self.charts_page_layout.addStretch()

    def _render_suites_page(self, data: Dict[str, Any]):
        """动态渲染【功能/套件】层级视图"""
        while self.suites_page_layout.count() > 0:
            item = self.suites_page_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        suites = data.get("suites", [])
        self.lbl_suites_page_badge.setText(f"{len(suites)} 个测试套")

        if suites:
            for s in suites:
                card = QFrame()
                card.setStyleSheet("background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px;")
                s_layout = QVBoxLayout(card)
                s_layout.setContentsMargins(4, 4, 4, 4)
                s_layout.setSpacing(8)

                head = QHBoxLayout()
                lbl_name = QLabel(f"📦 {s.get('name', 'tests')}")
                lbl_name.setStyleSheet("font-weight: 800; color: #0f172a; font-size: 13px;")
                head.addWidget(lbl_name)
                head.addStretch()

                s_tot = s.get("total", 0)
                s_bad = s.get("failed", 0)
                bg_col = "#ef4444" if s_bad > 0 else "#10b981"
                lbl_badge = QLabel(f"共 {s_tot} 项 (失败: {s_bad})")
                lbl_badge.setStyleSheet(f"background-color: {bg_col}; color: #ffffff; font-weight: 700; font-size: 11px; padding: 2px 8px; border-radius: 4px;")
                head.addWidget(lbl_badge)
                s_layout.addLayout(head)

                # 展示用例明细
                cases = data.get("cases", [])
                if cases:
                    for c in cases:
                        row = QHBoxLayout()
                        st = c.get("status", "unknown").lower()
                        dot = "🟢" if st == "passed" else ("🔴" if st == "failed" else ("🟠" if st == "broken" else "⚪"))
                        lbl_cn = QLabel(f"{dot} {c.get('name')}")
                        lbl_cn.setStyleSheet("color: #334155; font-size: 11px;")
                        lbl_cd = QLabel(f"{c.get('duration', '')}")
                        lbl_cd.setStyleSheet("color: #64748b; font-size: 10px; font-weight: 700;")
                        row.addWidget(lbl_cn)
                        row.addStretch()
                        row.addWidget(lbl_cd)
                        w = QWidget()
                        w.setLayout(row)
                        s_layout.addWidget(w)
                self.suites_page_layout.addWidget(card)
        else:
            card = QFrame()
            card.setStyleSheet("background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 24px;")
            c_layout = QVBoxLayout(card)
            lbl_empty = QLabel("💡 暂无测试套件数据")
            lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty.setStyleSheet("font-size: 15px; font-weight: 700; color: #64748b;")
            lbl_tip = QLabel("请在左侧选择测试用例并点击运行，测试完成后套件层级与结果将在此动态呈现。")
            lbl_tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_tip.setStyleSheet("color: #94a3b8; font-size: 12px; margin-top: 6px;")
            c_layout.addWidget(lbl_empty)
            c_layout.addWidget(lbl_tip)
            self.suites_page_layout.addWidget(card)

        self.suites_page_layout.addStretch()
