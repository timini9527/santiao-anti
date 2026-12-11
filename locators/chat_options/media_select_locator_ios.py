# -*- coding: utf-8 -*-
"""
iOS 平台聊天相册媒体选择通用定位器 (XCUITest / WebDriverAgent 原生架构)
直接继承 _CommonAlbumLocatorIos 复用全部网格/预览/发送栏定位，避免重复维护。
"""
from locators.chat.core.chat_panel_locator_ios import _ChatPanelLocatorIos
from locators.common.album_locator_ios import _CommonAlbumLocatorIos


class _MediaSelectLocatorIos(_CommonAlbumLocatorIos):
    """iOS 平台图片和视频选择面板通用定位器"""

    IMAGE_SELECT_ROOT_ID = _ChatPanelLocatorIos.MORE_ACTION_ROOT_ID
    IMAGE_SELECT_CONTENT_ID = _ChatPanelLocatorIos.MORE_ACTION_TEXT_ID
    IMAGE_SELECT_ROOT = _ChatPanelLocatorIos.BTN_ALBUM                                   # 加号面板“图片/相册”入口
