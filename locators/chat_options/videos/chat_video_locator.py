# -*- coding: utf-8 -*-
"""
聊天视频相册与视频气泡跨端定位器入口
包含 Android 原生实现 (_ChatVideoLocatorAndroid) 与三端透明代理 (ChatVideoLocator)。
"""
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat.core.chat_locator import _ChatLocatorAndroid
from locators.chat_options.media_select_locator import _MediaSelectLocatorAndroid
from locators.chat_options.videos.chat_video_locator_hos import _ChatVideoLocatorHos
from locators.chat_options.videos.chat_video_locator_ios import _ChatVideoLocatorIos


class _ChatVideoLocatorAndroid(_MediaSelectLocatorAndroid):
    """Android 平台视频模块专属定位器"""

    # ==================== 相册网格中的视频特征 ====================
    VIDEO_ITEM_CONTAINER = (AppiumBy.ID, f'{_MediaSelectLocatorAndroid.PACKAGE_ID}/iv_video_icon')  # 视频左下角小图标
    VIDEO_DURATION = (AppiumBy.ID, f'{_MediaSelectLocatorAndroid.PACKAGE_ID}/tv_duration')          # 视频时长文本 (如 00:05)
    VIDEO_CHECK_BOX = (AppiumBy.ID, f'{_MediaSelectLocatorAndroid.PACKAGE_ID}/select_right_ll')     # 视频勾选框

    # 预览页
    PREVIEW_VIDEO_PLAY = (AppiumBy.ID, f'{_MediaSelectLocatorAndroid.PACKAGE_ID}/iv_play_video')    # 预览页中央播放按钮
    VIDEO_SIZE_TEXT = (AppiumBy.ID, f'{_MediaSelectLocatorAndroid.PACKAGE_ID}/tv_video_size')       # 视频大小信息

    # ==================== 聊天页面中的视频气泡 ====================
    VIDEO_PLAY_BUTTON_ID = _ChatLocatorAndroid.VIDEO_PLAY_BUTTON_ID                                 # 视频播放按钮 ID
    VIDEO_PLAY_BUTTON_ITEM = _ChatLocatorAndroid.VIDEO_PLAY_BUTTON_ITEM                             # 视频播放按钮


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatVideoLocator(
    _ChatVideoLocatorHos,
    _ChatVideoLocatorAndroid,
    _ChatVideoLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端聊天视频相册与视频气泡定位器（支持 IDE Ctrl+左键跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatVideoLocatorAndroid
    _harmony_cls = _ChatVideoLocatorHos
    _ios_cls = _ChatVideoLocatorIos

