# -*- coding: utf-8 -*-
"""
iOS 平台位置消息与地图选点页面定位器 (XCUITest / WebDriverAgent 原生架构，已对照 STMapLocation 真机 DOM 校准)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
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

    # 位置选择页与地图详情页通用顶栏返回按钮 (位置选择页为 BackButton，地图详情页为空名 Button，均为导航栏第 1 个可见 Button)
    CANCEL_BUTTON = (                                                                    # 左上角返回/取消按钮
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][1]",
    )
    SEND_BUTTON = (                                                                      # 右上角发送按钮 (文本“发送”为 visible=false，真实可点节点为导航栏末个可见 Button)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][-1]",
    )
    LOCATION_IVCENTERPIN = (AppiumBy.ACCESSIBILITY_ID, "ic_chat_position_positioning")   # 地图中心定位针
    LOCATION_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "ic chat position back to the o")      # 回到当前位置按钮

    # 搜索区域与 POI 列表容器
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
        "type == 'XCUIElementTypeButton' AND (name == 'Clear text' OR name == '清除文本') AND visible == 1",
    )
    LOCATION_SEARCH_CANCLE = (AppiumBy.ACCESSIBILITY_ID, "取消")                         # 搜索取消按钮

    # 位置列表 POI 标题、副标题与选中勾选图标 (严格过滤屏外不可见 Cell 与未选中空 Image)
    LOCATION_TITLE = (                                                                   # 位置主标题 (可见 Cell 第 1 个可见 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    LOCATION_DETAIL_TITLE = (                                                            # 位置详细地址 (可见 Cell 第 2 个可见 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][2]",
    )
    LOCATION_SELECTED_ICON = (AppiumBy.ACCESSIBILITY_ID, "ic_choice_selected_48")        # 已选择位置勾选图标 (仅选中行具备该 ID)

    # 地图详情页面 (NavigationBar name="位置详情"，无独立放大/缩小按钮，标注文本位于 AnnotationContainer 下)
    MAP_DETAIL_TITLE = (                                                                 # 地图详情页顶部标题“位置详情”
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '位置详情' AND visible == 1",
    )
    MAP_VIEW = (                                                                         # 地图详情页原生 Apple Map 容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeMap' AND visible == 1",
    )
    LOCATION_NAME = (                                                                    # 地图详情页标注点位置名称与地址 (排除“我的位置”)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[`name == 'AnnotationContainer'`]"
        "/XCUIElementTypeOther[`visible == 1 AND name != '我的位置' AND name != ''`][1]",
    )
    LOCATION_ZOOM_IN_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "放大")                        # 保留兼容项 (iOS 原生地图页采用双指缩放)
    LOCATION_ZOOM_OUT_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "缩小")                       # 保留兼容项 (iOS 原生地图页采用双指缩放)
