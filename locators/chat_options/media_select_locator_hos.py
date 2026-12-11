# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天相册媒体选择通用定位器 (HarmonyOS ArkUI 专享架构)
直接继承 _CommonAlbumLocatorHos 复用全部网格/预览/发送栏定位，避免重复维护。
"""
from locators.chat.core.chat_panel_locator_hos import _ChatPanelLocatorHos
from locators.common.album_locator_hos import _CommonAlbumLocatorHos


class _MediaSelectLocatorHos(_CommonAlbumLocatorHos):
    """鸿蒙 NEXT 平台图片和视频选择面板通用定位器"""

    IMAGE_SELECT_ROOT_ID = _ChatPanelLocatorHos.MORE_ACTION_ROOT_ID
    IMAGE_SELECT_CONTENT_ID = _ChatPanelLocatorHos.MORE_ACTION_TEXT_ID
    IMAGE_SELECT_ROOT = _ChatPanelLocatorHos.BTN_ALBUM                                   # 加号面板“图片/相册”入口
