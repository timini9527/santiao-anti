# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天图片相册与图片气泡定位器 (HarmonyOS ArkUI 专享架构)
继承 _MediaSelectLocatorHos 复用全部相册网格与过滤定位，并接入 _ChatLocatorHos 图片气泡定位。
"""
from locators.chat.core.chat_locator_hos import _ChatLocatorHos
from locators.chat_options.media_select_locator_hos import _MediaSelectLocatorHos


class _ChatImageLocatorHos(_MediaSelectLocatorHos):
    """鸿蒙 NEXT 平台聊天图片相册与图片气泡元素定位器"""

    IMAGE_ID = _ChatLocatorHos.IMAGE_ID
    IMAGE_ITEM = _ChatLocatorHos.IMAGE_ITEM                                              # 聊天流图片气泡
