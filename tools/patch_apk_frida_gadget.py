# -*- coding: utf-8 -*-
"""三条 IM 免 Root 真机 Frida Gadget 一键 APK 注入工具（免 apktool / 无损 ELF 注入版）。

核心原理：
  在未 Root 真机上，外部 frida-server 无法 ptrace 挂接 App 进程；
  本工具通过 lief 直接向测试 APK 内启动必加载的原生 .so 添加 DT_NEEDED: libfrida-gadget.so，
  不反编译/回编译 resources.arsc 与 classes.dex（彻底避开 apktool 编炸复杂 IM 包的顽疾），
  再自动以 ZIP_STORED + zipalign -p 4 + apksigner 重签名生成免 Root 可压测测试包。

前置依赖：
  pip install lief

常用命令：
  # 1. 直接从已连接真机拉取当前安装的三条 IM 并注入 Gadget：
  python tools/patch_apk_frida_gadget.py --from-device 3B65BN02GU600000

  # 2. 对本地已有的 APK 文件注入 Gadget：
  python tools/patch_apk_frida_gadget.py D:/apks/santiao_debug.apk

  # 3. 手动指定要注入的宿主 .so 与监听端口：
  python tools/patch_apk_frida_gadget.py app.apk --target-so libmmkv.so --port 27042

  # 4. 免 Root 通过已注入的 Gadget 将三条 IM 切换至正式/灰度/测试/商店环境并重启：
  python tools/patch_apk_frida_gadget.py --device 3B65BN02GU600000 --switch-env official
"""

from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import glob
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import zipfile
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

import requests

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

def _resolve_writable_root() -> Path:
    """解析可写工作区目录：Windows 打包安装态 _internal、macOS .app/Contents 或只读 DMG 卷自动回落至 ~/SantiaoAutoTest。"""
    try:
        resolved = PROJECT_ROOT.resolve()
        resolved_posix = resolved.as_posix()
        if getattr(sys, "frozen", False) and (
            resolved.name == "_internal"
            or ".app/Contents/" in resolved_posix
            or resolved_posix.startswith("/Volumes/")
        ):
            raise PermissionError("打包安装版内部只读目录")
        if sys.platform == "darwin" and (
            resolved_posix.startswith("/Volumes/")
            or ".app/Contents/" in resolved_posix
        ):
            raise PermissionError("macOS 只读应用包目录")
        probe_dir = resolved / "logs"
        probe_dir.mkdir(parents=True, exist_ok=True)
        probe_file = probe_dir / ".gadget_write_probe"
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink()
        return resolved
    except Exception:
        fallback = Path.home() / "SantiaoAutoTest"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


PROJECT_ROOT = Path(__file__).resolve().parent.parent
WRITABLE_ROOT = _resolve_writable_root()
CACHE_DIR = WRITABLE_ROOT / "logs" / "frida_cache"
DEFAULT_PACKAGE = "com.santiaotalk.im"
DEFAULT_GADGET_PORT = 27042

_METRICS_LINE_PREFIX = "__IM_METRICS__"
_DISCOVER_LINE_PREFIX = "__IM_DISCOVER__"
_SUMMARY_LINE_PREFIX = "__IM_SUMMARY__"


def _emit_structured_event(prefix: str, payload: Dict[str, Any]) -> None:
    """向标准输出发射结构化 JSON 协议行（纯 ASCII 编码传输，免疫 Windows 管道编码异常）。"""
    try:
        print(f"{prefix}{json.dumps(payload, ensure_ascii=True)}", flush=True)
    except Exception as exc:
        print(f"⚠️ [协议事件发射异常] {prefix}: {exc}", file=sys.stderr, flush=True)

# 优先选择 IM 启动阶段必定被加载的公共原生库（按命中优先级排序）
PREFERRED_HOST_SO_CANDIDATES: Tuple[str, ...] = (
    "libmmkv.so",
    "libwcdb.so",
    "libWCDB.so",
    "libsqlcipher.so",
    "libmarsxlog.so",
    "libxlog.so",
    "libtencentloc.so",
    "libbugly.so",
    "libBugly.so",
    "libagora-rtc-sdk.so",
    "libflutter.so",
    "libc++_shared.so",
)

ABI_TO_FRIDA_ARCH = {
    "arm64-v8a": "arm64",
    "armeabi-v7a": "arm",
    "x86_64": "x86_64",
    "x86": "x86",
}

ENV_ALIAS_TO_ENUM: Dict[str, str] = {
    "official": "OFFICIAL",
    "prod": "OFFICIAL",
    "gray": "GRAY_SCALE",
    "gray_scale": "GRAY_SCALE",
    "dev": "DEVELOPMENT",
    "development": "DEVELOPMENT",
    "test": "DEVELOPMENT",
    "store": "STORE",
}

# 与 APK 内 com.bm.santiaotalk.environment.DebugEnvironment / DebugEnvironmentStore 完全一致的官方持久化配置
ENV_PREFS_FILENAME = "santiao_environment.xml"
ENVIRONMENT_PRESETS: Dict[str, Dict[str, object]] = {
    "DEVELOPMENT": {
        "name": "development",
        "api_base_url": "http://27.155.82.46:45966",
        "socket_host": "27.155.82.46",
        "file_base_url": "http://121.204.228.20",
        "file_host": "121.204.228.20",
        "h5_base_url": "http://27.155.82.48:30011",
        "api_encryption_enabled": True,
        "oss_endpoint_config_url": "https://v06xlyjw.oss-cn-beijing.aliyuncs.com/logo.png",
        "endpoint_fallback_enabled": False,
    },
    "GRAY_SCALE": {
        "name": "grayScale",
        "api_base_url": "https://api.3tai.vip",
        "socket_host": "blows.3tai.vip",
        "file_base_url": "https://3tai.vip",
        "file_host": "3tai.vip",
        "h5_base_url": "https://apph5.3tai.vip",
        "api_encryption_enabled": True,
        "oss_endpoint_config_url": "https://v06xlyjw.oss-cn-beijing.aliyuncs.com/logo.png",
        "endpoint_fallback_enabled": False,
    },
    "OFFICIAL": {
        "name": "official",
        "api_base_url": "https://gateway.3ts.xin",
        "socket_host": "blows.3ts.xin",
        "file_base_url": "https://3ts.xin",
        "file_host": "3ts.xin",
        "h5_base_url": "https://apph5.baimokeji.cn",
        "api_encryption_enabled": True,
        "oss_endpoint_config_url": "https://v06xlyjw.oss-cn-beijing.aliyuncs.com/logo.png",
        "endpoint_fallback_enabled": True,
    },
    "STORE": {
        "name": "store",
        "api_base_url": "https://gateway.3ts.xin",
        "socket_host": "blows.3ts.xin",
        "file_base_url": "https://3ts.xin",
        "file_host": "3ts.xin",
        "h5_base_url": "https://apph5.baimokeji.cn",
        "api_encryption_enabled": True,
        "oss_endpoint_config_url": "https://v06xlyjw.oss-cn-beijing.aliyuncs.com/logo.png",
        "endpoint_fallback_enabled": True,
    },
}


def _require_lief():
    try:
        import lief  # type: ignore
        return lief
    except ImportError as exc:
        raise RuntimeError(
            "未安装 Python 依赖 lief，请先执行一次：pip install lief"
        ) from exc


def _detect_local_frida_version() -> str:
    try:
        import frida  # type: ignore
        ver = str(getattr(frida, "__version__", "")).strip()
        if ver:
            return ver
    except Exception:
        pass
    return "16.5.9"


def ensure_frida_gadget_so(frida_version: str, abi: str = "arm64-v8a") -> Path:
    """确保本地缓存存在匹配版本与架构的 libfrida-gadget.so：优先缓存 -> 其次内置离线包 -> 最后多源在线下载。"""
    frida_arch = ABI_TO_FRIDA_ARCH.get(abi)
    if not frida_arch:
        raise ValueError(f"不支持的 Android ABI: {abi}")

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    so_name = f"frida-gadget-{frida_version}-android-{frida_arch}.so"
    cached_so = CACHE_DIR / so_name
    if cached_so.is_file() and cached_so.stat().st_size > 5_000_000:
        print(f"✅ 命中本地 Gadget 缓存: {cached_so}")
        return cached_so

    # 1. 优先读取随打包软件内置的离线 Gadget（国内无代理/离线环境免下载直接秒解压）
    bundled_dir = PROJECT_ROOT / "bin" / "frida-gadget"
    bundled_so = bundled_dir / so_name
    if bundled_so.is_file() and bundled_so.stat().st_size > 5_000_000:
        print(f"✅ 命中软件内置离线 Gadget: {bundled_so}")
        return bundled_so
    bundled_xz = bundled_dir / f"{so_name}.xz"
    if bundled_xz.is_file() and bundled_xz.stat().st_size > 1_000_000:
        print(f"📦 命中软件内置离线 Gadget 压缩包，正在本地解压: {bundled_xz.name} ...")
        raw_so = lzma.decompress(bundled_xz.read_bytes())
        if len(raw_so) <= 5_000_000 or not raw_so.startswith(b"\x7fELF"):
            raise RuntimeError(f"内置离线 Gadget 校验失败（文件损坏）: {bundled_xz}")
        tmp_path = cached_so.with_suffix(".tmp")
        tmp_path.write_bytes(raw_so)
        tmp_path.replace(cached_so)
        print(f"✅ 内置离线 Gadget 解压就绪: {cached_so} ({len(raw_so) / (1024 * 1024):.1f} MB)")
        return cached_so

    # 2. 未命中内置包（如冷门 ABI 或自定义版本）时走在线下载，并支持国内 GitHub 镜像回退
    official_url = (
        f"https://github.com/frida/frida/releases/download/"
        f"{frida_version}/{so_name}.xz"
    )
    download_urls = (
        official_url,
        f"https://gh-proxy.com/{official_url}",
        f"https://ghfast.top/{official_url}",
    )
    last_err: Optional[Exception] = None
    for idx, url in enumerate(download_urls, start=1):
        try:
            print(f"⬇️ [{idx}/{len(download_urls)}] 正在下载匹配本机 Frida {frida_version} ({frida_arch}) 的 Gadget 库...")
            print(f"   URL: {url}")
            resp = requests.get(url, timeout=(10, 60), stream=True)
            resp.raise_for_status()
            raw_so = lzma.decompress(resp.content)
            if len(raw_so) <= 5_000_000 or not raw_so.startswith(b"\x7fELF"):
                raise ValueError("解压后的内容不是有效的 Android ELF 动态库")
            tmp_path = cached_so.with_suffix(".tmp")
            tmp_path.write_bytes(raw_so)
            tmp_path.replace(cached_so)
            print(f"✅ 下载并解压完成: {cached_so} ({len(raw_so) / (1024 * 1024):.1f} MB)")
            return cached_so
        except Exception as exc:
            last_err = exc
            print(f"⚠️ 当前源下载失败，尝试切换下一镜像源: {exc}")

    raise RuntimeError(
        f"下载 Frida Gadget ({so_name}.xz) 失败，所有源均不可达: {last_err}\n"
        f"💡 可手动下载 {official_url} 解压后放至 {cached_so}"
    )


def _find_android_build_tool(tool_base: str) -> Optional[str]:
    """优先从内置 bin/build-tools，其次 PATH 与本机 Android SDK 定位 zipalign / apksigner / aapt2。"""
    ext_candidates = (f"{tool_base}.exe", f"{tool_base}.bat", tool_base) if sys.platform == "win32" else (tool_base,)

    # 1. 优先复用随打包软件内置的 build-tools（macOS .app / Windows 安装包开箱即用，免装 Android SDK）
    for bundled_dir in (
        PROJECT_ROOT / "bin" / "build-tools",
        PROJECT_ROOT / "bin",
    ):
        if bundled_dir.is_dir():
            for name in ext_candidates:
                cand = bundled_dir / name
                if cand.is_file():
                    return str(cand)

    # 2. 检索当前 PATH
    for name in ext_candidates:
        found = shutil.which(name)
        if found:
            return found

    # 3. 检索本机 Android SDK build-tools（含 macOS Android Studio / Homebrew 与 Windows 常见目录）
    sdk_roots = [
        os.environ.get("ANDROID_HOME", ""),
        os.environ.get("ANDROID_SDK_ROOT", ""),
        os.path.expanduser("~/AppData/Local/Android/Sdk"),
        os.path.expanduser("~/Library/Android/sdk"),
        "/opt/homebrew/share/android-sdk",
        "/opt/homebrew/share/android-commandlinetools",
        "/usr/local/share/android-sdk",
        "D:/data/Android/android-sdk",
    ]
    for root in sdk_roots:
        if not root or not os.path.isdir(root):
            continue
        for name in ext_candidates:
            hits = sorted(glob.glob(os.path.join(root, "build-tools", "*", name)))
            if hits:
                return hits[-1]
    return None


def _find_java_home() -> Optional[str]:
    """定位可用的真实 JDK 根目录（优先环境变量与便携 ~/.local/jdk，规避 macOS /usr/bin/java 占位桩）。"""
    java_bin = "java.exe" if sys.platform == "win32" else "java"

    def _is_valid(home: str) -> bool:
        return bool(home) and os.path.isfile(os.path.join(home, "bin", java_bin))

    candidates: List[str] = []
    for env_k in ("JAVA_HOME", "JDK_HOME"):
        jh = os.environ.get(env_k, "").strip()
        if jh:
            candidates.append(jh)
    # 兼容软件「一键装环境」落盘的便携 Java 17 JDK
    candidates.append(os.path.expanduser(os.path.join("~", ".local", "jdk")))
    candidates.append(os.path.expanduser(os.path.join("~", ".local", "jdk", "Contents", "Home")))

    if sys.platform == "darwin":
        for pat in (
            "/opt/homebrew/opt/openjdk*/libexec/openjdk.jdk/Contents/Home",
            "/usr/local/opt/openjdk*/libexec/openjdk.jdk/Contents/Home",
            "/Library/Java/JavaVirtualMachines/*/Contents/Home",
        ):
            candidates.extend(sorted(glob.glob(pat), reverse=True))

    for cand in candidates:
        if _is_valid(cand):
            return os.path.abspath(cand)

    if sys.platform == "darwin" and os.path.isfile("/usr/libexec/java_home"):
        try:
            r = subprocess.run(
                ["/usr/libexec/java_home"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=5,
            )
            mac_home = (r.stdout or "").strip()
            if r.returncode == 0 and _is_valid(mac_home):
                return os.path.abspath(mac_home)
        except Exception:
            pass
    return None


def _build_java_env() -> Dict[str, str]:
    """为 apksigner 构造带真实 JAVA_HOME 与 JDK/bin 前置 PATH 的运行环境（兼容 macOS GUI 无 ~/.zshrc 场景）。"""
    env = os.environ.copy()
    java_home = _find_java_home()
    if java_home:
        env["JAVA_HOME"] = java_home
        jdk_bin = os.path.join(java_home, "bin")
        old_path = env.get("PATH", "")
        env["PATH"] = f"{jdk_bin}{os.pathsep}{old_path}" if old_path else jdk_bin
    return env


def _find_keytool() -> Optional[str]:
    bin_name = "keytool.exe" if sys.platform == "win32" else "keytool"
    java_home = _find_java_home()
    if java_home:
        cand = os.path.join(java_home, "bin", bin_name)
        if os.path.isfile(cand):
            return cand
    found = shutil.which("keytool")
    # macOS 系统自带 /usr/bin/keytool 占位桩在无真实 JDK 时会弹窗/报错，仅放行真实路径
    if found and not (sys.platform == "darwin" and os.path.abspath(found) == "/usr/bin/keytool"):
        return found
    return None


def _ensure_debug_keystore() -> Tuple[Path, str, str]:
    """确保本地存在可用于重签名测试包的调试 Keystore。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ks_path = CACHE_DIR / "santiao_gadget_debug.keystore"
    alias = "santiao_gadget"
    store_pass = "android123"
    if ks_path.is_file():
        return ks_path, alias, store_pass

    keytool = _find_keytool()
    if not keytool:
        raise RuntimeError(
            "未找到可用的 Java JDK (keytool)，请在软件「移动端测试 → 一键装环境」安装便携 Java 17 JDK，或配置 JAVA_HOME。"
        )

    cmd = [
        keytool, "-genkeypair", "-v",
        "-keystore", str(ks_path),
        "-alias", alias,
        "-keyalg", "RSA",
        "-keysize", "2048",
        "-validity", "10000",
        "-storepass", store_pass,
        "-keypass", store_pass,
        "-dname", "CN=SantiaoQA, OU=QA, O=Santiao, L=Beijing, S=Beijing, C=CN",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=30)
    if res.returncode != 0 or not ks_path.is_file():
        raise RuntimeError(f"生成调试签名证书失败: {res.stderr or res.stdout}")
    print(f"🔑 已生成本地调试签名证书: {ks_path}")
    return ks_path, alias, store_pass


def pull_apk_from_device(device_id: str, package_name: str, dest_dir: Path) -> Path:
    """从在线 Android 真机提取已安装应用的 base.apk。"""
    res = subprocess.run(
        ["adb", "-s", device_id, "shell", "pm", "path", package_name],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=10,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(f"设备 {device_id} 未找到已安装应用 {package_name}: {res.stderr}")

    apk_paths = [
        ln.replace("package:", "", 1).strip()
        for ln in res.stdout.splitlines()
        if ln.strip().startswith("package:")
    ]
    if not apk_paths:
        raise RuntimeError(f"无法解析设备 {device_id} 上 {package_name} 的 APK 路径")

    # 优先选 base.apk（Split APK 场景若含多包则同时提示）
    remote_apk = next((p for p in apk_paths if p.endswith("base.apk")), apk_paths[0])
    if len(apk_paths) > 1:
        print(f"⚠️ 检测到该应用为 Split APK（共 {len(apk_paths)} 个分包），将优先提取主包: {remote_apk}")

    local_apk = dest_dir / f"{package_name}_{device_id.replace(':', '_')}_orig.apk"
    print(f"📱 正在从设备 {device_id} 拉取 APK: {remote_apk} ...")
    pull_res = subprocess.run(
        ["adb", "-s", device_id, "pull", remote_apk, str(local_apk)],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=120,
    )
    if pull_res.returncode != 0 or not local_apk.is_file():
        raise RuntimeError(f"ADB 拉取 APK 失败: {pull_res.stderr or pull_res.stdout}")
    print(f"✅ 已拉取原始 APK: {local_apk} ({local_apk.stat().st_size / (1024 * 1024):.1f} MB)")
    return local_apk


def pick_target_so(so_names: List[str], explicit_so: str = "") -> str:
    """挑选注入目标原生 .so：优先用户显式指定，其次命中常见必加载基础库，最后取首项。"""
    if not so_names:
        raise RuntimeError("目标 APK 的对应 ABI 目录下未包含任何 .so 原生库，无法通过 ELF 依赖注入。")
    if explicit_so:
        if explicit_so in so_names:
            return explicit_so
        raise ValueError(f"未在 APK 中找到指定的 .so: {explicit_so}；可选列表: {', '.join(so_names[:15])}")

    lower_map = {name.lower(): name for name in so_names}
    for cand in PREFERRED_HOST_SO_CANDIDATES:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    return so_names[0]


def _inspect_apk_capabilities(apk_path: Path) -> Dict[str, object]:
    """离线体检 APK 能力：判断是否开启 debuggable、是否内置切环境模块及默认内置域名。"""
    caps: Dict[str, object] = {
        "debuggable": None,
        "supports_switch_env": False,
        "api_base_url": "",
        "socket_host": "",
    }
    try:
        with zipfile.ZipFile(apk_path, "r") as zf:
            for name in zf.namelist():
                if name.endswith(".dex"):
                    dex_bytes = zf.read(name)
                    if b"com/bm/santiaotalk/environment/DebugEnvironment" in dex_bytes:
                        caps["supports_switch_env"] = True
                        break
    except Exception:
        pass

    aapt2 = _find_android_build_tool("aapt2")
    if not aapt2:
        return caps

    try:
        badging = subprocess.run(
            [aapt2, "dump", "badging", str(apk_path)],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=15,
        )
        if badging.returncode == 0:
            caps["debuggable"] = "application-debuggable" in (badging.stdout or "")
    except Exception:
        pass

    try:
        xmltree = subprocess.run(
            [aapt2, "dump", "xmltree", str(apk_path), "--file", "AndroidManifest.xml"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=15,
        )
        if xmltree.returncode == 0:
            lines = (xmltree.stdout or "").splitlines()
            meta_targets = {
                "com.santiao.domain.api_base_url": "api_base_url",
                "com.santiao.domain.socket_host": "socket_host",
            }
            for idx, line in enumerate(lines):
                for meta_key, cap_key in meta_targets.items():
                    if f'"{meta_key}"' in line and not caps[cap_key]:
                        for look_ahead in lines[idx + 1 : idx + 4]:
                            if "android:value" in look_ahead:
                                m = re.search(r'="([^"]+)"', look_ahead)
                                if m:
                                    caps[cap_key] = m.group(1)
                                break
    except Exception:
        pass

    return caps


def patch_apk_with_gadget(
    input_apk: Path,
    output_apk: Path,
    *,
    abi: str = "arm64-v8a",
    target_so_name: str = "",
    gadget_port: int = DEFAULT_GADGET_PORT,
    frida_version: str = "",
) -> Path:
    """执行完整免 Root Frida Gadget 注入、对齐与 V2/V3 签名，返回最终可安装 APK 路径。"""
    lief = _require_lief()
    if not input_apk.is_file():
        raise FileNotFoundError(f"未找到输入 APK: {input_apk}")

    ver = frida_version.strip() or _detect_local_frida_version()
    gadget_so_src = ensure_frida_gadget_so(ver, abi=abi)
    zipalign = _find_android_build_tool("zipalign")
    apksigner = _find_android_build_tool("apksigner")
    if not zipalign or not apksigner:
        raise RuntimeError(
            f"未找到 Android SDK 构建工具 (zipalign={zipalign}, apksigner={apksigner})，"
            "请确认已安装 Android SDK build-tools。"
        )
    ks_path, ks_alias, ks_pass = _ensure_debug_keystore()

    lib_prefix = f"lib/{abi}/"
    gadget_config = {
        "interaction": {
            "type": "listen",
            "address": "127.0.0.1",
            "port": int(gadget_port),
            "on_port_conflict": "fail",
            "on_load": "resume",
        }
    }
    gadget_config_bytes = json.dumps(gadget_config, indent=2).encode("utf-8")

    with tempfile.TemporaryDirectory(prefix="st_gadget_patch_") as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(input_apk, "r") as zin:
            so_entries = [
                info.filename[len(lib_prefix):]
                for info in zin.infolist()
                if info.filename.startswith(lib_prefix)
                and info.filename.endswith(".so")
                and "/" not in info.filename[len(lib_prefix):]
                and not info.filename.endswith("libfrida-gadget.so")
                and not info.filename.endswith("libfrida-gadget.config.so")
            ]
            chosen_so = pick_target_so(so_entries, explicit_so=target_so_name)
            host_so_entry = f"{lib_prefix}{chosen_so}"
            print(f"🎯 选中注入宿主原生库: {host_so_entry} (共发现 {len(so_entries)} 个 {abi} 原生库)")

            # 1. 提取宿主 .so 并用 lief 注入 DT_NEEDED: libfrida-gadget.so（已含依赖则无损保留原字节）
            orig_so_path = tmp_dir / chosen_so
            patched_so_path = tmp_dir / f"patched_{chosen_so}"
            orig_so_bytes = zin.read(host_so_entry)
            orig_so_path.write_bytes(orig_so_bytes)

            elf = lief.parse(str(orig_so_path))
            if elf is None:
                raise RuntimeError(f"lief 解析 ELF 失败: {chosen_so}")
            if elf.has_library("libfrida-gadget.so"):
                print(f"♻️ 宿主库 {chosen_so} 已含 libfrida-gadget.so 依赖，跳过二次改写 ELF（仅原地替换新版 Gadget）")
                patched_so_bytes = orig_so_bytes
            else:
                elf.add_library("libfrida-gadget.so")
                elf.write(str(patched_so_path))
                patched_so_bytes = patched_so_path.read_bytes()

            # 2. 重打包未签名 APK（剔除旧签名文件；所有 .so 强制 ZIP_STORED 兼容 Android 11+）
            unsigned_apk = tmp_dir / "unsigned.apk"
            with zipfile.ZipFile(unsigned_apk, "w") as zout:
                for info in zin.infolist():
                    fname = info.filename
                    if fname.startswith("META-INF/") and (
                        fname.endswith(".SF")
                        or fname.endswith(".RSA")
                        or fname.endswith(".DSA")
                        or fname.endswith(".EC")
                        or fname == "META-INF/MANIFEST.MF"
                    ):
                        continue
                    if fname in (f"{lib_prefix}libfrida-gadget.so", f"{lib_prefix}libfrida-gadget.config.so"):
                        continue

                    data = patched_so_bytes if fname == host_so_entry else zin.read(fname)
                    new_info = zipfile.ZipInfo(filename=fname, date_time=info.date_time)
                    new_info.external_attr = info.external_attr
                    if fname.startswith("lib/") and fname.endswith(".so"):
                        new_info.compress_type = zipfile.ZIP_STORED
                    else:
                        new_info.compress_type = info.compress_type
                    zout.writestr(new_info, data)

                # 写入 libfrida-gadget.so 与 libfrida-gadget.config.so（强制 ZIP_STORED 未压缩）
                for extra_name, extra_bytes in (
                    (f"{lib_prefix}libfrida-gadget.so", gadget_so_src.read_bytes()),
                    (f"{lib_prefix}libfrida-gadget.config.so", gadget_config_bytes),
                ):
                    zinfo = zipfile.ZipInfo(filename=extra_name)
                    zinfo.compress_type = zipfile.ZIP_STORED
                    zout.writestr(zinfo, extra_bytes)

        # 3. zipalign -p 4 页对齐（Android 11+ 未压缩 .so 强制要求）
        aligned_apk = tmp_dir / "aligned.apk"
        align_res = subprocess.run(
            [zipalign, "-p", "-f", "4", str(unsigned_apk), str(aligned_apk)],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
        )
        if align_res.returncode != 0 or not aligned_apk.is_file():
            raise RuntimeError(f"zipalign 失败: {align_res.stderr or align_res.stdout}")

        # 4. apksigner V1/V2/V3/V4 签名
        #    Windows 下优先直接以 java.exe -jar lib/apksigner.jar 执行（shell=False），
        #    彻底规避含空格/中文安装路径触发 cmd.exe 剥除首尾引号报错
        output_apk.parent.mkdir(parents=True, exist_ok=True)
        sign_tail = [
            "sign",
            "--ks", str(ks_path),
            "--ks-key-alias", ks_alias,
            "--ks-pass", f"pass:{ks_pass}",
            "--key-pass", f"pass:{ks_pass}",
            "--out", str(output_apk),
            str(aligned_apk),
        ]
        sign_env = _build_java_env()
        use_shell = False
        sign_cmd = [apksigner, *sign_tail]
        if sys.platform == "win32" and apksigner.lower().endswith(".bat"):
            apksigner_jar = Path(apksigner).resolve().parent / "lib" / "apksigner.jar"
            java_home = _find_java_home()
            java_exe = (
                os.path.join(java_home, "bin", "java.exe")
                if java_home
                else (shutil.which("java.exe") or shutil.which("java"))
            )
            if apksigner_jar.is_file() and java_exe and os.path.isfile(java_exe):
                sign_cmd = [java_exe, "-jar", str(apksigner_jar), *sign_tail]
            else:
                use_shell = True

        sign_res = subprocess.run(
            sign_cmd,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
            env=sign_env,
            shell=use_shell,
        )
        if sign_res.returncode != 0 or not output_apk.is_file():
            err_detail = (sign_res.stderr or sign_res.stdout or "").strip()
            if any(k in err_detail for k in ("Unable to locate a Java Runtime", "java: command not found", "JAVA_HOME")):
                err_detail += "\n💡 未检测到可用 Java 运行时，请在软件「移动端测试 → 一键装环境」安装便携 Java 17 JDK 后重试。"
            raise RuntimeError(f"apksigner 签名失败: {err_detail}")

    apk_caps = _inspect_apk_capabilities(output_apk)
    debuggable = apk_caps.get("debuggable")
    supports_switch_env = bool(apk_caps.get("supports_switch_env"))
    api_base_url = str(apk_caps.get("api_base_url") or "")
    socket_host = str(apk_caps.get("socket_host") or "")

    print("\n" + "=" * 72)
    print("🎉 免 Root Frida Gadget 测试包生成成功！")
    print(f"📦 输出 APK : {output_apk}")
    print(f"🧩 注入目标 : {lib_prefix}{chosen_so} -> libfrida-gadget.so (Frida {ver})")
    print(f"🔌 监听端口 : 127.0.0.1:{gadget_port} (on_load=resume，正常启动不卡白屏)")
    if supports_switch_env and debuggable is not False:
        print("🧪 包类型   : Debug 可切环境包（支持 --switch-env 切测试/灰度/正式 + 免 Root run-as 实时取库）")
    elif not supports_switch_env and debuggable is False:
        print("🧪 包类型   : Release 单环境包（固定单一环境，不支持 --switch-env 切环境与 run-as 实时取库）")
    else:
        dbg_text = "开启" if debuggable else ("关闭" if debuggable is False else "未知")
        env_text = "支持" if supports_switch_env else "不支持"
        print(f"🧪 包类型   : debuggable={dbg_text} | --switch-env={env_text}")
    if api_base_url or socket_host:
        print(f"🌐 内置环境 : API={api_base_url or '未知'} | Socket={socket_host or '未知'}")
    print("💡 安装提示 : 首次请先卸载原签名版本，再执行 adb install 安装此包，打开登录即可直连压测。")
    print("=" * 72)
    return output_apk


def _pick_free_local_port() -> int:
    """分配本机空闲 TCP 端口用于 ADB forward。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _kill_conflicting_frida_server(device_id: str) -> bool:
    """清理设备上可能霸占 27042 端口的残留非 Root frida-server 进程。"""
    try:
        ps_res = subprocess.run(
            ["adb", "-s", device_id, "shell", "ps -A"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=5,
        )
        pids: List[str] = []
        for line in (ps_res.stdout or "").splitlines():
            if "frida-server" in line:
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    pids.append(parts[1])
        if not pids:
            return False
        kill_cmd = f"pkill -9 -f frida-server 2>/dev/null; kill -9 {' '.join(pids)} 2>/dev/null || true"
        subprocess.run(
            ["adb", "-s", device_id, "shell", kill_cmd],
            capture_output=True,
            timeout=5,
        )
        time.sleep(0.4)
        return True
    except Exception:
        return False


def _restart_app(device_id: str, package: str, wait_sec: float = 2.5) -> None:
    """强制停止并重新拉起目标应用。"""
    subprocess.run(
        ["adb", "-s", device_id, "shell", "am", "force-stop", package],
        capture_output=True,
        timeout=10,
    )
    time.sleep(0.6)
    subprocess.run(
        [
            "adb", "-s", device_id, "shell",
            "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1",
        ],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=15,
    )
    if wait_sec > 0:
        time.sleep(wait_sec)


def _ensure_app_running(device_id: str, package: str) -> None:
    """若目标应用未运行，先通过 monkey 拉起以便 Frida Gadget 就绪。"""
    pid_res = subprocess.run(
        ["adb", "-s", device_id, "shell", "pidof", package],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=10,
    )
    if pid_res.returncode == 0 and (pid_res.stdout or "").strip():
        return
    print(f"🚀 设备 {device_id} 上 {package} 尚未启动，正在拉起应用 ...")
    subprocess.run(
        [
            "adb", "-s", device_id, "shell",
            "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1",
        ],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=15,
    )
    time.sleep(2.5)


def _build_env_prefs_xml(preset: Dict[str, object]) -> str:
    """生成与 Android SharedPreferences (DebugEnvironmentStore) 格式完全一致的 XML。"""
    lines = [
        "<?xml version='1.0' encoding='utf-8' standalone='yes' ?>",
        "<map>",
    ]
    for key, val in preset.items():
        if isinstance(val, bool):
            bool_str = "true" if val else "false"
            lines.append(f'    <boolean name="{xml_escape(key)}" value="{bool_str}" />')
        else:
            lines.append(f'    <string name="{xml_escape(key)}">{xml_escape(str(val))}</string>')
    lines.append("</map>\n")
    return "\n".join(lines)


def _switch_environment_via_run_as(
    device_id: str,
    enum_name: str,
    package: str = DEFAULT_PACKAGE,
    restart_app: bool = True,
) -> Optional[Dict[str, object]]:
    """优先通过 debuggable 包的 adb shell run-as 直接写入官方 SharedPreferences（免 Frida、0 闪退）。

    若目标包不支持 run-as（非 debuggable 包），返回 None 以便上层降级走 Frida Gadget。
    """
    preset = ENVIRONMENT_PRESETS[enum_name]
    probe = subprocess.run(
        ["adb", "-s", device_id, "shell", f"run-as {package} id"],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=8,
    )
    if probe.returncode != 0 or "uid=" not in (probe.stdout or ""):
        return None

    # 写入前先停止进程，避免旧进程退出时把内存中的旧 SharedPreferences 回写覆盖
    subprocess.run(
        ["adb", "-s", device_id, "shell", "am", "force-stop", package],
        capture_output=True,
        timeout=10,
    )
    time.sleep(0.4)

    xml_text = _build_env_prefs_xml(preset)
    xml_b64 = base64.b64encode(xml_text.encode("utf-8")).decode("ascii")
    write_cmd = (
        f"run-as {package} sh -c '"
        f"mkdir -p shared_prefs && "
        f"printf \"%s\" \"{xml_b64}\" | base64 -d > shared_prefs/{ENV_PREFS_FILENAME} && "
        f"cat shared_prefs/{ENV_PREFS_FILENAME}'"
    )
    res = subprocess.run(
        ["adb", "-s", device_id, "shell", write_cmd],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=10,
    )
    out = res.stdout or ""
    expected_name_tag = f'<string name="name">{preset["name"]}</string>'
    expected_url_tag = f'<string name="api_base_url">{preset["api_base_url"]}</string>'
    if res.returncode != 0 or expected_name_tag not in out or expected_url_tag not in out:
        raise RuntimeError(f"run-as 写入 {ENV_PREFS_FILENAME} 校验失败: {(res.stderr or out).strip()}")

    if restart_app:
        print(f"🔄 正在启动 {package} 加载 {enum_name} 环境 ...")
        subprocess.run(
            [
                "adb", "-s", device_id, "shell",
                "monkey", "-p", package, "-c", "android.intent.category.LAUNCHER", "1",
            ],
            capture_output=True,
            timeout=15,
        )

    result: Dict[str, object] = {
        "ok": True,
        "mode": "run-as",
        "enum_name": enum_name,
        "wire_name": preset["name"],
        "api_base_url": preset["api_base_url"],
        "socket_host": preset["socket_host"],
    }
    print("\n" + "=" * 72)
    print(f"✅ 已通过 run-as 持久化切换至 {enum_name} ({preset['name']}) 并重启应用！")
    print(f"🌐 API 地址  : {preset['api_base_url']}")
    print(f"🔌 Socket 域名: {preset['socket_host']}")
    print(f"📄 配置文件  : shared_prefs/{ENV_PREFS_FILENAME}")
    print(f"💡 现在可直接在手机上登录 {enum_name} ({preset['name']}) 环境对应账号。")
    print("=" * 72)
    return result


def _wrap_java_bridge_if_needed(js_code: str) -> str:
    """自适应 Frida 16/17 组装脚本：Frida 17 起自动拼入 frida_tools 内置 bridges/java.js。"""
    ver_str = _detect_local_frida_version()
    try:
        major_ver = int(ver_str.split(".")[0])
    except Exception:
        major_ver = 16
    if major_ver < 17:
        return js_code

    try:
        import frida_tools  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            f"当前 Frida 为 {ver_str} (17+)，需要配套 frida-tools 提供 Java Bridge，请执行: pip install -U frida-tools"
        ) from exc

    java_js_file = Path(frida_tools.__file__).parent / "bridges" / "java.js"
    if not java_js_file.is_file():
        raise FileNotFoundError(
            f"未找到 Frida 17 Java Bridge 文件: {java_js_file}，请升级 frida-tools: pip install -U frida-tools"
        )
    java_core = java_js_file.read_text(encoding="utf-8")
    return f"{java_core}\n;\n(function(Java) {{\n{js_code}\n}})(bridge);"


@contextmanager
def _open_gadget_session(
    device_id: str,
    package: str = DEFAULT_PACKAGE,
    gadget_port: int = DEFAULT_GADGET_PORT,
):
    """建立免 Root Frida Gadget 会话（自动清理残留 frida-server、建端口转发并在退出时安全释放）。"""
    try:
        import frida  # type: ignore
    except ImportError as exc:
        raise RuntimeError("未安装 Python 依赖 frida，请先安装 frida。") from exc

    if _kill_conflicting_frida_server(device_id):
        print(
            f"🧹 检测到设备 {device_id} 上有残留的 frida-server 占用 {gadget_port} 端口，"
            f"已清理并正在重启 {package} 让内置 Frida Gadget 重新绑定端口 ..."
        )
        _restart_app(device_id, package, wait_sec=3.0)
    else:
        _ensure_app_running(device_id, package)

    local_port = _pick_free_local_port()
    fwd = subprocess.run(
        ["adb", "-s", device_id, "forward", f"tcp:{local_port}", f"tcp:{gadget_port}"],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=10,
    )
    if fwd.returncode != 0:
        raise RuntimeError(f"ADB 端口转发失败: {(fwd.stderr or fwd.stdout).strip()}")

    detached_events: List[str] = []
    session = None
    try:
        print(f"🔌 正在连接设备 {device_id} 的 Frida Gadget (127.0.0.1:{local_port} -> :{gadget_port}) ...")
        remote_dev = frida.get_device_manager().add_remote_device(f"127.0.0.1:{local_port}")
        try:
            session = remote_dev.attach("Gadget")
        except Exception as first_err:
            time.sleep(1.5)
            try:
                session = remote_dev.attach("Gadget")
            except Exception as retry_err:
                raise RuntimeError(
                    f"连接设备 {device_id} 端口 {gadget_port} 上的 Frida Gadget 失败: {retry_err}。"
                    "请确认手机已安装注包后的 APK 且处于前台。"
                ) from first_err
        session.on("detached", lambda reason, crash=None: detached_events.append(f"reason={reason}, crash={crash}"))
        yield session, detached_events
    finally:
        if session is not None:
            try:
                session.detach()
            except Exception:
                pass
        try:
            subprocess.run(
                ["adb", "-s", device_id, "forward", "--remove", f"tcp:{local_port}"],
                capture_output=True,
                timeout=5,
            )
        except Exception:
            pass


def diagnose_gadget_on_device(
    device_id: str,
    package: str = DEFAULT_PACKAGE,
    gadget_port: int = DEFAULT_GADGET_PORT,
) -> Dict[str, object]:
    """诊断免 Root 真机 Android 版本、Frida Gadget 连通性与 Java.perform 可用性。"""
    def _getprop(prop: str) -> str:
        r = subprocess.run(
            ["adb", "-s", device_id, "shell", "getprop", prop],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=5,
        )
        return (r.stdout or "").strip()

    android_rel = _getprop("ro.build.version.release")
    android_sdk = _getprop("ro.build.version.sdk")
    model = _getprop("ro.product.model")
    local_frida_ver = _detect_local_frida_version()

    print("=" * 72)
    print(f"🩺 真机 Gadget 通道诊断 | 设备: {device_id} ({model})")
    print(f"📱 Android 版本: Android {android_rel or '未知'} (API {android_sdk or '未知'}) | 本机 Frida: {local_frida_ver}")
    print("=" * 72)

    script_messages: List[str] = []
    info: Dict[str, object] = {
        "android_release": android_rel,
        "android_sdk": android_sdk,
        "local_frida": local_frida_ver,
        "gadget_attached": False,
        "js_ping_ok": False,
        "java_perform_ok": False,
    }

    js_diag = """
rpc.exports = {
    ping: function() {
        return { pid: Process.id, arch: Process.arch, javaAvailable: (typeof Java !== 'undefined' && Java.available) };
    },
    testJava: function() {
        return new Promise(function(resolve) {
            Java.perform(function() {
                try {
                    var BuildVer = Java.use('android.os.Build$VERSION');
                    resolve({ ok: true, release: String(BuildVer.RELEASE.value), sdkInt: Number(BuildVer.SDK_INT.value) });
                } catch (e) {
                    resolve({ ok: false, error: String(e) });
                }
            });
        });
    }
};
"""
    with _open_gadget_session(device_id, package=package, gadget_port=gadget_port) as (session, detached_events):
        info["gadget_attached"] = True
        print("✅ [1/3] Frida Gadget TCP 附着成功")
        script = session.create_script(_wrap_java_bridge_if_needed(js_diag))
        script.on("message", lambda msg, _data: script_messages.append(str(msg)))
        try:
            script.load()
            ping_res = script.exports_sync.ping()
            info["js_ping_ok"] = True
            info["ping"] = ping_res
            print(f"✅ [2/3] 纯 JS RPC 正常: {ping_res}")

            try:
                java_res = script.exports_sync.test_java()
                info["java_perform_ok"] = bool(isinstance(java_res, dict) and java_res.get("ok"))
                info["java"] = java_res
                print(f"✅ [3/3] Java.perform 正常: {java_res}")
            except Exception as java_err:
                info["java_error"] = str(java_err)
                print(f"❌ [3/3] Java.perform 失败: {java_err}")
                if detached_events:
                    print(f"🔎 会话断开详情: {'; '.join(detached_events)}")
                if script_messages:
                    print(f"🔎 脚本消息日志: {'; '.join(script_messages)}")
                if android_sdk.isdigit() and int(android_sdk) >= 35:
                    print(
                        "💡 诊断结论: 你的真机为 Android 15/16/17+ (API >= 35)，"
                        f"而当前 Frida/Gadget 为 {local_frida_ver}，其 Java Bridge 在新版 ART 上触发了进程崩溃。\n"
                        "   建议升级本机 frida 至最新 Frida 17+ 后重新原地替换注包即可解决。"
                    )
        finally:
            try:
                script.unload()
            except Exception:
                pass
    return info


def switch_environment_via_gadget(
    device_id: str,
    env_name: str,
    package: str = DEFAULT_PACKAGE,
    gadget_port: int = DEFAULT_GADGET_PORT,
    restart_app: bool = True,
) -> Dict[str, object]:
    """持久化切换三条 IM 业务环境：优先走 debuggable run-as 直写官方 XML，不支持时回退 Frida Gadget。"""
    enum_name = ENV_ALIAS_TO_ENUM.get((env_name or "").strip().lower())
    if not enum_name:
        valid = ", ".join(sorted(ENV_ALIAS_TO_ENUM.keys()))
        raise ValueError(f"不支持的环境名 '{env_name}'，可选值: {valid}")

    # 优先路线：debuggable 包直接通过 run-as 写入 shared_prefs/santiao_environment.xml（0.2s、免 Frida、0 闪退）
    run_as_res = _switch_environment_via_run_as(
        device_id=device_id,
        enum_name=enum_name,
        package=package,
        restart_app=restart_app,
    )
    if run_as_res is not None:
        return run_as_res

    js_code = """
rpc.exports = {
    switchEnv: function(enumName) {
        return new Promise(function(resolve) {
            Java.perform(function() {
                try {
                    var ActivityThread = Java.use('android.app.ActivityThread');
                    var app = ActivityThread.currentApplication();
                    var context = app ? app.getApplicationContext() : null;
                    if (!context) {
                        resolve({ ok: false, error: 'ApplicationContext 尚未就绪，请等待 App 启动完成重试' });
                        return;
                    }
                    var DebugEnvironment = Java.use('com.bm.santiaotalk.environment.DebugEnvironment');
                    var DebugEnvironmentStore = Java.use('com.bm.santiaotalk.environment.DebugEnvironmentStore');
                    var store = DebugEnvironmentStore.INSTANCE.value;
                    var beforeName = String(store.currentName(context));
                    var target = DebugEnvironment.valueOf(enumName);
                    var wireName = String(target.getWireName());
                    var config = target.getConfig();
                    var ok = Boolean(store.write(context, wireName, config));
                    var afterName = String(store.currentName(context));
                    resolve({
                        ok: ok,
                        enum_name: enumName,
                        wire_name: wireName,
                        before: beforeName,
                        after: afterName,
                        config: String(config)
                    });
                } catch (err) {
                    resolve({ ok: false, error: String(err) });
                }
            });
        });
    }
};
"""
    script_errors: List[str] = []
    with _open_gadget_session(device_id, package=package, gadget_port=gadget_port) as (session, detached_reasons):
        script = session.create_script(_wrap_java_bridge_if_needed(js_code))
        script.on("message", lambda msg, _data: script_errors.append(str(msg)))
        try:
            script.load()
            result = script.exports_sync.switch_env(enum_name)
        except Exception as rpc_err:
            detail_parts = []
            if detached_reasons:
                detail_parts.append(f"会话断开({'; '.join(detached_reasons)})")
            if script_errors:
                detail_parts.append(f"脚本日志({'; '.join(script_errors)})")
            extra = f" | {' / '.join(detail_parts)}" if detail_parts else ""
            raise RuntimeError(f"Frida Gadget 切环境调用中断: {rpc_err}{extra}") from rpc_err
        finally:
            try:
                script.unload()
            except Exception:
                pass

    if not isinstance(result, dict) or not result.get("ok"):
        err_msg = str(result.get("error") if isinstance(result, dict) else result)
        if "ClassNotFoundException" in err_msg and "DebugEnvironment" in err_msg:
            raise RuntimeError(
                f"无法切换至 {enum_name}：当前手机安装的是 Release 单环境包"
                "（编译时已裁剪 DebugEnvironment 切环境模块，且未开启 debuggable）。\n"
                "💡 解决方法：\n"
                "   1) 若需一个包自由切换测试/灰度/正式服并支持免 Root run-as 实时取库，请改用 Debug 母包重新注包安装；\n"
                "   2) 若必须验证 Release 包，请直接拿目标环境（测试/灰度/正式）对应的 Release APK 分别注包安装。"
            )
        raise RuntimeError(f"写入环境配置失败: {err_msg}")

    if restart_app:
        print(f"🔄 正在重启 {package} 使 {enum_name} 环境生效 ...")
        _restart_app(device_id, package, wait_sec=0.0)

    print("\n" + "=" * 72)
    print(f"✅ 环境切换并持久化成功: {result.get('before')} -> {result.get('after')} ({enum_name})")
    print(f"🌐 目标配置: {result.get('config')}")
    print(f"💡 该配置已持久化保存在手机本地，现在可直接登录 {enum_name} 环境账号并进行压测。")
    print("=" * 72)
    return result


def _list_online_adb_devices() -> List[str]:
    """扫描当前 ADB 实时在线设备（真机优先、模拟器其次）。"""
    try:
        res = subprocess.run(
            ["adb", "devices"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=5,
        )
        if res.returncode != 0:
            return []
        devs: List[str] = []
        for line in (res.stdout or "").splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devs.append(parts[0])
        return sorted(devs, key=lambda d: (d.startswith("emulator-") or d.startswith("127.0.0.1:"), d))
    except Exception:
        return []


def _probe_device_env_state(device_id: str, package: str = DEFAULT_PACKAGE) -> Dict[str, Any]:
    """轻量探测单台 Android 真机的系统版本、是否安装目标包、是否 debuggable 及当前环境。"""
    info: Dict[str, Any] = {
        "device_id": device_id,
        "online": True,
        "installed": False,
        "debuggable": False,
        "current_env": "",
        "android_release": "",
    }
    try:
        rel = subprocess.run(
            ["adb", "-s", device_id, "shell", "getprop", "ro.build.version.release"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=3,
        )
        if rel.returncode == 0:
            info["android_release"] = (rel.stdout or "").strip()
    except Exception:
        pass

    try:
        pm = subprocess.run(
            ["adb", "-s", device_id, "shell", f"pm list packages {package}"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=4,
        )
        if pm.returncode == 0 and package in (pm.stdout or ""):
            info["installed"] = True
    except Exception:
        pass

    if info["installed"]:
        try:
            ra = subprocess.run(
                ["adb", "-s", device_id, "shell", f"run-as {package} cat shared_prefs/{ENV_PREFS_FILENAME} 2>/dev/null || run-as {package} id"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=4,
            )
            out = ra.stdout or ""
            if "uid=" in out or "<map>" in out:
                info["debuggable"] = True
            m = re.search(r'<string\s+name="name">([^<]+)</string>', out)
            if m:
                info["current_env"] = m.group(1).strip()
            elif info["debuggable"]:
                info["current_env"] = "default(development)"
        except Exception:
            pass
    return info


def _discover_gadget_snapshot_json(package: str = DEFAULT_PACKAGE) -> Dict[str, Any]:
    """生成桌面端注包与切环境工具所需的实时在线设备与环境快照。"""
    online = _list_online_adb_devices()
    devices_info = [_probe_device_env_state(dev, package=package) for dev in online]
    installed = [d["device_id"] for d in devices_info if d.get("installed")]
    return {
        "online_devices": online,
        "installed_devices": installed,
        "discovery_device": installed[0] if installed else (online[0] if online else ""),
        "devices": devices_info,
        "package_name": package,
        "local_frida": _detect_local_frida_version(),
    }


def _install_patched_apk(
    device_id: str,
    apk_path: Path,
    package: str,
    uninstall_first: bool = False,
) -> Tuple[bool, str]:
    """将重签名 APK 安装至目标设备，支持首次切签名自动卸载原包。"""
    if uninstall_first:
        print(f"🗑️ 正在卸载设备 {device_id} 上的原签名应用 {package} ...", flush=True)
        subprocess.run(
            ["adb", "-s", device_id, "uninstall", package],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
        )
    print(f"📲 正在安装重签包至设备 {device_id}: {apk_path.name} ...", flush=True)
    cmd = ["adb", "-s", device_id, "install", str(apk_path)] if uninstall_first else ["adb", "-s", device_id, "install", "-r", str(apk_path)]
    inst = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=120)
    out_msg = (inst.stderr or inst.stdout or "").strip()
    if inst.returncode == 0 and "Success" in (inst.stdout or "Success"):
        print("✅ 安装成功！请打开三条 IM 并登录，随后即可直连发消息压测或批量建群。", flush=True)
        return True, "安装成功"
    if "INSTALL_FAILED_UPDATE_INCOMPATIBLE" in out_msg:
        print(
            "⚠️ 覆盖安装失败（原包与重签包签名证书不一致）：请勾选【首次切签名时先卸载原包】后重试。",
            flush=True,
        )
        return False, "签名不一致，请先卸载原包"
    print(f"❌ 安装失败: {out_msg}", flush=True)
    return False, out_msg[:120] or "安装失败"


def _run_gadget_cli_task(task_cfg: Dict[str, Any]) -> int:
    """消费桌面端下发的 JSON 配置执行一键切环境 / Gadget 体检 / 注包重签任务，并输出结构化战报。"""
    action = str(task_cfg.get("action") or "switch_env").strip().lower()
    device_id = str(task_cfg.get("device_id") or "").strip()
    package = str(task_cfg.get("package") or DEFAULT_PACKAGE).strip() or DEFAULT_PACKAGE
    target_env = str(task_cfg.get("target_env") or "official").strip().lower()
    apk_path_raw = str(task_cfg.get("apk_path") or "").strip()
    abi = str(task_cfg.get("abi") or "arm64-v8a").strip() or "arm64-v8a"
    target_so = str(task_cfg.get("target_so") or "").strip()
    gadget_port = max(1024, min(65535, int(task_cfg.get("port") or DEFAULT_GADGET_PORT)))
    output_dir_raw = str(task_cfg.get("output_dir") or "").strip()
    auto_install = bool(task_cfg.get("auto_install", False))
    uninstall_first = bool(task_cfg.get("uninstall_first", False))

    online = _list_online_adb_devices()
    if not device_id and (action != "patch_local_apk" or auto_install):
        device_id = online[0] if online else ""
    if not device_id and (action != "patch_local_apk" or auto_install):
        print("❌ 未检测到在线 Android 设备，请确认已开启 USB 调试并连接电脑。", flush=True)
        return 1

    started_at = time.strftime("%Y-%m-%d %H:%M:%S")
    t0 = time.time()
    out_dir = Path(output_dir_raw).resolve() if output_dir_raw else (WRITABLE_ROOT / "outputs" / "gadget_apks")
    rows: List[List[Any]] = []
    columns = ["检查/执行项", "目标", "详情", "状态"]
    status = "passed"
    headline = ""
    summary_output_dir = ""
    succ_cnt = 0
    total_cnt = 1

    try:
        if action == "switch_env":
            res = switch_environment_via_gadget(
                device_id=device_id,
                env_name=target_env,
                package=package,
                gadget_port=gadget_port,
                restart_app=True,
            )
            enum_name = str(res.get("enum_name") or target_env.upper())
            mode_used = str(res.get("mode") or "gadget")
            api_url = str(res.get("api_base_url") or res.get("config") or "-")
            socket_host = str(res.get("socket_host") or "-")
            rows = [
                ["环境写入与持久化", f"{device_id} ({package})", f"{enum_name} (通道: {mode_used})", "通过"],
                ["业务 API 地址", enum_name, api_url, "通过"],
                ["长连接 Socket", enum_name, socket_host, "通过"],
            ]
            succ_cnt = 1
            total_cnt = 1
            headline = f"环境切换成功：{device_id} 已持久化切换至 {enum_name} 并重启生效"

        elif action == "check_gadget":
            info = diagnose_gadget_on_device(
                device_id=device_id,
                package=package,
                gadget_port=gadget_port,
            )
            step1 = bool(info.get("gadget_attached"))
            step2 = bool(info.get("js_ping_ok"))
            step3 = bool(info.get("java_perform_ok"))
            total_cnt = 3
            succ_cnt = int(step1) + int(step2) + int(step3)
            rows = [
                ["[1/3] Frida Gadget TCP 附着", f"{device_id}:{gadget_port}", f"Android {info.get('android_release') or '未知'} (API {info.get('android_sdk') or '?'})", "通过" if step1 else "失败"],
                ["[2/3] 纯 JS RPC 连通性", f"Frida {info.get('local_frida')}", str(info.get("ping") or "-"), "通过" if step2 else "失败"],
                ["[3/3] Java.perform 兼容性", package, str(info.get("java") or info.get("java_error") or "-"), "通过" if step3 else "失败"],
            ]
            if succ_cnt == 3:
                status = "passed"
                headline = f"Gadget 体检通过 (3/3)：{device_id} 可直接用于免 Root 协议压测与批量建群"
            elif succ_cnt > 0:
                status = "partial"
                headline = f"Gadget 体检部分通过 ({succ_cnt}/3)：请查看下方 Java.perform 诊断建议"
            else:
                status = "failed"
                headline = "Gadget 体检失败 (0/3)：请确认已安装注包版 APK 且处于前台"

        elif action in ("patch_from_device", "patch_local_apk"):
            out_dir.mkdir(parents=True, exist_ok=True)
            summary_output_dir = str(out_dir)
            if action == "patch_from_device":
                input_apk = pull_apk_from_device(device_id, package, out_dir)
                rows.append(["拉取设备原包", device_id, input_apk.name, "通过"])
            else:
                if not apk_path_raw or not Path(apk_path_raw).is_file():
                    raise FileNotFoundError(f"未找到本地 APK 文件: {apk_path_raw}")
                input_apk = Path(apk_path_raw).resolve()
                rows.append(["读取本地 APK", input_apk.name, f"{input_apk.stat().st_size / (1024 * 1024):.1f} MB", "通过"])

            clean_stem = input_apk.stem.removesuffix("_gadget_signed")
            output_apk = out_dir / f"{clean_stem}_gadget_signed.apk"
            if output_apk.resolve() == input_apk.resolve():
                output_apk = out_dir / f"{clean_stem}_gadget_upgraded.apk"
            final_apk = patch_apk_with_gadget(
                input_apk=input_apk,
                output_apk=output_apk,
                abi=abi,
                target_so_name=target_so,
                gadget_port=gadget_port,
            )
            rows.append(["注入 Gadget 并重签名", f"{abi} / :{gadget_port}", str(final_apk), "通过"])
            total_cnt = 2
            succ_cnt = 2

            if auto_install and device_id:
                total_cnt += 1
                inst_ok, inst_msg = _install_patched_apk(
                    device_id=device_id,
                    apk_path=final_apk,
                    package=package,
                    uninstall_first=uninstall_first,
                )
                rows.append(["自动安装至真机", device_id, inst_msg, "通过" if inst_ok else "失败"])
                if inst_ok:
                    succ_cnt += 1
                else:
                    status = "partial"
            headline = (
                f"注包重签完成：{final_apk.name}" + ("（已安装至设备）" if auto_install and status == "passed" else "")
                if status == "passed"
                else f"注包成功但自动安装失败：{final_apk.name}，可手动安装或勾选先卸载原包重试"
            )
        else:
            print(f"❌ 不支持的操作类型: {action}", flush=True)
            return 2
    except Exception as exc:
        status = "failed"
        headline = f"执行失败：{exc}"
        rows.append(["任务异常", device_id or apk_path_raw or "-", str(exc), "失败"])
        print(f"❌ [注包与切环境异常] {exc}", flush=True)

    elapsed = max(0.01, time.time() - t0)
    fail_cnt = max(0, total_cnt - succ_cnt)
    _emit_structured_event(_METRICS_LINE_PREFIX, {
        "ready_devices": 1 if device_id in online else 0,
        "total_devices": max(1, len(online)),
        "completed": total_cnt,
        "total": total_cnt,
        "success": succ_cnt,
        "fail": fail_cnt,
        "retried": 0,
        "tps": round(succ_cnt / elapsed, 2),
        "inflight": 0,
        "round": 1,
        "elapsed": round(elapsed, 2),
    })
    _emit_structured_event(_SUMMARY_LINE_PREFIX, {
        "tool_id": "apk_gadget",
        "tool_name": "APK 注包与切环境",
        "status": status,
        "headline": headline,
        "started_at": started_at,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_seconds": round(elapsed, 2),
        "output_dir": summary_output_dir,
        "metrics": [
            {"label": "执行动作", "value": action},
            {"label": "通过 / 总项", "value": f"{succ_cnt} / {total_cnt}"},
            {"label": "本机 Frida", "value": _detect_local_frida_version()},
            {"label": "总耗时", "value": f"{elapsed:.2f}s"},
        ],
        "columns": columns,
        "rows": rows,
        "tps_series": [],
        "config_snapshot": {
            "action": action,
            "device_id": device_id,
            "package": package,
            "target_env": target_env,
        },
    })
    return 0 if status != "failed" else 1


def main() -> None:
    # 桌面端结构化 CLI 快捷入口（--discover-json / --task-json）
    if "--discover-json" in sys.argv or "--task-json" in sys.argv:
        q_parser = argparse.ArgumentParser(description="三条 IM APK 注包与切环境引擎 (桌面端模式)")
        q_parser.add_argument("--discover-json", action="store_true")
        q_parser.add_argument("--discover-out", type=str, default="")
        q_parser.add_argument("--package", type=str, default=DEFAULT_PACKAGE)
        q_parser.add_argument("--task-json", type=str, default="")
        q_args, _ = q_parser.parse_known_args()
        if q_args.discover_json:
            snap = _discover_gadget_snapshot_json(package=q_args.package)
            if q_args.discover_out:
                try:
                    Path(q_args.discover_out).write_text(json.dumps(snap, ensure_ascii=True), encoding="utf-8")
                except Exception:
                    pass
            _emit_structured_event(_DISCOVER_LINE_PREFIX, snap)
            sys.exit(0)
        if q_args.task_json:
            try:
                payload = json.loads(Path(q_args.task_json).read_text(encoding="utf-8"))
                sys.exit(_run_gadget_cli_task(payload))
            except KeyboardInterrupt:
                sys.exit(0)
            except SystemExit:
                raise
            except Exception as exc:
                print(f"❌ [注包与切环境异常] {exc}", flush=True)
                sys.exit(1)

    parser = argparse.ArgumentParser(description="三条 IM 免 Root 真机 Frida Gadget 一键 APK 注入与切环境工具")
    parser.add_argument("apk", nargs="?", default="", help="待注入的本地 APK 文件路径（不填则配合 --from-device 自动拉取）")
    parser.add_argument("--from-device", type=str, default="", help="直接从在线 Android 设备拉取已安装 APK (填 UDID)")
    parser.add_argument("--device", type=str, default="", help="目标在线 Android 设备 UDID（配合 --switch-env 使用）")
    parser.add_argument(
        "--switch-env",
        type=str,
        default="",
        help="切换三条 IM 业务环境 (official/prod/gray/dev/test/store) 并持久化重启生效（优先 run-as，回退 Gadget）",
    )
    parser.add_argument(
        "--check-gadget",
        action="store_true",
        help="诊断目标真机 Android 版本、Frida Gadget 连通性与 Java.perform 兼容性（配合 --device 使用）",
    )
    parser.add_argument("--package", type=str, default=DEFAULT_PACKAGE, help="应用包名（默认 com.santiaotalk.im）")
    parser.add_argument("--abi", type=str, default="arm64-v8a", help="目标原生库 ABI（真机默认 arm64-v8a）")
    parser.add_argument("--target-so", type=str, default="", help="手动指定宿主 .so 名称（如 libmmkv.so），留空自动选择")
    parser.add_argument("--port", type=int, default=DEFAULT_GADGET_PORT, help="Gadget 监听端口（默认 27042）")
    parser.add_argument("--frida-version", type=str, default="", help="手动指定 Frida 版本（默认跟随本机已安装版本）")
    parser.add_argument("-o", "--output", type=str, default="", help="输出已签名 APK 路径")
    parser.add_argument("--install", action="store_true", help="注入完成后自动通过 adb install 安装到 --from-device 指定设备")
    args = parser.parse_args()

    if args.check_gadget:
        target_device = (args.device or args.from_device or "").strip()
        if not target_device:
            parser.error("使用 --check-gadget 时请同时指定 --device <设备UDID>。")
            return
        diagnose_gadget_on_device(
            device_id=target_device,
            package=args.package,
            gadget_port=args.port,
        )
        return

    if args.switch_env:
        target_device = (args.device or args.from_device or "").strip()
        if not target_device:
            parser.error("使用 --switch-env 时请同时指定 --device <设备UDID>。")
            return
        switch_environment_via_gadget(
            device_id=target_device,
            env_name=args.switch_env,
            package=args.package,
            gadget_port=args.port,
        )
        return

    out_dir = WRITABLE_ROOT / "outputs" / "gadget_apks"
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.from_device:
        input_apk = pull_apk_from_device(args.from_device, args.package, out_dir)
    elif args.apk:
        input_apk = Path(args.apk).resolve()
    else:
        parser.error("请提供本地 APK 路径，或指定 --from-device <设备UDID>。")
        return

    output_apk = (
        Path(args.output).resolve()
        if args.output
        else out_dir / f"{input_apk.stem}_gadget_signed.apk"
    )

    final_apk = patch_apk_with_gadget(
        input_apk=input_apk,
        output_apk=output_apk,
        abi=args.abi,
        target_so_name=args.target_so,
        gadget_port=args.port,
        frida_version=args.frida_version,
    )

    if args.install and args.from_device:
        print(f"📲 正在安装注入包至设备 {args.from_device} ...")
        inst = subprocess.run(
            ["adb", "-s", args.from_device, "install", "-r", str(final_apk)],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=120,
        )
        if inst.returncode == 0:
            print("✅ 安装成功！请打开三条 IM 并登录，随后即可直接发消息压测或批量建群。")
        else:
            print(f"⚠️ 直接覆盖安装失败（通常因签名变更，请先卸载原包后重试）:\n{inst.stderr or inst.stdout}")


if __name__ == "__main__":
    main()
