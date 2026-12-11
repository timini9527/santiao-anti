# -*- coding: utf-8 -*-
"""
iOS 平台名片模块元素定位器 (XCUITest / WebDriverAgent 原生架构)
仅保留名片入口与群聊名片详情相关定位（TODO: 群聊名片详情字段需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_ios import _ChatPanelLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatContactCardLocatorIos(_CommonLocatorIos):
    """iOS 平台名片模块特有定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # ==================== 名片入口（加号面板内）====================
    CONTACT_CARD_BTN_ID = "imCardIcon"
    CONTACT_CARD_BTN = _ChatPanelLocatorIos.BTN_CARD

    CONTACT_CARD_ROOT_ID = "more_action_root"
    CONTACT_CARD_CONTENT_ID = "more_action_content"
    CONTACT_CARD_ROOT = _ChatPanelLocatorIos.BTN_CARD

    # ==================== 群聊名片详情 ====================
    # 群头像（TODO: 需对照真机 DOM 复核）
    GROUP_CARD_AVATAR = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeImage[`visible == 1`][1]",
    )
    # 群名称（TODO: 需对照真机 DOM 复核）
    GROUP_CARD_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    # 群成员数量（TODO: 需对照真机 DOM 复核）
    GROUP_CARD_MEMBER_COUNT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label CONTAINS '人' OR label CONTAINS '成员')",
    )
    # 加入群状态（TODO: 需对照真机 DOM 复核）
    JOIN_GROUP_STATUS_TEXT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label CONTAINS '已在群' OR label CONTAINS '加入群')",
    )
    # 加入群聊 / 发送消息按钮
    JOIN_GROUP_BTN = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'加入群聊', '发消息', '发送消息', '进入群聊'}",
    )
