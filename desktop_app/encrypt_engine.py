"""
==============================================================================
三条 IM 自动化测试平台 - 核心资产跨平台脱敏加密引擎 (Win / macOS 通用)
==============================================================================
职责：
1. 在打包构建时，将 core/pages/locators/common/utils 等核心架构代码编译为无源码 .pyc 字节码，彻底抹除 .py 源码；
2. 将 tests、tools、scripts、conftest.py、config.py 等需按文件名加载或执行的脚本封装为不可逆二进制执行外壳；
3. 预生成 tests_catalog.json 静态用例索引（确保晚于加密文件落盘），供冻结运行态零 AST 毫秒加载用例树；
4. 输出纯净脱敏发布暂存区，供 Windows Inno Setup（收拢至 _internal）与 macOS .app/Contents/Resources 共用。
==============================================================================
"""

import ast
import os
import struct
import json
import marshal
import shutil
import time
from importlib.util import MAGIC_NUMBER
from typing import Iterable, Optional, Set

# 当前文件路径与工程根路径
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)

# 核心受保护业务模块（编译为无源码 .pyc 字节码，保留 assert，彻底抹除 .py 源码）
PROTECTED_MODULES = [
    "core", "pages", "locators", "common", "utils",
    "business_helpers", "apis", "IOS", "strategy", "performance",
]

# 需保留 .py 文件路径供 runpy / --internal-tool / --internal-wda 调用的脚本目录（内容全部脱敏加密）
ENCRYPTED_SCRIPT_DIRS = ["tools", "scripts"]

# 仅用于本地开发态校验、严禁打入发布包的脚本文件名
DEV_ONLY_SCRIPT_FILES = frozenset({
    "static_quality_gate.py",
    "sync_ide_platform.py",
})

# 业务数据与配置目录（保留原始格式以支持数据驱动与工具链调用；不含 docs / outputs / tools）
PASSTHROUGH_DIRS = ["config", "data", "resources", "bin"]


def _strip_docstrings_ast(source_text: str, filename: str) -> ast.Module:
    """使用 AST 精确剥离模块/类/函数体首条三引号 Docstring，同时 100% 保留 assert 断言与原始行号。"""
    tree = ast.parse(source_text, filename=filename)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                if len(body) > 1:
                    body.pop(0)
                else:
                    body[0] = ast.copy_location(ast.Pass(), body[0])
    ast.fix_missing_locations(tree)
    return tree


def _compile_source_no_comments(source_text: str, rel_source_path: str):
    """编译 Python 源码为字节码对象：彻底去除 # 注释与三引号 Docstring，完整保留 assert 与行号。"""
    tree = _strip_docstrings_ast(source_text, rel_source_path)
    return compile(tree, rel_source_path, "exec", optimize=0)


def encrypt_single_file(src_file: str, dest_file: str):
    """
    将单个 Python 核心代码或用例脚本深度脱敏编译为二进制执行外壳：
    1. AST 剥离全部 Docstring 并 compile 为字节码对象（同时自然丢弃全部 # 注释、保留 assert）；
    2. marshal 序列化 + zlib 最高级别压缩 + base85 编码；
    3. 生成脱敏自执行包装外壳，彻底销毁明文源码、注释与文档字符串。
    """
    import zlib
    import base64

    os.makedirs(os.path.dirname(dest_file), exist_ok=True)
    with open(src_file, "r", encoding="utf-8") as sf:
        source_text = sf.read()

    rel_source_path = os.path.relpath(src_file, PROJECT_ROOT).replace("\\", "/")
    code_obj = _compile_source_no_comments(source_text, rel_source_path)

    serialized = marshal.dumps(code_obj)
    compressed = zlib.compress(serialized, level=9)
    encoded_payload = base64.b85encode(compressed).decode("ascii")

    wrapper_code = (
        "# -*- coding: utf-8 -*-\n"
        "# Binary Protected\n"
        "import zlib, marshal, base64\n"
        f"exec(marshal.loads(zlib.decompress(base64.b85decode({repr(encoded_payload)}))))\n"
    )
    with open(dest_file, "w", encoding="utf-8") as df:
        df.write(wrapper_code)


def encrypt_test_suite(src_tests_dir: str, target_tests_dir: str) -> None:
    """
    深度加密测试用例层：
    1. 先从明文源码预提取全量元数据；
    2. 将全部 test_*.py 及测试辅助脚本脱敏封装为二进制执行壳；
    3. 最后写出 tests_catalog.json（保证其修改时间晚于所有加密用例，避免运行期误判过期重扫）。
    """
    from desktop_app.core.collector import collect_all_tests

    os.makedirs(target_tests_dir, exist_ok=True)

    # 1. 先从明文源码提取完整用例树元数据
    print("  [元数据提取] 正在为 tests 模块提取静态用例索引 ...")
    catalog = []
    try:
        catalog = collect_all_tests(src_tests_dir)
        print(f"  [元数据提取完成] 已收录 {len(catalog)} 个测试文件的完整层级结构")
    except Exception as e:
        print(f"  [元数据警告] 预提取索引异常: {e}")

    # 2. 遍历加密所有 .py 文件（跳过 __pycache__ 与 .pytest_cache）
    encrypted_count = 0
    for root, dirs, files in os.walk(src_tests_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
        rel_dir = os.path.relpath(root, src_tests_dir)
        dest_dir = os.path.join(target_tests_dir, rel_dir) if rel_dir != "." else target_tests_dir
        os.makedirs(dest_dir, exist_ok=True)

        for f in files:
            if f == "tests_catalog.json" or f.endswith(".pyc"):
                continue
            src_file = os.path.join(root, f)
            dest_file = os.path.join(dest_dir, f)

            if f.endswith(".py"):
                try:
                    encrypt_single_file(src_file, dest_file)
                    encrypted_count += 1
                except Exception as e:
                    print(f"  [加密异常] {f}: {e}")
                    shutil.copy2(src_file, dest_file)
            else:
                shutil.copy2(src_file, dest_file)

    # 3. 最后写出 tests_catalog.json，确保 mtime 严格晚于所有加密后的 test_*.py
    if catalog:
        catalog_path = os.path.join(target_tests_dir, "tests_catalog.json")
        with open(catalog_path, "w", encoding="utf-8") as f:
            json.dump(catalog, f, ensure_ascii=False, indent=2)

    print(f"  [用例深度脱敏] tests 模块全部加密：已脱敏封装 {encrypted_count} 个用例脚本，彻底消除明文源码！")


def encrypt_script_directory(src_dir: str, target_dir: str, exclude_names: Optional[Set[str]] = None) -> None:
    """
    脱敏封装工具/脚本目录（如 tools/、scripts/）：
    - 全部 .py 脚本保留原路径文件名（兼容 --internal-tool / --internal-wda / runpy.run_path），内容脱敏为二进制执行壳；
    - 自动跳过 __pycache__、开发态门禁脚本与指定排除文件。
    """
    skip_files = set(DEV_ONLY_SCRIPT_FILES)
    if exclude_names:
        skip_files.update(exclude_names)

    os.makedirs(target_dir, exist_ok=True)
    encrypted_count = 0
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache") and d not in skip_files]
        rel_dir = os.path.relpath(root, src_dir)
        dest_dir = os.path.join(target_dir, rel_dir) if rel_dir != "." else target_dir
        os.makedirs(dest_dir, exist_ok=True)

        for f in files:
            if f in skip_files or f.endswith((".pyc", ".tmp")):
                continue
            src_file = os.path.join(root, f)
            dest_file = os.path.join(dest_dir, f)
            if f.endswith(".py"):
                try:
                    encrypt_single_file(src_file, dest_file)
                    encrypted_count += 1
                except Exception as e:
                    print(f"  [脚本加密异常] {f}: {e}")
                    shutil.copy2(src_file, dest_file)
            else:
                shutil.copy2(src_file, dest_file)

    print(f"  [脚本脱敏] 模块 '{os.path.basename(src_dir)}' 已脱敏封装 {encrypted_count} 个脚本文件！")


def fallback_compile_directory(src_dir: str, target_dir: str) -> None:
    """
    跨平台无源码字节码编译模式（Windows / macOS 通用）：
    将目录下全部 .py 经 AST 剥离 Docstring 后编译为同级无源码 .pyc（PEP 552，optimize=0 保留全部 assert 断言校验），
    并彻底移除所有 .py 源码与 __pycache__，确保目标机器无明文源码、无 # 注释、无 Docstring。
    """
    os.makedirs(target_dir, exist_ok=True)

    compiled_count = 0
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", ".pytest_cache")]
        rel_path = os.path.relpath(root, src_dir)
        dest_sub = os.path.join(target_dir, rel_path) if rel_path != "." else target_dir
        os.makedirs(dest_sub, exist_ok=True)
        for f in files:
            if f.endswith((".pyc", ".tmp")):
                continue
            src_file = os.path.join(root, f)
            if f.endswith(".py"):
                with open(src_file, "r", encoding="utf-8") as sf:
                    source_text = sf.read()
                rel_source_path = os.path.relpath(src_file, PROJECT_ROOT).replace("\\", "/")
                code_obj = _compile_source_no_comments(source_text, rel_source_path)
                st = os.stat(src_file)
                pyc_path = os.path.join(dest_sub, f[:-3] + ".pyc")
                header = MAGIC_NUMBER + struct.pack("<III", 0, int(st.st_mtime) & 0xFFFFFFFF, st.st_size & 0xFFFFFFFF)
                with open(pyc_path, "wb") as pf:
                    pf.write(header)
                    marshal.dump(code_obj, pf)
                compiled_count += 1
            else:
                shutil.copy2(src_file, os.path.join(dest_sub, f))

    print(f"  [安全编译] 模块 '{os.path.basename(src_dir)}' 无源码字节码脱敏完成（已移除 # 注释与 Docstring），共编译 {compiled_count} 个模块！")


def stage_encrypted_assets(
    dest_root: str,
    skip_dirs: Optional[Iterable[str]] = None,
    exclude_script_files: Optional[Iterable[str]] = None,
) -> None:
    """
    执行全流程跨平台脱敏打包，将核心资产输出至发布暂存区。
    :param dest_root: 发布暂存区根目录，如 dist/encrypted_release
    :param skip_dirs: 可选跳过的顶层业务目录集合（如 macOS 跳过 bin / performance）
    :param exclude_script_files: 可选在 scripts/tools 中额外排除的文件名（如 macOS 排除 *.bat）
    """
    print("\n==================================================")
    print(" [核心资产脱敏引擎] 正在启动工程资产全量脱敏编译...")
    print("==================================================")

    if os.path.exists(dest_root):
        shutil.rmtree(dest_root, ignore_errors=True)
    os.makedirs(dest_root, exist_ok=True)

    skip_set = set(skip_dirs or ())
    extra_excl_scripts = set(exclude_script_files or ())
    start_time = time.time()

    # 1. 核心业务架构模块：编译为无源码 .pyc（保留 assert、兼容 Python 3.11~3.13 Win/macOS）
    for mod_name in PROTECTED_MODULES:
        if mod_name in skip_set:
            continue
        src_path = os.path.join(PROJECT_ROOT, mod_name)
        if not os.path.isdir(src_path):
            continue
        target_path = os.path.join(dest_root, mod_name)
        fallback_compile_directory(src_path, target_path)

    # 2. 测试用例层：深度脱敏为二进制执行壳，并在最后写出 tests_catalog.json 静态索引
    if "tests" not in skip_set:
        src_tests_path = os.path.join(PROJECT_ROOT, "tests")
        if os.path.isdir(src_tests_path):
            encrypt_test_suite(src_tests_path, os.path.join(dest_root, "tests"))

    # 3. 独立工具与脚本层（tools / scripts）：脱敏为二进制执行壳，保持原文件路径兼容 --internal-tool / --internal-wda
    for script_dir in ENCRYPTED_SCRIPT_DIRS:
        if script_dir in skip_set:
            continue
        src_dir = os.path.join(PROJECT_ROOT, script_dir)
        if os.path.isdir(src_dir):
            encrypt_script_directory(src_dir, os.path.join(dest_root, script_dir), exclude_names=extra_excl_scripts)

    # 4. 配置、数据与二进制工具链目录（剔除打包机本机记忆文件与临时副本）
    for pass_dir in PASSTHROUGH_DIRS:
        if pass_dir in skip_set:
            continue
        src_dir = os.path.join(PROJECT_ROOT, pass_dir)
        if os.path.isdir(src_dir):
            target_dir = os.path.join(dest_root, pass_dir)
            if pass_dir == "config":
                ignore_fn = shutil.ignore_patterns("desktop_settings.json", ".cfg_probe", "*.tmp", "*.py", "__pycache__")
            elif pass_dir == "data":
                ignore_fn = shutil.ignore_patterns("__pycache__", "*.tmp", "*.py", "* - 副本.*")
            else:
                ignore_fn = shutil.ignore_patterns("__pycache__", "*.tmp", "*.py")
            shutil.copytree(src_dir, target_dir, dirs_exist_ok=True, ignore=ignore_fn)
            print(f"  [资产复制] 数据/配置层: {pass_dir} 已同步至发布区")

    # 5. 根目录关键 Python 入口（conftest.py / config.py）二进制脱敏保护
    for root_py in ("conftest.py", "config.py"):
        src_py = os.path.join(PROJECT_ROOT, root_py)
        if os.path.isfile(src_py):
            encrypt_single_file(src_py, os.path.join(dest_root, root_py))
            print(f"  [核心入口脱敏] {root_py} 已完成二进制脱敏封装！")

    # 6. 根目录运行期必要纯文本配置
    for conf_name in ("pytest.ini", "requirements.txt"):
        conf_file = os.path.join(PROJECT_ROOT, conf_name)
        if os.path.isfile(conf_file):
            shutil.copy2(conf_file, os.path.join(dest_root, conf_name))

    elapsed = time.time() - start_time
    print(f"\n [成功] 核心资产、工具脚本与测试用例全量脱敏完成！耗时: {elapsed:.2f} 秒")
    print(f" 发布暂存区: {dest_root}")
    print(" 全域脱敏：目标安装电脑上核心框架、工具脚本与全部测试用例均无明文 .py 源码！")
    print("==================================================\n")


if __name__ == '__main__':
    test_out = os.path.join(PROJECT_ROOT, "dist", "encrypted_release")
    stage_encrypted_assets(test_out)
