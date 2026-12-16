# -*- coding: utf-8 -*-
"""
聊天页面“+”号扩展面板跨端元素定位器入口
包含 Android 原生实现 (_ChatPanelLocatorAndroid) 与三端透明代理 (ChatPanelLocator)。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat.call.call_locator import _CallLocator
from locators.chat.core.chat_panel_locator_hos import _ChatPanelLocatorHos
from locators.chat.core.chat_panel_locator_ios import _ChatPanelLocatorIos
from locators.common.common_locator import _CommonLoactroAndroid


class _ChatPanelLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台聊天页面“+”号扩展面板的元素定位器"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 扩展面板主容器
    INPUT_MORE_PAGER = (AppiumBy.ID, f'{PACKAGE_ID}/input_more_pager')

    # 扩展面板主容器 - 功能
    LL_INPUT_MORE = (AppiumBy.ID, f'{PACKAGE_ID}/llInputMore')

    # 面板按钮项根容器 ID
    MORE_ACTION_ROOT_ID = f'{PACKAGE_ID}/more_action_root'
    MORE_ACTION_ROOT = (AppiumBy.ID, MORE_ACTION_ROOT_ID)

    # 面板按钮项文本 ID
    MORE_ACTION_TEXT_ID = f'{PACKAGE_ID}/more_action_text'
    MORE_ACTION_TEXT = (AppiumBy.ID, MORE_ACTION_TEXT_ID)

    # 常用功能项的静态 XPath 定位
    BTN_FILE = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="文件"]]')
    BTN_VOTE = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="投票"]]')
    BTN_SOLITAIRE = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="接龙"]]')
    BTN_COLLECTION = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="收藏"]]')
    BTN_CARD = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="名片"]]')
    BTN_LOCATION = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="位置"]]')
    BTN_VIDEO_CALL = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="视频通话"]]')
    BTN_ALBUM = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="图片"]]')
    BTN_CAMERA = (AppiumBy.XPATH, f'//*[@resource-id="{MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{MORE_ACTION_TEXT_ID}" and @text="拍摄"]]')

    # =========================================================================
    # 扩展面板二级弹窗（通话选择 ActionSheet）
    # =========================================================================
    BTN_POP_DIALOG_MORE_ONE1 = (AppiumBy.ID, f'{PACKAGE_ID}/btn_pop_dialog_more_one1')          # 语音通话容器
    POP_DIALOG_MORE_ONE_BTN1 = (AppiumBy.ID, f'{PACKAGE_ID}/pop_dialog_more_one_btn1')          # 语音通话按钮
    BTN_POP_DIALOG_MORE_ONE2 = (AppiumBy.ID, f'{PACKAGE_ID}/btn_pop_dialog_more_one2')          # 视频通话容器
    POP_DIALOG_MORE_ONE_BTN2 = (AppiumBy.ID, f'{PACKAGE_ID}/pop_dialog_more_one_btn2')          # 视频通话按钮
    BTN_CANCEL = (AppiumBy.ID, f'{PACKAGE_ID}/btn_cancel')                                      # 弹窗取消按钮

    IV_HANGUP = _CallLocator.IV_HANGUP

    @classmethod
    def get_panel_item_by_text(cls, text: str) -> Tuple[str, str]:
        """根据动态文本获取对应的面板按钮项"""
        return (AppiumBy.XPATH, f'//*[@resource-id="{cls.MORE_ACTION_ROOT_ID}" and .//*[@resource-id="{cls.MORE_ACTION_TEXT_ID}" and @text="{text}"]]')


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatPanelLocator(
    _ChatPanelLocatorHos,
    _ChatPanelLocatorAndroid,
    _ChatPanelLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端聊天“+”号扩展面板定位器（支持 IDE Ctrl+左键跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatPanelLocatorAndroid
    _harmony_cls = _ChatPanelLocatorHos
    _ios_cls = _ChatPanelLocatorIos
