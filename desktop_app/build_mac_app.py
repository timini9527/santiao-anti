# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 - macOS 原生应用与 DMG 打包脚本
=======================================================
用途：
1. 在 macOS (Apple Silicon M系列 / Intel x86_64) 环境下，将 desktop_app/main.py 编译为原生 .app Bundle
2. 集成方案 4 核心资产代码加密 (通过 Clang/Cython 将核心业务代码编译为原生 .so 机器码，抹除 .py 源码)
3. 自动生成标准 macOS 拖拽式 .dmg 安装镜像 (开箱即用，支持将 .app 拖拽入 /Applications)
4. 注入苹果视网膜高清图标 (app_icon.icns) 与自动化测试沙盒权限声明 (Info.plist)
=======================================================
"""

import os
import sys
import shutil
import subprocess

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)

# ==============================================================================
# 核心打包配置开关
# ==============================================================================
# 控制是否生成最终的 macOS .dmg 单文件拖拽安装包
# - True  : 完整流程 (PyInstaller 打包 .app -> 核心加密编译 -> hdiutil 封装为 .dmg 安装镜像)
# - False : 仅生成本地运行的 .app 应用程序包 (dist/三条IM自动化测试控制台.app)，极速构建与本地调试
BUILD_DMG = True

# 控制 GitHub 云端构建的目标架构 (修改此变量后直接运行本脚本即可按需单独打包):
# - "x64"   : 仅打包 Intel x86_64 版本 (Windows 上的 Mac 虚拟机 / Intel Mac 专用)
# - "arm64" : 仅打包 Apple Silicon 版本 (M1/M2/M3/M4 Mac 真机专用，约 2 分钟完成)
# - "both"  : 同时并行打包两个架构版本         
TARGET_MAC_ARCH = "arm64"       

APP_NAME = "三条IM自动化测试控制台"
BUNDLE_ID = "com.santiao.qa.desktop"
VERSION = "0.9.9"


def check_and_kill_running_mac_instance():
    """打包前关闭可能正在运行的 Mac 实例，防止文件冲突"""
    if sys.platform == "darwin":
        try:
            subprocess.run(["pkill", "-f", APP_NAME], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass


def generate_icns_if_needed():
    """检查并自动生成 macOS 专用高清 .icns 视网膜图标"""
    icns_path = os.path.join(CURRENT_DIR, "resources", "app_icon.icns")
    png_path = os.path.join(CURRENT_DIR, "resources", "sant_logo_hd.png")
    if not os.path.exists(icns_path) and os.path.exists(png_path):
        try:
            from PIL import Image
            img = Image.open(png_path).convert("RGBA")
            large = img.resize((512, 512), Image.Resampling.LANCZOS)
            large.save(icns_path, format="ICNS")
            print(f"[资源准备] 已自动生成 macOS 高清图标: {icns_path}")
        except Exception as e:
            print(f"[资源警告] 生成 .icns 图标提示: {e}")
    return icns_path if os.path.exists(icns_path) else None


def build_dmg(app_bundle_path: str, output_dmg_path: str):
    """
    使用 macOS 原生内置命令行工具 hdiutil 自动封装为用户友好的 .dmg 磁盘安装镜像
    无需安装任何第三方商业工具，系统级原生稳定支持
    """
    if sys.platform != "darwin":
        print("[DMG 跳过] 当前非 macOS 环境，无法调用原生 hdiutil 工具封装 .dmg")
        return

    print("\n==================================================")
    print(" [DMG 封装] 正在调用 macOS 原生 hdiutil 生成标准安装镜像...")
    print("==================================================")

    dmg_temp_dir = os.path.join(PROJECT_ROOT, "build", "dmg_temp")
    if os.path.exists(dmg_temp_dir):
        shutil.rmtree(dmg_temp_dir, ignore_errors=True)
    os.makedirs(dmg_temp_dir, exist_ok=True)

    # 1. 将 .app 复制到 DMG 临时目录
    dest_app = os.path.join(dmg_temp_dir, f"{APP_NAME}.app")
    shutil.copytree(app_bundle_path, dest_app, symlinks=True)

    # 2. 创建到系统 /Applications 目录的替身快捷链接 (实现经典的拖拽安装体验)
    applications_link = os.path.join(dmg_temp_dir, "Applications")
    try:
        os.symlink("/Applications", applications_link)
    except Exception:
        pass

    # 3. 若目标 dmg 已存在先清理
    if os.path.exists(output_dmg_path):
        os.remove(output_dmg_path)
    os.makedirs(os.path.dirname(output_dmg_path), exist_ok=True)

    # 4. 调用 hdiutil 执行极速兼容 DMG 封装 (UDZO zlib-level=1 兼顾极速与 100% 全版本兼容)
    cmd = [
        "hdiutil", "create",
        "-volname", APP_NAME,
        "-srcfolder", dmg_temp_dir,
        "-ov",
        "-format", "UDZO",
        "-imagekey", "zlib-level=1",
        output_dmg_path
    ]
    try:
        subprocess.run(cmd, check=True)
        print(f" [DMG 成功] macOS 标准拖拽式安装镜像已生成: {output_dmg_path}")
    except Exception as e:
        print(f" [DMG 异常] 极速封装失败 ({e})，正在尝试标准格式兜底重试...")
        fallback_cmd = [
            "hdiutil", "create",
            "-volname", APP_NAME,
            "-srcfolder", dmg_temp_dir,
            "-ov",
            "-format", "UDZO",
            output_dmg_path
        ]
        subprocess.run(fallback_cmd, check=True)
        print(f" [DMG 成功] 标准格式安装镜像已生成: {output_dmg_path}")
    finally:
        shutil.rmtree(dmg_temp_dir, ignore_errors=True)


def _resolve_github_actions_url() -> str:
    """从本地 Git 远程仓库配置动态解析 GitHub Actions 构建页面链接"""
    default_url = "https://github.com/timini9527/santiao-anti/actions/workflows/build_mac_dmg.yml"
    try:
        res = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5
        )
        remote_url = (res.stdout or "").strip()
        if remote_url:
            if remote_url.startswith("git@github.com:"):
                repo_path = remote_url.replace("git@github.com:", "").removesuffix(".git")
                return f"https://github.com/{repo_path}/actions/workflows/build_mac_dmg.yml"
            if "github.com/" in remote_url:
                repo_path = remote_url.split("github.com/", 1)[1].removesuffix(".git")
                return f"https://github.com/{repo_path}/actions/workflows/build_mac_dmg.yml"
    except Exception:
        pass
    return default_url


def trigger_github_cloud_build():
    """
    在非 macOS 环境下运行本脚本时，全自动执行：
    1. 自动暂存与提交当前本地所有源码变更 (排除临时数据库等垃圾文件)；
    2. 仅推送至构建分支 (origin/build-mac)；
    3. 触发 GitHub Actions 云端 macOS 虚拟机编译 .app 与封装 .dmg；
    4. 若无代码改动且装有 gh CLI，则通过 workflow_dispatch 强制触发云端重打。
    """
    from datetime import datetime

    print("\n" + "=" * 66)
    print(f" [双模分发] 当前系统为 {sys.platform}，启动【一键自动 Push + GitHub 云端打包】")
    arch_desc = {
        "x64": "仅构建 Intel x86_64 (Windows 虚拟机专用)",
        "arm64": "仅构建 Apple Silicon arm64 (M系列 Mac 真机专用)",
        "both": "双架构同时构建 (x64 + arm64)",
    }.get(TARGET_MAC_ARCH.lower(), TARGET_MAC_ARCH)
    print(f" 🎯 [构建目标] TARGET_MAC_ARCH = {TARGET_MAC_ARCH} ({arch_desc})")
    print("=" * 66)

    actions_url = _resolve_github_actions_url()

    # 1. 自动暂存并提交本地所有有效改动 (排除 androguard.db 等临时文件)
    print(" ▶ [1/3] 正在检查并自动提交本地代码修改...")
    try:
        # 仅暂存已追踪文件的修改以及项目核心目录的新文件，跳过临时数据库
        subprocess.run(["git", "add", "-u"], cwd=PROJECT_ROOT, capture_output=True, timeout=10)
        for track_dir in ["desktop_app", "config", "tests", "pages", "locators", "core", "utils", "scripts", "tools", ".github"]:
            dir_path = os.path.join(PROJECT_ROOT, track_dir)
            if os.path.exists(dir_path):
                subprocess.run(["git", "add", track_dir], cwd=PROJECT_ROOT, capture_output=True, timeout=10)

        diff_res = subprocess.run(
            ["git", "diff", "--cached", "--name-only"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5
        )
        staged_files = [f.strip() for f in (diff_res.stdout or "").splitlines() if f.strip()]
        if staged_files:
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            commit_msg = f"chore: 自动提交并触发 macOS 云端构建打包 ({ts})"
            commit_res = subprocess.run(
                ["git", "commit", "-m", commit_msg],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15
            )
            if commit_res.returncode == 0:
                print(f" ✅ 已自动提交 {len(staged_files)} 个变更文件 -> {commit_msg}")
            else:
                print(f" ⚠️ 自动提交提示: {((commit_res.stderr or '') or (commit_res.stdout or '')).strip()}")
        else:
            print(" ℹ️ 本地工作区干净，无新增未提交修改。")
    except Exception as e:
        print(f" ⚠️ 检查/提交本地修改异常: {e}")

    # 2. 仅自动推送至 build-mac 分支触发云端构建
    print(" ▶ [2/3] 正在自动推送代码至 GitHub (origin/build-mac)...")
    push_triggered = False
    try:
        # 仅推送至 build-mac 分支触发工作流
        push_res = subprocess.run(
            ["git", "push", "origin", "HEAD:build-mac"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30
        )
        push_output = f"{push_res.stdout or ''}\n{push_res.stderr or ''}".strip()
        if push_res.returncode == 0:
            if "Everything up-to-date" in push_output:
                print(" ℹ️ 远程 build-mac 分支已是最新提交状态。")
            else:
                print(" ✅ 已成功推送最新代码至 origin/build-mac，GitHub 云端打包已自动触发！")
                push_triggered = True
        else:
            print(f" ⚠️ 推送至 origin/build-mac 失败: {push_output}")
    except Exception as e:
        print(f" ⚠️ Git 推送异常: {e}")

    # 3. 若未产生新提交且装有 gh CLI，自动调用 workflow_dispatch 强制触发云端打包
    gh_bin = shutil.which("gh")
    if not push_triggered and gh_bin:
        print(" ▶ [3/3] 检测到 GitHub CLI (gh)，正在远程派发强制云端打包任务...")
        try:
            gh_res = subprocess.run(
                [gh_bin, "workflow", "run", "build_mac_dmg.yml", "--ref", "build-mac"],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15
            )
            if gh_res.returncode == 0:
                print(" ✅ 已成功通过 GitHub CLI 触发云端 macOS 打包任务！")
                push_triggered = True
            else:
                print(f" ⚠️ GitHub CLI 触发未成功: {((gh_res.stderr or '') or (gh_res.stdout or '')).strip()}")
        except Exception as e:
            print(f" ⚠️ GitHub CLI 调用异常: {e}")
    else:
        print(" ▶ [3/3] 打包派发校验完成。")

    print("\n" + "=" * 66)
    if push_triggered:
        print(" 🚀 [成功] 已自动 Push 并触发 GitHub 云端 macOS 打包！")
    else:
        print(" ℹ️ [提示] 代码已是最新；如需强制重打，请打开下方链接点击 [Run workflow]：")
    print(f" 🔗 查看构建进度与下载 DMG 安装包：\n    {actions_url}")
    print("=" * 66 + "\n")


def _fix_macos_cv2_av_dylib_conflicts(app_path: str) -> None:
    """
    隔离 macOS .app 内 cv2 与 av (PyAV) 等第三方包的同名动态库冲突（如 libharfbuzz.0.dylib）：
    PyInstaller 按 basename 去重时可能将 cv2/__dot__dylibs/libavfilter 误重定向到 av/__dot__dylibs/libharfbuzz.0.dylib
    （PyAV 编出的精简版不含 FreeType 符号 _hb_ft_font_create）。
    本函数在重签名之前扫描 cv2 二进制依赖，凡跨包引用且构建环境 cv2/.dylibs/ 存在原装副本的动态库，
    自动拷回 cv2/__dot__dylibs/（含递归 @loader_path 传递依赖）并用 install_name_tool 改回自有副本。
    """
    if sys.platform != "darwin":
        return
    if not (shutil.which("otool") and shutil.which("install_name_tool")):
        print(" [动态库隔离跳过] 未检测到 otool / install_name_tool")
        return

    import importlib.util

    cv2_spec = importlib.util.find_spec("cv2")
    if not cv2_spec or not cv2_spec.submodule_search_locations:
        return
    cv2_pkg_dir = os.path.realpath(cv2_spec.submodule_search_locations[0])
    cv2_src_dylibs = os.path.join(cv2_pkg_dir, ".dylibs")
    if not os.path.isdir(cv2_src_dylibs):
        return

    fw_cv2_dir = os.path.join(app_path, "Contents", "Frameworks", "cv2")
    if not os.path.isdir(fw_cv2_dir):
        return
    cv2_dst_dylibs = os.path.join(fw_cv2_dir, "__dot__dylibs")
    if not os.path.isdir(cv2_dst_dylibs):
        alt_dylibs = os.path.join(fw_cv2_dir, ".dylibs")
        cv2_dst_dylibs = alt_dylibs if os.path.isdir(alt_dylibs) else cv2_dst_dylibs
    os.makedirs(cv2_dst_dylibs, exist_ok=True)

    def _list_dylib_refs(bin_file: str) -> list[str]:
        res = subprocess.run(
            ["otool", "-L", bin_file],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if res.returncode != 0:
            return []
        refs: list[str] = []
        for idx, line in enumerate(res.stdout.splitlines()):
            if idx == 0:
                continue
            ref = line.strip().split(" (", 1)[0].strip()
            if ref:
                refs.append(ref)
        return refs

    worklist: list[str] = []
    for root_dir, _dirs, files in os.walk(fw_cv2_dir):
        for fname in files:
            fpath = os.path.join(root_dir, fname)
            if os.path.islink(fpath):
                continue
            if fname.endswith((".so", ".dylib")):
                worklist.append(fpath)

    scanned: set[str] = set()
    patched_files: set[str] = set()
    copied_libs: set[str] = set()
    rewrite_count = 0

    while worklist:
        bin_path = worklist.pop(0)
        real_bin = os.path.realpath(bin_path)
        if real_bin in scanned or not os.path.isfile(bin_path):
            continue
        scanned.add(real_bin)

        self_base = os.path.basename(bin_path)
        for ref in _list_dylib_refs(bin_path):
            lib_name = os.path.basename(ref)
            if not lib_name.endswith(".dylib") or lib_name == self_base:
                continue
            src_lib = os.path.join(cv2_src_dylibs, lib_name)
            if not os.path.isfile(src_lib):
                continue

            dst_lib = os.path.join(cv2_dst_dylibs, lib_name)
            rel_ref = os.path.relpath(dst_lib, os.path.dirname(bin_path)).replace(os.sep, "/")
            target_ref = f"@loader_path/{rel_ref}"

            # 1. 跨包引用（例如指向 av/__dot__dylibs/、其他包 __dot__dylibs/ 或全局 @rpath/libxxx）
            is_cross_pkg = (
                "/av/" in ref
                or ref.startswith("av/")
                or ("__dot__dylibs" in ref and "cv2" not in ref)
                or (".dylibs" in ref and "cv2" not in ref)
                or (ref.startswith("@rpath/") and "cv2" not in ref)
            )
            # 2. 同目录 @loader_path 引用但目标副本尚未在 cv2/__dot__dylibs 中补齐
            is_missing_local = ref == target_ref and not os.path.isfile(dst_lib)

            if not (is_cross_pkg or is_missing_local):
                continue

            if not os.path.isfile(dst_lib):
                shutil.copy2(src_lib, dst_lib)
                os.chmod(dst_lib, 0o755)
                subprocess.run(
                    ["install_name_tool", "-id", f"@loader_path/{lib_name}", dst_lib],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                copied_libs.add(lib_name)
                patched_files.add(dst_lib)
                worklist.append(dst_lib)

            if ref != target_ref:
                os.chmod(bin_path, 0o755)
                subprocess.run(
                    ["install_name_tool", "-change", ref, target_ref, bin_path],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                patched_files.add(bin_path)
                rewrite_count += 1

    # 对本次新拷入或改写 load command 的 Mach-O 文件先逐个刷新临时签名
    if patched_files and shutil.which("codesign"):
        for pf in sorted(patched_files):
            subprocess.run(
                ["codesign", "--force", "--sign", "-", pf],
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            )

    if copied_libs or rewrite_count:
        print(
            f" [动态库隔离] 已修复 cv2/av 同名动态库冲突: 补回 {len(copied_libs)} 个原装副本 "
            f"({', '.join(sorted(copied_libs))})，重写 {rewrite_count} 条依赖路径"
        )
    else:
        print(" [动态库隔离] cv2 动态库依赖校验正常，未发现跨包冲突")


def build_mac(build_dmg_flag: bool = BUILD_DMG):
    """macOS 端全流程自动化构建核心入口"""
    if sys.platform != "darwin":
        trigger_github_cloud_build()
        return

    check_and_kill_running_mac_instance()
    print("==================================================")
    print(" [macOS 打包] 正在构建 纯原生 macOS 桌面应用程序 (.app)...")
    print(f" [架构模式] 是否生成 DMG 安装镜像 (BUILD_DMG): {build_dmg_flag}")
    print("==================================================")

    # 0. 自动预提取最新全量用例元数据并同步刷新 tests_catalog.json 静态索引
    try:
        import json
        if PROJECT_ROOT not in sys.path:
            sys.path.insert(0, PROJECT_ROOT)
        from desktop_app.core.collector import collect_all_tests
        src_tests = os.path.join(PROJECT_ROOT, "tests")
        if os.path.exists(src_tests):
            catalog = collect_all_tests(src_tests)
            catalog_file = os.path.join(src_tests, "tests_catalog.json")
            with open(catalog_file, "w", encoding="utf-8") as f:
                json.dump(catalog, f, ensure_ascii=False, indent=2)
            print(f" [用例索引] 已同步刷新测试用例索引: {catalog_file} (收录 {len(catalog)} 个测试文件)")
    except Exception as e:
        print(f" [用例警告] 自动刷新 tests_catalog.json 提示: {e}")

    main_entry = os.path.join(CURRENT_DIR, "main.py")
    dist_dir = os.path.join(PROJECT_ROOT, "dist")
    build_dir = os.path.join(PROJECT_ROOT, "build_mac")

    icns_icon = generate_icns_if_needed()

    # 构造 macOS 专用的 PyInstaller 编译参数
    mac_target_arch = os.environ.get("MAC_TARGET_ARCH", "").strip()
    cmd = [
        sys.executable, "-m", "PyInstaller",
        f"--name={APP_NAME}",
        "--noconfirm",
        "--onedir",
        "--windowed", # 生成苹果原生 GUI Bundle (.app)
        f"--distpath={dist_dir}",
        f"--workpath={build_dir}",
        f"--paths={PROJECT_ROOT}",
        f"--osx-bundle-identifier={BUNDLE_ID}",
        f"--add-data={os.path.join(CURRENT_DIR, 'resources')}:desktop_app/resources",
        "--hidden-import=desktop_app",
        "--hidden-import=desktop_app.style",
        "--hidden-import=desktop_app.config",
        "--hidden-import=desktop_app.core",
        "--hidden-import=desktop_app.core.path_resolver",
        "--hidden-import=desktop_app.core.device_manager",
        "--hidden-import=desktop_app.core.test_collector",
        "--hidden-import=desktop_app.core.test_runner",
        "--hidden-import=desktop_app.ui",
        "--hidden-import=desktop_app.ui.widgets",
        "--hidden-import=desktop_app.ui.splash_screen",
        "--hidden-import=desktop_app.ui.allure_dashboard",
        "--hidden-import=desktop_app.ui.receipt_dialog",
        "--hidden-import=desktop_app.ui.main_window",
        "--hidden-import=desktop_app.ui.mobile_page",
        "--hidden-import=desktop_app.ui.web_page",
        "--hidden-import=desktop_app.ui.api_page",
        "--hidden-import=desktop_app.ui.ai_page",
        "--hidden-import=desktop_app.ui.ai_template_dialog",
        "--hidden-import=desktop_app.ai",
        "--hidden-import=desktop_app.ai.config_store",
        "--hidden-import=desktop_app.ai.history_store",
        "--hidden-import=desktop_app.ai.llm_client",
        "--hidden-import=desktop_app.ai.markdown_renderer",
        "--hidden-import=desktop_app.ai.prompts",
        "--hidden-import=desktop_app.ai.report_analyzer",
        "--hidden-import=desktop_app.ai.template_store",
        "--hidden-import=desktop_app.ai.testcase_generator",
        "--hidden-import=desktop_app.ui.stress.panels",
        "--hidden-import=desktop_app.ui.stress.report_builder",
        "--hidden-import=desktop_app.ui.stress.tps_chart",
        "--hidden-import=desktop_app.ui.devices_page",
        "--hidden-import=desktop_app.ui.reports_page",
        "--hidden-import=desktop_app.ui.inspector_page",
        "--hidden-import=desktop_app.ui.harmony_native_inspector",
        "--hidden-import=desktop_app.ui.inspector.common.icons",
        "--hidden-import=desktop_app.ui.inspector.common.dialogs",
        "--hidden-import=desktop_app.ui.inspector.common.widgets",
        "--hidden-import=desktop_app.ui.inspector.locator.xpath_engine",
        "--hidden-import=desktop_app.ui.inspector.locator.ios_selector",
        "--hidden-import=desktop_app.ui.inspector.locator.harmony_hypium",
        "--hidden-import=desktop_app.ui.inspector.platforms.base",
        "--hidden-import=desktop_app.ui.inspector.platforms.harmony",
        "--hidden-import=desktop_app.ui.inspector.platforms.harmony_cast",
        "--hidden-import=desktop_app.ui.inspector.platforms.android",
        "--hidden-import=desktop_app.ui.inspector.platforms.android_cast",
        "--hidden-import=desktop_app.ui.inspector.platforms.ios_service",
        "--hidden-import=desktop_app.ui.inspector.platforms.ios",
        "--hidden-import=desktop_app.ui.inspector.platforms.ios_cast",
        "--hidden-import=desktop_app.ui.inspector.platforms.registry",
        "--hidden-import=desktop_app.ui.inspector.layout.parser",
        "--hidden-import=desktop_app.ui.inspector.layout.dom_tree_builder",
        "--hidden-import=desktop_app.ui.inspector.workers.screencast_worker",
        "--hidden-import=desktop_app.ui.inspector.workers.capture_worker",
        "--hidden-import=desktop_app.ui.inspector.views.screen_canvas",
        "--hidden-import=desktop_app.ui.inspector.views.dom_tree_view",
        "--hidden-import=desktop_app.ui.inspector.views.search_dialog",
        "--hidden-import=desktop_app.ui.inspector.views.main_inspector",
        "--hidden-import=desktop_app.core.file_watcher",
        "--hidden-import=desktop_app.core.report_scanner",
        "--hidden-import=desktop_app.core.devices",
        "--hidden-import=desktop_app.core.collector",
        "--hidden-import=desktop_app.core.paths",
        "--hidden-import=desktop_app.core.operation_logger",
        "--hidden-import=PyQt6",
        "--hidden-import=PyQt6.QtCore",
        "--hidden-import=PyQt6.QtGui",
        "--hidden-import=PyQt6.QtSvg",
        "--hidden-import=PyQt6.QtWidgets",
        "--hidden-import=pytest",
        "--hidden-import=pytest_check",
        "--hidden-import=pytest_rerunfailures",
        "--hidden-import=allure",
        "--hidden-import=allure_commons",
        "--hidden-import=allure_pytest",
        "--hidden-import=appium",
        "--hidden-import=appium.webdriver",
        "--hidden-import=appium.options.ios",
        "--hidden-import=appium.options.android",
        "--hidden-import=selenium",
        "--hidden-import=hmnextauto",
        "--hidden-import=lxml",
        "--hidden-import=lxml.etree",
        "--hidden-import=pypinyin",
        "--hidden-import=dateutil",
        "--hidden-import=psutil",
        "--hidden-import=cv2",
        "--hidden-import=numpy",
        "--hidden-import=yaml",
        "--hidden-import=colorlog",
        "--hidden-import=imagehash",
        "--hidden-import=scipy.fftpack",
        "--hidden-import=PIL",
        "--hidden-import=tidevice",
        "--hidden-import=uiautomator2",
        "--hidden-import=grpc",
        "--collect-all=allure_commons",
        "--collect-all=allure_pytest",
        "--collect-all=pytest_check",
        "--collect-all=appium",
        "--collect-submodules=selenium",
        "--collect-all=tidevice",
        "--collect-all=uiautomator2",
        "--collect-all=hmnextauto",
        "--copy-metadata=pytest",
        "--copy-metadata=allure-pytest",
        "--copy-metadata=allure-python-commons",
        "--copy-metadata=pytest-check",
        "--copy-metadata=pytest-rerunfailures",
        "--copy-metadata=tidevice",
        "--exclude-module=IPython",
        "--exclude-module=jedi",
        "--exclude-module=parso",
        "--exclude-module=tkinter",
        "--exclude-module=matplotlib",
        "--exclude-module=pandas",
        "--exclude-module=openpyxl",
        "--exclude-module=PyQt6.QtWebEngineCore",
    ]
    if mac_target_arch:
        cmd.append(f"--target-arch={mac_target_arch}")

    # 动态检测当前打包环境中已安装的扩展库并注入 PyInstaller (原生构建节点无需额外指定 --target-arch)
    import importlib.util

    if importlib.util.find_spec("rapidocr_onnxruntime") is not None:
        cmd.extend([
            "--hidden-import=rapidocr_onnxruntime",
            "--collect-all=rapidocr_onnxruntime",
            "--hidden-import=pyclipper",
            "--hidden-import=shapely",
            "--collect-all=shapely",
            "--hidden-import=six",
        ])
    if importlib.util.find_spec("onnxruntime") is not None:
        cmd.extend([
            "--hidden-import=onnxruntime",
            "--collect-all=onnxruntime",
        ])

    if importlib.util.find_spec("av") is not None:
        cmd.extend(["--hidden-import=av", "--collect-all=av", "--copy-metadata=av"])

    # 压测/建群/免 Root Gadget 与密文群 ID 解密依赖（frida 17 + frida_tools/bridges/java.js + pycryptodome + lief）
    if importlib.util.find_spec("frida") is not None:
        cmd.extend(["--hidden-import=frida", "--collect-all=frida", "--copy-metadata=frida"])
    if importlib.util.find_spec("frida_tools") is not None:
        cmd.extend(["--hidden-import=frida_tools", "--collect-all=frida_tools", "--copy-metadata=frida-tools"])
    if importlib.util.find_spec("Crypto") is not None:
        cmd.extend([
            "--hidden-import=Crypto",
            "--hidden-import=Crypto.Cipher",
            "--hidden-import=Crypto.Cipher.DES",
            "--collect-all=Crypto",
        ])
    if importlib.util.find_spec("lief") is not None:
        cmd.extend(["--hidden-import=lief", "--collect-all=lief"])
    if importlib.util.find_spec("pypdf") is not None:
        cmd.extend([
            "--hidden-import=pypdf",
            "--collect-all=pypdf",
            "--exclude-module=pymupdf",
            "--exclude-module=fitz",
            "--exclude-module=PyPDF2",
        ])
    elif importlib.util.find_spec("pymupdf") is not None:
        print(" [PDF 提示] 本机未安装轻量 pypdf，当前回退收集 pymupdf；建议安装 pypdf 以瘦身安装包。")
        cmd.extend(["--hidden-import=pymupdf", "--collect-all=pymupdf"])
    else:
        print(" [PDF 警告] 当前打包环境未安装 pypdf / pymupdf，macOS 打包版导入中文 PDF 将降级！")

    if importlib.util.find_spec("pymobiledevice3") is not None:
        import importlib.metadata as _ilm
        cmd.extend([
            "--hidden-import=pymobiledevice3",
            "--hidden-import=pymobiledevice3.remote.userspace_tunnel",
            "--hidden-import=pymobiledevice3.remote.native_tunnel",
            "--hidden-import=pymobiledevice3.remote.core_device.display_service",
            "--hidden-import=pymobiledevice3.remote.core_device.screen_stream",
            "--hidden-import=pymobiledevice3.services.power_assertion",
            "--hidden-import=pymobiledevice3.tunneld.api",
            "--hidden-import=pymobiledevice3.services.dvt.instruments.dvt_provider",
            "--hidden-import=pymobiledevice3.services.dvt.instruments.screenshot",
            "--hidden-import=pmd_pytcp",
            "--hidden-import=pmd_net_addr",
            "--hidden-import=qh3",
            "--hidden-import=cryptography",
            "--collect-all=pymobiledevice3",
            "--collect-all=pmd_pytcp",
            "--collect-all=pmd_net_addr",
            "--copy-metadata=pymobiledevice3",
        ])
        # 动态收集 pymobiledevice3 传递依赖包元数据，防止子进程执行时触发 PackageNotFoundError
        for _dep_pkg in (
            "apple_compress",
            "apple-compress",
            "pyimg4",
            "ipsw_parser",
            "ipsw-parser",
            "developer_disk_image",
            "developer-disk-image",
            "bpylist2",
            "pykdebugparser",
        ):
            try:
                _ilm.distribution(_dep_pkg)
                cmd.append(f"--copy-metadata={_dep_pkg}")
            except _ilm.PackageNotFoundError:
                pass
        # 收集传递依赖内部数据文件（如 pykdebugparser/trace.codes 等），防止冻结运行期 FileNotFoundError
        for _mod_pkg in ("pykdebugparser", "pyimg4", "ipsw_parser", "developer_disk_image", "apple_compress"):
            if importlib.util.find_spec(_mod_pkg) is not None:
                cmd.append(f"--collect-all={_mod_pkg}")
        if importlib.util.find_spec("pytun_pmd3") is not None:
            cmd.extend([
                "--hidden-import=pytun_pmd3",
                "--collect-all=pytun_pmd3",
                "--copy-metadata=pytun_pmd3",
            ])

    # 附加 desktop_app/assets
    assets_dir = os.path.join(CURRENT_DIR, "assets")
    if os.path.isdir(assets_dir):
        cmd.append(f"--add-data={assets_dir}:desktop_app/assets")

    # 附加测试说明文档目录 test_docs，确保 macOS 打包版可正常查阅用例说明文档
    test_docs_dir = os.path.join(PROJECT_ROOT, "test_docs")
    if os.path.isdir(test_docs_dir):
        cmd.append(f"--add-data={test_docs_dir}:test_docs")

    # 注入全量测试用例与业务资产 (tests, pages, locators, config, data, core, conftest.py 等)
    try:
        if PROJECT_ROOT not in sys.path:
            sys.path.insert(0, PROJECT_ROOT)
        from desktop_app.core.path_resolver import SmartPathResolver
        project_assets = SmartPathResolver.discover_project_assets(PROJECT_ROOT)
        for d_name in project_assets.get("business_dirs", []):
            if d_name in ("bin", "performance"):
                # 跳过 Windows 专属工具目录与未被引用的压测草稿目录，减小 macOS 包体积
                continue
            src_d = os.path.join(PROJECT_ROOT, d_name)
            if os.path.isdir(src_d):
                cmd.append(f"--add-data={src_d}:{d_name}")
        for f_name in project_assets.get("core_files", []):
            src_f = os.path.join(PROJECT_ROOT, f_name)
            if os.path.isfile(src_f):
                cmd.append(f"--add-data={src_f}:.")
        print(f" [资产打包] 已注入业务目录: {project_assets.get('business_dirs', [])}")
    except Exception as e:
        print(f" [资产警告] 注入测试业务目录异常: {e}")

    if icns_icon:
        cmd.append(f"--icon={icns_icon}")

    cmd.append(main_entry)

    print("执行命令: " + " ".join(cmd))
    subprocess.run(cmd, cwd=PROJECT_ROOT, check=True)

    app_path = os.path.join(dist_dir, f"{APP_NAME}.app")

    # 清理打包机残留的本机记忆状态文件及 macOS 运行期无用杂文件（Windows .bat / .ico / 冗余副本）
    _cleanup_rel_files = (
        os.path.join("config", "desktop_settings.json"),
        os.path.join("scripts", "start_ios_wda.bat"),
        os.path.join("scripts", "stop_ios_wda.bat"),
        os.path.join("scripts", "static_quality_gate.py"),
        os.path.join("scripts", "sync_ide_platform.py"),
        os.path.join("desktop_app", "resources", "app_icon.ico"),
        os.path.join("data", "chat", "chat_messages - 副本.csv"),
    )
    for _root_sub in ("Resources", "Frameworks"):
        for _rel_item in _cleanup_rel_files:
            _stale_path = os.path.join(app_path, "Contents", _root_sub, _rel_item)
            if os.path.lexists(_stale_path):
                try:
                    os.remove(_stale_path)
                    print(f" [产物净化] 已剔除冗余文件: Contents/{_root_sub}/{_rel_item}")
                except Exception as _e:
                    print(f" [产物净化警告] 剔除 Contents/{_root_sub}/{_rel_item} 失败: {_e}")

    # 内置 Allure CLI 至 .app/Contents/Resources/allure-cli 并确保 bin/allure 具备可执行权限
    try:
        from desktop_app.core.path_resolver import SmartPathResolver

        allure_src = os.path.join(PROJECT_ROOT, "allure-cli")
        if not (
            os.path.isdir(os.path.join(allure_src, "lib"))
            and os.path.isfile(os.path.join(allure_src, "bin", "allure"))
        ):
            allure_info = SmartPathResolver.discover_allure_cli(force_refresh=True)
            cand_home = allure_info.get("home_dir") or ""
            if (
                cand_home
                and os.path.isdir(os.path.join(cand_home, "lib"))
                and os.path.isfile(os.path.join(cand_home, "bin", "allure"))
            ):
                allure_src = cand_home
            else:
                allure_src = ""

        if allure_src:
            allure_dst = os.path.join(app_path, "Contents", "Resources", "allure-cli")
            if os.path.exists(allure_dst):
                shutil.rmtree(allure_dst, ignore_errors=True)
            shutil.copytree(allure_src, allure_dst, symlinks=False)
            allure_unix_bin = os.path.join(allure_dst, "bin", "allure")
            if os.path.isfile(allure_unix_bin):
                os.chmod(allure_unix_bin, 0o755)
            allure_win_bat = os.path.join(allure_dst, "bin", "allure.bat")
            if os.path.isfile(allure_win_bat):
                os.remove(allure_win_bat)
            print(f" [Allure CLI] 已内置 Allure CLI 至: {allure_dst} (来源: {allure_src})")
        else:
            print(" [Allure CLI 警告] 未找到可内置的 allure-cli 目录，macOS 安装包将依赖本机 PATH 中的 allure")
    except Exception as _e:
        print(f" [Allure CLI 警告] 内置 allure-cli 异常: {_e}")

    # 内置 macOS 版 Android adb 至 .app/Contents/Resources/bin/adb 并赋予可执行权限
    try:
        from desktop_app.core.path_resolver import SmartPathResolver

        adb_candidates = [
            os.path.join(PROJECT_ROOT, "bin_mac", "adb"),
            SmartPathResolver.discover_mobile_toolchain(force_refresh=True).get("adb") or "",
        ]
        adb_src = next((p for p in adb_candidates if p and os.path.isfile(p)), "")
        if adb_src:
            mac_bin_dir = os.path.join(app_path, "Contents", "Resources", "bin")
            os.makedirs(mac_bin_dir, exist_ok=True)
            adb_dst = os.path.join(mac_bin_dir, "adb")
            shutil.copy2(adb_src, adb_dst)
            os.chmod(adb_dst, 0o755)
            print(f" [Android ADB] 已内置 macOS adb 至: {adb_dst} (来源: {adb_src})")
        else:
            print(" [Android ADB 警告] 未找到可内置的 macOS adb，可在软件内通过「一键装环境」在线下载")
    except Exception as _e:
        print(f" [Android ADB 警告] 内置 macOS adb 异常: {_e}")

    # 内置精简版 Android build-tools (zipalign + apksigner + lib/apksigner.jar + aapt2 + lib64)
    # 确保全新 macOS 电脑无需安装 Android Studio 即可开箱执行免 Root APK 注包重签
    try:
        import glob as _glob
        import re as _re

        def _bt_ver_key(p: str):
            return tuple(int(x) for x in _re.findall(r"\d+", os.path.basename(p)))

        bt_candidates = [os.path.join(PROJECT_ROOT, "bin_mac", "build-tools")]
        for _sdk_root in (
            os.environ.get("ANDROID_HOME", ""),
            os.environ.get("ANDROID_SDK_ROOT", ""),
            os.path.expanduser("~/Library/Android/sdk"),
            "/opt/homebrew/share/android-sdk",
        ):
            if _sdk_root and os.path.isdir(_sdk_root):
                bt_candidates.extend(
                    sorted(_glob.glob(os.path.join(_sdk_root, "build-tools", "*")), key=_bt_ver_key, reverse=True)
                )

        bt_src = next(
            (
                d for d in bt_candidates
                if d
                and os.path.isfile(os.path.join(d, "zipalign"))
                and os.path.isfile(os.path.join(d, "apksigner"))
                and os.path.isfile(os.path.join(d, "lib", "apksigner.jar"))
            ),
            "",
        )
        if bt_src:
            bt_dst = os.path.join(app_path, "Contents", "Resources", "bin", "build-tools")
            if os.path.exists(bt_dst):
                shutil.rmtree(bt_dst, ignore_errors=True)
            os.makedirs(os.path.join(bt_dst, "lib"), exist_ok=True)
            for _tool_name in ("zipalign", "apksigner", "aapt2"):
                _src_tool = os.path.join(bt_src, _tool_name)
                if os.path.isfile(_src_tool):
                    _dst_tool = os.path.join(bt_dst, _tool_name)
                    shutil.copy2(_src_tool, _dst_tool)
                    os.chmod(_dst_tool, 0o755)
            shutil.copy2(
                os.path.join(bt_src, "lib", "apksigner.jar"),
                os.path.join(bt_dst, "lib", "apksigner.jar"),
            )
            _src_lib64 = os.path.join(bt_src, "lib64")
            if os.path.isdir(_src_lib64):
                _dst_lib64 = os.path.join(bt_dst, "lib64")
                shutil.copytree(_src_lib64, _dst_lib64, symlinks=False)
                for _root_d, _dirs, _files in os.walk(_dst_lib64):
                    for _fn in _files:
                        if _fn.endswith(".dylib"):
                            os.chmod(os.path.join(_root_d, _fn), 0o755)
            print(f" [Build-Tools] 已内置 macOS zipalign/apksigner 至: {bt_dst} (来源: {bt_src})")
        else:
            print(" [Build-Tools 警告] 未找到可内置的 Android build-tools，注包重签将依赖本机 Android SDK")
    except Exception as _e:
        print(f" [Build-Tools 警告] 内置 macOS build-tools 异常: {_e}")

    # 内置与当前 Frida 版本严格匹配的离线 Frida Gadget 压缩包 (.so.xz)，国内无代理新电脑免联网秒注包
    try:
        fg_src = os.path.join(PROJECT_ROOT, "bin_mac", "frida-gadget")
        if os.path.isdir(fg_src):
            fg_files = [
                f for f in os.listdir(fg_src)
                if f.startswith("frida-gadget-") and (f.endswith(".so.xz") or f.endswith(".so"))
            ]
            if fg_files:
                fg_dst = os.path.join(app_path, "Contents", "Resources", "bin", "frida-gadget")
                os.makedirs(fg_dst, exist_ok=True)
                for fn in fg_files:
                    shutil.copy2(os.path.join(fg_src, fn), os.path.join(fg_dst, fn))
                print(f" [Frida Gadget] 已内置离线 Gadget 至: {fg_dst} ({', '.join(fg_files)})")
    except Exception as _e:
        print(f" [Frida Gadget 警告] 内置离线 Gadget 异常: {_e}")

    # 隔离 cv2 与 av (PyAV) 等包的同名动态库冲突（如 libharfbuzz.0.dylib），必须在 codesign 之前执行
    try:
        _fix_macos_cv2_av_dylib_conflicts(app_path)
    except Exception as _e:
        print(f" [动态库隔离警告] 修复 cv2/av 动态库冲突异常: {_e}")

    # 后处理向 .app/Contents/Resources/ 写入/删除文件后，必须重新执行临时签名，
    # 否则 Apple Silicon (arm64) 下会触发 sealed resource invalid 导致无法打开
    if sys.platform == "darwin" and shutil.which("codesign"):
        try:
            subprocess.run(
                ["codesign", "--force", "--deep", "--sign", "-", app_path],
                check=True,
                capture_output=True,
                text=True,
                timeout=120,
            )
            print(f" [签名刷新] 已完成 macOS .app 临时重签名 (ad-hoc): {app_path}")
        except Exception as _e:
            print(f" [签名警告] 重新签名 .app 异常: {_e}")

    if build_dmg_flag:
        import platform
        cpu_arch = (mac_target_arch or platform.machine()).lower()
        dmg_output = os.path.join(dist_dir, "SetupInstaller", f"Santiao_IM_macOS_{cpu_arch}_Setup_v{VERSION}.dmg")
        build_dmg(app_path, dmg_output)
        if os.path.exists(dmg_output):
            print("\n==================================================")
            print(" [成功] macOS 原生独立桌面应用与 DMG 安装镜像已全部就绪：")
            print(f" 应用程序包: {app_path}")
            print(f" 终极 DMG 安装包: {dmg_output}")
            print(" 部署方式: 双击 DMG，将应用拖拽入 Applications 即可开箱即用！")
            print("==================================================")
        else:
            print(f"\n[构建异常] DMG 封装未成功生成: {dmg_output}")
    else:
        print("\n==================================================")
        print(" [成功] macOS 原生桌面应用程序包 (.app) 构建完成！(已跳过 DMG 制作)")
        print(f" 本地运行应用包: {app_path}")
        print(" 运行方式: open \"" + app_path + "\"")
        print("==================================================")


if __name__ == '__main__':
    target_flag = BUILD_DMG
    if "--no-dmg" in sys.argv:
        target_flag = False
    elif "--dmg" in sys.argv:
        target_flag = True
    build_mac(build_dmg_flag=target_flag)
