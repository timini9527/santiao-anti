"""
Santiao Anti 三端自动化静态质量巡检门禁脚本（零外部依赖，纯标准库执行）

校验项：
1. 全仓 Python 文件 AST 语法完整性；
2. locators/ 目录下零同类属性重复覆盖；
3. tests/ 目录下零同类同名用例覆盖、零 _has_entered_* 脆弱布尔锁、零直连 AppiumBy/By/locators 定位泄漏；
4. pages/ 与 utils/ 目录下零新增 ANDROID_UIAUTOMATOR / press_keycode / @resource-id / android.widget.* 硬耦合。

用法：
    python scripts/static_quality_gate.py
"""

from __future__ import annotations

import ast
import pathlib
import re
import sys

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", "logs", "reports", "screenshots", "venv", ".venv"}

_PAGES_UTILS_FORBIDDEN_RE = re.compile(
    r"ANDROID_UIAUTOMATOR|press_keycode|@resource-id|android\.widget\."
)
_TESTS_LOCATOR_LEAK_RE = re.compile(
    r"\bAppiumBy\b|\bfrom locators\b|\bBy\.XPATH\b|\bBy\.ID\b"
)


def _iter_py_files(base_dir: pathlib.Path) -> list[pathlib.Path]:
    if not base_dir.exists():
        return []
    return sorted(
        p for p in base_dir.rglob("*.py")
        if not any(part in IGNORED_DIRS for part in p.parts)
    )


def run_gate() -> list[str]:
    """执行全部静态质量卡口校验并返回违规明细列表（空列表表示全部通过）。"""
    violations: list[str] = []

    # 1. 全仓 AST 语法校验
    for py_file in _iter_py_files(PROJECT_ROOT):
        rel = py_file.relative_to(PROJECT_ROOT)
        try:
            ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"), filename=str(rel))
        except SyntaxError as err:
            violations.append(f"[SYNTAX] {rel}:{err.lineno}: {err.msg}")

    # 2. locators/ 同类重复属性检查
    for loc_file in _iter_py_files(PROJECT_ROOT / "locators"):
        rel = loc_file.relative_to(PROJECT_ROOT)
        tree = ast.parse(loc_file.read_text(encoding="utf-8"), filename=str(rel))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                seen: dict[str, int] = {}
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if isinstance(target, ast.Name):
                                if target.id in seen:
                                    violations.append(
                                        f"[LOCATOR_DUP] {rel}:{node.name}.{target.id} "
                                        f"(L{seen[target.id]} 与 L{stmt.lineno} 重复定义)"
                                    )
                                seen[target.id] = stmt.lineno

    # 3. tests/ 同名用例、脆弱布尔锁与直连定位检查
    for test_file in _iter_py_files(PROJECT_ROOT / "tests"):
        rel = test_file.relative_to(PROJECT_ROOT)
        text = test_file.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(rel))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                seen_tests: dict[str, int] = {}
                for stmt in node.body:
                    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and stmt.name.startswith("test_"):
                        if stmt.name in seen_tests:
                            violations.append(
                                f"[TEST_DUP] {rel}:{node.name}.{stmt.name} "
                                f"(L{seen_tests[stmt.name]} 与 L{stmt.lineno} 同名覆盖)"
                            )
                        seen_tests[stmt.name] = stmt.lineno
        for lineno, raw_line in enumerate(text.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith("#"):
                continue
            if "_has_entered_" in stripped:
                violations.append(f"[BOOL_LOCK] {rel}:{lineno}: {stripped}")
            if _TESTS_LOCATOR_LEAK_RE.search(stripped):
                violations.append(f"[TEST_LOCATOR_LEAK] {rel}:{lineno}: {stripped}")

    # 4. pages/ 与 utils/ 平台硬耦合检查
    for sub in ("pages", "utils"):
        for py_file in _iter_py_files(PROJECT_ROOT / sub):
            rel = py_file.relative_to(PROJECT_ROOT)
            for lineno, raw_line in enumerate(py_file.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                stripped = raw_line.strip()
                if stripped.startswith("#"):
                    continue
                if _PAGES_UTILS_FORBIDDEN_RE.search(stripped):
                    violations.append(f"[PLATFORM_HARDCODE] {rel}:{lineno}: {stripped}")

    return violations


def main() -> int:
    violations = run_gate()
    if violations:
        print(f"STATIC QUALITY GATE FAILED ({len(violations)} violation(s)):")
        for item in violations:
            print(f"  - {item}")
        return 1
    print("STATIC QUALITY GATE PASSED: 0 violations across syntax / locators / tests / pages / utils.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

