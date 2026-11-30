# -*- coding: utf-8 -*-
"""
iOS 平台聊天长按菜单弹窗元素定位器 (XCUITest / WebDriverAgent 原生架构)
基于真实 iOS 长按弹窗 DOM 校准：菜单项外层为 XCUIElementTypeButton（name 为空），
菜单文案位于其子级可见 XCUIElementTypeStaticText 上，统一采用 IOS_CLASS_CHAIN 直查。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_ios import _ChatLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


def _ios_menu_item(name: str) -> Tuple[str, str]:
    """构建 iOS 长按弹窗菜单项定位器（限定父级 Button，直通单次 WDA 快照极速查找）。"""
    safe_name = str(name).replace("'", "\\'")
    return (
        AppiumBy.IOS_CLASS_CHAIN,
        f"**/XCUIElementTypeButton/XCUIElementTypeStaticText[`name == '{safe_name}' AND visible == 1`]",
    )


class _ChatLongPressLocatorIos(_CommonLocatorIos):
    """iOS 平台聊天长按菜单弹窗元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 长按菜单容器与菜单项（基于 iOS 真实弹窗 DOM 校准）
    # =========================================================================
    LONG_PRESS_MENU_CONTAINER = (                                                       # 长按菜单弹窗容器（匹配任意可见菜单项）
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeButton/XCUIElementTypeStaticText["
        "`name IN {'复制', '翻译', '收藏', '转发', '回复', '撤回', '删除', '多选', '添加表情', '听筒', '扬声器'}"
        " AND visible == 1`]",
    )

    COPY = _ios_menu_item("复制")                                                       # 复制
    TRANSLATE = _ios_menu_item("翻译")                                                  # 翻译
    COLLECTION = _ios_menu_item("收藏")                                                 # 收藏
    FORWARD = _ios_menu_item("转发")                                                    # 转发
    REPLY = _ios_menu_item("回复")                                                      # 回复
    REVOKE = _ios_menu_item("撤回")                                                     # 撤回
    DELETE = _ios_menu_item("删除")                                                     # 删除
    MULTI_SELECT = _ios_menu_item("多选")                                               # 多选
    ADD_EMOJI = _ios_menu_item("添加表情")                                              # 添加表情

    # =========================================================================
    # 2. 媒体类型气泡映射（复用已校准的 iOS 聊天流定位器）
    # =========================================================================
    MEDIA_TYPE_MAP = {
        "text": _ChatLocatorIos.MESSAGE_CONTENT_ITEM,
        "image": _ChatLocatorIos.IMAGE_ITEM,
        "video": _ChatLocatorIos.VIDEO_PLAY_BUTTON_ITEM,
        "file": _ChatLocatorIos.FILE_CARD_ITEM,
        "card": _ChatLocatorIos.PROFILE_CARD_ITEM,
        "position": _ChatLocatorIos.LOCATION_CARD_ITEM,
    }

    # =========================================================================
    # 3. 二次确认弹窗按钮
    # =========================================================================
    BTN_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN                                  # 确定
    BTN_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN                                    # 取消

    @classmethod
    def get_menu_item_by_name(cls, name: str) -> Tuple[str, str]:
        """根据菜单名称动态生成 iOS 长按菜单项定位器"""
        return _ios_menu_item(name)
