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
    def _resolve_device_route(data: dict[str, Any], device_key: str) -> tuple[str, str, dict[str, Any], str]:
        """解析测试环境、角色路由后的实际设备键、设备配置字典与规范化目标平台。"""
        current_env = os.environ.get("ENV") or data.get("current_env", "dev")
        logger.info(f"{LogIcon.ACTION} [DriverFactory] 当前测试环境: [{current_env}], 请求设备: [{device_key}]")

        env_config = data.get("devices", {}).get(current_env)
        if not env_config:
            raise ValueError(f"在 devices.yaml 的 devices 下找不到环境配置: {current_env}")

        clean_key = str(device_key).strip()
        actual_key = clean_key
        target_platform = normalize_platform_name(os.environ.get("PLATFORM") or data.get("current_platform") or "android")

        # 规则 1：通用角色 (sender / receiver) 根据当前目标测试平台自动智能路由
        if clean_key in ("sender", "receiver"):
            if target_platform == "harmonyos":
                target_key = f"harmony_{clean_key}"
                if target_key in env_config:
                    actual_key = target_key
                    logger.info(
                        f"{LogIcon.SETUP} [DriverFactory] 当前测试平台为鸿蒙，通用角色 '{clean_key}' 智能路由至: '{actual_key}'"
                    )
            elif target_platform == "ios":
                target_key = f"ios_{clean_key}"
                if target_key in env_config:
                    actual_key = target_key
                    logger.info(
                        f"{LogIcon.SETUP} [DriverFactory] 当前测试平台为 iOS，通用角色 '{clean_key}' 智能路由至: '{actual_key}'"
                    )
        # 规则 2：显式端别名映射 (android_sender -> sender)
        elif clean_key == "android_sender" and "sender" in env_config:
            actual_key = "sender"
        elif clean_key == "android_receiver" and "receiver" in env_config:
            actual_key = "receiver"

        # 从当前环境中提取最终设备配置
        device_config = env_config.get(actual_key)
        if not device_config:
            raise ValueError(
                f"在 devices.yaml 的 '{current_env}' 环境下找不到设备配置: {clean_key} (最终路由: {actual_key})"
            )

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
