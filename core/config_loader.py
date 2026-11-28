import copy
import os
from typing import Any
import yaml
from core.logger_utils import logger, LogIcon


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """递归深合并两个配置字典（环境级嵌套字段如 headers/db_info 仅覆盖指定子键，不丢失公共字段）。"""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


class ConfigLoader:
    """YAML 配置加载器（支持环境变量覆盖、嵌套字典深合并及 verify/verify_ssl 语义统一）。"""

    def __init__(self, config_path: str = "config/api_config.yaml"):
        self.config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), config_path)
        self._config = self.load_yaml_data()

    def load_yaml_data(self) -> dict[str, Any]:
        """加载 YAML 并根据 current_env 深合并组装最终配置"""
        if not os.path.exists(self.config_path):
            logger.error(f"{LogIcon.FAIL} 配置文件不存在: {self.config_path}")
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")

        with open(self.config_path, 'r', encoding='utf-8') as f:
            raw_data = yaml.safe_load(f) or {}

        # 1. 获取当前环境 (优先读取系统环境变量，方便 CI/CD 注入)
        current_env = os.getenv('ENV', raw_data.get('current_env', 'test'))

        # 2. 获取公共配置与特定环境配置
        common_config = raw_data.get('common') or {}
        env_config = (raw_data.get('envs') or {}).get(current_env) or {}

        # 3. 递归深合并（环境配置覆盖公共配置，且保留嵌套字典的其余默认键）
        merged = _deep_merge(common_config, env_config)

        # 4. 统一 verify 与 verify_ssl 语义（环境级显式配置优先于公共默认配置）
        if "verify" in env_config:
            ssl_verify = bool(env_config["verify"])
        elif "verify_ssl" in env_config:
            ssl_verify = bool(env_config["verify_ssl"])
        elif "verify" in common_config:
            ssl_verify = bool(common_config["verify"])
        elif "verify_ssl" in common_config:
            ssl_verify = bool(common_config["verify_ssl"])
        else:
            ssl_verify = True
        merged["verify"] = ssl_verify
        merged["verify_ssl"] = ssl_verify

        merged['env_name'] = current_env
        return merged

    @property
    def data(self) -> dict[str, Any]:
        """获取最终配置"""
        return self._config


# 单例模式：初始化一次，全局使用
config = ConfigLoader().data

if __name__ == "__main__":
    # 调试打印
    logger.info(f"{LogIcon.SETUP} 当前环境配置: {config['env_name']}")
    logger.info(f"{LogIcon.SETUP} 基础请求地址 Base URL: {config['base_url']}")
    logger.info(f"{LogIcon.SETUP} 全局超时时间 Timeout: {config['timeout']}")



