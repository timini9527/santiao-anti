# -*- coding: utf-8 -*-
"""
=======================================================
三条 IM 自动化测试控制台 (原生桌面端) - 配置与持久化管理
=======================================================
负责所有选择状态、设备端口、聊天好友昵称、测试视角等参数的本地持久化记忆，
确保软件关闭或切换页面后 100% 保持上一次的配置，绝不重置（实时设备 UDID 除外）。
"""
import os
import re
import sys
import json
from typing import Dict, Any, Optional

def resolve_project_root() -> str:
    """自适应获取真实项目根目录（基于 SmartPathResolver 动态雷达定位）"""
    try:
        from desktop_app.core.path_resolver import SmartPathResolver
        return SmartPathResolver.get_project_root()
    except Exception:
        if getattr(sys, 'frozen', False):
            return os.path.dirname(sys.executable)
        current_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.dirname(current_dir)

PROJECT_ROOT = resolve_project_root()


def _resolve_desktop_config_file() -> str:
    """
    解析桌面端记忆配置文件路径：
    - 打包安装态（资产收拢于 _internal 或 macOS .app/Contents/Resources）：落盘至 ~/SantiaoAutoTest/config/desktop_settings.json；
    - 源码开发态：沿用工程目录下 config/desktop_settings.json。
    """
    try:
        from desktop_app.core.path_resolver import SmartPathResolver

        if SmartPathResolver.is_packaged_internal_root(PROJECT_ROOT):
            user_cfg_dir = os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "config")
            os.makedirs(user_cfg_dir, exist_ok=True)
            return os.path.join(user_cfg_dir, "desktop_settings.json")
    except Exception:
        pass
    try:
        if sys.platform == "darwin" and os.path.abspath(PROJECT_ROOT).startswith("/Volumes/"):
            raise PermissionError("DMG 只读卷")
        cfg_dir = os.path.join(PROJECT_ROOT, "config")
        os.makedirs(cfg_dir, exist_ok=True)
        probe = os.path.join(cfg_dir, ".cfg_probe")
        with open(probe, "w", encoding="utf-8") as _f:
            _f.write("ok")
        os.remove(probe)
        return os.path.join(cfg_dir, "desktop_settings.json")
    except Exception:
        user_cfg_dir = os.path.join(os.path.expanduser("~"), "SantiaoAutoTest", "config")
        os.makedirs(user_cfg_dir, exist_ok=True)
        return os.path.join(user_cfg_dir, "desktop_settings.json")


CONFIG_FILE = _resolve_desktop_config_file()

DEFAULT_SETTINGS: Dict[str, Any] = {
    # 移动端测试默认状态
    "mobile": {
        "env": "",
        "app_env": "",
        "device1_platform": "",
        "device2_platform": "",
        "device3_platform": "",
        "remote_appium": "127.0.0.1:4723",
        "remote_appium2": "127.0.0.1:4724",
        "remote_appium3": "127.0.0.1:4725",
        "appium_urls_expanded": False,
        "private_chat_name": "",
        "group_chat_name": "",
        "debug_mode": False,
        "role": "business",  # 默认业务精简视角
        "selected_test_file": "",
        "auto_scroll_log": True,
        # 布局与分割器持久化记忆
        "splitter_h_sizes": [450, 850],   # 左右布局分割器尺寸记忆 (左边栏 : 右工作区)
        "splitter_v_sizes": [450, 230],   # 上下报告与日志分割器尺寸记忆 (上方看板 : 下方日志)
        "log_collapsed": False,           # 日志控制台吸底折叠状态
        "last_log_height": 230,           # 折叠前日志高度记忆
        "params_collapsed": False,        # 远程测试与设备配置面板折叠状态记忆
        "node_status_map": {},            # 用例执行状态映射记忆
        "expanded_targets": [],           # 用例树展开节点记忆
        # 默认 Web 回执表单结构
        "web_receipt_fields": [
            {"key": "设备1", "val": ""},
            {"key": "私聊用户1", "val": ""},
            {"key": "私聊用户2", "val": ""},
            {"key": "群聊名称1", "val": ""},
            {"key": "群聊名称2", "val": ""},
        ]
    },
    # Web 端测试默认状态
    "web": {
        "browser": "chromium",
        "headless": False,
        "base_url": "https://test.im.example.com",
        "env": "dev"
    },
    # 接口端测试默认状态
    "api": {
        "target_env": "dev",
        "concurrency": 1
    },
    # AI 智能助手默认配置（API Key 单独隔离在本机用户目录 ~/SantiaoAutoTest/ai_secret.json，绝不写入此处）
    "ai": {
        "provider": "qwen",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "text_model": "qwen-plus",
        "vision_model": "qwen-vl-max",
        "temperature": 0.2
    },
    # 窗口大小与位置 (支持非最大化时的窗口坐标与尺寸完整记忆)
    "window": {
        "x": None,
        "y": None,
        "width": 1440,
        "height": 920,
        "maximized": False
    }
}

class DesktopConfigManager:
    """桌面应用配置管理器"""
    
    def __init__(self):
        self._settings = self._load()

    @staticmethod
    def _strip_transient_device_fields(settings: Dict[str, Any]) -> None:
        """清理无需本地持久化的实时设备 UDID 字段，防止历史旧设备号残留。"""
        mobile_cfg = settings.get("mobile")
        if isinstance(mobile_cfg, dict):
            for key in ("remote_udid", "remote_udid2", "remote_udid3"):
                mobile_cfg.pop(key, None)

        api_cfg = settings.get("api")
        if isinstance(api_cfg, dict):
            workbench = api_cfg.get("stress_workbench")
            if isinstance(workbench, dict):
                panels = workbench.get("panels")
                if isinstance(panels, dict):
                    for panel_state in panels.values():
                        if isinstance(panel_state, dict):
                            panel_state.pop("device_id", None)

    def _load(self) -> Dict[str, Any]:
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    # 递归合并默认配置，防止缺失键
                    merged = json.loads(json.dumps(DEFAULT_SETTINGS))
                    for k, v in data.items():
                        if isinstance(v, dict) and k in merged:
                            merged[k].update(v)
                        else:
                            merged[k] = v
                    self._strip_transient_device_fields(merged)
                    return merged
            except Exception as e:
                print(f"[Config] 加载本地配置异常: {e}")
        return json.loads(json.dumps(DEFAULT_SETTINGS))

    def save(self):
        """将当前内存中的配置保存至本地磁盘"""
        try:
            self._strip_transient_device_fields(self._settings)
            os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[Config] 保存本地配置失败: {e}")

    def get(self, section: str, key: str, default: Any = None) -> Any:
        return self._settings.get(section, {}).get(key, default)

    def set(self, section: str, key: str, value: Any):
        if section not in self._settings:
            self._settings[section] = {}
        self._settings[section][key] = value
        self.save()

    def get_section(self, section: str) -> Dict[str, Any]:
        return self._settings.get(section, {})

def get_devices_yaml_path() -> str:
    """获取项目根目录下的 config/devices.yaml 绝对路径。"""
    return os.path.join(PROJECT_ROOT, "config", "devices.yaml")


def read_devices_yaml_globals(yaml_path: Optional[str] = None) -> Dict[str, str]:
    """读取 config/devices.yaml 顶部全局配置（环境与设备 1/2/3 平台）。"""
    path = yaml_path or get_devices_yaml_path()
    result = {
        "current_env": "dev",
        "app_env": "prod",
        "current_platform": "android",
        "receiver_platform": "",
        "device3_platform": "",
    }
    if not os.path.isfile(path):
        return result
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        for key in ("current_env", "app_env", "current_platform", "receiver_platform", "device3_platform"):
            m = re.search(rf'^(?!\s*#)\s*{key}\s*:\s*["\']?([A-Za-z0-9_\-]+)["\']?', content, flags=re.MULTILINE)
            if m:
                result[key] = m.group(1).strip().lower()
    except Exception as e:
        print(f"[Config] 读取 devices.yaml 失败: {e}")
    return result


def sync_devices_yaml_globals(
    current_env: Optional[str] = None,
    app_env: Optional[str] = None,
    current_platform: Optional[str] = None,
    receiver_platform: Optional[str] = None,
    device3_platform: Optional[str] = None,
    yaml_path: Optional[str] = None,
) -> bool:
    """
    原地保注释同步全局配置到 config/devices.yaml（仅修改对应行，保留全部注释与排版）：
    - 若目标键已有活动行，直接原地替换引号内的值；
    - 若对应键被全部注释，取消首条注释行并写入新值；
    - 若槽位键（receiver_platform / device3_platform）尚不存在，紧跟 current_platform 后补齐。
    """
    path = yaml_path or get_devices_yaml_path()
    if not os.path.isfile(path):
        return False

    updates: Dict[str, str] = {}
    if current_env and current_env.strip():
        updates["current_env"] = current_env.strip().lower()
    if app_env and app_env.strip():
        updates["app_env"] = app_env.strip().lower()
    if current_platform and current_platform.strip():
        updates["current_platform"] = current_platform.strip().lower()
    if receiver_platform and receiver_platform.strip():
        updates["receiver_platform"] = receiver_platform.strip().lower()
    if device3_platform and device3_platform.strip():
        updates["device3_platform"] = device3_platform.strip().lower()
    if not updates:
        return False

    insert_comments = {
        "receiver_platform": "    # 设备 2（接收端/协同）平台，留空或注释则自动跟随 current_platform",
        "device3_platform": "   # 设备 3（第三端/并发）平台，留空或注释则自动跟随 current_platform",
    }

    try:
        with open(path, "r", encoding="utf-8") as f:
            original = f.read()
        updated = original
        eol = "\r\n" if "\r\n" in original else "\n"

        for key, val in updates.items():
            active_pat = re.compile(
                rf'^([ \t]*{key}[ \t]*:[ \t]*)(["\']?)([A-Za-z0-9_\-]+)\2(.*)$',
                flags=re.MULTILINE,
            )
            if active_pat.search(updated):
                updated = active_pat.sub(
                    lambda m, v=val: f'{m.group(1)}"{v}"{m.group(4)}',
                    updated,
                    count=1,
                )
            else:
                commented_pat = re.compile(
                    rf'^[ \t]*#[ \t]*({key}[ \t]*:[ \t]*)(["\']?)([A-Za-z0-9_\-]+)\2(.*)$',
                    flags=re.MULTILINE,
                )
                if commented_pat.search(updated):
                    updated = commented_pat.sub(
                        lambda m, v=val: f'{m.group(1)}"{v}"{m.group(4)}',
                        updated,
                        count=1,
                    )
                elif key in insert_comments:
                    anchor_key = "receiver_platform" if key == "device3_platform" else "current_platform"
                    anchor_pat = re.compile(rf'^([ \t]*{anchor_key}[ \t]*:[^\r\n]*)', flags=re.MULTILINE)
                    if not anchor_pat.search(updated):
                        anchor_pat = re.compile(r'^([ \t]*current_platform[ \t]*:[^\r\n]*)', flags=re.MULTILINE)
                    if anchor_pat.search(updated):
                        line_to_add = f'{key}: "{val}"{insert_comments[key]}'
                        updated = anchor_pat.sub(
                            lambda m, line=line_to_add: f"{m.group(1)}{eol}{line}",
                            updated,
                            count=1,
                        )

        if updated != original:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(updated)
            return True
        return False
    except Exception as e:
        print(f"[Config] 同步 devices.yaml 失败: {e}")
        return False


# 全局单例
desktop_config = DesktopConfigManager()
