"""
Santiao Anti 三端自动化静态质量巡检门禁脚本（零外部依赖，纯标准库执行）

校验项：
1. 全仓 Python 文件 AST 语法完整性；
2. locators/ 目录下零同类属性重复覆盖；
3. tests/ 目录下零同类同名用例覆盖、零 _has_entered_* 脆弱布尔锁、零直连 AppiumBy/By/locators 定位泄漏、零未注册 pytest marker、零活跃空壳 pass 用例与空串 Toast 假绿断言；
4. tests/ 活跃（非 skip）用例调用 Page 方法时零 AttributeError 缺失方法；
5. pages/ 与 utils/ 目录下零新增 ANDROID_UIAUTOMATOR / press_keycode / @resource-id / android.widget.* 硬耦合；
6. pages/ 目录下零绕过实例平台解析的 .find_element(*...) / .find_elements(*...) 解包调用、零将 WebElement 误传给定位器入口（self.click/send_keys 等）、零裸 self.driver.swipe(、零裸 get_attribute("content-desc") / 裸元素 get_attribute("text"|"checked")。

用法：
    python scripts/static_quality_gate.py
"""

from __future__ import annotations

import ast
import configparser
import pathlib
import re
import sys

PROJECT_ROOT = pathlib.Path(__file__).resolve().parent.parent
IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", "logs", "reports", "screenshots", "venv", ".venv"}

_PAGES_UTILS_FORBIDDEN_RE = re.compile(
    r"ANDROID_UIAUTOMATOR|press_keycode|@resource-id|android\.widget\."
)
_PAGES_RAW_COMPAT_RE = re.compile(
    r"self\.driver\.swipe\s*\(|get_attribute\(\s*['\"]content-desc['\"]\s*\)"
)
_PAGES_RAW_ELEM_TEXT_RE = re.compile(
    r"(?<!self)\.get_attribute\(\s*['\"](text|checked)['\"]\s*\)"
)
_TESTS_LOCATOR_LEAK_RE = re.compile(
    r"\bAppiumBy\b|\bfrom locators\b|\bBy\.XPATH\b|\bBy\.ID\b"
)
_FAKE_GREEN_TOAST_RE = re.compile(
    r"\bor\s+\w*toast\w*\s*==\s*['\"]['\"]"
)
_BUILTIN_PYTEST_MARKERS = {
    "skip", "skipif", "xfail", "parametrize", "usefixtures",
    "filterwarnings", "tryfirst", "trylast", "flaky", "dependency", "order", "run",
}


def _iter_py_files(base_dir: pathlib.Path) -> list[pathlib.Path]:
    if not base_dir.exists():
        return []
    return sorted(
        p for p in base_dir.rglob("*.py")
        if not any(part in IGNORED_DIRS for part in p.parts)
    )


def _load_registered_markers() -> set[str]:
    """解析 pytest.ini 中已注册的自定义 marker 集合。"""
    ini_path = PROJECT_ROOT / "pytest.ini"
    markers: set[str] = set()
    if not ini_path.exists():
        return markers
    cp = configparser.ConfigParser()
    cp.read(ini_path, encoding="utf-8")
    if cp.has_option("pytest", "markers"):
        for line in cp.get("pytest", "markers").splitlines():
            name = line.strip().split(":")[0].strip()
            if name and not name.startswith("#"):
                markers.add(name)
    return markers


def _build_page_class_method_index() -> dict[str, set[str]]:
    """纯 AST 构建 pages/ 与 common/ 所有 Page 类及其继承链上的公开方法与属性集合。"""
    direct_members: dict[str, set[str]] = {}
    base_map: dict[str, list[str]] = {}

    for sub in ("common", "pages"):
        for py_file in _iter_py_files(PROJECT_ROOT / sub):
            tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"), filename=str(py_file))
            for node in tree.body:
                if not isinstance(node, ast.ClassDef):
                    continue
                members = direct_members.setdefault(node.name, set())
                bases = base_map.setdefault(node.name, [])
                for base in node.bases:
                    if isinstance(base, ast.Name):
                        bases.append(base.id)
                    elif isinstance(base, ast.Attribute):
                        bases.append(base.attr)
                for stmt in node.body:
                    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        members.add(stmt.name)
                    elif isinstance(stmt, ast.Assign):
                        for target in stmt.targets:
                            if isinstance(target, ast.Name):
                                members.add(target.id)
                    elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                        members.add(stmt.target.id)
                for sub_node in ast.walk(node):
                    if (
                        isinstance(sub_node, ast.Attribute)
                        and isinstance(sub_node.value, ast.Name)
                        and sub_node.value.id == "self"
                        and isinstance(sub_node.ctx, ast.Store)
                    ):
                        members.add(sub_node.attr)

    resolved: dict[str, set[str]] = {}

    def _collect(cls_name: str, visiting: set[str]) -> set[str]:
        if cls_name in resolved:
            return resolved[cls_name]
        if cls_name in visiting:
            return set()
        visiting.add(cls_name)
        all_m = set(direct_members.get(cls_name, set()))
        for b in base_map.get(cls_name, []):
            all_m |= _collect(b, visiting)
        visiting.remove(cls_name)
        resolved[cls_name] = all_m
        return all_m

    for name in list(direct_members):
        _collect(name, set())
    return resolved


def _has_skip_decorator(decorators: list[ast.expr]) -> bool:
    return any("skip" in ast.unparse(d).lower() for d in decorators)


def run_gate() -> list[str]:
    """执行全部静态质量卡口校验并返回违规明细列表（空列表表示全部通过）。"""
    violations: list[str] = []
    registered_markers = _load_registered_markers()
    page_method_index = _build_page_class_method_index()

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

    # 3. tests/ 同名用例、脆弱布尔锁、直连定位、未注册 marker、空壳假绿、缺失 Page 方法检查
    for test_file in _iter_py_files(PROJECT_ROOT / "tests"):
        rel = test_file.relative_to(PROJECT_ROOT)
        text = test_file.read_text(encoding="utf-8")
        tree = ast.parse(text, filename=str(rel))
        class_defs = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}

        for node in ast.walk(tree):
            # 3a. 未注册 pytest marker 检查
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Attribute)
                and node.value.attr == "mark"
                and node.attr not in registered_markers
                and node.attr not in _BUILTIN_PYTEST_MARKERS
            ):
                violations.append(
                    f"[UNKNOWN_MARKER] {rel}:{node.lineno}: @pytest.mark.{node.attr} 未在 pytest.ini 中注册"
                )

            if isinstance(node, ast.ClassDef):
                class_skipped = _has_skip_decorator(node.decorator_list)
                seen_tests: dict[str, int] = {}
                # 收集类（及同文件基类）中 self.attr = SomePage(...) 绑定
                attr_types: dict[str, str] = {}
                nodes_to_scan = [node]
                for base in node.bases:
                    if isinstance(base, ast.Name) and base.id in class_defs:
                        nodes_to_scan.append(class_defs[base.id])
                for cls_item in nodes_to_scan:
                    for sub in ast.walk(cls_item):
                        if (
                            isinstance(sub, ast.Assign)
                            and isinstance(sub.value, ast.Call)
                            and isinstance(sub.value.func, ast.Name)
                            and sub.value.func.id in page_method_index
                        ):
                            for target in sub.targets:
                                if (
                                    isinstance(target, ast.Attribute)
                                    and isinstance(target.value, ast.Name)
                                    and target.value.id == "self"
                                ):
                                    attr_types[target.attr] = sub.value.func.id

                for stmt in node.body:
                    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        fn_skipped = class_skipped or _has_skip_decorator(stmt.decorator_list)
                        if stmt.name.startswith("test_"):
                            if stmt.name in seen_tests:
                                violations.append(
                                    f"[TEST_DUP] {rel}:{node.name}.{stmt.name} "
                                    f"(L{seen_tests[stmt.name]} 与 L{stmt.lineno} 同名覆盖)"
                                )
                            seen_tests[stmt.name] = stmt.lineno
                            # 3b. 非 skip 空壳 pass 用例检查
                            body = stmt.body
                            if (
                                body
                                and isinstance(body[0], ast.Expr)
                                and isinstance(body[0].value, ast.Constant)
                                and isinstance(body[0].value.value, str)
                            ):
                                body = body[1:]
                            if not fn_skipped and len(body) == 1 and isinstance(body[0], ast.Pass):
                                violations.append(
                                    f"[EMPTY_TEST] {rel}:{stmt.lineno}: {node.name}.{stmt.name} 仅含 pass 且未标记 skip"
                                )

                        # 3c. 活跃用例/夹具调用不存在的 Page 方法检查
                        if not fn_skipped:
                            for sub in ast.walk(stmt):
                                if (
                                    isinstance(sub, ast.Call)
                                    and isinstance(sub.func, ast.Attribute)
                                    and isinstance(sub.func.value, ast.Attribute)
                                    and isinstance(sub.func.value.value, ast.Name)
                                    and sub.func.value.value.id == "self"
                                ):
                                    obj_attr = sub.func.value.attr
                                    method_name = sub.func.attr
                                    cls_name = attr_types.get(obj_attr)
                                    if cls_name and method_name not in page_method_index[cls_name]:
                                        violations.append(
                                            f"[TEST_BAD_CALL] {rel}:{sub.lineno}: "
                                            f"self.{obj_attr}({cls_name}).{method_name}() 方法不存在"
                                        )

        for lineno, raw_line in enumerate(text.splitlines(), 1):
            stripped = raw_line.strip()
            if stripped.startswith("#"):
                continue
            if "_has_entered_" in stripped:
                violations.append(f"[BOOL_LOCK] {rel}:{lineno}: {stripped}")
            if _TESTS_LOCATOR_LEAK_RE.search(stripped):
                violations.append(f"[TEST_LOCATOR_LEAK] {rel}:{lineno}: {stripped}")
            if _FAKE_GREEN_TOAST_RE.search(stripped):
                violations.append(f"[FAKE_GREEN_ASSERT] {rel}:{lineno}: {stripped}")

    # 4. pages/ 与 utils/ 平台硬耦合检查
    for sub in ("pages", "utils"):
        for py_file in _iter_py_files(PROJECT_ROOT / sub):
            rel = py_file.relative_to(PROJECT_ROOT)
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            for lineno, raw_line in enumerate(text.splitlines(), 1):
                stripped = raw_line.strip()
                if stripped.startswith("#"):
                    continue
                if _PAGES_UTILS_FORBIDDEN_RE.search(stripped):
                    violations.append(f"[PLATFORM_HARDCODE] {rel}:{lineno}: {stripped}")
                if sub == "pages" and _PAGES_RAW_COMPAT_RE.search(stripped):
                    violations.append(f"[RAW_PLATFORM_CALL] {rel}:{lineno}: {stripped}")
                if sub == "pages" and _PAGES_RAW_ELEM_TEXT_RE.search(stripped):
                    violations.append(
                        f"[RAW_ELEM_ATTR] {rel}:{lineno}: 请改用 self.read_element_attr(elem, 'text'|'checked') 兼容三端 -> {stripped}"
                    )

            # 5. pages/ 子元素查找严禁 *Locator 解包，且禁止将 WebElement 误传给定位器入口
            if sub == "pages":
                tree = ast.parse(text, filename=str(rel))
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Attribute)
                        and node.func.attr in ("find_element", "find_elements")
                        and any(isinstance(arg, ast.Starred) for arg in node.args)
                    ):
                        violations.append(
                            f"[UNPACK_FIND] {rel}:{node.lineno}: "
                            f"禁止在 Page 中解包调用 .{node.func.attr}(*...)，请改用 self.find_child_elements()"
                        )
                    if isinstance(node, ast.FunctionDef):
                        elem_vars: set[str] = set()
                        for fn_node in ast.walk(node):
                            if (
                                isinstance(fn_node, ast.Assign)
                                and isinstance(fn_node.value, ast.Call)
                                and isinstance(fn_node.value.func, ast.Attribute)
                                and fn_node.value.func.attr in ("find_element", "scroll_to_element", "find_by_text", "scroll_to_text")
                            ):
                                for target in fn_node.targets:
                                    if isinstance(target, ast.Name):
                                        elem_vars.add(target.id)
                            elif isinstance(fn_node, ast.For) and isinstance(fn_node.target, ast.Name):
                                iter_src = ast.unparse(fn_node.iter)
                                if any(k in iter_src for k in ("elems", "elements", "find_elements", "find_child_elements")):
                                    elem_vars.add(fn_node.target.id)
                        for fn_node in ast.walk(node):
                            if (
                                isinstance(fn_node, ast.Call)
                                and isinstance(fn_node.func, ast.Attribute)
                                and isinstance(fn_node.func.value, ast.Name)
                                and fn_node.func.value.id == "self"
                                and fn_node.func.attr in ("click", "send_keys", "find_element", "find_elements", "get_attribute")
                                and fn_node.args
                                and isinstance(fn_node.args[0], ast.Name)
                                and fn_node.args[0].id in elem_vars
                            ):
                                violations.append(
                                    f"[ELEM_AS_LOCATOR] {rel}:{fn_node.lineno}: "
                                    f"禁止将 WebElement 变量 '{fn_node.args[0].id}' 传入 self.{fn_node.func.attr}()，请改用 click_element / read_element_attr"
                                )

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

