# -*- coding: utf-8 -*-
"""
图片和视频选择面板跨端通用定位器入口
包含 Android 原生实现 (_MediaSelectLocatorAndroid) 与三端透明代理 (MediaSelectLocator)。
"""
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat_options.media_select_locator_hos import _MediaSelectLocatorHos
from locators.chat_options.media_select_locator_ios import _MediaSelectLocatorIos
from locators.common.album_locator import _CommonAlbumLocatorAndroid


class _MediaSelectLocatorAndroid(_CommonAlbumLocatorAndroid):
    """Android 平台图片和视频选择面板的通用定位器"""

    PACKAGE_ID = _CommonAlbumLocatorAndroid.PACKAGE_ID

    IMAGE_SELECT_ROOT_ID = f'{PACKAGE_ID}/more_action_root'
    IMAGE_SELECT_CONTENT_ID = f'{PACKAGE_ID}/more_action_content'
    IMAGE_SELECT_ROOT = (AppiumBy.XPATH, f'//*[@resource-id="{IMAGE_SELECT_ROOT_ID}" and .//*[@text="图片"]]')


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class MediaSelectLocator(
    _MediaSelectLocatorHos,
    _MediaSelectLocatorAndroid,
    _MediaSelectLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端图片与视频选择面板定位器（支持 IDE Ctrl+左键跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _MediaSelectLocatorAndroid
    _harmony_cls = _MediaSelectLocatorHos
    _ios_cls = _MediaSelectLocatorIos
