"""
Santiao Anti 三端自动化静态质量巡检门禁脚本（零外部依赖，纯标准库执行）

校验项：
1. 全仓 Python 文件 AST 语法完整性；
2. locators/ 目录下零同类属性重复覆盖、零通用定位器同名重声明、零与通用定位器同值重复定义、零包名/Bundle ID 硬编码、零策略/语法错误（含 f-string 动态定位器）及跨端串味、零未使用的定位器导入；
3. tests/ 目录下零同类同名用例覆盖、零 _has_entered_* 脆弱布尔锁、零直连 AppiumBy/By/locators 定位泄漏、零未注册 pytest marker、零活跃空壳 pass 用例与空串 Toast 假绿断言；
4. tests/ 活跃（非 skip）用例调用 Page 方法时零 AttributeError 缺失方法；
5. tests/ 变更文件（或 --test-files / --all-tests 指定范围）严格用例规范门禁：禁止 try/except、禁止返回非 None 值、类间 3 空行与用例间 2 空行、Allure 5 项元数据与 allure.step、参数化入参与 -> None 注解、禁止多层嵌套 try...finally；
6. pages/ 与 utils/ 目录下零新增 ANDROID_UIAUTOMATOR / press_keycode / @resource-id / android.widget.* 硬耦合；
7. pages/ 与 business_helpers/ 目录下零缺失的 *Locator.ATTR 死引用；
8. pages/ 目录下零绕过实例平台解析的 .find_element(*...) / .find_elements(*...) 解包调用、零将 WebElement 误传给定位器入口（self.click/send_keys 等）、零裸 self.driver.swipe(、零裸 get_attribute("content-desc") / 裸元素 get_attribute("text"|"checked")、零未使用的定位器导入。

用法：
    python scripts/static_quality_gate.py
    python scripts/static_quality_gate.py --test-files tests/smoke_test/test_smoke_personal.py
    python scripts/static_quality_gate.py --all-tests
"""

from __future__ import annotations

import argparse
import ast
import configparser
import pathlib
import re
import subprocess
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
_LOCATOR_COMMON_FILES = {
    "common_locator.py", "common_locator_ios.py", "common_locator_hos.py", "hos_by.py",
}
_LOCATOR_COMMON_BASES = (
    "CommonLocator", "_CommonLoactroAndroid", "_CommonLocatorIos", "_CommonLocatorHos",
)
_HARDCODED_PKG_RE = re.compile(
    r"\b(?:com\.santiaotalk\.im|com\.baimo\.santiao|com\.santiaohms\.im)\b"
)
_PLAIN_IDENT_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_PKG_ID_REF_RE = re.compile(r"\{PACKAGE_ID\}/([a-zA-Z0-9_]+)")
_SINGLE_PKG_ID_FSTR_RE = re.compile(r"^f['\"]\{PACKAGE_ID\}/([a-zA-Z0-9_]+)['\"]$")
_SINGLE_PKG_ID_XPATH_RE = re.compile(
    r"^f['\"]//\*\[@resource-id=['\"]\{PACKAGE_ID\}/([a-zA-Z0-9_]+)['\"]\]['\"]$"
)
_QUOTED_LITERAL_RE = re.compile(r"'[^']*'|\"[^\"]*\"")
# 极少数与通用定位器字面重合但业务语义明确不同的豁免项（也支持行内注释 # gate-ignore: LOCATOR_COMMON_DUP_VALUE）
_COMMON_DUP_VALUE_ALLOWLIST = {
    "_ContactDetailLocatorAndroid.ADD_FRIEND_TITLE_TV",  # 好友详情页“好友动态”行标题，非顶部导航标题
    "_SideSlipLocatorIos.IV_QR_CODE",                    # 侧滑抽屉头部唯一可见 Button，非弹窗按钮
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


def _build_locator_class_member_index() -> dict[str, set[str]]:
    """纯 AST 构建 locators/ 所有定位器类（含 DynamicLocatorMeta 三端代理链）的公开成员集合。"""
    direct_members: dict[str, set[str]] = {}
    base_map: dict[str, list[str]] = {}

    for loc_file in _iter_py_files(PROJECT_ROOT / "locators"):
        tree = ast.parse(loc_file.read_text(encoding="utf-8", errors="ignore"), filename=str(loc_file))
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
                            if (
                                target.id in ("_android_cls", "_ios_cls", "_harmony_cls")
                                and isinstance(stmt.value, ast.Name)
                            ):
                                bases.append(stmt.value.id)
                elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                    members.add(stmt.target.id)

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


def _load_common_locator_signatures() -> tuple[dict[str, dict[tuple[str, str], str]], dict[str, str]]:
    """提取 common_locator*.py 已收录的各端精确二元组与 Android 通用单 ID 映射。"""
    common_tuples: dict[str, dict[tuple[str, str], str]] = {"android": {}, "ios": {}, "hos": {}}
    common_android_ids: dict[str, str] = {}
    platform_files = (
        ("common_locator.py", "android"),
        ("common_locator_ios.py", "ios"),
        ("common_locator_hos.py", "hos"),
    )

    for fname, plat in platform_files:
        path = PROJECT_ROOT / "locators" / "common" / fname
        if not path.exists():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for cls in tree.body:
            if not isinstance(cls, ast.ClassDef):
                continue
            for stmt in cls.body:
                if not (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and isinstance(stmt.value, ast.Tuple)
                    and len(stmt.value.elts) == 2
                ):
                    continue
                by_src = ast.unparse(stmt.value.elts[0])
                if not by_src.startswith(("AppiumBy.", "By.", "HosBy.")):
                    continue
                attr = stmt.targets[0].id
                val_src = ast.unparse(stmt.value.elts[1])
                common_tuples[plat].setdefault((by_src, val_src), attr)
                if plat == "android":
                    for match in _PKG_ID_REF_RE.finditer(val_src):
                        common_android_ids.setdefault(match.group(1), attr)

    return common_tuples, common_android_ids


def _extract_str_skeleton(val_node: ast.expr) -> tuple[str | None, bool]:
    """提取纯字符串常量或 f-string 的静态字面量骨架，返回 (骨架串, 是否为 f-string)。"""
    if isinstance(val_node, ast.Constant) and isinstance(val_node.value, str):
        return val_node.value, False
    if isinstance(val_node, ast.JoinedStr):
        parts = [
            part.value if isinstance(part, ast.Constant) and isinstance(part.value, str) else "__EXPR__"
            for part in val_node.values
        ]
        return "".join(parts), True
    return None, False


def _has_unbalanced_xpath_brackets(expr: str) -> bool:
    """剥离引号内字符串字面量后检查 XPath 方括号与圆括号是否成对闭合。"""
    stripped = _QUOTED_LITERAL_RE.sub("''", expr)
    return stripped.count("[") != stripped.count("]") or stripped.count("(") != stripped.count(")")


def _check_locator_refs_in_module(
    tree: ast.Module,
    rel: pathlib.Path,
    locator_member_index: dict[str, set[str]],
) -> list[str]:
    """检查模块中通过 from locators.* 导入的定位器类引用是否均存在于对应继承链中。"""
    imported_locators: dict[str, str] = {}
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.ImportFrom)
            and node.module
            and (node.module == "locators" or node.module.startswith("locators."))
        ):
            for alias in node.names:
                if alias.name in locator_member_index:
                    imported_locators[alias.asname or alias.name] = alias.name

    issues: list[str] = []
    if not imported_locators:
        return issues

    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in imported_locators
        ):
            if node.attr.startswith("__") and node.attr.endswith("__"):
                continue
            orig_cls = imported_locators[node.value.id]
            if node.attr not in locator_member_index[orig_cls]:
                issues.append(
                    f"[PAGE_BAD_LOCATOR_REF] {rel}:{node.lineno}: "
                    f"{node.value.id}({orig_cls}).{node.attr} 属性不存在"
                )
    return issues


def _has_skip_decorator(decorators: list[ast.expr]) -> bool:
    return any("skip" in ast.unparse(d).lower() for d in decorators)


def _get_changed_test_files() -> set[pathlib.Path]:
    """通过 git status 识别当前工作区新增或修改的 tests/**/*.py 文件（排除 conftest.py）。"""
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain", "-uall", "--", "tests"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()

    changed: set[pathlib.Path] = set()
    for raw_line in proc.stdout.splitlines():
        if len(raw_line) < 4:
            continue
        status = raw_line[:2]
        if "D" in status:
            continue
        rel_str = raw_line[3:].strip()
        if " -> " in rel_str:
            rel_str = rel_str.split(" -> ", 1)[1].strip()
        rel_str = rel_str.strip('"')
        candidate = (PROJECT_ROOT / rel_str).resolve()
        if candidate.is_file() and candidate.suffix == ".py" and candidate.name != "conftest.py":
            changed.add(candidate)
    return changed


def _resolve_strict_test_targets(
    strict_test_files: set[pathlib.Path] | None = None,
    strict_all_tests: bool = False,
) -> set[pathlib.Path]:
    """解析本次需要执行严格用例规范门禁的 tests/**/*.py 目标集合。"""
    if strict_all_tests:
        return {p.resolve() for p in _iter_py_files(PROJECT_ROOT / "tests") if p.name != "conftest.py"}
    if strict_test_files is not None:
        return {p.resolve() for p in strict_test_files if p.is_file()}
    return _get_changed_test_files()


def _extract_parametrize_arg_names(decorators: list[ast.expr]) -> set[str]:
    """提取 @pytest.mark.parametrize 声明的参数名集合，用于精准校验参数化入参类型注解。"""
    arg_names: set[str] = set()
    for dec in decorators:
        if not isinstance(dec, ast.Call):
            continue
        if "parametrize" not in ast.unparse(dec.func):
            continue
        first_arg: ast.expr | None = dec.args[0] if dec.args else None
        if first_arg is None:
            for kw in dec.keywords:
                if kw.arg == "argnames":
                    first_arg = kw.value
                    break
        if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
            for name in first_arg.value.split(","):
                cleaned = name.strip()
                if cleaned:
                    arg_names.add(cleaned)
        elif isinstance(first_arg, (ast.List, ast.Tuple)):
            for elt in first_arg.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    cleaned = elt.value.strip()
                    if cleaned:
                        arg_names.add(cleaned)
    return arg_names


def _count_preceding_blank_lines(lines: list[str], first_lineno: int) -> int:
    """统计指定起始行（1-based）上方紧邻的连续空行数。"""
    blanks = 0
    idx = first_lineno - 2
    while idx >= 0 and lines[idx].strip() == "":
        blanks += 1
        idx -= 1
    return blanks


def _walk_own_body(node: ast.AST, try_finally_depth: int = 0) -> list[tuple[ast.AST, int]]:
    """遍历测试函数自身语句树（不进入嵌套子函数/lambda/类定义），同步记录 try...finally 嵌套深度。"""
    results: list[tuple[ast.AST, int]] = []
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        next_depth = try_finally_depth
        if isinstance(child, ast.Try) and child.finalbody:
            next_depth = try_finally_depth + 1
        results.append((child, next_depth))
        results.extend(_walk_own_body(child, next_depth))
    return results


def _check_strict_test_file(
    rel: pathlib.Path,
    tree: ast.Module,
    text: str,
) -> list[str]:
    """对目标测试文件执行 AGENTS.md §3/§5 严格用例规范校验。"""
    violations: list[str] = []
    lines = text.splitlines()

    def _audit_test_fn(
        fn: ast.FunctionDef | ast.AsyncFunctionDef,
        owner_prefix: str,
        owner_decs: list[str],
        owner_skipped: bool,
    ) -> None:
        if owner_skipped or _has_skip_decorator(fn.decorator_list):
            return
        dec_texts = owner_decs + [ast.unparse(d) for d in fn.decorator_list]
        body_src = ast.unparse(fn)
        qual = f"{owner_prefix}{fn.name}"

        # 1. Allure 规范：epic / feature / story / title(含 dynamic.title) / severity / step
        for meta_tag in ("allure.epic", "allure.feature", "allure.story", "allure.severity"):
            if not any(meta_tag in d for d in dec_texts):
                violations.append(f"[TEST_MISSING_ALLURE] {rel}:{fn.lineno}: {qual} 缺少 @{meta_tag} 元数据")
        if not any("allure.title" in d for d in dec_texts) and "allure.dynamic.title" not in body_src:
            violations.append(
                f"[TEST_MISSING_ALLURE] {rel}:{fn.lineno}: {qual} 缺少 @allure.title 或 allure.dynamic.title"
            )
        if "allure.step" not in body_src:
            violations.append(f"[TEST_MISSING_ALLURE] {rel}:{fn.lineno}: {qual} 缺少 with allure.step(...) 步骤包装")

        # 2. 类型注解：要求 -> None 及参数化入参注解
        if not (isinstance(fn.returns, ast.Constant) and fn.returns.value is None):
            violations.append(f"[TEST_MISSING_ANNOTATION] {rel}:{fn.lineno}: {qual} 必须标注返回注解 '-> None'")
        param_names = _extract_parametrize_arg_names(fn.decorator_list)
        for arg in fn.args.args:
            if arg.arg in param_names and arg.annotation is None:
                violations.append(
                    f"[TEST_MISSING_ANNOTATION] {rel}:{fn.lineno}: {qual} 参数化入参 '{arg.arg}' 缺少类型注解"
                )

        # 3. 语句体检查：禁用 try/except、禁用非 None 返回、禁止多层嵌套 try...finally
        for sub, tf_depth in _walk_own_body(fn):
            if isinstance(sub, ast.Return) and sub.value is not None:
                if not (isinstance(sub.value, ast.Constant) and sub.value.value is None):
                    violations.append(f"[TEST_RETURN_VAL] {rel}:{sub.lineno}: {qual} 严禁返回非 None 值")
            elif isinstance(sub, ast.Try):
                if sub.handlers:
                    violations.append(f"[TEST_TRY_EXCEPT] {rel}:{sub.lineno}: {qual} 用例体内严禁使用 try / except")
                if sub.finalbody and tf_depth > 1:
                    violations.append(
                        f"[TEST_TRY_FINALLY] {rel}:{sub.lineno}: {qual} 仅允许单层 try...finally，禁止多层嵌套"
                    )

    # 类间 3 空行检查 + 类内测试用例检查
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
    for ci, cls in enumerate(classes):
        if ci > 0:
            first_l = min([cls.lineno] + [d.lineno for d in cls.decorator_list])
            blanks = _count_preceding_blank_lines(lines, first_l)
            if blanks != 3:
                violations.append(
                    f"[TEST_BLANK_CLASS] {rel}:{first_l}: 类 {cls.name} 之前空行数为 {blanks}（规范要求精确 3 空行）"
                )
        cls_skipped = _has_skip_decorator(cls.decorator_list)
        cls_decs = [ast.unparse(d) for d in cls.decorator_list]
        tests = [
            s for s in cls.body
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name.startswith("test_")
        ]
        for ti, fn in enumerate(tests):
            if ti > 0:
                first_l = min([fn.lineno] + [d.lineno for d in fn.decorator_list])
                blanks = _count_preceding_blank_lines(lines, first_l)
                if blanks != 2:
                    violations.append(
                        f"[TEST_BLANK_TEST] {rel}:{first_l}: 用例 {cls.name}.{fn.name} 之前空行数为 {blanks}（规范要求精确 2 空行）"
                    )
            _audit_test_fn(fn, f"{cls.name}.", cls_decs, cls_skipped)

    # 顶层独立 test_* 函数检查
    top_tests = [
        s for s in tree.body
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name.startswith("test_")
    ]
    for ti, fn in enumerate(top_tests):
        if ti > 0:
            first_l = min([fn.lineno] + [d.lineno for d in fn.decorator_list])
            blanks = _count_preceding_blank_lines(lines, first_l)
            if blanks != 2:
                violations.append(
                    f"[TEST_BLANK_TEST] {rel}:{first_l}: 用例 {fn.name} 之前空行数为 {blanks}（规范要求精确 2 空行）"
                )
        _audit_test_fn(fn, "", [], False)

    return violations


def _iter_non_docstring_str_constants(tree: ast.Module) -> list[ast.Constant]:
    """收集模块中除文档字符串外的全部字符串常量（含 f-string 片段）。"""
    docstring_ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                docstring_ids.add(id(node.body[0].value))

    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstring_ids
    ]


def _check_unused_locator_imports(tree: ast.Module, rel: pathlib.Path) -> list[str]:
    """检查顶层从 locators.* 导入但文件内未使用的符号。"""
    used_names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    issues: list[str] = []
    for stmt in tree.body:
        if (
            isinstance(stmt, ast.ImportFrom)
            and stmt.module
            and (stmt.module == "locators" or stmt.module.startswith("locators."))
        ):
            for alias in stmt.names:
                if alias.name == "*":
                    continue
                local_name = alias.asname or alias.name
                if local_name not in used_names:
                    issues.append(
                        f"[UNUSED_LOCATOR_IMPORT] {rel}:{stmt.lineno}: "
                        f"导入的定位器 '{local_name}' 未被使用"
                    )
    return issues


def _check_locator_tuple_strategy(node: ast.Tuple, rel: pathlib.Path, file_name: str) -> list[str]:
    """检查二元组定位器（含 f-string 动态定位器）的平台策略匹配、语法完整性及跨端串味。"""
    if len(node.elts) != 2:
        return []
    by_src = ast.unparse(node.elts[0])
    if not by_src.startswith(("AppiumBy.", "By.", "HosBy.")):
        return []

    val_node = node.elts[1]
    val_src = ast.unparse(val_node)
    val_skel, is_fstr = _extract_str_skeleton(val_node)
    issues: list[str] = []

    is_ios = file_name.endswith("_ios.py")
    is_hos = file_name.endswith("_hos.py")

    if is_ios:
        if by_src.endswith(".IOS_CLASS_CHAIN") and val_skel is not None and "//" in val_skel:
            issues.append(
                f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: IOS_CLASS_CHAIN 不支持 '//'，请改用 '/**/'"
            )
        if by_src.endswith(".XPATH") and val_skel is not None and "//NavigationBar/StaticText" in val_skel:
            issues.append(
                f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: iOS XPath 必须使用完整 XCUIElementType* 标签名"
            )
        if "ANDROID" in by_src or "com.santiaotalk.im" in val_src or "android.widget." in val_src:
            issues.append(
                f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: iOS 定位器混入 Android 策略或特征 ({by_src})"
            )
    elif is_hos:
        if "ANDROID" in by_src or "IOS_" in by_src or "XCUIElementType" in val_src or "com.santiaotalk.im" in val_src:
            issues.append(
                f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: 鸿蒙定位器混入 Android/iOS 策略或特征 ({by_src})"
            )
    else:
        if "ANDROID_UIAUTOMATOR" in by_src:
            if "UiSelector" not in val_src and "UiScrollable" not in val_src and not _PLAIN_IDENT_RE.match(val_src):
                issues.append(
                    f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: ANDROID_UIAUTOMATOR 值缺少 UiSelector/UiScrollable ({val_src})"
                )
        if by_src.endswith(".ID") and ("//" in val_src or "UiSelector" in val_src or "@" in val_src):
            issues.append(
                f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: ID 策略中包含 XPath/UiSelector 语法 ({val_src})"
            )

    if by_src.endswith(".XPATH") and val_skel is not None:
        # 动态前缀拼接 f"{prefix} and ...]" 的左方括号在前缀变量内，仅对非前缀拼接校验括号闭合
        if (not is_fstr or not val_skel.startswith("__EXPR__")) and _has_unbalanced_xpath_brackets(val_skel):
            issues.append(
                f"[LOCATOR_STRATEGY] {rel}:{node.lineno}: XPath 括号未成对闭合 ({val_src})"
            )

    return issues


def run_gate(
    strict_test_files: set[pathlib.Path] | None = None,
    strict_all_tests: bool = False,
) -> list[str]:
    """执行全部静态质量卡口校验并返回违规明细列表（空列表表示全部通过）。"""
    violations: list[str] = []
    target_strict_tests = _resolve_strict_test_targets(strict_test_files, strict_all_tests)
    registered_markers = _load_registered_markers()
    page_method_index = _build_page_class_method_index()
    locator_member_index = _build_locator_class_member_index()
    common_tuples, common_android_ids = _load_common_locator_signatures()

    # 1. 全仓 AST 语法校验
    for py_file in _iter_py_files(PROJECT_ROOT):
        rel = py_file.relative_to(PROJECT_ROOT)
        try:
            ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"), filename=str(rel))
        except SyntaxError as err:
            violations.append(f"[SYNTAX] {rel}:{err.lineno}: {err.msg}")

    # 2. locators/ 同类重复属性、通用同名重声明、通用同值重复、策略语法、包名硬编码与无用导入检查
    for loc_file in _iter_py_files(PROJECT_ROOT / "locators"):
        rel = loc_file.relative_to(PROJECT_ROOT)
        text = loc_file.read_text(encoding="utf-8")
        lines = text.splitlines()
        tree = ast.parse(text, filename=str(rel))
        is_common_file = loc_file.name in _LOCATOR_COMMON_FILES
        plat = "ios" if loc_file.name.endswith("_ios.py") else ("hos" if loc_file.name.endswith("_hos.py") else "android")

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                seen: dict[str, int] = {}
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign):
                        val_src = ast.unparse(stmt.value)
                        for target in stmt.targets:
                            if isinstance(target, ast.Name):
                                if target.id in seen:
                                    violations.append(
                                        f"[LOCATOR_DUP] {rel}:{node.name}.{target.id} "
                                        f"(L{seen[target.id]} 与 L{stmt.lineno} 重复定义)"
                                    )
                                seen[target.id] = stmt.lineno
                                if (
                                    not is_common_file
                                    and target.id != "PACKAGE_ID"
                                    and any(val_src == f"{base}.{target.id}" for base in _LOCATOR_COMMON_BASES)
                                ):
                                    violations.append(
                                        f"[LOCATOR_COMMON_REDECL] {rel}:{stmt.lineno}: "
                                        f"{node.name}.{target.id} 冗余重声明通用定位器 ({val_src})"
                                    )
                                if (
                                    not is_common_file
                                    and isinstance(stmt.value, ast.Tuple)
                                    and len(stmt.value.elts) == 2
                                ):
                                    full_attr = f"{node.name}.{target.id}"
                                    line_text = lines[stmt.lineno - 1] if 0 < stmt.lineno <= len(lines) else ""
                                    if (
                                        full_attr not in _COMMON_DUP_VALUE_ALLOWLIST
                                        and "gate-ignore: LOCATOR_COMMON_DUP_VALUE" not in line_text
                                    ):
                                        by_s = ast.unparse(stmt.value.elts[0])
                                        expr_s = ast.unparse(stmt.value.elts[1])
                                        if (by_s, expr_s) in common_tuples[plat]:
                                            common_attr = common_tuples[plat][(by_s, expr_s)]
                                            violations.append(
                                                f"[LOCATOR_COMMON_DUP_VALUE] {rel}:{stmt.lineno}: "
                                                f"{full_attr} 与通用定位器 {common_attr} 同值重复，请直接复用"
                                            )
                                        elif plat == "android":
                                            id_match = (
                                                _SINGLE_PKG_ID_FSTR_RE.match(expr_s)
                                                if by_s.endswith(".ID")
                                                else (
                                                    _SINGLE_PKG_ID_XPATH_RE.match(expr_s)
                                                    if by_s.endswith(".XPATH")
                                                    else None
                                                )
                                            )
                                            if id_match and id_match.group(1) in common_android_ids:
                                                short_id = id_match.group(1)
                                                common_attr = common_android_ids[short_id]
                                                violations.append(
                                                    f"[LOCATOR_COMMON_DUP_VALUE] {rel}:{stmt.lineno}: "
                                                    f"{full_attr} 使用的 ID '{short_id}' 已收录于通用定位器 {common_attr}，请直接复用"
                                                )

        if loc_file.name != "hos_by.py":
            for node in ast.walk(tree):
                if isinstance(node, ast.Tuple):
                    violations.extend(_check_locator_tuple_strategy(node, rel, loc_file.name))
            violations.extend(_check_unused_locator_imports(tree, rel))

        if not is_common_file:
            for str_node in _iter_non_docstring_str_constants(tree):
                if _HARDCODED_PKG_RE.search(str_node.value):
                    violations.append(
                        f"[LOCATOR_HARDCODED_PKG] {rel}:{str_node.lineno}: "
                        f"禁止在业务定位器中硬编码包名，请复用 PACKAGE_ID ({str_node.value})"
                    )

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

        # 3d. 对变动（或显式指定）的 tests/ 文件执行严格用例规范门禁
        if test_file.resolve() in target_strict_tests:
            violations.extend(_check_strict_test_file(rel, tree, text))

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

            # 5. pages/ 子元素查找严禁 *Locator 解包、禁止 WebElement 误传定位器入口、禁止无用定位器导入及定位器死引用
            if sub == "pages":
                tree = ast.parse(text, filename=str(rel))
                violations.extend(_check_unused_locator_imports(tree, rel))
                violations.extend(_check_locator_refs_in_module(tree, rel, locator_member_index))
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

    # 6. business_helpers/ 定位器死引用与无用定位器导入检查
    for helper_file in _iter_py_files(PROJECT_ROOT / "business_helpers"):
        rel = helper_file.relative_to(PROJECT_ROOT)
        tree = ast.parse(helper_file.read_text(encoding="utf-8", errors="ignore"), filename=str(rel))
        violations.extend(_check_unused_locator_imports(tree, rel))
        violations.extend(_check_locator_refs_in_module(tree, rel, locator_member_index))

    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Santiao Anti 三端自动化静态质量门禁")
    parser.add_argument(
        "--test-files",
        nargs="+",
        default=None,
        help="显式指定需要执行严格用例规范门禁的测试文件路径（默认自动检查 git 变更的 tests/**/*.py）",
    )
    parser.add_argument(
        "--all-tests",
        action="store_true",
        help="对全仓所有 tests/**/*.py 文件启用严格用例规范门禁",
    )
    args = parser.parse_args(argv)

    explicit_tests: set[pathlib.Path] | None = None
    if args.test_files:
        explicit_tests = {
            (PROJECT_ROOT / p if not pathlib.Path(p).is_absolute() else pathlib.Path(p)).resolve()
            for p in args.test_files
        }

    target_strict = _resolve_strict_test_targets(explicit_tests, args.all_tests)
    violations = run_gate(strict_test_files=target_strict)
    if violations:
        print(f"STATIC QUALITY GATE FAILED ({len(violations)} violation(s)):")
        for item in violations:
            print(f"  - {item}")
        return 1
    print(
        "STATIC QUALITY GATE PASSED: 0 violations across syntax / locators / tests / pages / utils"
        f" (strict test rules checked: {len(target_strict)} file(s))."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

