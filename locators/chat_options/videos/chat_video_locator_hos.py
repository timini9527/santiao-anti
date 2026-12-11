# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天视频相册与视频气泡定位器 (HarmonyOS ArkUI 专享架构)
继承 _MediaSelectLocatorHos 复用基础相册定位（TODO: 视频预览播放/大小节点需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_hos import _ChatLocatorHos
from locators.chat_options.media_select_locator_hos import _MediaSelectLocatorHos
from locators.common.hos_by import HosBy


class _ChatVideoLocatorHos(_MediaSelectLocatorHos):
    """鸿蒙 NEXT 平台视频模块专属定位器"""

    # 相册网格中的视频特征
    VIDEO_ITEM_CONTAINER = (AppiumBy.XPATH, "//GridItem[.//Text[contains(@text, ':')]]")  # 视频项容器
    VIDEO_DURATION = _MediaSelectLocatorHos.PHOTO_VIDEO_DURATION_VIEW                    # 视频时长文本 (如 00:05)
    VIDEO_CHECK_BOX = _MediaSelectLocatorHos.PHOTO_CHECK_BUTTON_VIDEO                    # 视频勾选框

    # 预览页
    PREVIEW_VIDEO_PLAY = (AppiumBy.XPATH, "//NavDestination//Stack/Image[last()]")       # 预览页播放按钮（待真机复核）
    VIDEO_SIZE_TEXT = HosBy.text_regex("(KB|MB|GB|B)$", comp_type="Text")                # 视频大小信息

    # 聊天页面中的视频气泡
    VIDEO_PLAY_BUTTON_ID = _ChatLocatorHos.VIDEO_PLAY_BUTTON_ID                          # 视频播放按钮 ID
    VIDEO_PLAY_BUTTON_ITEM = _ChatLocatorHos.VIDEO_PLAY_BUTTON_ITEM                      # 视频播放按钮
