from typing import Any, Tuple

from urllib3.exceptions import HTTPError

from core.driver_recovery import UiAutomator2RecoveryError
from core.locator_manager import (
    LazyLocator,
    LocatorNotAdaptedError,
    resolve_driver_platform,
    validate_locator_for_platform,
)

# 底层通信中断、会话已自动重建或跨端定位器未适配的致命异常：严禁在轮询/降级中被吞掉或伪装为元素不存在
FATAL_DRIVER_EXCEPTIONS = (UiAutomator2RecoveryError, HTTPError, LocatorNotAdaptedError)


class BasePageCore:
    """页面对象底层核心基座：负责驱动绑定、平台识别、窗口尺寸缓存与定位器解析。"""

    def __init__(self, driver: Any) -> None:
        self.driver = driver
        self._platform_name = self._resolve_driver_platform(driver)

    @staticmethod
    def _resolve_driver_platform(driver: Any) -> str:
        """解析底层驱动真实所属平台 (android / harmonyos / ios)，固化在 Page 实例中。"""
        return resolve_driver_platform(driver)

    @property
    def platform(self) -> str:
        """获取当前页面绑定的设备平台。"""
        return self._platform_name

    def get_window_size_cached(self) -> dict[str, int | float]:
        """
        获取当前设备屏幕宽高并缓存至底层真实 Driver（同一会话内首次请求后 0ms 复用，
        会话重建时自动失效；鸿蒙建连预热写入的 _cached_window_size 也会直接命中）。
        """
        raw_driver = getattr(self.driver, "raw_driver", self.driver)
        cached = getattr(raw_driver, "_cached_window_size", None)
        if isinstance(cached, dict) and cached.get("width") and cached.get("height"):
            return cached
        try:
            size = self.driver.get_window_size()
            if isinstance(size, dict) and size.get("width") and size.get("height"):
                setattr(raw_driver, "_cached_window_size", size)
                return size
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass
        if self._platform_name == "ios":
            return {"width": 390, "height": 844}
        return {"width": 1080, "height": 2400}

    def _resolve_locator(self, locator: Any) -> Tuple[str, str]:
        """
        基于当前 Page 实例固化的 self._platform_name 实时解析目标平台定位器：
        1. 若传入 LazyLocator，按实例平台解析真实 (strategy, value) 元组；
        2. 若传入静态定位器元组，执行跨端合法性校验，在 iOS / 鸿蒙上提前拦截 Android 专属定位器。
        """
        if isinstance(locator, LazyLocator):
            return locator.resolve(self._platform_name)
        return validate_locator_for_platform(locator, self._platform_name)

