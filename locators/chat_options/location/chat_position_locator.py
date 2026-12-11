# -*- coding: utf-8 -*-
"""
位置消息与地图选点页面跨端元素定位器入口
包含 Android 原生实现 (_ChatPositionLocatorAndroid) 与三端透明代理 (ChatPositionLocator)。
"""
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat.core.chat_panel_locator import _ChatPanelLocatorAndroid
from locators.chat_options.location.chat_position_locator_hos import _ChatPositionLocatorHos
from locators.chat_options.location.chat_position_locator_ios import _ChatPositionLocatorIos
from locators.common.common_locator import _CommonLoactroAndroid


class _ChatPositionLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台位置选择页面定位器"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # ==================== 位置入口（加号面板内）====================
    LOCATION_SELECT_ROOT_ID = _ChatPanelLocatorAndroid.MORE_ACTION_ROOT_ID
    LOCATION_SELECT_ROOT = _ChatPanelLocatorAndroid.MORE_ACTION_ROOT
    LOCATION_SELECT_TEXT = _ChatPanelLocatorAndroid.BTN_LOCATION
    LOCATION_SELECT_BTN = _ChatPanelLocatorAndroid.BTN_LOCATION

    # ==================== 位置选择页面 (地图页) ====================
    CANCEL_BUTTON = (AppiumBy.ID, f'{PACKAGE_ID}/left_text')                             # 左上角取消按钮
    SEND_BUTTON = (AppiumBy.ID, f'{PACKAGE_ID}/right_text')                              # 右上角发送按钮
    LOCATION_IVCENTERPIN = (AppiumBy.ID, f'{PACKAGE_ID}/ivCenterPin')                    # 地图展示当前的位置
    LOCATION_BUTTON = (AppiumBy.ID, f'{PACKAGE_ID}/backLocation')                        # 定位当前位置按钮

    # 搜索区域
    LOCATION_SEARCH_AREA = (AppiumBy.ID, f'{PACKAGE_ID}/position_rv')                    # 搜索区域容器的 position_rv 控件
    LOCATION_SEARCH_EDITTEXT = (AppiumBy.ID, f'{PACKAGE_ID}/edit_search')                # 搜索区域的 edit_search 控件
    LOCATION_SEARCH_EDITTEXT_CLEAR = (AppiumBy.ID, f'{PACKAGE_ID}/edit_search')          # 搜索区域的 edit_search 控件
    LOCATION_SEARCH_CANCLE = (AppiumBy.ID, f'{PACKAGE_ID}/position_cancel')              # 搜索区域的取消按钮

    # 位置标题
    LOCATION_TITLE = (AppiumBy.ID, f'{PACKAGE_ID}/locationTitle')
    LOCATION_DETAIL_TITLE = (AppiumBy.ID, f'{PACKAGE_ID}/locationDetail')
    LOCATION_SELECTED_ICON = (AppiumBy.ID, f'{PACKAGE_ID}/locationSelected')

    # === 下面3个元素暂时保留
    LOCATION_ZOOM_IN_BUTTON = (AppiumBy.ID, f'{PACKAGE_ID}/iv_zoomin')                   # 放大按钮
    LOCATION_ZOOM_OUT_BUTTON = (AppiumBy.ID, f'{PACKAGE_ID}/iv_zoom_out')                # 缩小按钮
    LOCATION_NAME = (AppiumBy.ID, f'{PACKAGE_ID}/bubble_title')                          # 位置名称标题


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatPositionLocator(
    _ChatPositionLocatorHos,
    _ChatPositionLocatorAndroid,
    _ChatPositionLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端位置消息与地图选点定位器（支持 IDE Ctrl+左键跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatPositionLocatorAndroid
    _harmony_cls = _ChatPositionLocatorHos
    _ios_cls = _ChatPositionLocatorIos








