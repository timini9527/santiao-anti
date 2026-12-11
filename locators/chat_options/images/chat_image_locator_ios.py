# -*- coding: utf-8 -*-
"""
iOS 平台聊天图片相册与图片气泡定位器 (XCUITest / WebDriverAgent 原生架构)
继承 _MediaSelectLocatorIos 复用全部相册网格与过滤定位，并接入 _ChatLocatorIos 图片气泡定位。
"""
from locators.chat.core.chat_locator_ios import _ChatLocatorIos
from locators.chat_options.media_select_locator_ios import _MediaSelectLocatorIos


class _ChatImageLocatorIos(_MediaSelectLocatorIos):
    """iOS 平台聊天图片相册与图片气泡元素定位器"""

    IMAGE_ID = _ChatLocatorIos.IMAGE_ID
    IMAGE_ITEM = _ChatLocatorIos.IMAGE_ITEM                                              # 聊天流图片气泡
