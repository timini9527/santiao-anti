# -*- coding: utf-8 -*-
"""
HarmonyOS NEXT 平台群公告子页面元素定位器 (ArkUI 架构，结构向 iOS 新版 UI 对齐)
顶部返回/标题/编辑与发布按钮直接继承 _CommonLocatorHos。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos


class _GroupNoticeLocatorHos(_CommonLocatorHos):
    """HarmonyOS NEXT 平台群公告编辑/查看子页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 群公告编辑框
    NOTICE_CONTENT_INPUT = (
        AppiumBy.XPATH,
        "//NavDestinationContent//*[self::TextArea or self::TextInput][1]",
    )
