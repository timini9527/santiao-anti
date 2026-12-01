# -*- coding: utf-8 -*-
"""
聊天长按菜单弹窗跨端元素定位器入口
包含 Android 原生实现 (_ChatLongPressLocatorAndroid) 与三端透明代理 (ChatLongPressLocator)。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat.core.chat_long_press_locator_hos import _ChatLongPressLocatorHos
from locators.chat.core.chat_long_press_locator_ios import _ChatLongPressLocatorIos
from locators.common.common_locator import _CommonLoactroAndroid


class _ChatLongPressLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台聊天长按菜单弹窗元素定位器"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # =========================================================================
    # 1. 长按菜单容器与菜单项
    # =========================================================================
    LONG_PRESS_MENU_CONTAINER = (AppiumBy.ID, f"{PACKAGE_ID}/gv_menu")                  # 长按菜单容器

    COPY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("复制")')              # 复制
    TRANSLATE = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("翻译")')         # 翻译
    COLLECTION = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("收藏")')        # 收藏
    FORWARD = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("转发")')           # 转发
    MULTI_SELECT = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("多选")')      # 多选
    REPLY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("回复")')             # 回复
    DELETE = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("删除")')            # 删除
    REVOKE = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("撤回")')            # 撤回
    ADD_EMOJI = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("添加表情")')     # 添加表情

    # =========================================================================
    # 2. 媒体类型定位（用于根据消息类型过滤气泡）
    # =========================================================================
    MEDIA_TYPE_MAP = {
        "text": (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description(".*text.*")'),
        "image": (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description(".*image.*")'),
        "video": (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description(".*video.*")'),
        "file": (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description(".*file.*")'),
        "card": (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description(".*card.*")'),
        "position": (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().description(".*position.*")'),
    }

    # =========================================================================
    # 3. 二次确认弹窗按钮
    # =========================================================================
    BTN_CONFIRM = _CommonLoactroAndroid.DIALOG_CONFIRM_BTN                              # 确定
    BTN_CANCEL = _CommonLoactroAndroid.DIALOG_CANCEL_BTN                                # 取消

    @classmethod
    def get_menu_item_by_name(cls, name: str) -> Tuple[str, str]:
        """根据菜单名称动态生成 Android 长按菜单项定位器"""
        return (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("{name}")')


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatLongPressLocator(
    _ChatLongPressLocatorHos,
    _ChatLongPressLocatorAndroid,
    _ChatLongPressLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端聊天长按菜单弹窗定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatLongPressLocatorAndroid
    _harmony_cls = _ChatLongPressLocatorHos
    _ios_cls = _ChatLongPressLocatorIos
