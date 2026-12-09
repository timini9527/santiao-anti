from common.base.device_base import DeviceBase
from common.base.interaction_base import InteractionBase
from common.base.page_core import FATAL_DRIVER_EXCEPTIONS

__all__ = ["BasePage", "FATAL_DRIVER_EXCEPTIONS"]


class BasePage(InteractionBase, DeviceBase):
    """
    三端页面对象统一门面基类（Android / iOS / HarmonyOS）。

    按显式单向无环分层继承聚合底层能力：
    BasePageCore -> ElementBase -> GestureBase -> InteractionBase
                                -> DeviceBase
    """
