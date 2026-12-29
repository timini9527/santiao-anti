# -*- coding: utf-8 -*-
"""
AI 输出模板管理引擎：
1. 支持按业务场景（testcase 需求生成用例 / report 失败报告分析）管理内置模板与用户自定义模板；
2. 用户自定义模板保存在本机用户目录 ~/SantiaoAutoTest/ai_templates.json，不污染仓库源码且升级不丢失；
3. 支持基于模板强制约束 AI 输出的章节结构、表格列名与编号规则。
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional

from desktop_app.ai.config_store import AI_SECRET_DIR
from desktop_app.ai.prompts import (
    REPORT_ANALYSIS_SYSTEM_PROMPT,
    TESTCASE_GENERATION_SYSTEM_PROMPT,
)

AI_TEMPLATES_FILE = os.path.join(AI_SECRET_DIR, "ai_templates.json")

SCOPE_TESTCASE = "testcase"
SCOPE_REPORT = "report"


@dataclass
class AiOutputTemplate:
    """单条 AI 输出模板实体"""

    template_id: str
    scope: str  # "testcase" | "report"
    name: str
    description: str
    content: str
    is_builtin: bool = False


BUILTIN_TEMPLATES: List[AiOutputTemplate] = [
    AiOutputTemplate(
        template_id="builtin_tc_standard_8col",
        scope=SCOPE_TESTCASE,
        name="三条标准 8 列规范 (gen-testcases)",
        description="对齐项目 .agents/skills/gen-testcases/SKILL.md 权威规范：冒烟/正向/反向/异常/边界值五类齐全，严格 P0→P1→P2 排序与 8 列表头。",
        content=TESTCASE_GENERATION_SYSTEM_PROMPT,
        is_builtin=True,
    ),
    AiOutputTemplate(
        template_id="builtin_rep_deep_rca",
        scope=SCOPE_REPORT,
        name="默认失败归因分析模板",
        description="根因 5 类判定 + 证据拆解 + 分层修改建议（locators/pages/tests/core）+ 防复发。",
        content=REPORT_ANALYSIS_SYSTEM_PROMPT,
        is_builtin=True,
    ),
]


def _load_custom_templates_raw() -> List[AiOutputTemplate]:
    if not os.path.isfile(AI_TEMPLATES_FILE):
        return []
    try:
        with open(AI_TEMPLATES_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if not isinstance(raw, list):
            return []
        result: List[AiOutputTemplate] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("template_id") or "").strip()
            scope = str(item.get("scope") or "").strip()
            name = str(item.get("name") or "").strip()
            content = str(item.get("content") or "").strip()
            if tid and scope in (SCOPE_TESTCASE, SCOPE_REPORT) and name and content:
                result.append(
                    AiOutputTemplate(
                        template_id=tid,
                        scope=scope,
                        name=name,
                        description=str(item.get("description") or "").strip(),
                        content=content,
                        is_builtin=False,
                    )
                )
        return result
    except Exception:
        return []


def _save_custom_templates_raw(templates: List[AiOutputTemplate]) -> None:
    os.makedirs(AI_SECRET_DIR, exist_ok=True)
    payload = [asdict(t) for t in templates if not t.is_builtin]
    with open(AI_TEMPLATES_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def list_templates(scope: str) -> List[AiOutputTemplate]:
    """返回指定场景下全部可用模板（内置模板在前，用户自定义模板在后）。"""
    builtins = [t for t in BUILTIN_TEMPLATES if t.scope == scope]
    customs = [t for t in _load_custom_templates_raw() if t.scope == scope]
    return builtins + customs


def get_template_by_id(scope: str, template_id: str) -> AiOutputTemplate:
    """按 ID 获取模板，未命中时回退该场景的首个内置默认模板。"""
    all_items = list_templates(scope)
    for item in all_items:
        if item.template_id == template_id:
            return item
    return all_items[0]


def save_custom_template(
    scope: str,
    name: str,
    content: str,
    description: str = "",
    template_id: Optional[str] = None,
) -> AiOutputTemplate:
    """新增或更新一条用户自定义模板并持久化保存。"""
    clean_name = name.strip()
    clean_content = content.strip()
    if not clean_name:
        raise ValueError("模板名称不能为空。")
    if not clean_content:
        raise ValueError("模板内容不能为空。")

    customs = _load_custom_templates_raw()
    target_id = (template_id or "").strip()
    if not target_id or target_id.startswith("builtin_"):
        target_id = f"custom_{scope}_{int(time.time() * 1000)}"

    new_tpl = AiOutputTemplate(
        template_id=target_id,
        scope=scope,
        name=clean_name,
        description=description.strip(),
        content=clean_content,
        is_builtin=False,
    )

    updated = False
    for idx, existing in enumerate(customs):
        if existing.template_id == target_id:
            customs[idx] = new_tpl
            updated = True
            break
    if not updated:
        customs.append(new_tpl)

    _save_custom_templates_raw(customs)
    return new_tpl


def delete_custom_template(template_id: str) -> bool:
    """删除指定用户自定义模板（内置模板不允许删除）。"""
    if not template_id or template_id.startswith("builtin_"):
        return False
    customs = _load_custom_templates_raw()
    filtered = [t for t in customs if t.template_id != template_id]
    if len(filtered) == len(customs):
        return False
    _save_custom_templates_raw(filtered)
    return True

