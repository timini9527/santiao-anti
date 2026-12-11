# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台名片模块元素定位器 (HarmonyOS ArkUI 专享架构)
仅保留名片入口与群聊名片详情相关定位（TODO: 群聊名片详情字段需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_hos import _ChatPanelLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatContactCardLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台名片模块特有定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # ==================== 名片入口（加号面板内）====================
    CONTACT_CARD_BTN_ID = "__ContactCardBtn__"
    CONTACT_CARD_BTN = _ChatPanelLocatorHos.BTN_CARD

    CONTACT_CARD_ROOT_ID = "__ContactCardRoot__"
    CONTACT_CARD_CONTENT_ID = "__ContactCardContent__"
    CONTACT_CARD_ROOT = _ChatPanelLocatorHos.BTN_CARD

    # ==================== 群聊名片详情 ====================
    # 群头像（TODO: 需对照真机 DOM 复核）
    GROUP_CARD_AVATAR = (AppiumBy.XPATH, "//NavDestinationContent//Column//Image")
    # 群名称（TODO: 需对照真机 DOM 复核）
    GROUP_CARD_NAME = (AppiumBy.XPATH, "(//NavDestinationContent//Column/Text)[1]")
    # 群成员数量（TODO: 需对照真机 DOM 复核）
    GROUP_CARD_MEMBER_COUNT = HosBy.text_regex(r".*(人|成员).*", comp_type="Text")
    # 加入群状态（TODO: 需对照真机 DOM 复核）
    JOIN_GROUP_STATUS_TEXT = HosBy.text_regex(r".*(已在群|加入群|群聊).*", comp_type="Text")
    # 加入群聊 / 发送消息按钮
    JOIN_GROUP_BTN = HosBy.text_regex(r"^(加入群聊|发消息|发送消息|进入群聊)$", comp_type="Text")
