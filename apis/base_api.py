import allure
import requests
from typing import Any, Optional

from core.logger_utils import logger, LogIcon
from core.config_loader import config
from utils.file_reader.data_loader import load_yaml_data


# HTTP 协议基类
class BaseApi:
    """HTTP 接口协议基类（基于 requests.Session 复用连接池与统一配置）"""

    # 从配置文件读取 HOST（保留历史属性名 BASE_UTL 兼容既有子类引用）
    BASE_UTL: str = config["base_url"]
    TIMEOUT: float = config["timeout"]
    VERIFY: bool = config.get("verify", config.get("verify_ssl", True))

    # 设置全局 Token
    data = load_yaml_data('api/auth_config.yaml')["headers"]

    if data.get('Authorization') and data.get('open_id'):
        config["headers"]["Authorization"] = data.get('Authorization')
        config["headers"]["open_id"] = data.get('open_id')

    HEADERS: dict[str, Any] = dict(config["headers"])

    def __init__(self, session: Optional[requests.Session] = None):
        # 复用 Session，实现 TCP 连接池复用及 Cookie/Token 自动携带
        self.session = session if session is not None else requests.Session()
        self.session.headers.update(self.HEADERS)

    @classmethod
    def set_token(cls, token: str) -> None:
        """设置全局 Token"""
        cls.HEADERS["Authorization"] = f"{token}"

    # 发送请求
    @allure.step("HTTP Request")
    def request(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        full_url = f"{self.BASE_UTL}{url}"

        # 尊重调用方显式传参，未传时再使用全局配置默认值
        kwargs.setdefault("timeout", self.TIMEOUT)
        kwargs.setdefault("verify", self.VERIFY)

        # 同步最新全局请求头并与单次自定义 headers 合并（不污染共享字典）
        merged_headers = dict(self.HEADERS)
        if kwargs.get("headers"):
            merged_headers.update(kwargs["headers"])
        kwargs["headers"] = merged_headers

        logger.info(f"{LogIcon.FIND} 发送 HTTP 请求: {method} {full_url} | 请求体: {kwargs.get('json', '')}")

        try:
            response = self.session.request(method, full_url, **kwargs)
            logger.info(f"{LogIcon.SUCCESS} 收到 HTTP 响应: 状态码 {response.status_code} | 响应体: {response.text[:200]}...")

            # 将请求详情附加到 Allure
            allure.attach(full_url, "Request URL", allure.attachment_type.TEXT)
            allure.attach(response.text, "Response Body", allure.attachment_type.JSON)
            return response
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} HTTP 请求执行失败: {e}")
            raise

