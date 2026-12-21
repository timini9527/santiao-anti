# -*- coding: utf-8 -*-
"""
iOS 平台群公告子页面元素定位器 (XCUITest / WebDriverAgent 原生架构，已对照真机 DOM 校准)
顶部返回/标题/编辑与发布按钮直接继承 _CommonLocatorIos。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _GroupNoticeLocatorIos(_CommonLocatorIos):
    """iOS 平台群公告编辑/查看子页面定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 群公告编辑框 (命中外层可编辑 UITextView 节点，避开内层 TextKit 文本片段子节点)
    NOTICE_CONTENT_INPUT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextView' AND visible == 1",
    )
