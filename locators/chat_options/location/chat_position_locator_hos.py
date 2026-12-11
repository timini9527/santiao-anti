# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台位置消息与地图选点页面定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查（TODO: 地图选点列表与中心针图标需对照鸿蒙真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_hos import _ChatPanelLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatPositionLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台位置选择页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 位置入口（加号面板内）
    LOCATION_SELECT_ROOT_ID = _ChatPanelLocatorHos.MORE_ACTION_ROOT_ID
    LOCATION_SELECT_ROOT = _ChatPanelLocatorHos.MORE_ACTION_ROOT
    LOCATION_SELECT_TEXT = _ChatPanelLocatorHos.BTN_LOCATION                             # 位置入口文本
    LOCATION_SELECT_BTN = _ChatPanelLocatorHos.BTN_LOCATION                              # 位置入口按钮

    # 位置选择页面 (地图页)
    CANCEL_BUTTON = HosBy.type_text("Text", "取消")                                      # 左上角取消按钮
    SEND_BUTTON = HosBy.type_text("Text", "发送")                                        # 右上角发送按钮
    LOCATION_IVCENTERPIN = (AppiumBy.XPATH, "//NavDestination//Stack/Image[1]")          # 地图中心定位针（待真机复核）
    LOCATION_BUTTON = (AppiumBy.XPATH, "//NavDestination//Stack/Image[last()]")          # 定位当前位置按钮（待真机复核）

    # 搜索区域
    LOCATION_SEARCH_AREA = HosBy.type_only("List")                                       # POI 搜索结果列表容器
    LOCATION_SEARCH_EDITTEXT = HosBy.type_only("TextInput")                              # 搜索输入框
    LOCATION_SEARCH_EDITTEXT_CLEAR = (AppiumBy.XPATH, "//Row[TextInput]//Image[last()]")  # 搜索框清除图标
    LOCATION_SEARCH_CANCLE = HosBy.type_text("Text", "取消")                             # 搜索区取消按钮

    # 位置列表 POI 标题与副标题
    LOCATION_TITLE = (AppiumBy.XPATH, "//List/ListItem//Text[1]")                        # 位置主标题
    LOCATION_DETAIL_TITLE = (AppiumBy.XPATH, "//List/ListItem//Text[2]")                 # 位置详细地址
    LOCATION_SELECTED_ICON = (AppiumBy.XPATH, "//List/ListItem//Image")                  # 已选择位置勾选图标

    # 保留定位项
    LOCATION_ZOOM_IN_BUTTON = HosBy.type_text("Text", "+")                               # 放大按钮
    LOCATION_ZOOM_OUT_BUTTON = HosBy.type_text("Text", "-")                              # 缩小按钮
    LOCATION_NAME = (AppiumBy.XPATH, "//NavDestination//Column/Text[1]")                 # 地图详情页位置名称标题
