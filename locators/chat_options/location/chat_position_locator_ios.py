# -*- coding: utf-8 -*-
"""
iOS 平台位置消息与地图选点页面定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（TODO: 需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_ios import _ChatPanelLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatPositionLocatorIos(_CommonLocatorIos):
    """iOS 平台位置选择页面定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 位置入口（加号面板内）
    LOCATION_SELECT_ROOT_ID = _ChatPanelLocatorIos.MORE_ACTION_ROOT_ID
    LOCATION_SELECT_ROOT = _ChatPanelLocatorIos.MORE_ACTION_ROOT
    LOCATION_SELECT_TEXT = _ChatPanelLocatorIos.BTN_LOCATION                             # 位置入口文本
    LOCATION_SELECT_BTN = _ChatPanelLocatorIos.BTN_LOCATION                              # 位置入口按钮

    # 位置选择页面 (地图页)
    CANCEL_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "取消")                                  # 左上角取消按钮
    SEND_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "发送")                                    # 右上角发送按钮
    LOCATION_IVCENTERPIN = (                                                             # 地图中心定位针
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND (name CONTAINS 'pin' OR name CONTAINS 'location')",
    )
    LOCATION_BUTTON = (                                                                  # 定位当前位置按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS 'location' OR name CONTAINS '定位')",
    )

    # 搜索区域
    LOCATION_SEARCH_AREA = (                                                             # POI 列表容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTable' AND visible == 1",
    )
    LOCATION_SEARCH_EDITTEXT = (                                                         # 搜索输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    LOCATION_SEARCH_EDITTEXT_CLEAR = (                                                   # 搜索清除按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name == 'Clear text' OR name == '清除文本')",
    )
    LOCATION_SEARCH_CANCLE = (AppiumBy.ACCESSIBILITY_ID, "取消")                         # 搜索取消按钮

    # 位置列表 POI 标题与副标题
    LOCATION_TITLE = (                                                                   # 位置主标题
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[1]",
    )
    LOCATION_DETAIL_TITLE = (                                                            # 位置详细地址
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[2]",
    )
    LOCATION_SELECTED_ICON = (                                                           # 已选择位置勾选图标
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeImage",
    )

    # 保留定位项
    LOCATION_ZOOM_IN_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "放大")                        # 放大按钮
    LOCATION_ZOOM_OUT_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "缩小")                       # 缩小按钮
    LOCATION_NAME = (                                                                    # 地图详情页位置名称标题
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
