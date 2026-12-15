# -*- coding: utf-8 -*-
"""
iOS 平台聊天视频相册与视频气泡定位器 (XCUITest / WebDriverAgent 原生架构)
继承 _MediaSelectLocatorIos 复用基础相册定位（TODO: 视频预览播放/大小节点需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_ios import _ChatLocatorIos
from locators.chat_options.media_select_locator_ios import _MediaSelectLocatorIos


class _ChatVideoLocatorIos(_MediaSelectLocatorIos):
    """iOS 平台视频模块专属定位器"""

    # 相册网格中的视频特征
    VIDEO_ITEM_CONTAINER = _MediaSelectLocatorIos.PHOTO_VIDEO_ITEM                       # 视频缩略图容器
    VIDEO_DURATION = _MediaSelectLocatorIos.PHOTO_VIDEO_DURATION_VIEW                    # 视频时长文本 (如 00:05)
    VIDEO_CHECK_BOX = _MediaSelectLocatorIos.PHOTO_CHECK_BUTTON_VIDEO                    # 视频勾选框

    # 预览页 (真实 DOM：MMVideoPreviewPlay@2x，NSPredicate CONTAINS 默认区分大小写故使用 BEGINSWITH + CONTAINS[c])
    PREVIEW_VIDEO_PLAY = (                                                               # 预览页播放按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name BEGINSWITH 'MMVideoPreviewPlay' OR name CONTAINS[c] 'play' OR name CONTAINS '播放') AND visible == 1",
    )
    VIDEO_SIZE_TEXT = (                                                                  # 视频大小信息
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS 'MB' OR name CONTAINS 'KB')",
    )

    # 聊天页面中的视频气泡
    VIDEO_PLAY_BUTTON_ID = _ChatLocatorIos.VIDEO_PLAY_BUTTON_ID                          # 视频播放按钮 ID
    VIDEO_PLAY_BUTTON_ITEM = _ChatLocatorIos.VIDEO_PLAY_BUTTON_ITEM                      # 视频播放按钮
