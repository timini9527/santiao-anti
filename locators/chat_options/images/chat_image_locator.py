# -*- coding: utf-8 -*-
"""
聊天图片相册与图片气泡跨端定位器入口
包含 Android 原生实现 (_ChatImageLocatorAndroid) 与三端透明代理 (ChatImageLocator)。
"""
from core.locator_manager import DynamicLocatorMeta
from locators.chat.core.chat_locator import _ChatLocatorAndroid
from locators.chat_options.images.chat_image_locator_hos import _ChatImageLocatorHos
from locators.chat_options.images.chat_image_locator_ios import _ChatImageLocatorIos
from locators.chat_options.media_select_locator import _MediaSelectLocatorAndroid


class _ChatImageLocatorAndroid(_MediaSelectLocatorAndroid):
    """Android 平台聊天图片相册与图片气泡元素定位器（网格与定向过滤继承自 _MediaSelectLocatorAndroid）"""

    IMAGE_ID = _ChatLocatorAndroid.IMAGE_ID
    IMAGE_ITEM = _ChatLocatorAndroid.IMAGE_ITEM


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatImageLocator(
    _ChatImageLocatorHos,
    _ChatImageLocatorAndroid,
    _ChatImageLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端聊天图片相册与图片气泡定位器（支持 IDE Ctrl+左键跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatImageLocatorAndroid
    _harmony_cls = _ChatImageLocatorHos
    _ios_cls = _ChatImageLocatorIos
