# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 原生多线程测试执行器
=======================================================
基于 PyQt6 QThread 实现非阻塞测试执行、实时日志多线程投递、
强力进程清理以及 Allure 报告生成。
"""
import os
import sys
import time
import subprocess
import shutil
import re
from typing import Optional, Dict, Any
from PyQt6.QtCore import QThread, pyqtSignal

from desktop_app.config import PROJECT_ROOT
from desktop_app.core.path_resolver import SmartPathResolver

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from desktop_app.core.paths import (
    LOGS_DIR,
    REPORTS_DIR,
    ALLURE_CLI_DIR,
)

# 国际标准 ANSI / VT100 转义控制序列与不可打印字符匹配正则
ANSI_ESCAPE_RE = re.compile(
    r'\x1b\[[0-?]*[ -/]*[@-~]'            # CSI 转义控制序列 (如 \x1b[32m, \x1b[0m, \x1b[2K)
    r'|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)'  # OSC 序列
    r'|\x1b[ -/]*[@-~]'                   # 2 字节 ANSI 转义码
    r'|[\x00-\x08\x0b\x0c\x0e-\x1f]'     # 不可打印控制字符 (保留 \t 与 \n)
)

def clean_ansi_log(text: str) -> str:
    """清洗日志文本中的 ANSI 颜色代码与特殊终端控制符，消除头部和尾部多余字符"""
    if not text:
        return ""
    cleaned = ANSI_ESCAPE_RE.sub('', text)
    # 规避日志框架占位符导致的行首单空格，确保 [2026-xx-xx ...] 顶格平齐
    if cleaned.startswith(" [") and "]" in cleaned:
        cleaned = cleaned[1:]
    return cleaned.rstrip("\r\n")

class TestExecutionWorker(QThread):
    """PyQt6 独立的测试执行线程，确保主界面 120 帧丝滑不卡顿"""
    
    # 信号定义
    log_signal = pyqtSignal(str)              # 逐行实时日志
    status_signal = pyqtSignal(str, str)      # (状态类型: 'running'|'finished'|'error', 提示信息)
    finished_signal = pyqtSignal(int, str)    # (返回码, 报告目录路径)

    def __init__(self, run_config: Dict[str, Any]):
        super().__init__()
        self.config = run_config
        self.process: Optional[subprocess.Popen] = None
        self._is_killed = False
        self.task_id = f"task_{int(time.time() * 1000)}"
        self.allure_results_dir = os.path.join(REPORTS_DIR, "allure_results", self.task_id)
        self.allure_report_dir = os.path.join(REPORTS_DIR, "allure_reports", self.task_id)

    def run(self):
        """线程主执行逻辑"""
        try:
            self._execute_pytest()
        except Exception as e:
            self.log_signal.emit(f"\n❌ [执行引擎异常]: {str(e)}\n")
            self.status_signal.emit("error", str(e))
            self.finished_signal.emit(-1, "")

    def _execute_pytest(self):
        self.status_signal.emit("running", "测试运行中...")
        self.log_signal.emit("==================================================")
        self.log_signal.emit(f"  🚀 启动三条 IM 自动化测试任务: {self.task_id}")
        self.log_signal.emit(f"  测试目标: {self.config.get('nodeid', '全量用例')}")
        self.log_signal.emit(
            f"  运行环境: 设备池={self.config.get('env') or '(读取devices.yaml)'} | "
            f"业务环境={self.config.get('app_env') or '(读取devices.yaml)'}"
        )
        self.log_signal.emit(
            f"  设备 1 (发送端): [{self.config.get('device1_platform') or '默认'}] "
            f"UDID={self.config.get('remote_udid') or '(回退devices.yaml)'} "
            f"(Appium: {self.config.get('remote_appium') or '默认'})"
        )
        self.log_signal.emit(
            f"  设备 2 (接收端): [{self.config.get('device2_platform') or '默认'}] "
            f"UDID={self.config.get('remote_udid2') or '(回退devices.yaml)'} "
            f"(Appium: {self.config.get('remote_appium2') or '默认'})"
        )
        if self.config.get("remote_udid3") or self.config.get("device3_platform"):
            self.log_signal.emit(
                f"  设备 3 (协同端): [{self.config.get('device3_platform') or '默认'}] "
                f"UDID={self.config.get('remote_udid3') or '(回退devices.yaml)'} "
                f"(Appium: {self.config.get('remote_appium3') or '默认'})"
            )
        self.log_signal.emit(f"  私聊好友: {self.config.get('private_chat_name')} | 群聊好友: {self.config.get('group_chat_name')}")
        self.log_signal.emit(f"  调试模式: {'开启 (失败保持现场)' if self.config.get('debug_mode') else '关闭'}")
        if self.config.get("web_receipt_data"):
            self.log_signal.emit(f"  Web 回执: {self.config.get('web_receipt_data')}")
        self.log_signal.emit("==================================================\n")

        # 准备 Allure 结果目录
        os.makedirs(self.allure_results_dir, exist_ok=True)
        os.makedirs(self.allure_report_dir, exist_ok=True)

        # 环境变量注入
        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"

        # 净化运行环境：彻底移除 PyInstaller 与 pytest 禁用变量污染，确保外部 Python 能够自动扫描并加载全局 site-packages 中的全部插件 (如 allure-pytest, pytest-rerunfailures)
        for var in (
            "PYTHONHOME", "PYTHONPATH", "_MEIPASS2", "_MEIPASS",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD", "PYTHONNOUSERSITE",
            # 清空可能残留的设备/环境覆盖变量，确保控制台留空时纯净回退 devices.yaml
            "ENV", "TEST_ENV", "APP_ENV", "PLATFORM",
            "SENDER_PLATFORM", "RECEIVER_PLATFORM", "DEVICE3_PLATFORM",
            "REMOTE_APPIUM", "REMOTE_APPIUM2", "REMOTE_APPIUM3",
            "REMOTE_APPIUM_URL", "REMOTE_APPIUM_URL2", "REMOTE_APPIUM_URL3",
            "REMOTE_UDID", "REMOTE_UDID2", "REMOTE_UDID3",
        ):
            env.pop(var, None)

        # 净化 PATH：剔除 PyInstaller 打包注入的 _internal / _MEI 目录，避免污染外部 Python 进程环境
        path_items = [p for p in env.get("PATH", "").split(os.pathsep) if p and "_internal" not in p and "_MEI" not in p]
        # 注入内置移动端工具链目录（如 macOS .app/Contents/Resources/bin 内的 adb / hdc），保障驱动层子进程直接调用成功
        try:
            tc = SmartPathResolver.discover_mobile_toolchain()
            for tool_key in ("adb", "hdc"):
                tool_path = tc.get(tool_key)
                if tool_path and os.path.isfile(tool_path):
                    tool_dir = os.path.dirname(os.path.abspath(tool_path))
                    if tool_dir and tool_dir not in path_items:
                        path_items.insert(0, tool_dir)
        except Exception:
            pass
        env["PATH"] = os.pathsep.join(path_items)

        # 同步注入 ANDROID_HOME / ANDROID_SDK_ROOT，并在连接本机 Appium 时自动自愈缺 ANDROID_HOME 的旧 Appium 进程
        try:
            sdk_root = SmartPathResolver.ensure_android_sdk_root()
            if sdk_root:
                env["ANDROID_HOME"] = sdk_root
                env["ANDROID_SDK_ROOT"] = sdk_root
            local_ports: list[int] = []
            for ap_key in ("remote_appium", "remote_appium2", "remote_appium3"):
                raw_ap = str(self.config.get(ap_key) or "").strip()
                if not raw_ap:
                    continue
                host_part = raw_ap.replace("http://", "").replace("https://", "").split("/", 1)[0]
                if host_part.startswith(("127.0.0.1:", "localhost:")):
                    port_s = host_part.rsplit(":", 1)[-1]
                    if port_s.isdigit() and int(port_s) not in local_ports:
                        local_ports.append(int(port_s))
            if not local_ports and not any(self.config.get(k) for k in ("remote_appium", "remote_appium2", "remote_appium3")):
                local_ports = [4723, 4724, 4725]
            if local_ports and not self._is_killed:
                SmartPathResolver.ensure_local_appium_has_android_sdk(
                    ports=local_ports,
                    log_cb=self.log_signal.emit,
                    logs_dir=LOGS_DIR,
                )
        except Exception:
            pass

        env["PYTHONPATH"] = PROJECT_ROOT

        # 注入用户在控制台配置的动态环境、三端独立平台与设备参数（优先级：控制台 > devices.yaml）
        if self.config.get("env"):
            env["ENV"] = self.config["env"]
            env["TEST_ENV"] = self.config["env"]
        if self.config.get("app_env"):
            env["APP_ENV"] = self.config["app_env"]
        if self.config.get("device1_platform"):
            env["PLATFORM"] = self.config["device1_platform"]
            env["SENDER_PLATFORM"] = self.config["device1_platform"]
        if self.config.get("device2_platform"):
            env["RECEIVER_PLATFORM"] = self.config["device2_platform"]
        if self.config.get("device3_platform"):
            env["DEVICE3_PLATFORM"] = self.config["device3_platform"]

        if self.config.get("remote_appium"):
            env["REMOTE_APPIUM"] = self.config["remote_appium"]
            env["REMOTE_APPIUM_URL"] = self.config["remote_appium"]
        if self.config.get("remote_appium2"):
            env["REMOTE_APPIUM2"] = self.config["remote_appium2"]
            env["REMOTE_APPIUM_URL2"] = self.config["remote_appium2"]
        if self.config.get("remote_appium3"):
            env["REMOTE_APPIUM3"] = self.config["remote_appium3"]
            env["REMOTE_APPIUM_URL3"] = self.config["remote_appium3"]

        if self.config.get("remote_udid"):
            env["REMOTE_UDID"] = self.config["remote_udid"]
        if self.config.get("remote_udid2"):
            env["REMOTE_UDID2"] = self.config["remote_udid2"]
        if self.config.get("remote_udid3"):
            env["REMOTE_UDID3"] = self.config["remote_udid3"]

        if self.config.get("private_chat_name"):
            env["PRIVATE_CHAT_NAME"] = self.config["private_chat_name"]
        if self.config.get("group_chat_name"):
            env["GROUP_CHAT_NAME"] = self.config["group_chat_name"]
        if self.config.get("debug_mode"):
            env["DEBUG_MODE"] = "1"
        if self.config.get("web_receipt_data"):
            env["WEB_RECEIPT_DATA"] = self.config["web_receipt_data"]

        # 智能动态定位真实的 Python 解释器，并校验其是否具备 pytest 运行环境
        py_info = SmartPathResolver.discover_python_runtime()
        py_bin = py_info.get("executable") or (sys.executable if not getattr(sys, 'frozen', False) else "python3")

        use_internal_pytest = False
        if getattr(sys, 'frozen', False):
            # 打包运行态（Windows 安装包 / macOS .app）统一锁定内置自举测试引擎 --internal-pytest，
            # 彻底摆脱外部 python_runtime 依赖，杜绝宿主机不同版本 Python 劫持导致缺包崩溃
            use_internal_pytest = True

        if use_internal_pytest:
            cmd = [
                sys.executable, "--internal-pytest",
                "-v", "-s",
                f"--alluredir={self.allure_results_dir}",
                "--clean-alluredir"
            ]
            self.log_signal.emit("[运行环境]: 内置自举测试引擎 (免外部 Python 依赖)")
        else:
            # 外部 Python 环境：使用 os.pathsep 跨平台兼容注入 PATH
            py_home = os.path.dirname(os.path.abspath(py_bin))
            scripts_dir = os.path.join(py_home, "Scripts" if sys.platform == "win32" else "bin")
            env["PATH"] = f"{py_home}{os.pathsep}{scripts_dir}{os.pathsep}{env.get('PATH', '')}"
            cmd = [
                py_bin, "-m", "pytest",
                "-v", "-s",
                f"--alluredir={self.allure_results_dir}",
                "--clean-alluredir"
            ]
            self.log_signal.emit(f"[运行环境]: {py_bin}")

        nodeid = self.config.get("nodeid")
        if nodeid:
            cmd.append(nodeid)
        else:
            cmd.append("tests/chat")

        self.log_signal.emit(f"[执行命令]: {' '.join(cmd)}\n")

        # 启动子进程：在 Windows 平台显式指定 CREATE_NO_WINDOW，彻底杜绝弹出控制台命令框
        creationflags = (subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if sys.platform == "win32" else 0
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=PROJECT_ROOT,
            env=env,
            creationflags=creationflags,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1
        )

        # 逐行非阻塞读取控制台输出
        if self.process.stdout:
            for line in iter(self.process.stdout.readline, ''):
                if self._is_killed:
                    break
                self.log_signal.emit(clean_ansi_log(line))
            self.process.stdout.close()

        exit_code = self.process.wait() if not self._is_killed else -9

        if self._is_killed:
            self.log_signal.emit("\n⚠️ [测试已被用户强力终止]\n")
            self.status_signal.emit("error", "测试已被手动终止")
            # 自动物理清理本次任务预建的空结果与报告目录，防止残留空报告污染历史
            for d in (self.allure_results_dir, self.allure_report_dir):
                if d and os.path.exists(d):
                    try:
                        shutil.rmtree(d, ignore_errors=True)
                    except Exception:
                        pass
            self.finished_signal.emit(-9, "")
            return

        self.log_signal.emit("\n==================================================")
        self.log_signal.emit(f"  🏁 测试执行完毕，退出码: {exit_code}")
        self.log_signal.emit("  正在自动生成 Allure 多维度测试报告...")
        self.log_signal.emit("==================================================")

        # 自动生成 Allure 测试报告
        report_path = self._generate_allure_report()
        
        self.status_signal.emit("finished", f"测试完成 (退出码: {exit_code})")
        self.finished_signal.emit(exit_code, report_path)

    def _generate_allure_report(self) -> str:
        """自动定位 Java 环境与 Allure CLI 并编译报告"""
        allure_info = SmartPathResolver.discover_allure_cli()
        allure_bin = allure_info.get("executable")
        if not allure_bin or not os.path.exists(allure_bin):
            allure_bin = os.path.join(ALLURE_CLI_DIR, "bin", "allure.bat" if sys.platform == "win32" else "allure")
        java_home = SmartPathResolver.discover_java_home()

        gen_env = os.environ.copy()
        extra_paths = []
        if java_home:
            gen_env["JAVA_HOME"] = java_home
            extra_paths.append(os.path.join(java_home, "bin"))
        if allure_bin and os.path.exists(allure_bin):
            extra_paths.append(os.path.dirname(os.path.abspath(allure_bin)))
        if sys.platform == "darwin":
            extra_paths.extend(["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"])
        if extra_paths:
            gen_env["PATH"] = f"{os.pathsep.join(extra_paths)}{os.pathsep}{gen_env.get('PATH', '')}"

        if not allure_bin or not os.path.exists(allure_bin):
            self.log_signal.emit("[Allure] 未检测到本地 Allure CLI，可直接在软件内看板查看原始测试数据。")
            return self.allure_results_dir

        if sys.platform == "darwin" and not java_home:
            self.log_signal.emit(
                "[Allure] 已内置 Allure CLI，但当前 macOS 未检测到 Java (JDK) 环境，"
                "跳过独立 HTML 报告编译（软件内看板仍可直接预览测试结果）。"
                "如需生成独立 HTML 报告，请在终端执行: brew install openjdk"
            )
            return self.allure_results_dir

        try:
            cmd = [allure_bin, "generate", self.allure_results_dir, "-o", self.allure_report_dir, "--clean"]
            no_window = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            subprocess.run(
                cmd,
                env=gen_env,
                cwd=PROJECT_ROOT,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
                creationflags=no_window,
            )
            self.log_signal.emit(f"✅ Allure 报告生成成功: {self.allure_report_dir}")

            # 生成精简/完整视角标记
            role = self.config.get("role", "business")
            self.log_signal.emit(f"✅ 当前已配置测试视角: {'💼 业务精简视角' if role == 'business' else '🛠️ 开发完整视角'}")
            return self.allure_report_dir
        except subprocess.CalledProcessError as e:
            err_detail = (e.stderr or e.stdout or b"").decode("utf-8", errors="replace").strip()
            err_tail = err_detail.splitlines()[-1] if err_detail else str(e)
            self.log_signal.emit(f"⚠️ 生成 Allure 报告失败: {err_tail}")
            return self.allure_report_dir
        except Exception as e:
            self.log_signal.emit(f"⚠️ 生成 Allure 报告遇到警告: {e}")
            return self.allure_report_dir

    def stop(self):
        """强力终止当前正在执行的测试进程树"""
        self._is_killed = True
        if self.process and self.process.poll() is None:
            pid = self.process.pid
            try:
                if sys.platform == "win32":
                    subprocess.run(
                        ["taskkill", "/F", "/T", "/PID", str(pid)],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=subprocess.CREATE_NO_WINDOW
                    )
                else:
                    self.process.terminate()
            except Exception as e:
                print(f"终止进程树异常: {e}")
