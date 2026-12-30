# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - EXE 打包脚本
=======================================================
用途：
1. 将 desktop_app/main.py 编译为纯原生 Windows 独立应用程序
2. 环境净化：自动过滤 PATH 中的第三方不兼容 DLL 注入 (如 poppler/icuuc.dll)
3. 产物后处理与自愈：清理冲突文件，确保 PyQt6 原生链接 Windows 系统 DLL
4. 自动生成配套的 Inno Setup 安装包制作脚本
"""
import os
import sys
import time
import shutil
import subprocess

# 强制终端输出兼容 UTF-8
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from desktop_app.core.path_resolver import SmartPathResolver
PROJECT_ROOT = SmartPathResolver.get_project_root()

# ==============================================================================
# 核心打包配置开关
# ==============================================================================
# 控制是否编译生成 Inno Setup 单文件安装包 (SetupInstaller/Santiao_IM_Native_Setup_v0.9.9.exe)
# - True  : 完整全量流水线 (PyInstaller 打包 -> 核心资产加密脱敏 -> Inno Setup 编译生成单文件安装包)
# - False : 仅执行 PyInstaller 打包 (输出 dist/三条IM自动化测试控制台 绿色运行目录，跳过加密与安装包制作，极速秒级构建)
# BUILD_INSTALLER = False
BUILD_INSTALLER = True


def sanitize_build_environment() -> dict:
    """
    深度净化构建环境变量，剔除第三方工具路径中冲突的 DLL。
    Windows 下 PyQt6 依赖 C:\\Windows\\System32\\icuuc.dll。
    若 PATH 中含有第三方 poppler/icuuc.dll，PyInstaller 会将其误复制进 _internal，
    导致运行时报 [WinError 127 找不到指定的程序]。
    """
    clean_env = os.environ.copy()
    current_path = clean_env.get("PATH", "")
    filtered_dirs = []

    for path_item in current_path.split(os.pathsep):
        p_clean = path_item.strip()
        if not p_clean:
            continue
        # 排除包含冲突 icuuc.dll 或第三方运行时工具库的路径
        p_lower = p_clean.lower()
        if "poppler" in p_lower or "codex-runtimes" in p_lower:
            continue
        filtered_dirs.append(p_clean)

    # 确保 Windows 系统核心目录排列在最前
    sys32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
    if sys32 not in filtered_dirs and os.path.isdir(sys32):
        filtered_dirs.insert(0, sys32)

    clean_env["PATH"] = os.pathsep.join(filtered_dirs)
    clean_env["PYTHONUTF8"] = "1"
    clean_env["PYTHONIOENCODING"] = "utf-8"
    return clean_env


def post_build_cleanup(dist_app_dir: str):
    """
    打包后产物自愈与校验：清理 _internal 目录中被错误打包进来的第三方冲突 DLL。
    """
    internal_dir = os.path.join(dist_app_dir, "_internal")
    if not os.path.isdir(internal_dir):
        return

    # 需清理的冲突 DLL 列表
    conflict_dlls = ["icuuc.dll", "icudt78.dll", "icudt77.dll", "icudt76.dll"]
    for dll_name in conflict_dlls:
        target_file = os.path.join(internal_dir, dll_name)
        if os.path.exists(target_file):
            try:
                os.remove(target_file)
                print(f"[产物净化] 已自动清理第三方冲突 DLL: {dll_name}")
            except Exception as e:
                print(f"[产物净化] 清理 {dll_name} 提示: {e}")

    # 深度自愈：彻底根治 Python 3.12/3.13 下 PyInstaller 对 pkg_resources 运行时 hook 扫描 setuptools 缺失资源导致的崩溃
    try:
        import setuptools._vendor.jaraco.text as j_text
        src_text_dir = os.path.dirname(j_text.__file__)
        src_lorem = os.path.join(src_text_dir, "Lorem ipsum.txt")
        if os.path.exists(src_lorem):
            dst_text_dir = os.path.join(internal_dir, "setuptools", "_vendor", "jaraco", "text")
            os.makedirs(dst_text_dir, exist_ok=True)
            dst_lorem = os.path.join(dst_text_dir, "Lorem ipsum.txt")
            if not os.path.exists(dst_lorem):
                shutil.copy2(src_lorem, dst_lorem)
                print("[产物自愈] 已自动补全 pkg_resources 扫描依赖资源: Lorem ipsum.txt")
    except Exception:
        pass


def ensure_clean_native_build(dist_app_dir: str):
    """
    确保普通 build 绿色产物目录极致纯净：严格仅保留 `_internal` 运行时文件夹与主程序 `三条IM自动化测试控制台.exe`。
    若存在任何历史遗留的测试业务文件夹（tests、pages 等）或配置文件，自动清空，完全契合纯净应用分发标准。
    """
    if not os.path.isdir(dist_app_dir):
        return
    allowed_items = {"_internal", "三条IM自动化测试控制台.exe"}
    for item in os.listdir(dist_app_dir):
        if item in allowed_items:
            continue
        target_path = os.path.join(dist_app_dir, item)
        try:
            if os.path.isdir(target_path):
                shutil.rmtree(target_path, ignore_errors=True)
            else:
                os.remove(target_path)
            print(f"[纯净净化] 已自动剔除多余文件/目录: {item}")
        except Exception as e:
            print(f"[纯净提示] 清理 {item} 提示: {e}")


def stage_windows_gadget_toolchain(encrypted_dir: str) -> None:
    """
    对齐 macOS 打包体验：将本机精简 Android build-tools（zipalign/apksigner/lib/apksigner.jar/aapt2）
    与同版本离线 Frida Gadget (.so.xz) 一并纳入加密发布区 bin/，随 Inno Setup 收拢至 {app}\\_internal\\bin，
    确保无 Android SDK / 无外网代理的新 Windows 电脑也能开箱执行「APK 注包与切环境」。
    """
    import glob as _glob
    import lzma as _lzma
    import re as _re

    bin_dst = os.path.join(encrypted_dir, "bin")
    os.makedirs(bin_dst, exist_ok=True)

    # 1. 精简 Android build-tools
    try:
        def _bt_ver_key(p: str):
            return tuple(int(x) for x in _re.findall(r"\d+", os.path.basename(p)))

        bt_candidates = [os.path.join(PROJECT_ROOT, "bin", "build-tools")]
        for _sdk_root in (
            os.environ.get("ANDROID_HOME", ""),
            os.environ.get("ANDROID_SDK_ROOT", ""),
            os.path.expanduser(r"~\AppData\Local\Android\Sdk"),
            r"D:\data\Android\android-sdk",
        ):
            if _sdk_root and os.path.isdir(_sdk_root):
                bt_candidates.extend(
                    sorted(_glob.glob(os.path.join(_sdk_root, "build-tools", "*")), key=_bt_ver_key, reverse=True)
                )

        bt_src = next(
            (
                d for d in bt_candidates
                if d
                and os.path.isfile(os.path.join(d, "zipalign.exe"))
                and os.path.isfile(os.path.join(d, "apksigner.bat"))
                and os.path.isfile(os.path.join(d, "lib", "apksigner.jar"))
            ),
            "",
        )
        if bt_src:
            bt_dst = os.path.join(bin_dst, "build-tools")
            os.makedirs(os.path.join(bt_dst, "lib"), exist_ok=True)
            for _tool_name in ("zipalign.exe", "apksigner.bat", "aapt2.exe"):
                _src_f = os.path.join(bt_src, _tool_name)
                if os.path.isfile(_src_f):
                    shutil.copy2(_src_f, os.path.join(bt_dst, _tool_name))
            shutil.copy2(
                os.path.join(bt_src, "lib", "apksigner.jar"),
                os.path.join(bt_dst, "lib", "apksigner.jar"),
            )
            print(f"[Build-Tools] 已内置 Windows 精简 zipalign/apksigner 至发布区: {bt_dst} (来源: {bt_src})")
        else:
            print("[Build-Tools 提示] 本机未检测到 Android build-tools，Windows 安装包将依赖目标机 Android SDK")
    except Exception as e:
        print(f"[Build-Tools 警告] 内置 Windows build-tools 异常: {e}")

    # 2. 同版本离线 Frida Gadget (.so.xz)
    try:
        import frida as _frida

        frida_ver = getattr(_frida, "__version__", "")
        if frida_ver:
            so_name = f"frida-gadget-{frida_ver}-android-arm64.so"
            xz_name = f"{so_name}.xz"
            fg_dst_dir = os.path.join(bin_dst, "frida-gadget")
            fg_dst_xz = os.path.join(fg_dst_dir, xz_name)

            xz_cands = [
                os.path.join(PROJECT_ROOT, "bin", "frida-gadget", xz_name),
                os.path.join(PROJECT_ROOT, "logs", "frida_cache", xz_name),
                os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "logs", "frida_cache", xz_name),
            ]
            so_cands = [
                os.path.join(PROJECT_ROOT, "bin", "frida-gadget", so_name),
                os.path.join(PROJECT_ROOT, "logs", "frida_cache", so_name),
                os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "logs", "frida_cache", so_name),
            ]
            xz_src = next((p for p in xz_cands if os.path.isfile(p) and os.path.getsize(p) > 1_000_000), "")
            if xz_src:
                os.makedirs(fg_dst_dir, exist_ok=True)
                if os.path.abspath(xz_src) != os.path.abspath(fg_dst_xz):
                    shutil.copy2(xz_src, fg_dst_xz)
                print(f"[Frida Gadget] 已内置离线 Gadget 至发布区: {fg_dst_xz}")
            else:
                so_src = next((p for p in so_cands if os.path.isfile(p) and os.path.getsize(p) > 5_000_000), "")
                if so_src:
                    with open(so_src, "rb") as sf:
                        raw_so = sf.read()
                    if raw_so.startswith(b"\x7fELF"):
                        os.makedirs(fg_dst_dir, exist_ok=True)
                        compressed = _lzma.compress(raw_so, preset=6)
                        with open(fg_dst_xz, "wb") as df:
                            df.write(compressed)
                        print(
                            f"[Frida Gadget] 已压缩并内置离线 Gadget ({len(compressed) / (1024 * 1024):.1f} MB): {fg_dst_xz}"
                        )
    except Exception as e:
        print(f"[Frida Gadget 提示] 内置离线 Gadget 跳过: {e}")


def generate_inno_setup_script(output_dir: str, encrypted_dir: str = None, install_password: str = ""):
    """生成 Inno Setup 安装包脚本（密码为空时免密码直接安装，密码非空时激活 AES-256 原生保护）"""
    # 优先采用已完成深度加密编译的脱敏资产目录，杜绝明文 .py 源码被打包进安装包
    source_root = encrypted_dir if (encrypted_dir and os.path.exists(encrypted_dir)) else PROJECT_ROOT

    # 动态密码策略：密码为空时，不配置 Password 与 Encryption，安装向导不会显示密码输入界面，直达安装向导；
    # 只有当显式传入非空密码时，才激活 Inno Setup 原生 AES-256 加密与密码拦截。
    password_section = ""
    if install_password and install_password.strip():
        password_section = f"""; ===== 方案 4: 工业级 AES-256 安装包加密与授权保护 =====
Encryption=yes
Password={install_password.strip()}
"""

    # 动态扫描识别全部测试业务目录与核心配置文件，统一收拢至 {app}\_internal\（安装根目录仅保留主程序 exe 与 _internal）
    assets = SmartPathResolver.discover_project_assets(source_root)
    files_entries = []
    for d in assets["business_dirs"]:
        if d in ("allure-cli", "performance"):
            continue
        if d == "config":
            # 排除打包机本地记忆状态文件，确保新电脑安装后保持纯净初始状态
            files_entries.append(
                f'Source: "{source_root}\\{d}\\*"; DestDir: "{{app}}\\_internal\\{d}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "desktop_settings.json,.cfg_probe"'
            )
        else:
            files_entries.append(
                f'Source: "{source_root}\\{d}\\*"; DestDir: "{{app}}\\_internal\\{d}"; Flags: ignoreversion recursesubdirs createallsubdirs'
            )
    for f in assets["core_files"]:
        files_entries.append(f'Source: "{source_root}\\{f}"; DestDir: "{{app}}\\_internal"; Flags: ignoreversion')
    business_files_section = "\n".join(files_entries)

    # 动态定位 Allure-CLI 命令行工具（同样收拢至 {app}\_internal\allure-cli）
    allure_info = SmartPathResolver.discover_allure_cli()
    allure_section = ""
    if allure_info.get("home_dir") and os.path.exists(allure_info["home_dir"]):
        allure_section = f"""; 4. 内置 Allure CLI 命令行工具 (收拢于 _internal，开箱即用支持生成可视化测试报告)
Source: "{allure_info['home_dir']}\\*"; DestDir: "{{app}}\\_internal\\allure-cli"; Flags: ignoreversion recursesubdirs createallsubdirs
"""

    # Appium 批处理与静默启动脚本源路径（收拢至 {app}\_internal\，不暴露在安装根目录）
    bat_src = os.path.join(PROJECT_ROOT, "start_appium_batch.bat")
    vbs_src = os.path.join(PROJECT_ROOT, "start_appium_silent.vbs")
    appium_scripts_entries = []
    if os.path.isfile(bat_src):
        appium_scripts_entries.append(
            f'Source: "{bat_src}"; DestDir: "{{app}}\\_internal"; DestName: "start_appium_batch.bat"; Flags: ignoreversion'
        )
    if os.path.isfile(vbs_src):
        appium_scripts_entries.append(
            f'Source: "{vbs_src}"; DestDir: "{{app}}\\_internal"; DestName: "start_appium_silent.vbs"; Flags: ignoreversion'
        )
    appium_scripts_section = "\n".join(appium_scripts_entries)

    iss_content = f"""[Setup]
AppName=三条IM自动化测试控制台
AppVersion=0.9.9
DefaultDirName={{autopf}}\\SantiaoAntiDesktop
DefaultGroupName=三条IM自动化测试控制台
OutputDir={output_dir}\\SetupInstaller
OutputBaseFilename=Santiao_IM_Native_Setup_v0.9.9
Compression=lzma2/fast
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
; 显式开启路径选择页面，允许用户在安装向导中点击【浏览】自由选择安装到任意磁盘目录
DisableDirPage=no
; 严禁静默复用历史安装路径，确保每次安装均可自定义新位置
UsePreviousAppDir=no
DirExistsWarning=auto
AlwaysShowDirOnReadyPage=yes
; 绑定应用程序专属品牌高清图标 (应用于安装向导主程序与卸载器)
SetupIconFile={os.path.join(CURRENT_DIR, 'resources', 'app_icon.ico')}
{password_section}
; 强制关闭正在运行的应用程序，避免卸载或覆盖安装时文件被占用无法删除
CloseApplications=yes
CloseApplicationsFilter=*.exe
RestartApplications=no

[Dirs]
; 将运行时与加密资产收拢目录设为系统级隐藏文件夹（H+S），即使开启「显示隐藏的项目」也默认不可见（不影响程序读写与完整卸载）
Name: "{{app}}\\_internal"; Attribs: hidden system

[Files]
; 1. 桌面端应用主程序与内部运行库（安装根目录仅呈现主程序 exe 与 _internal，彻底隐藏业务工程结构）
Source: "{output_dir}\\三条IM自动化测试控制台\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

; 2. 核心自动化测试工程（全量脱敏加密后统一封箱至 {{app}}\\_internal，无外部 python_runtime 冗余）
{business_files_section}

; 3. Appium 辅助脚本与用例说明文档（统一收拢至 {{app}}\\_internal）
{appium_scripts_section}
Source: "{PROJECT_ROOT}\\test_docs\\*"; DestDir: "{{app}}\\_internal\\test_docs"; Flags: ignoreversion recursesubdirs createallsubdirs

{allure_section}

[Icons]
Name: "{{autoprograms}}\\三条IM自动化测试控制台"; Filename: "{{app}}\\三条IM自动化测试控制台.exe"
Name: "{{autodesktop}}\\三条IM自动化测试控制台"; Filename: "{{app}}\\三条IM自动化测试控制台.exe"

[Run]
Filename: "{{app}}\\三条IM自动化测试控制台.exe"; Description: "运行 三条IM自动化测试控制台"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 显式指示卸载程序彻底清除内部运行库与主安装目录（用户数据位于 %USERPROFILE%\\SantiaoAutoTest 不受影响）
Type: filesandordirs; Name: "{{app}}\\_internal"
Type: filesandordirs; Name: "{{app}}"

[Code]
// 卸载初始化阶段：强制终止正在运行的主程序与后台任务，彻底解除 Windows 独占文件锁
function InitializeUninstall(): Boolean;
var
  ErrorCode: Integer;
begin
  Exec('taskkill.exe', '/F /IM 三条IM自动化测试控制台.exe', '', SW_HIDE, ewWaitUntilTerminated, ErrorCode);
  Sleep(500);
  Result := True;
end;

// 卸载收尾阶段：确保整个应用安装根目录连根拔起彻底清除，做到 0 字节残留
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DelTree(ExpandConstant('{{app}}'), True, True, True);
  end;
end;
"""
    iss_path = os.path.join(CURRENT_DIR, "installer.iss")
    with open(iss_path, "w", encoding="utf-8") as f:
        f.write(iss_content)
    enc_label = "AES-256 密码保护已激活" if (install_password and install_password.strip()) else "免密直装模式"
    print(f"[Inno Setup] 原生安装包脚本已生成 ({enc_label}): {iss_path}")


def check_and_kill_running_instance():
    """打包前关闭可能正在运行的旧实例与解除目录占用，彻底解决 WinError 32 权限拒绝"""
    if sys.platform == "win32":
        # 1. 强制终止可能残留的主程序实例
        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", "三条IM自动化测试控制台.exe"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
        except Exception:
            pass

        # 2. 检查并终止将 dist 目录作为当前工作目录(CWD)挂起的后台进程 (如被拉起的 adb.exe / hdc.exe)
        try:
            import psutil
            dist_marker = os.path.normpath(os.path.join(PROJECT_ROOT, "dist")).lower()
            current_pid = os.getpid()
            for p in psutil.process_iter(['pid', 'name', 'exe', 'cwd']):
                try:
                    if p.info['pid'] != current_pid:
                        p_exe = os.path.normpath(p.info.get('exe') or "").lower()
                        p_cwd = os.path.normpath(p.info.get('cwd') or "").lower()
                        if dist_marker in p_exe or dist_marker in p_cwd or "三条im" in p_exe or "三条im" in p_cwd:
                            p.kill()
                except Exception:
                    pass
        except Exception:
            pass

        # 3. 若 Windows 资源管理器正打开在待覆盖目录，令其后退一层至 dist/ 目录以释放目录句柄锁
        try:
            import win32com.client
            shell = win32com.client.Dispatch("Shell.Application")
            for w in shell.Windows():
                try:
                    loc = str(getattr(w, "LocationURL", ""))
                    if "三条IM" in loc or "三条" in loc:
                        w.Navigate(os.path.join(PROJECT_ROOT, "dist"))
                except Exception:
                    pass
        except Exception:
            pass

        time.sleep(1)


def ensure_compatible_inno_icon() -> str:
    """
    确保生成符合 Inno Setup 与 Windows PE 资源规范的原生标准 DIB ICO 图标。
    必须显式指定 bitmap_format="bmp" 生成非 PNG 压缩的 Windows 经典 DIB 格式（涵盖 16x16, 24x24, 32x32, 48x48, 64x64, 128x128, 256x256）。
    杜绝 PNG 压缩流导致 Windows 资源管理器解码失败而回退显示为默认 Python 白纸蛇标。
    """
    ico_path = os.path.join(CURRENT_DIR, "resources", "app_icon.ico")
    png_path = os.path.join(CURRENT_DIR, "resources", "sant_logo_hd.png")
    if os.path.exists(png_path):
        try:
            from PIL import Image
            img = Image.open(png_path).convert("RGBA")
            img.save(
                ico_path,
                format="ICO",
                bitmap_format="bmp",
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
            )
            print(f"[图标生成] Windows 原生标准 DIB 高清 ICO 图标已生成 (361KB 全尺寸): {ico_path}")
        except Exception as e:
            print(f"[图标警告] 生成 app_icon.ico 提示: {e}")
    return ico_path


def build(build_installer: bool = BUILD_INSTALLER):
    check_and_kill_running_instance()
    print("==================================================")
    print(" [打包] 正在打包 纯原生 Windows 独立桌面端 (PyQt6 架构)...")
    print(f" [模式] 是否编译生成安装包 (BUILD_INSTALLER): {build_installer}")
    print("==================================================")

    # 0. 仅非加密绿色开发版 (--no-installer) 刷新源码仓 tests_catalog.json；
    # 完整安装包模式由 stage_encrypted_assets() 独立生成脱敏区索引，避免重复扫描且不污染源码仓
    if not build_installer:
        try:
            import json
            from desktop_app.core.collector import collect_all_tests
            src_tests = os.path.join(PROJECT_ROOT, "tests")
            if os.path.exists(src_tests):
                catalog = collect_all_tests(src_tests)
                catalog_file = os.path.join(src_tests, "tests_catalog.json")
                with open(catalog_file, "w", encoding="utf-8") as f:
                    json.dump(catalog, f, ensure_ascii=False, indent=2)
                print(f"[用例索引] 已自动同步刷新测试用例索引: {catalog_file} (收录 {len(catalog)} 个测试文件)")
        except Exception as e:
            print(f"[用例警告] 自动刷新 tests_catalog.json 提示: {e}")

    main_entry = os.path.join(CURRENT_DIR, "main.py")
    dist_dir = os.path.join(PROJECT_ROOT, "dist")
    build_dir = os.path.join(PROJECT_ROOT, "build_native")

    target_app_dir = os.path.join(dist_dir, "三条IM自动化测试控制台")
    if os.path.exists(target_app_dir):
        import time
        for _ in range(5):
            try:
                shutil.rmtree(target_app_dir)
                break
            except Exception:
                time.sleep(0.8)

    if os.path.exists(build_dir):
        try:
            shutil.rmtree(build_dir, ignore_errors=True)
            time.sleep(0.3)
        except Exception:
            pass
    target_work_sub = os.path.join(build_dir, "三条IM自动化测试控制台")
    os.makedirs(target_work_sub, exist_ok=True)

    # 1. 净化环境变量，杜绝不兼容动态链接库被打包
    build_env = sanitize_build_environment()

    # 2. 构造 PyInstaller 编译参数 (自动校验并使用 Inno Setup 兼容的合规 ICO 图标)
    icon_ico = ensure_compatible_inno_icon()
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name=三条IM自动化测试控制台",
        "--noconfirm",
        "--onedir",
        "--windowed", # 隐藏黑框控制台，以真正的 Windows 窗口程序运行
        f"--distpath={dist_dir}",
        f"--workpath={build_dir}",
        f"--paths={PROJECT_ROOT}",
        f"--icon={icon_ico}", # 注入专属品牌高清图标到生成的 Windows exe 资源段
        f"--add-data={os.path.join(CURRENT_DIR, 'resources')};desktop_app/resources",
        f"--add-data={os.path.join(CURRENT_DIR, 'assets')};desktop_app/assets",
        "--hidden-import=desktop_app",
        "--hidden-import=desktop_app.style",
        "--hidden-import=desktop_app.config",
        "--hidden-import=desktop_app.core",
        "--hidden-import=desktop_app.core.path_resolver",
        "--hidden-import=desktop_app.core.device_manager",
        "--hidden-import=desktop_app.core.test_collector",
        "--hidden-import=desktop_app.core.test_runner",
        "--hidden-import=desktop_app.core.file_watcher",
        "--hidden-import=desktop_app.core.report_scanner",
        "--hidden-import=desktop_app.core.operation_logger",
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
        "--hidden-import=desktop_app.core.collector",
        "--hidden-import=desktop_app.core.devices",
        "--hidden-import=desktop_app.core.paths",
        "--hidden-import=PyQt6",
        "--hidden-import=PyQt6.QtCore",
        "--hidden-import=PyQt6.QtGui",
        "--hidden-import=PyQt6.QtSvg",
        "--hidden-import=PyQt6.QtWidgets",
        "--hidden-import=PIL",
        "--hidden-import=requests",
        "--hidden-import=yaml",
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
        "--hidden-import=pypinyin",
        "--hidden-import=dateutil",
        "--hidden-import=psutil",
        "--hidden-import=cv2",
        "--hidden-import=numpy",
        "--hidden-import=colorlog",
        "--hidden-import=imagehash",
        "--hidden-import=av",
        "--hidden-import=pymobiledevice3",
        "--hidden-import=pymobiledevice3.remote.userspace_tunnel",
        "--hidden-import=pymobiledevice3.remote.core_device.display_service",
        "--hidden-import=pymobiledevice3.remote.core_device.screen_stream",
        "--hidden-import=pymobiledevice3.services.power_assertion",
        "--hidden-import=pymobiledevice3.tunneld.api",
        "--hidden-import=pymobiledevice3.services.dvt.instruments.dvt_provider",
        "--hidden-import=pymobiledevice3.services.dvt.instruments.screenshot",
        "--hidden-import=pmd_pytcp",
        "--hidden-import=pmd_net_addr",
        "--hidden-import=uiautomator2",
        "--hidden-import=grpc",
        "--hidden-import=lxml",
        "--hidden-import=lxml.etree",
        "--hidden-import=tidevice",
        "--collect-all=allure_commons",
        "--collect-all=allure_pytest",
        "--collect-all=pytest_check",
        "--collect-all=appium",
        "--collect-submodules=selenium",
        "--collect-all=av",
        "--collect-all=pymobiledevice3",
        "--collect-all=pmd_pytcp",
        "--collect-all=pmd_net_addr",
        "--collect-all=uiautomator2",
        "--collect-all=tidevice",
        "--copy-metadata=pytest",
        "--copy-metadata=allure-pytest",
        "--copy-metadata=allure-python-commons",
        "--copy-metadata=pytest-check",
        "--copy-metadata=pytest-rerunfailures",
        "--copy-metadata=av",
        "--copy-metadata=pymobiledevice3",
        "--copy-metadata=tidevice",
        "--collect-data=setuptools",
        "--copy-metadata=setuptools",
        # 排除与桌面UI控制台及测试运行无关的巨型第三方计算/AI库，大幅瘦身安装包
        "--exclude-module=torch",
        "--exclude-module=torchvision",
        "--exclude-module=torchaudio",
        "--exclude-module=tensorflow",
        "--exclude-module=tensorboard",
        "--exclude-module=sympy",
        "--exclude-module=matplotlib",
        "--exclude-module=skimage",
        "--exclude-module=pandas",
        "--exclude-module=openpyxl",
        "--exclude-module=IPython",
        "--exclude-module=jupyter",
        "--exclude-module=notebook",
        "--exclude-module=pywt",
        "--exclude-module=paddle",
        main_entry
    ]

    # 绿色开发版 (--no-installer) 直接携带 bin/ 与 scripts/；完整安装包模式由加密暂存区统一释放进 _internal/
    if not build_installer:
        bin_dir = os.path.join(PROJECT_ROOT, "bin")
        scripts_dir = os.path.join(PROJECT_ROOT, "scripts")
        if os.path.isdir(bin_dir):
            cmd.insert(-1, f"--add-data={bin_dir};bin")
        if os.path.isdir(scripts_dir):
            cmd.insert(-1, f"--add-data={scripts_dir};scripts")

    # 动态收集内置自举测试引擎可选扩展依赖（OCR / imagehash scipy / pymobiledevice3）
    import importlib.metadata as _ilm
    import importlib.util as _ilu
    if _ilu.find_spec("scipy.fftpack") is not None:
        cmd.insert(-1, "--hidden-import=scipy.fftpack")
    if _ilu.find_spec("rapidocr_onnxruntime") is not None:
        cmd.insert(-1, "--hidden-import=rapidocr_onnxruntime")
        cmd.insert(-1, "--collect-all=rapidocr_onnxruntime")
        cmd.insert(-1, "--hidden-import=pyclipper")
        cmd.insert(-1, "--hidden-import=shapely")
        cmd.insert(-1, "--collect-all=shapely")
        cmd.insert(-1, "--hidden-import=six")
    if _ilu.find_spec("onnxruntime") is not None:
        cmd.insert(-1, "--hidden-import=onnxruntime")
        cmd.insert(-1, "--collect-all=onnxruntime")
    if _ilu.find_spec("pytun_pmd3") is not None:
        cmd.insert(-1, "--hidden-import=pytun_pmd3")
        cmd.insert(-1, "--collect-all=pytun_pmd3")
        cmd.insert(-1, "--copy-metadata=pytun_pmd3")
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
            cmd.insert(-1, f"--copy-metadata={_dep_pkg}")
        except _ilm.PackageNotFoundError:
            pass
    # 收集 pymobiledevice3 传递依赖的包数据文件（如 pykdebugparser/trace.codes、pyimg4 等）
    for _mod_pkg in ("pykdebugparser", "pyimg4", "ipsw_parser", "developer_disk_image", "apple_compress"):
        if _ilu.find_spec(_mod_pkg) is not None:
            cmd.insert(-1, f"--collect-all={_mod_pkg}")

    # 动态收集压测/建群/免 Root Gadget 与密文群 ID 解密依赖（frida 17 + frida_tools/bridges/java.js + pycryptodome + lief）
    if _ilu.find_spec("frida") is not None:
        cmd.insert(-1, "--hidden-import=frida")
        cmd.insert(-1, "--collect-all=frida")
        cmd.insert(-1, "--copy-metadata=frida")
    if _ilu.find_spec("frida_tools") is not None:
        cmd.insert(-1, "--hidden-import=frida_tools")
        cmd.insert(-1, "--collect-all=frida_tools")
        cmd.insert(-1, "--copy-metadata=frida-tools")
    if _ilu.find_spec("Crypto") is not None:
        cmd.insert(-1, "--hidden-import=Crypto")
        cmd.insert(-1, "--hidden-import=Crypto.Cipher")
        cmd.insert(-1, "--hidden-import=Crypto.Cipher.DES")
        cmd.insert(-1, "--collect-all=Crypto")
    if _ilu.find_spec("lief") is not None:
        cmd.insert(-1, "--hidden-import=lief")
        cmd.insert(-1, "--collect-all=lief")
    if _ilu.find_spec("hmnextauto") is not None:
        cmd.insert(-1, "--hidden-import=hmnextauto")
        cmd.insert(-1, "--collect-all=hmnextauto")
    if _ilu.find_spec("pypdf") is not None:
        cmd.insert(-1, "--hidden-import=pypdf")
        cmd.insert(-1, "--collect-all=pypdf")
        # 已内置轻量纯 Python pypdf（<1MB），显式排除 100MB+ 的 pymupdf/fitz 防止 Windows 包体积暴涨
        cmd.insert(-1, "--exclude-module=pymupdf")
        cmd.insert(-1, "--exclude-module=fitz")
        cmd.insert(-1, "--exclude-module=PyPDF2")
    elif _ilu.find_spec("pymupdf") is not None:
        print("[PDF 提示] 本机未安装轻量 pypdf，当前回退收集 pymupdf（约 100MB）；建议 pip install pypdf 以瘦身安装包。")
        cmd.insert(-1, "--hidden-import=pymupdf")
        cmd.insert(-1, "--collect-all=pymupdf")
    else:
        print("[PDF 警告] 本机未安装 pypdf / pymupdf，打包后 AI 助手导入中文 PDF 将降级，请执行 pip install pypdf！")

    print("执行命令: " + " ".join(cmd))
    subprocess.run(cmd, cwd=PROJECT_ROOT, env=build_env, check=True)

    # 3. 产物后处理与清理自愈（保持 dist/三条IM自动化测试控制台 仅含 exe 与 _internal）
    app_output_dir = os.path.join(dist_dir, "三条IM自动化测试控制台")
    post_build_cleanup(app_output_dir)
    ensure_clean_native_build(app_output_dir)

    if build_installer:
        # 4. 执行方案 4 核心资产全量加密编译 (抹除 .py 源码，生成机器码/二进制发布包；同步跳过无用的 performance 目录)
        from desktop_app.encrypt_engine import stage_encrypted_assets
        encrypted_dir = os.path.join(dist_dir, "encrypted_release")
        stage_encrypted_assets(encrypted_dir, skip_dirs=("performance",))
        stage_windows_gadget_toolchain(encrypted_dir)

        # 5. 生成 Inno Setup 安装包制作脚本 (基于已加密的资产库与免密策略)
        generate_inno_setup_script(dist_dir, encrypted_dir=encrypted_dir, install_password="")

        # 6. 自动检测并调用 Inno Setup 编译器输出最终单文件安装包
        installer_built = compile_installer_if_available()
        setup_exe = os.path.join(dist_dir, "SetupInstaller", "Santiao_IM_Native_Setup_v0.9.9.exe")

        print("\n==================================================")
        print(" [成功] 打包完成！纯原生 Windows 独立桌面软件与安装包状态：")
        print(f" 本地绿色目录: {app_output_dir}")
        print(f" 主程序文件: {os.path.join(app_output_dir, '三条IM自动化测试控制台.exe')}")
        print(f" 安装包配置脚本: {os.path.join(CURRENT_DIR, 'installer.iss')}")
        if installer_built and os.path.isfile(setup_exe):
            size_mb = round(os.path.getsize(setup_exe) / (1024 * 1024), 2)
            print(f" 终极单文件安装包: {setup_exe} (体积: {size_mb} MB)")
            # 同时在 dist/ 根目录生成一份直达副本，方便用户直接获取与分发
            root_setup_exe = os.path.join(dist_dir, "Santiao_IM_Native_Setup_v0.9.9.exe")
            try:
                shutil.copy2(setup_exe, root_setup_exe)
                print(f" 便捷安装包直达: {root_setup_exe}")
            except Exception:
                pass
        else:
            print(" 终极单文件安装包: 未生成 (请检查 Inno Setup 编译器环境)")
        print("==================================================")
    else:
        # 4. 纯净应用编译模式：严格仅保留主程序与 _internal 运行时，杜绝多余业务目录
        ensure_clean_native_build(app_output_dir)

        print("\n==================================================")
        print(" [成功] 本地桌面端纯净独立版编译完成！")
        print(f" 输出目录: {app_output_dir}")
        print(f" 主程序文件: {os.path.join(app_output_dir, '三条IM自动化测试控制台.exe')}")
        print(" 目录结构: 仅包含 '_internal' 文件夹与 '三条IM自动化测试控制台.exe' (极致精简无多余文件)")
        print(" 安装提示: 完整的测试业务库与执行环境将在生成 Setup 安装包后通过安装向导自动释放")
        print("==================================================")

    # 深度清理打包过程中的临时工作目录与 .spec 临时文件，彻底根除根目录多余文件
    clean_temp_build_artifacts(build_dir)


def clean_temp_build_artifacts(build_dir: str):
    """自动清理 PyInstaller 产生的临时中间目录 (build_native)、加密暂存目录与临时 .spec 文件"""
    if os.path.exists(build_dir):
        try:
            shutil.rmtree(build_dir, ignore_errors=True)
            print(f"[环境净化] 已自动清理中间构建缓存目录: {os.path.basename(build_dir)}")
        except Exception:
            pass

    for spec_name in ["三条IM自动化测试控制台.spec", "main.spec"]:
        spec_path = os.path.join(PROJECT_ROOT, spec_name)
        if os.path.isfile(spec_path):
            try:
                os.remove(spec_path)
            except Exception:
                pass

    # 清理加密资产暂存目录
    enc_dir = os.path.join(PROJECT_ROOT, "dist", "encrypted_release")
    if os.path.exists(enc_dir):
        try:
            shutil.rmtree(enc_dir, ignore_errors=True)
            print("[环境净化] 已自动清理加密资产编译暂存目录: encrypted_release")
        except Exception:
            pass

    waste_temp = os.path.join(PROJECT_ROOT, "temp_dist_core")
    if os.path.exists(waste_temp):
        try:
            shutil.rmtree(waste_temp, ignore_errors=True)
            print("[环境净化] 已自动清理历史临时目录: temp_dist_core")
        except Exception:
            pass


def compile_installer_if_available() -> bool:
    """智能探测并自动调用 Inno Setup 编译器生成最终单文件安装包"""
    iss_path = os.path.join(CURRENT_DIR, "installer.iss")
    iscc_bin = SmartPathResolver.discover_inno_compiler()
    if not iscc_bin:
        print("\n[Inno Setup 提示] 未检测到 Inno Setup 编译器 (ISCC.exe)，跳过单文件安装包制作。")
        print(" 提示: 请安装 Inno Setup 6/7，或将其加入系统环境变量 PATH。")
        return False

    print(f"\n[Inno Setup] 智能雷达探测到编译器: {iscc_bin}")
    print(" 正在一键编译生成最终 Setup 安装程序 (压缩 Python 运行时与业务资产)...")
    try:
        subprocess.run([iscc_bin, iss_path], cwd=PROJECT_ROOT, check=True)
        print(" [Inno Setup 成功] 包含自定义路径与内置运行时的安装包已编译完成！")
        return True
    except Exception as e:
        print(f" [Inno Setup 异常] 编译遇到异常: {e}")
        return False


if __name__ == '__main__':
    # 优先解析命令行参数，支持命令行动态控制开关：
    # python desktop_app/build_native_exe.py --no-installer  (仅打包本地绿色版程序)
    # python desktop_app/build_native_exe.py --installer     (完整打包并生成单文件安装包)
    target_build_installer = BUILD_INSTALLER
    if "--no-installer" in sys.argv:
        target_build_installer = False
    elif "--installer" in sys.argv:
        target_build_installer = True
    build(build_installer=target_build_installer)
