# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 - 环境解析器 (SmartPathResolver)
=======================================================
设计原则：
1. 遵循标准工程规范：直接通过系统 cmd 命令 (where / shutil.which) 及标准环境变量检索工具链。
2. 坚决摒弃复杂扫盘与注册表黑魔法：找不到即代表本机未安装或未加入环境变量，直接返回 None，
   避免猜测路径导致加载错误或残留环境。
3. 高效极简：零冗余磁盘 I/O，毫秒级响应。
"""

import os
import sys
import shutil
import socket
import subprocess
import time
from typing import Callable, Dict, List, Optional, Sequence


def ensure_cross_platform_path() -> None:
    """
    跨平台环境变量健全性自愈补全：
    解决 macOS / Linux 下桌面 GUI 应用由于未加载 shell profile 导致 PATH 缺失，
    无法定位 homebrew (如 /opt/homebrew/bin)、nvm、sdk 等命令行工具链的固有顽疾。
    """
    if sys.platform == "darwin":
        import glob
        extra_paths = [
            "/opt/homebrew/bin",
            "/opt/homebrew/sbin",
            "/usr/local/bin",
            "/usr/local/sbin",
            os.path.expanduser("~/bin"),
            os.path.expanduser("~/.local/bin"),
            os.path.expanduser("~/.local/node/bin"),
            os.path.expanduser("~/.local/jdk/bin"),
            os.path.expanduser("~/.local/allure/bin"),
            "/usr/local/node/bin",
            # Android SDK 默认目录 (adb)
            os.path.expanduser("~/Library/Android/sdk/platform-tools"),
            # 鸿蒙 DevEco Studio 内置默认 toolchains 目录 (hdc)
            "/Applications/DevEco-Studio.app/Contents/sdk/default/openharmony/toolchains",
            "/Applications/DevEco-Studio.app/Contents/tools/ohpm/bin",
        ]
        glob_patterns = [
            os.path.expanduser("~/Library/Huawei/Sdk/*/openharmony/toolchains"),
            os.path.expanduser("~/Library/Huawei/Sdk/openharmony/*/toolchains"),
            os.path.expanduser("~/Library/OpenHarmony/Sdk/*/toolchains"),
            os.path.expanduser("~/Library/Python/3.*/bin"),
            "/Library/Frameworks/Python.framework/Versions/3.*/bin",
            os.path.expanduser("~/.nvm/versions/node/*/bin"),
        ]
        for pat in glob_patterns:
            try:
                for matched in sorted(glob.glob(pat), reverse=True):
                    if os.path.isdir(matched):
                        extra_paths.append(matched)
            except Exception:
                pass
        current_path = os.environ.get("PATH", "")
        parts = current_path.split(":")
        for p in extra_paths:
            if os.path.isdir(p) and p not in parts:
                parts.insert(0, p)
        os.environ["PATH"] = ":".join(parts)
    elif sys.platform == "win32":
        appdata = os.environ.get("APPDATA", "")
        prog_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        win_extra = [
            os.path.join(prog_files, "nodejs"),
            os.path.join(appdata, "npm") if appdata else "",
            os.path.expanduser(r"~\.local\jdk\bin"),
            os.path.expanduser(r"~\.local\allure\bin"),
            os.path.expanduser(r"~\.local\android-platform-tools"),
        ]
        current_path = os.environ.get("PATH", "")
        parts = [p for p in current_path.split(os.pathsep) if p]
        lower_set = {p.lower() for p in parts}
        for p in win_extra:
            if p and os.path.isdir(p) and p.lower() not in lower_set:
                parts.insert(0, p)
                lower_set.add(p.lower())
        os.environ["PATH"] = os.pathsep.join(parts)


ensure_cross_platform_path()


class SmartPathResolver:
    """系统环境与项目路径解析器"""

    _cached_project_root: Optional[str] = None
    _cached_python_runtime: Optional[Dict[str, Optional[str]]] = None
    _cached_java_home: Optional[str] = None
    _cached_inno_compiler: Optional[str] = None
    _cached_allure_cli: Optional[Dict[str, Optional[str]]] = None
    _cached_mobile_toolchain: Optional[Dict[str, Optional[str]]] = None

    @classmethod
    def get_project_root(cls) -> str:
        """
        获取项目真实根目录。
        1. 环境变量 SANTIAO_PROJECT_ROOT 显式指定
        2. 打包运行态 (sys.frozen)：主程序 exe 所在目录
        3. 源码开发态：向上回溯寻找 tests 或 config 目录
        4. 兜底回退：当前工作目录
        """
        if cls._cached_project_root and os.path.isdir(cls._cached_project_root):
            return cls._cached_project_root

        # 1. 显式环境变量
        env_root = os.environ.get("SANTIAO_PROJECT_ROOT", "").strip()
        if env_root and os.path.isdir(env_root):
            cls._cached_project_root = os.path.abspath(env_root)
            return cls._cached_project_root

        # 2. 打包运行态
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(os.path.abspath(sys.executable))
            # 2.1 macOS .app 下 PyInstaller 6 的 _MEIPASS 指向 Contents/Frameworks（仅含软链），
            # 后处理内置的 bin / allure-cli 均位于 Contents/Resources，故 macOS 优先锁定 Contents/Resources
            if sys.platform == "darwin":
                mac_resources = os.path.abspath(os.path.join(exe_dir, "..", "Resources"))
                if os.path.isdir(os.path.join(mac_resources, "tests")) or os.path.isdir(os.path.join(mac_resources, "config")):
                    cls._cached_project_root = mac_resources
                    return cls._cached_project_root
            # 2.2 Windows 精简安装目录（全部业务资产收拢于 _MEIPASS / exe_dir/_internal）
            meipass = getattr(sys, "_MEIPASS", "")
            if meipass and (os.path.isdir(os.path.join(meipass, "tests")) or os.path.isdir(os.path.join(meipass, "config"))):
                cls._cached_project_root = os.path.abspath(meipass)
                return cls._cached_project_root
            win_internal = os.path.join(exe_dir, "_internal")
            if os.path.isdir(os.path.join(win_internal, "tests")) or os.path.isdir(os.path.join(win_internal, "config")):
                cls._cached_project_root = os.path.abspath(win_internal)
                return cls._cached_project_root
            if sys.platform != "darwin":
                mac_resources = os.path.abspath(os.path.join(exe_dir, "..", "Resources"))
                if os.path.isdir(os.path.join(mac_resources, "tests")) or os.path.isdir(os.path.join(mac_resources, "config")):
                    cls._cached_project_root = mac_resources
                    return cls._cached_project_root
            # 2.3 兼容历史安装目录（与 exe 同级平铺了 tests 或 config）
            if os.path.isdir(os.path.join(exe_dir, "tests")) or os.path.isdir(os.path.join(exe_dir, "config")):
                cls._cached_project_root = exe_dir
                return cls._cached_project_root
            # 2.3 若位于本地工程编译产物目录 (dist/三条IM自动化测试控制台)，向上回溯定位工程根目录
            parent = os.path.dirname(exe_dir)
            while parent and parent != os.path.dirname(parent):
                if os.path.isdir(os.path.join(parent, "tests")) or os.path.isdir(os.path.join(parent, "config")):
                    cls._cached_project_root = parent
                    return cls._cached_project_root
                parent = os.path.dirname(parent)
            cls._cached_project_root = exe_dir
            return cls._cached_project_root

        # 3. 源码态：向上递归查找项目特征目录
        current = os.path.dirname(os.path.abspath(__file__))
        while True:
            if os.path.isdir(os.path.join(current, "tests")) or os.path.isdir(os.path.join(current, "config")):
                cls._cached_project_root = current
                return cls._cached_project_root
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent

        # 4. 兜底当前目录
        cls._cached_project_root = os.path.abspath(os.getcwd())
        return cls._cached_project_root

    @staticmethod
    def is_packaged_internal_root(root_path: str) -> bool:
        """
        判断给定根目录是否属于打包安装版的内部只读资产目录（Windows _internal 或 macOS .app/Contents/Resources）。
        用于将动态写入产物（reports/logs/screenshots/desktop_settings.json）自动隔离至用户主目录 ~/SantiaoAutoTest，
        保持安装目录纯净只读且升级卸载不丢失历史数据；本地源码开发态始终返回 False。
        """
        if not getattr(sys, "frozen", False):
            return False
        norm = os.path.abspath(root_path).replace("\\", "/")
        return (
            norm.endswith("/_internal")
            or "/_internal/" in norm
            or ".app/Contents/" in norm
            or norm.startswith("/Volumes/")
        )

    @classmethod
    def _find_cmd(cls, cmd_name: str) -> Optional[str]:
        """
        通过系统原生命令探测工具绝对路径。
        过滤 WindowsApps 微软商店占位符替身。找不到直接返回 None。
        """
        # 1. 首选标准库快速查询
        found = shutil.which(cmd_name)
        if found and os.path.isfile(found) and "windowsapps" not in found.lower():
            return os.path.abspath(found)

        # 2. Windows 环境下调用 where 命令检索所有候选路径
        if sys.platform == "win32":
            try:
                proc = subprocess.run(
                    ["where", cmd_name],
                    capture_output=True,
                    text=True,
                    shell=True,
                    timeout=2
                )
                if proc.returncode == 0 and proc.stdout:
                    for line in proc.stdout.splitlines():
                        candidate = line.strip()
                        if candidate and os.path.isfile(candidate) and "windowsapps" not in candidate.lower():
                            return os.path.abspath(candidate)
            except Exception:
                pass
        else:
            # 3. macOS / POSIX 图形化 .app 启动时默认 PATH 缺失 Homebrew/用户目录，兜底检索标准 bin 目录
            posix_dirs = [
                "/opt/homebrew/bin",
                "/usr/local/bin",
                os.path.expanduser("~/.local/bin"),
                "/opt/local/bin",
            ]
            for d in posix_dirs:
                candidate = os.path.join(d, cmd_name)
                if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                    return os.path.abspath(candidate)

        return None

    @classmethod
    def discover_python_runtime(cls, force_refresh: bool = False) -> Dict[str, Optional[str]]:
        """
        定位 Python 运行环境。
        找不到即代表环境未就绪，返回 None。
        """
        if not force_refresh and cls._cached_python_runtime:
            return cls._cached_python_runtime

        root = cls.get_project_root()
        exe_path: Optional[str] = None

        # 1. 项目内置独立便携包 (如果有)
        portable_py = os.path.join(root, "python_runtime", "python.exe" if sys.platform == "win32" else "bin/python")
        if os.path.isfile(portable_py):
            exe_path = os.path.abspath(portable_py)

        # 2. 源码开发状态下当前正在执行的 Python
        elif not getattr(sys, "frozen", False) and sys.executable and os.path.isfile(sys.executable):
            exe_path = os.path.abspath(sys.executable)

        # 3. 命令行 where python 查找
        if not exe_path:
            exe_path = cls._find_cmd("python") or cls._find_cmd("python3")

        if exe_path and os.path.isfile(exe_path):
            parent = os.path.dirname(exe_path)
            # 若位于 Scripts 或 bin 虚拟环境目录，推导实际环境根目录
            if os.path.basename(parent).lower() in ["scripts", "bin"]:
                home_dir = os.path.dirname(parent)
            else:
                home_dir = parent

            cls._cached_python_runtime = {
                "executable": exe_path,
                "home_dir": os.path.abspath(home_dir)
            }
            return cls._cached_python_runtime

        # 找不到环境，绝不去猜其他路径
        cls._cached_python_runtime = {
            "executable": None,
            "home_dir": None
        }
        return cls._cached_python_runtime

    @classmethod
    def discover_java_home(cls, force_refresh: bool = False) -> Optional[str]:
        """
        定位 Java 运行环境根目录 (JAVA_HOME)。
        1. 优先读取系统环境变量 JAVA_HOME / JDK_HOME
        2. macOS 下优先调用 /usr/libexec/java_home 并检索 Homebrew / 系统 JVM 标准目录
        3. 通过 PATH/where java 反推其所在根目录（自动排除 macOS /usr/bin/java 空壳占位符）
        找不到即返回 None。
        """
        if not force_refresh and cls._cached_java_home:
            return cls._cached_java_home

        java_name = "java.exe" if sys.platform == "win32" else "java"

        def _is_valid_java_home(home_path: str) -> bool:
            if not home_path or not os.path.isdir(home_path):
                return False
            norm_home = os.path.abspath(home_path)
            if sys.platform == "darwin" and norm_home == "/usr":
                return False
            return os.path.isfile(os.path.join(norm_home, "bin", java_name))

        # 1. 环境变量与「一键装环境」落地的用户级便携 JDK 优先
        for env_k in ["JAVA_HOME", "JDK_HOME"]:
            val = os.environ.get(env_k, "").strip()
            if _is_valid_java_home(val):
                cls._cached_java_home = os.path.abspath(val)
                return cls._cached_java_home

        for user_jdk in (
            os.path.expanduser("~/.local/jdk"),
            os.path.expanduser("~/.local/jdk/Contents/Home"),
        ):
            if _is_valid_java_home(user_jdk):
                cls._cached_java_home = os.path.abspath(user_jdk)
                return cls._cached_java_home

        # 2. macOS 专用权威探测：/usr/libexec/java_home + Homebrew/系统 JDK 标准目录
        if sys.platform == "darwin":
            if os.path.isfile("/usr/libexec/java_home"):
                try:
                    proc = subprocess.run(
                        ["/usr/libexec/java_home"],
                        capture_output=True,
                        text=True,
                        timeout=2,
                    )
                    if proc.returncode == 0:
                        cand = (proc.stdout or "").strip()
                        if _is_valid_java_home(cand):
                            cls._cached_java_home = os.path.abspath(cand)
                            return cls._cached_java_home
                except Exception:
                    pass

            import glob

            mac_jdk_patterns = [
                "/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home",
                "/opt/homebrew/opt/openjdk@*/libexec/openjdk.jdk/Contents/Home",
                "/usr/local/opt/openjdk/libexec/openjdk.jdk/Contents/Home",
                "/usr/local/opt/openjdk@*/libexec/openjdk.jdk/Contents/Home",
                "/Library/Java/JavaVirtualMachines/*/Contents/Home",
                os.path.expanduser("~/Library/Java/JavaVirtualMachines/*/Contents/Home"),
            ]
            for pat in mac_jdk_patterns:
                for matched in sorted(glob.glob(pat), reverse=True):
                    if _is_valid_java_home(matched):
                        cls._cached_java_home = os.path.abspath(matched)
                        return cls._cached_java_home

        # 3. 通过 PATH / where java 反推
        java_exe = cls._find_cmd("java")
        if java_exe:
            real_path = os.path.realpath(java_exe)
            # 排除 macOS 系统自带的 /usr/bin/java 占位启动器
            if not (sys.platform == "darwin" and real_path == "/usr/bin/java"):
                bin_dir = os.path.dirname(real_path)
                candidate_home = os.path.dirname(bin_dir)
                if _is_valid_java_home(candidate_home):
                    cls._cached_java_home = os.path.abspath(candidate_home)
                    return cls._cached_java_home

        cls._cached_java_home = None
        return None

    @classmethod
    def discover_inno_compiler(cls, force_refresh: bool = False) -> Optional[str]:
        """
        定位 Inno Setup 编译器 (ISCC.exe)。
        直接通过 cmd 命令 where iscc 查找，找不到即返回 None。
        """
        if not force_refresh and cls._cached_inno_compiler:
            return cls._cached_inno_compiler

        # 1. 优先检查 cmd 命令与环境变量
        found = cls._find_cmd("iscc") or cls._find_cmd("iscc.exe")
        if found:
            cls._cached_inno_compiler = os.path.abspath(found)
            return cls._cached_inno_compiler

        # 2. 未配置 PATH 时，秒级检查各盘标准 Program Files 默认安装目录 (绝不全盘递归)
        if sys.platform == "win32":
            import glob
            for drv in ["C", "D", "E", "F"]:
                for sub in ["Program Files", "Program Files (x86)"]:
                    patterns = [
                        rf"{drv}:\{sub}\Inno Setup*\ISCC.exe",
                        rf"{drv}:\Inno Setup*\ISCC.exe",
                    ]
                    for pat in patterns:
                        for matched in glob.glob(pat):
                            if os.path.isfile(matched):
                                cls._cached_inno_compiler = os.path.abspath(matched)
                                return cls._cached_inno_compiler

        cls._cached_inno_compiler = None
        return None

    @classmethod
    def discover_allure_cli(cls, force_refresh: bool = False) -> Dict[str, Optional[str]]:
        """
        定位 Allure-CLI 命令行工具。
        1. macOS .app Contents/Resources/allure-cli、_MEIPASS、项目根目录或可执行文件同级 allure-cli 目录
        2. 系统 PATH / Homebrew 目录查找 allure 命令
        找不到即返回 None。
        """
        if not force_refresh and cls._cached_allure_cli:
            return cls._cached_allure_cli

        root = cls.get_project_root()
        local_candidates = [
            os.path.join(root, "allure-cli"),
            os.path.join(os.path.dirname(root), "allure-cli"),
            os.path.expanduser("~/.local/allure"),
        ]
        if getattr(sys, "frozen", False):
            exe_dir = os.path.dirname(os.path.abspath(sys.executable))
            meipass = getattr(sys, "_MEIPASS", "")
            frozen_cands = [
                os.path.abspath(os.path.join(exe_dir, "..", "Resources", "allure-cli")),
                os.path.abspath(os.path.join(exe_dir, "..", "Frameworks", "allure-cli")),
                os.path.join(exe_dir, "allure-cli"),
            ]
            if meipass and os.path.isdir(meipass):
                frozen_cands.insert(1, os.path.join(meipass, "allure-cli"))
            local_candidates = frozen_cands + local_candidates

        bin_name = "allure.bat" if sys.platform == "win32" else "allure"
        for cand in local_candidates:
            bat_bin = os.path.join(cand, "bin", bin_name)
            if os.path.isfile(bat_bin):
                cls._cached_allure_cli = {
                    "home_dir": os.path.abspath(cand),
                    "executable": os.path.abspath(bat_bin),
                }
                return cls._cached_allure_cli

        # PATH / Homebrew 命令查找
        allure_bin = cls._find_cmd("allure") or cls._find_cmd("allure.bat") or cls._find_cmd("allure.cmd")
        if allure_bin:
            real_bin = os.path.realpath(allure_bin)
            cand_home = os.path.dirname(os.path.dirname(real_bin))
            # 兼容 Homebrew Cellar/allure/<ver>/bin/allure 包装脚本 -> libexec 真实安装根目录
            libexec_home = os.path.join(cand_home, "libexec")
            if os.path.isdir(os.path.join(libexec_home, "lib")) and os.path.isfile(
                os.path.join(libexec_home, "bin", bin_name)
            ):
                home = libexec_home
            elif os.path.isdir(os.path.join(cand_home, "lib")):
                home = cand_home
            else:
                home = os.path.dirname(os.path.dirname(allure_bin))
            cls._cached_allure_cli = {
                "home_dir": os.path.abspath(home),
                "executable": os.path.abspath(allure_bin),
            }
            return cls._cached_allure_cli

        cls._cached_allure_cli = {"home_dir": None, "executable": None}
        return cls._cached_allure_cli

    @classmethod
    def get_asset_path(cls, subpath: str) -> Optional[str]:
        """
        全场景鲁棒定位项目/运行时内置资产文件 (支持源码开发态、PyInstaller 打包态与 Inno Setup 安装态)。
        subpath 示例: "desktop_app/assets/android/scrcpy-server" 或 "desktop_app/assets/harmony/agent.so"
        """
        subpath_norm = subpath.replace("/", os.sep)
        candidates = []

        # 1. 打包运行态：优先检索 _internal 与 sys._MEIPASS 以及同级目录
        if getattr(sys, "frozen", False):
            meipass = getattr(sys, "_MEIPASS", "")
            if meipass and os.path.isdir(meipass):
                candidates.append(os.path.join(meipass, subpath_norm))
            exe_dir = os.path.dirname(os.path.abspath(sys.executable))
            candidates.append(os.path.join(exe_dir, "_internal", subpath_norm))
            candidates.append(os.path.join(exe_dir, subpath_norm))

        # 2. 源码开发态与安装态外层目录
        root = cls.get_project_root()
        candidates.append(os.path.join(root, subpath_norm))

        for cand in candidates:
            if os.path.isfile(cand) or os.path.isdir(cand):
                return os.path.abspath(cand)

        return None

    @classmethod
    def discover_mobile_toolchain(cls, force_refresh: bool = False) -> Dict[str, Optional[str]]:
        """
        定位移动端调试工具链 (ADB / HDC / iOS 工具链: tidevice, idevice_id, xcrun)。
        优先级策略 (傻瓜式开箱即用闭环):
        1. 优先检索程序安装目录或项目根目录下的内置 bin/ 目录 (免装 SDK、零配置开箱即用)；
        2. 检索专用环境变量 (ANDROID_HOME / HDC_HOME 等)；
        3. 检索系统 PATH 命令 (where/which 工具)；找不到返回 None。
        """
        if not force_refresh and cls._cached_mobile_toolchain:
            return cls._cached_mobile_toolchain

        tools: Dict[str, Optional[str]] = {
            "adb": None,
            "hdc": None,
            "tidevice": None,
            "idevice_id": None,
            "xcrun": None,
        }

        # 0. 优先检测内置绿色 bin/ 工具链目录 (涵盖 _internal、sys._MEIPASS、exe_dir 与项目根目录)
        root = cls.get_project_root()
        bin_candidates = [
            os.path.join(root, "bin"),
            os.path.join(os.path.dirname(root), "bin"),
            os.path.expanduser("~/.local/android-platform-tools"),
            os.path.expanduser("~/Library/Android/sdk/platform-tools"),
        ]
        if getattr(sys, "frozen", False):
            meipass = getattr(sys, "_MEIPASS", "")
            exe_dir = os.path.dirname(os.path.abspath(sys.executable))
            frozen_bins = [
                os.path.abspath(os.path.join(exe_dir, "..", "Resources", "bin")),
                os.path.abspath(os.path.join(exe_dir, "..", "Frameworks", "bin")),
                os.path.join(exe_dir, "_internal", "bin"),
                os.path.join(exe_dir, "bin"),
            ]
            if meipass and os.path.isdir(meipass):
                frozen_bins.insert(1, os.path.join(meipass, "bin"))
            bin_candidates = frozen_bins + bin_candidates

        for b_dir in bin_candidates:
            if not os.path.isdir(b_dir):
                continue
            cand_adb = os.path.join(b_dir, "adb.exe" if sys.platform == "win32" else "adb")
            cand_hdc = os.path.join(b_dir, "hdc.exe" if sys.platform == "win32" else "hdc")
            cand_tidevice = os.path.join(b_dir, "tidevice.exe" if sys.platform == "win32" else "tidevice")
            cand_idevice = os.path.join(b_dir, "idevice_id.exe" if sys.platform == "win32" else "idevice_id")
            if not tools["adb"] and os.path.isfile(cand_adb):
                tools["adb"] = os.path.abspath(cand_adb)
            if not tools["hdc"] and os.path.isfile(cand_hdc):
                tools["hdc"] = os.path.abspath(cand_hdc)
            if not tools["tidevice"] and os.path.isfile(cand_tidevice):
                tools["tidevice"] = os.path.abspath(cand_tidevice)
            if not tools["idevice_id"] and os.path.isfile(cand_idevice):
                tools["idevice_id"] = os.path.abspath(cand_idevice)

        # 1. ADB 降级检索: ANDROID_HOME 环境变量 -> cmd 命令 where adb
        if not tools["adb"]:
            android_home = os.environ.get("ANDROID_HOME", "").strip() or os.environ.get("ANDROID_SDK_ROOT", "").strip()
            if android_home and os.path.isdir(android_home):
                adb_file = os.path.join(android_home, "platform-tools", "adb.exe" if sys.platform == "win32" else "adb")
                if os.path.isfile(adb_file):
                    tools["adb"] = os.path.abspath(adb_file)

        if not tools["adb"]:
            tools["adb"] = cls._find_cmd("adb")

        # 2. HDC 降级检索: HDC_HOME 环境变量 -> cmd 命令 where hdc
        if not tools["hdc"]:
            hdc_home = os.environ.get("HDC_HOME", "").strip() or os.environ.get("OHOS_BASE_SDK_HOME", "").strip()
            if hdc_home and os.path.isdir(hdc_home):
                for sub in ["toolchains/hdc.exe" if sys.platform == "win32" else "toolchains/hdc", "hdc.exe" if sys.platform == "win32" else "hdc"]:
                    hdc_file = os.path.join(hdc_home, sub.replace("/", os.sep))
                    if os.path.isfile(hdc_file):
                        tools["hdc"] = os.path.abspath(hdc_file)
                        break

        if not tools["hdc"]:
            tools["hdc"] = cls._find_cmd("hdc")

        # 3. iOS 工具链检索: tidevice / idevice_id / xcrun
        if not tools["tidevice"]:
            tools["tidevice"] = cls._find_cmd("tidevice")

        if not tools["idevice_id"]:
            tools["idevice_id"] = cls._find_cmd("idevice_id")

        if sys.platform == "darwin":
            tools["xcrun"] = cls._find_cmd("xcrun")

        cls._cached_mobile_toolchain = tools
        return tools

    @classmethod
    def ensure_android_sdk_root(cls) -> Optional[str]:
        """
        解析或自愈可用的 Android SDK 根目录（专供 Appium UiAutomator2 / appium-adb 使用）：
        1. 优先复用本机已存在的合法 Android SDK（含 platform-tools/adb(.exe)），绝不覆盖用户配置；
        2. 若干净新机未安装 Android Studio / SDK，但软件已内置 bin/adb（及可选 bin/build-tools），
           则在可写用户目录 ~/SantiaoAutoTest/android_sdk 下自动构建标准 SDK 目录布局
           （platform-tools/adb 与 build-tools/35.0.0），彻底解决 Appium 报
           'Neither ANDROID_HOME nor ANDROID_SDK_ROOT environment variable was exported'。
        """
        adb_name = "adb.exe" if sys.platform == "win32" else "adb"

        def _is_valid_sdk(sdk_dir: str) -> bool:
            return bool(sdk_dir) and os.path.isfile(os.path.join(sdk_dir, "platform-tools", adb_name))

        # 1. 优先校验现有环境变量与标准 SDK 安装路径
        candidates: List[str] = [
            os.environ.get("ANDROID_HOME", "").strip(),
            os.environ.get("ANDROID_SDK_ROOT", "").strip(),
        ]
        if sys.platform == "darwin":
            candidates.extend([
                os.path.expanduser("~/Library/Android/sdk"),
                "/opt/homebrew/share/android-sdk",
                "/usr/local/share/android-sdk",
            ])
        elif sys.platform == "win32":
            candidates.extend([
                os.path.expanduser(r"~\AppData\Local\Android\Sdk"),
                r"D:\data\Android\android-sdk",
            ])

        tc = cls.discover_mobile_toolchain()
        adb_bin = tc.get("adb") or cls._find_cmd("adb")
        if adb_bin and os.path.isfile(adb_bin):
            adb_parent = os.path.dirname(os.path.abspath(adb_bin))
            if os.path.basename(adb_parent).lower() == "platform-tools":
                candidates.append(os.path.dirname(adb_parent))

        for cand in candidates:
            if _is_valid_sdk(cand):
                return os.path.abspath(cand)

        # 2. 无外部 Android SDK 时，基于软件内置/可用 adb 自动在可写用户目录构造标准 SDK 兼容布局
        if not (adb_bin and os.path.isfile(adb_bin)):
            return None

        adb_abs = os.path.abspath(adb_bin)
        adb_dir = os.path.dirname(adb_abs)
        shim_root = os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "android_sdk")
        pt_dir = os.path.join(shim_root, "platform-tools")
        bt_parent = os.path.join(shim_root, "build-tools")
        bt_ver_dir = os.path.join(bt_parent, "35.0.0")

        def _sync_file(src_f: str, dst_f: str) -> None:
            if not os.path.isfile(src_f):
                return
            if sys.platform != "win32":
                try:
                    if os.path.islink(dst_f):
                        if os.path.realpath(dst_f) == os.path.realpath(src_f):
                            return
                        os.unlink(dst_f)
                    elif os.path.exists(dst_f):
                        os.remove(dst_f)
                    os.symlink(src_f, dst_f)
                    return
                except Exception:
                    pass
            try:
                src_st = os.stat(src_f)
                if os.path.isfile(dst_f):
                    dst_st = os.stat(dst_f)
                    if dst_st.st_size == src_st.st_size and int(dst_st.st_mtime) == int(src_st.st_mtime):
                        return
                shutil.copy2(src_f, dst_f)
                if sys.platform != "win32":
                    os.chmod(dst_f, 0o755)
            except Exception:
                pass

        try:
            os.makedirs(pt_dir, exist_ok=True)
            _sync_file(adb_abs, os.path.join(pt_dir, adb_name))
            if sys.platform == "win32":
                for dll_name in ("AdbWinApi.dll", "AdbWinUsbApi.dll"):
                    _sync_file(os.path.join(adb_dir, dll_name), os.path.join(pt_dir, dll_name))

            bundled_bt = os.path.join(adb_dir, "build-tools")
            if os.path.isdir(bundled_bt):
                os.makedirs(bt_parent, exist_ok=True)
                if sys.platform != "win32":
                    # build-tools/35.0.0 必须为真实目录（Node.js readdir withFileTypes 对目录软链返回 isDirectory()=false）
                    if os.path.islink(bt_ver_dir):
                        os.unlink(bt_ver_dir)
                    os.makedirs(bt_ver_dir, exist_ok=True)
                    for entry in os.listdir(bundled_bt):
                        src_item = os.path.join(bundled_bt, entry)
                        dst_item = os.path.join(bt_ver_dir, entry)
                        try:
                            if os.path.islink(dst_item):
                                if os.path.realpath(dst_item) == os.path.realpath(src_item):
                                    continue
                                os.unlink(dst_item)
                            elif os.path.isdir(dst_item):
                                shutil.rmtree(dst_item, ignore_errors=True)
                            elif os.path.exists(dst_item):
                                os.remove(dst_item)
                            os.symlink(src_item, dst_item)
                        except Exception:
                            if os.path.isdir(src_item):
                                shutil.copytree(src_item, dst_item, dirs_exist_ok=True)
                            elif os.path.isfile(src_item):
                                _sync_file(src_item, dst_item)
                else:
                    shutil.copytree(bundled_bt, bt_ver_dir, dirs_exist_ok=True)

            if _is_valid_sdk(shim_root):
                return os.path.abspath(shim_root)
        except Exception:
            pass
        return None

    @classmethod
    def build_appium_env(cls, appium_bin: Optional[str] = None) -> Dict[str, str]:
        """
        构造拉起 Appium Server 的跨平台完整子进程环境：
        1. 自动注入 ANDROID_HOME / ANDROID_SDK_ROOT（优先已有 SDK，缺失时回退至内置 adb 构建的兼容 SDK）；
        2. 自动注入 JAVA_HOME（兼顾 macOS/Win 便携 JDK，保障 UiAutomator2 签名不报缺 Java）；
        3. 前置注入 appium、adb、hdc、java 与 Node/Homebrew 常用 bin 目录至 PATH。
        """
        ensure_cross_platform_path()

        env = os.environ.copy()
        extra_bins: List[str] = []

        if appium_bin and os.path.isabs(appium_bin):
            extra_bins.append(os.path.dirname(os.path.abspath(appium_bin)))

        sdk_root = cls.ensure_android_sdk_root()
        if sdk_root:
            env["ANDROID_HOME"] = sdk_root
            env["ANDROID_SDK_ROOT"] = sdk_root
            pt_dir = os.path.join(sdk_root, "platform-tools")
            if os.path.isdir(pt_dir):
                extra_bins.append(pt_dir)

        java_home = cls.discover_java_home()
        if java_home:
            env["JAVA_HOME"] = java_home
            jdk_bin = os.path.join(java_home, "bin")
            if os.path.isdir(jdk_bin):
                extra_bins.append(jdk_bin)

        tc = cls.discover_mobile_toolchain()
        for tk in ("adb", "hdc"):
            tp = tc.get(tk)
            if tp and os.path.isfile(tp):
                extra_bins.append(os.path.dirname(os.path.abspath(tp)))

        if sys.platform != "win32":
            extra_bins.extend([
                os.path.expanduser("~/.local/node/bin"),
                "/opt/homebrew/bin",
                "/usr/local/bin",
            ])

        cur_parts = [p for p in env.get("PATH", "").split(os.pathsep) if p]
        for b in reversed(extra_bins):
            if b and os.path.isdir(b) and b not in cur_parts:
                cur_parts.insert(0, b)
        env["PATH"] = os.pathsep.join(cur_parts)
        return env

    @classmethod
    def find_appium_executable(cls) -> Optional[str]:
        """定位本机可用的 appium 可执行文件路径（兼容 macOS GUI 无 ~/.zshrc 与 Windows 刚装完 Node/Appium 场景）。"""
        ensure_cross_platform_path()
        found = shutil.which("appium.cmd") or shutil.which("appium")
        if found and os.path.isfile(found):
            return os.path.abspath(found)
        if sys.platform == "darwin":
            for cand in (
                "/opt/homebrew/bin/appium",
                "/usr/local/bin/appium",
                os.path.expanduser("~/.local/node/bin/appium"),
                "/usr/local/node/bin/appium",
                os.path.expanduser("~/.nvm/versions/node/current/bin/appium"),
            ):
                if os.path.isfile(cand) and os.access(cand, os.X_OK):
                    return os.path.abspath(cand)
        return None

    @staticmethod
    def find_stale_appium_pids_without_sdk() -> List[int]:
        """扫描当前运行中的 Appium 进程，找出环境变量缺少 ANDROID_HOME/ANDROID_SDK_ROOT 的旧进程 PID。"""
        stale: List[int] = []
        try:
            import psutil

            my_pid = os.getpid()
            for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                pid = proc.info.get("pid")
                if not pid or pid == my_pid:
                    continue
                pname = (proc.info.get("name") or "").lower()
                cmdline = " ".join(proc.info.get("cmdline") or []).lower()
                if "appium" not in cmdline:
                    continue
                if "node" not in pname and "appium" not in pname:
                    continue
                try:
                    p_env = proc.environ()
                except Exception:
                    continue
                if p_env and not (p_env.get("ANDROID_HOME") or p_env.get("ANDROID_SDK_ROOT")):
                    stale.append(int(pid))
        except Exception:
            pass
        return sorted(set(stale))

    @classmethod
    def ensure_local_appium_has_android_sdk(
        cls,
        ports: Sequence[int] = (4723, 4724, 4725),
        log_cb: Optional[Callable[[str], None]] = None,
        logs_dir: Optional[str] = None,
    ) -> bool:
        """
        用例启动前极速自检（正常场景 <3ms 直接放行）：
        若本机已有存活的 Appium 进程但缺少 ANDROID_HOME/ANDROID_SDK_ROOT，且本机可重新拉起 Appium，
        则自动平滑重启对应端口的 Appium 并注入 ANDROID_HOME / JAVA_HOME，避免升级或旧进程导致建连失败。
        """
        sdk_root = cls.ensure_android_sdk_root()
        if not sdk_root:
            return False

        stale_pids = cls.find_stale_appium_pids_without_sdk()
        if not stale_pids:
            return False

        appium_bin = cls.find_appium_executable()
        if not appium_bin:
            return False

        def _is_port_open(port: int) -> bool:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(0.15)
                    return s.connect_ex(("127.0.0.1", port)) == 0
            except Exception:
                return False

        # 尽量从旧进程命令行还原原端口，兜底保留当前监听中的目标端口
        target_ports: List[int] = []
        try:
            import psutil

            for pid in stale_pids:
                try:
                    argv = psutil.Process(pid).cmdline()
                    for idx, tok in enumerate(argv):
                        if tok in ("-p", "--port") and idx + 1 < len(argv) and argv[idx + 1].isdigit():
                            p_num = int(argv[idx + 1])
                            if p_num not in target_ports:
                                target_ports.append(p_num)
                except Exception:
                    pass
        except Exception:
            pass

        if not target_ports:
            for p_num in ports:
                if _is_port_open(p_num) and p_num not in target_ports:
                    target_ports.append(p_num)
        if not target_ports:
            target_ports = [int(ports[0])] if ports else [4723]

        if log_cb:
            log_cb(
                f"⚠️ [环境自愈] 检测到本机 Appium 进程 (PID: {', '.join(map(str, stale_pids))}) "
                f"缺少 ANDROID_HOME，自动重启端口 {', '.join(map(str, target_ports))} 并注入 {sdk_root} ..."
            )

        no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0
        for pid in stale_pids:
            try:
                if sys.platform == "win32":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=5,
                        creationflags=no_window,
                    )
                else:
                    import psutil

                    psutil.Process(pid).kill()
            except Exception:
                pass

        wait_close = time.monotonic() + 3.0
        while time.monotonic() < wait_close:
            if not any(_is_port_open(p) for p in target_ports):
                break
            time.sleep(0.15)

        appium_env = cls.build_appium_env(appium_bin=appium_bin)
        log_root = logs_dir or os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "logs")
        try:
            os.makedirs(log_root, exist_ok=True)
        except Exception:
            pass

        cwd_dir = cls.get_project_root()
        for port in target_ports:
            if _is_port_open(port):
                continue
            log_file = os.path.join(log_root, f"appium_{port}.log")
            try:
                if sys.platform == "win32":
                    subprocess.Popen(
                        f'"{appium_bin}" -p {port} -a 0.0.0.0 --log "{log_file}"',
                        cwd=cwd_dir,
                        env=appium_env,
                        shell=True,
                        creationflags=no_window,
                    )
                else:
                    subprocess.Popen(
                        [appium_bin, "-p", str(port), "-a", "0.0.0.0", "--log", log_file],
                        cwd=cwd_dir,
                        env=appium_env,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        start_new_session=True,
                    )
            except Exception as exc:
                if log_cb:
                    log_cb(f"⚠️ [环境自愈] 重启端口 {port} Appium 失败: {exc}")

        wait_ready = time.monotonic() + 12.0
        while time.monotonic() < wait_ready:
            if all(_is_port_open(p) for p in target_ports):
                if log_cb:
                    log_cb(
                        f"✅ [环境自愈] 本机 Appium 已带 ANDROID_HOME 重启就绪 "
                        f"(端口: {', '.join(map(str, target_ports))})，继续执行测试..."
                    )
                return True
            time.sleep(0.3)

        if any(_is_port_open(p) for p in target_ports):
            return True
        if log_cb:
            log_cb("⚠️ [环境自愈] Appium 重启等待超时，请检查 logs/appium_*.log")
        return False

    @classmethod
    def discover_project_assets(cls, source_root: str) -> Dict[str, List[str]]:
        """
        精确收敛纯测试业务模块与核心配置文件（供构建与独立运行使用）。
        严禁将临时目录 (build_native, temp_dist_core, tmp)、
        桌面端源码自身 (desktop_app) 以及根目录历史调试脚本拷贝进发布运行包。
        """
        source_root = os.path.abspath(source_root)

        # 1. 严格限定必须同步的测试业务模块白名单 (包含绿色工具链 bin 与协议压测/取库 tools，排除 docs / outputs)
        candidate_dirs = [
            "tests", "pages", "locators", "common", "core",
            "business_helpers", "config", "data", "utils", "apis",
            "resources", "strategy", "performance", "IOS", "bin", "scripts", "tools"
        ]
        business_dirs = [
            d for d in candidate_dirs
            if os.path.isdir(os.path.join(source_root, d))
        ]

        # 2. 严格限定必须同步的测试核心配置文件
        candidate_files = [
            "config.py", "pytest.ini", "conftest.py", "requirements.txt"
        ]
        core_files = [
            f for f in candidate_files
            if os.path.isfile(os.path.join(source_root, f))
        ]

        return {
            "business_dirs": sorted(business_dirs),
            "core_files": sorted(core_files)
        }


# 兼容简写别名
PathResolver = SmartPathResolver
