# -*- coding: utf-8 -*-
"""
iOS 平台名片模块元素定位器 (XCUITest / WebDriverAgent 原生架构，群资料页已对照真机 DOM 校准)
仅保留名片入口与群聊名片详情相关定位。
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

    # ==================== 群聊名片详情（点击群名片进入的群资料页）====================
    GROUP_CARD_AVATAR = (                                                               # 群头像 (node_16: 内容区首个可见 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1`][1]",
    )
    GROUP_CARD_NAME = (                                                                 # 群名称 (node_18: 排除顶栏"群资料"与底部按钮文案)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther/XCUIElementTypeStaticText["
        "`visible == 1 AND name != '' AND name != '群资料' AND name != '发送消息'"
        " AND name != '发消息' AND name != '加入群聊' AND name != '进入群聊'`][1]",
    )
    GROUP_CARD_MEMBER_COUNT = (                                                         # 群成员数量 (未加群场景展示时命中)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label CONTAINS '人' OR label CONTAINS '成员') AND visible == 1",
    )
    JOIN_GROUP_STATUS_TEXT = (                                                          # 加入群状态
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label CONTAINS '已在群' OR label CONTAINS '加入群') AND visible == 1",
    )
    JOIN_GROUP_BTN = (                                                                  # 加入群聊 / 发送消息大按钮 (仅命中外层 Button，防内部 StaticText 重复)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'加入群聊', '发消息', '发送消息', '进入群聊'} AND visible == 1",
    )
