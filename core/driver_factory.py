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
        explicit_device3_platform = bool(
            (os.environ.get("DEVICE3_PLATFORM") or "").strip()
            or str(data.get("device3_platform") or "").strip()
        )

        # 规则 1：通用角色 (sender / receiver / device3) 根据本槽位目标平台智能路由，支持三端异构同时启动
        if clean_key in ("sender", "receiver"):
            if target_platform == "harmonyos":
                target_key = f"harmony_{clean_key}"
                if target_key in env_config:
                    actual_key = target_key
                    logger.info(
                        f"{LogIcon.SETUP} [DriverFactory] 角色 '{clean_key}' 目标平台为鸿蒙，智能路由至: '{actual_key}'"
                    )
            elif target_platform == "ios":
                target_key = f"ios_{clean_key}"
                if target_key in env_config:
                    actual_key = target_key
                    logger.info(
                        f"{LogIcon.SETUP} [DriverFactory] 角色 '{clean_key}' 目标平台为 iOS，智能路由至: '{actual_key}'"
                    )
        elif clean_key == "device3" and explicit_device3_platform:
            # device3 显式指定了平台（环境变量或 devices.yaml）时，优先匹配对应平台节点，缺失则回退对应平台模板并错开端口
            if target_platform == "harmonyos":
                actual_key = "harmony_device3" if "harmony_device3" in env_config else "harmony_receiver"
            elif target_platform == "ios":
                actual_key = "ios_device3" if "ios_device3" in env_config else "ios_receiver"
            else:
                actual_key = "device3" if "device3" in env_config else "receiver"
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
        # device3 借用 receiver 模板时自动错开默认端口，防止三机并发端口碰撞
        if clean_key == "device3" and actual_key == "ios_receiver":
            device_config["wdaLocalPort"] = 8102
            device_config["appiumServerUrl"] = "http://127.0.0.1:4725"
        elif clean_key == "device3" and actual_key == "harmony_receiver":
            device_config["appiumServerUrl"] = "http://127.0.0.1:4725"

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
