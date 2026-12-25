"""跨端移动端驱动统一调度工厂：按环境与设备角色路由至 Android / iOS / HarmonyOS 构建模块，并统一对外导出。"""
import os
from typing import Any
from core.driver_android import create_android_driver
from core.driver_harmony import create_harmony_driver
from core.driver_ios import create_ios_driver
from core.driver_recovery import (
    RecoverableDriver,
    UiAutomator2RecoveryError,
    activate_driver_app,
    is_driver_app_in_foreground,
    resolve_driver_app_activity,
    resolve_driver_app_package,
)
from core.locator_manager import LocatorPlatformManager, normalize_platform_name
from core.logger_utils import logger, LogIcon
from utils.file_reader.data_loader import load_yaml_data


class DriverFactory:
    """跨端驱动统一调度工厂：负责环境配置加载、角色平台路由，并分发至各平台专属构建模块。"""

    @staticmethod
    def get_driver(device_key: str) -> RecoverableDriver:
        """获取带自动断连恢复能力的跨端 Driver 代理实例。"""
        return RecoverableDriver(device_key, driver_creator=DriverFactory._create_driver)

    @staticmethod
    def _resolve_role_platform(
        clean_key: str,
        default_platform: str,
        data: dict[str, Any] | None = None,
    ) -> str:
        """按设备槽位解析目标平台：设备级环境变量 > devices.yaml 槽位平台 > 全局 PLATFORM / current_platform。"""
        role_env_map = {
            "sender": "SENDER_PLATFORM",
            "receiver": "RECEIVER_PLATFORM",
            "device3": "DEVICE3_PLATFORM",
        }
        role_yaml_map = {
            "receiver": "receiver_platform",
            "device3": "device3_platform",
        }
        env_var = role_env_map.get(clean_key)
        if env_var:
            role_val = (os.environ.get(env_var) or "").strip()
            if role_val:
                return normalize_platform_name(role_val)
        yaml_key = role_yaml_map.get(clean_key)
        if yaml_key and data:
            yaml_val = str(data.get(yaml_key) or "").strip()
            if yaml_val:
                return normalize_platform_name(yaml_val)
        return default_platform

    # 各平台设备池梯队（按同平台第 1/2/3 台顺序：主设备 -> 备选第2台 -> 备选第3台）
    _PLATFORM_DEVICE_POOL: dict[str, tuple[str, ...]] = {
        "android": ("sender", "receiver", "device3"),
        "ios": ("ios_sender", "ios_receiver", "ios_device3"),
        "harmonyos": ("harmony_sender", "harmony_receiver", "harmony_device3"),
    }
    # 通用槽位默认 Appium 服务端口与 Android systemPort（防止多机并发端口冲突）
    _SLOT_DEFAULT_APPIUM_URL: dict[str, str] = {
        "sender": "http://127.0.0.1:4723",
        "receiver": "http://127.0.0.1:4724",
        "device3": "http://127.0.0.1:4725",
    }
    _SLOT_DEFAULT_ANDROID_PORT: dict[str, int] = {
        "sender": 8200,
        "receiver": 8201,
        "device3": 8202,
    }

    @staticmethod
    def _pick_platform_device_key(
        env_config: dict[str, Any],
        platform: str,
        same_platform_rank: int,
    ) -> str:
        """按目标平台及同平台序号（0=第1台主设备, 1=第2台, 2=第3台）挑选 devices.yaml 中的设备键。"""
        candidates = DriverFactory._PLATFORM_DEVICE_POOL.get(platform, DriverFactory._PLATFORM_DEVICE_POOL["android"])
        idx = min(same_platform_rank, len(candidates) - 1)
        if candidates[idx] in env_config:
            return candidates[idx]
        # 目标序号未单独配置时，向下回退到该平台最后一个可用配置（如 device3 借用 *_receiver 或主设备）
        for fallback_idx in range(idx - 1, -1, -1):
            if candidates[fallback_idx] in env_config:
                return candidates[fallback_idx]
        return candidates[0]

    @staticmethod
    def _resolve_device_route(data: dict[str, Any], device_key: str) -> tuple[str, str, dict[str, Any], str]:
        """解析测试环境、角色路由后的实际设备键、设备配置字典与规范化目标平台（支持三端任意异构组合）。"""
        current_env = (
            os.environ.get("ENV")
            or os.environ.get("TEST_ENV")
            or data.get("current_env", "dev")
        ).strip()
        logger.info(f"{LogIcon.ACTION} [DriverFactory] 当前测试环境: [{current_env}], 请求设备: [{device_key}]")

        env_config = data.get("devices", {}).get(current_env)
        if not env_config:
            raise ValueError(f"在 devices.yaml 的 devices 下找不到环境配置: {current_env}")

        clean_key = str(device_key).strip()
        actual_key = clean_key
        global_platform = normalize_platform_name(os.environ.get("PLATFORM") or data.get("current_platform") or "android")
        target_platform = DriverFactory._resolve_role_platform(clean_key, global_platform, data)
        same_platform_rank = 0
        borrowed_for_slot = False

        # 规则 1：通用槽位 (sender / receiver / device3) 按“同平台出现序号”智能路由：
        #   - 异构跨端（该平台首次出现，rank=0）自动复用该平台主设备真机（如 sender / ios_sender / harmony_sender），
        #     并按当前槽位自动对齐独立 Appium 服务端口与 systemPort，避免交换平台后踩中占位 UDID 或 WDA 端口错配；
        #   - 同平台多机（rank>=1）依次路由到第 2/3 台独立设备配置（receiver / ios_receiver / harmony_receiver 等）。
        if clean_key in ("sender", "receiver", "device3"):
            prior_slots = {
                "sender": (),
                "receiver": ("sender",),
                "device3": ("sender", "receiver"),
            }[clean_key]
            same_platform_rank = sum(
                1
                for prev_slot in prior_slots
                if DriverFactory._resolve_role_platform(prev_slot, global_platform, data) == target_platform
            )
            actual_key = DriverFactory._pick_platform_device_key(env_config, target_platform, same_platform_rank)
            # 当槽位为 receiver/device3 且复用了更前序平台设备模板时，需要按当前槽位重写服务端口防碰撞
            expected_slot_keys = {
                "sender": {"sender", "ios_sender", "harmony_sender"},
                "receiver": {"receiver", "ios_receiver", "harmony_receiver"},
                "device3": {"device3", "ios_device3", "harmony_device3"},
            }[clean_key]
            borrowed_for_slot = actual_key not in expected_slot_keys
            if actual_key != clean_key or borrowed_for_slot:
                mode_desc = "异构复用主设备" if same_platform_rank == 0 and clean_key != "sender" else "同平台顺位路由"
                logger.info(
                    f"{LogIcon.SETUP} [DriverFactory] 角色 '{clean_key}' 目标平台为 {target_platform} "
                    f"({mode_desc}, rank={same_platform_rank})，路由至: '{actual_key}'"
                )
        # 规则 2：显式端别名映射 (android_sender -> sender)
        elif clean_key == "android_sender" and "sender" in env_config:
            actual_key = "sender"
        elif clean_key == "android_receiver" and "receiver" in env_config:
            actual_key = "receiver"

        # 从当前环境中提取最终设备配置（拷贝一份避免原地修改共享缓存）
        raw_device_config = env_config.get(actual_key)
        if not raw_device_config:
            raise ValueError(
                f"在 devices.yaml 的 '{current_env}' 环境下找不到设备配置: {clean_key} (最终路由: {actual_key})"
            )
        device_config = dict(raw_device_config)

        # 以设备自身配置的 platformName 为最高准则，支持异构三端多设备共存交互
        raw_platform_cfg = device_config.get("platformName") or device_config.get("appium:platformName") or ""
        if str(raw_platform_cfg).strip():
            raw_platform = normalize_platform_name(str(raw_platform_cfg))
        elif "harmony" in actual_key.lower():
            raw_platform = "harmonyos"
        elif "ios" in actual_key.lower():
            raw_platform = "ios"
        else:
            raw_platform = "android"

        # 槽位端口隔离：复用其他槽位模板时，按当前槽位保持独立 Appium 端口与 systemPort；
        # iOS WDA 端口按同平台序号分配（8100 + same_platform_rank），单台 iOS 参与异构测试时始终对齐本机 8100
        if borrowed_for_slot:
            slot_appium_url = DriverFactory._SLOT_DEFAULT_APPIUM_URL.get(clean_key)
            if slot_appium_url:
                device_config["appiumServerUrl"] = slot_appium_url
            if raw_platform == "android":
                device_config["systemPort"] = DriverFactory._SLOT_DEFAULT_ANDROID_PORT.get(clean_key, 8201)
            elif raw_platform == "ios":
                device_config["wdaLocalPort"] = 8100 + same_platform_rank

        return current_env, actual_key, device_config, raw_platform

    @staticmethod
    def _create_driver(device_key: str) -> Any:
        """工厂方法：按路由结果分发至 HarmonyOS / iOS / Android 专属构建模块。"""
        data = load_yaml_data("devices.yaml")
        current_env, actual_key, device_config, raw_platform = DriverFactory._resolve_device_route(data, device_key)

        if raw_platform == "harmonyos":
            LocatorPlatformManager.set_current_platform("harmonyos")
            return create_harmony_driver(
                device_key=device_key,
                device_config=device_config,
                common_caps=data.get("harmony_app", {}),
                current_env=current_env,
            )

        if raw_platform == "ios":
            LocatorPlatformManager.set_current_platform("ios")
            return create_ios_driver(
                device_key=device_key,
                actual_key=actual_key,
                device_config=device_config,
                common_caps=data.get("ios_app", {}),
                current_env=current_env,
            )

        LocatorPlatformManager.set_current_platform("android")
        return create_android_driver(
            device_key=device_key,
            actual_key=actual_key,
            device_config=device_config,
            common_caps=data.get("app", {}),
            current_env=current_env,
        )


__all__ = [
    "DriverFactory",
    "RecoverableDriver",
    "UiAutomator2RecoveryError",
    "activate_driver_app",
    "is_driver_app_in_foreground",
    "resolve_driver_app_activity",
    "resolve_driver_app_package",
]
