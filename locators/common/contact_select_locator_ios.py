# -*- coding: utf-8 -*-
"""
iOS 平台通用好友/群聊选择组件元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（TODO: 需对照真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ContactSelectLocatorIos(_CommonLocatorIos):
    """iOS 平台通用好友/群聊选择组件定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 顶部导航栏与二次弹窗公共映射
    TOP_IV_BACK_BTN = _CommonLocatorIos.TOP_IV_BACK_BTN
    TOP_TV_TITLE = _CommonLocatorIos.TOP_TV_TITLE
    TOP_IV_ACTION_BTN = _CommonLocatorIos.TOP_IV_ACTION_BTN
    IV_BACK_BTN = _CommonLocatorIos.TOP_IV_BACK_BTN
    TV_TITLE = _CommonLocatorIos.TOP_TV_TITLE
    TV_FB_ACTION = _CommonLocatorIos.TOP_IV_CONFIRM_BTN

    SECOND_DIALOG_CONTAINER = _CommonLocatorIos.DIALOG_CONTAINER
    SECOND_DIALOG_TITLE = _CommonLocatorIos.DIALOG_CONFIRM_TITLE
    SECOND_DIALOG_CANCEL_BUTTON = _CommonLocatorIos.DIALOG_CANCEL_BTN
    SECOND_DIALOG_CONFIRM_BUTTON = _CommonLocatorIos.DIALOG_CONFIRM_BTN

    # 创建新的会话入口
    CREATE_NEW_CONVERSATION = (AppiumBy.ACCESSIBILITY_ID, "创建新的会话")

    # 搜索框
    SEARCH_EDIT = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    SEARCH_CLEAR = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name IN {'清除文本', 'Clear text', 'ic_clear'} OR label IN {'清除文本', 'Clear text'})",
    )
    SEARCH_ICON = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND (name CONTAINS 'search' OR label CONTAINS '搜索')",
    )

    # 列表容器
    CONTACT_LIST_RV = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTable', 'XCUIElementTypeCollectionView'} AND visible == 1",
    )
    RECYCLER_VIEW = CONTACT_LIST_RV

    # 好友条目元素
    CONTACT_FIRST_CHAR = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeOther/XCUIElementTypeStaticText",
    )
    CONTACT_CHECK = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell/XCUIElementTypeButton",
    )
    CONTACT_AVATAR = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell/XCUIElementTypeImage",
    )
    CONTACT_ITEM_ROW = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell",
    )
    CONTACT_NAME_ID = "tv_name"
    CONTACT_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell/XCUIElementTypeStaticText",
    )

    # 右侧字母索引栏
    INDEX_BAR = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeOther' AND (name CONTAINS '索引' OR name CONTAINS 'index')",
    )

    # 会话与转发页面
    CONVERSATION_NAME = CONTACT_NAME
    CREATE_GROUP = (AppiumBy.ACCESSIBILITY_ID, "创建新聊天")
    FRIEND_RV_ID = "friend_rv"
    FRIEND_RV = CONTACT_LIST_RV
    FRIEND_NAME_ID = "friend_name"
    FRIEND_NAME = CONTACT_NAME
    RV_FRIENDS_ID = "rv_friends"
    RV_FRIENDS = CONTACT_LIST_RV

    # 好友选择勾选按钮
    CB_SELECT_ID = "cb_select"
    CB_SELECT = CONTACT_CHECK
    CB_SELECT_NO_CHECK = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[not(.//XCUIElementTypeStaticText[@label='Abel 江湖' or @label='black'])]"
        "//XCUIElementTypeButton[@value!='1' or not(@value)]",
    )
    CB_SELECT_CHECKED = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (value == '1' OR selected == 1)",
    )

    @classmethod
    def get_contact_by_name(cls, name: str) -> Tuple[str, str]:
        """通过好友名称精确获取 iOS 好友条目定位器。"""
        safe_name = str(name).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type == 'XCUIElementTypeStaticText' AND (label == '{safe_name}' OR name == '{safe_name}')",
        )

    @classmethod
    def get_forward_contact_by_name(cls, name: str) -> Tuple[str, str]:
        """通过名称精确获取 iOS 转发目标条目定位器。"""
        return cls.get_contact_by_name(name)

    @classmethod
    def get_group_by_name(cls, name: str) -> Tuple[str, str]:
        """通过群名称精确获取 iOS 群聊条目定位器。"""
        return cls.get_contact_by_name(name)

    @classmethod
    def get_checkbox_by_contact_name(cls, name: str) -> Tuple[str, str]:
        """通过好友名称定位该行内的 iOS 勾选按钮。"""
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='{name}' or @name='{name}']]"
            f"//XCUIElementTypeButton[1]",
        )
