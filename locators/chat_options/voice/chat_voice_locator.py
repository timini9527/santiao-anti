# -*- coding: utf-8 -*-
"""
语音消息与录音交互跨端元素定位器入口
包含 Android 原生实现 (_ChatVoiceLocatorAndroid) 与三端透明代理 (ChatVoiceLocator)。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat.core.chat_locator import _ChatLocatorAndroid
from locators.chat_options.voice.chat_voice_locator_hos import _ChatVoiceLocatorHos
from locators.chat_options.voice.chat_voice_locator_ios import _ChatVoiceLocatorIos


class _ChatVoiceLocatorAndroid(_ChatLocatorAndroid):
    """Android 平台语音消息与录音交互元素定位器"""

    PACKAGE_ID = _ChatLocatorAndroid.PACKAGE_ID

    # ==== 语音输入相关定位 ====
    VOICE_PRESS_BUTTON = (AppiumBy.ID, f'{PACKAGE_ID}/voice_press_btn')                         # 按住说话按钮
    VOICE_RECORD_PREVIEW_ACTION = (AppiumBy.ID, f'{PACKAGE_ID}/voice_record_preview_action')    # 试听按钮
    VOICE_RECORD_CANCEL_ACTION = (AppiumBy.ID, f'{PACKAGE_ID}/voice_record_cancel_action')      # 录制时取消按钮
    VOICE_RECORD_HINT = (AppiumBy.ID, f'{PACKAGE_ID}/voice_record_hint')                        # 录制时提示文案
    VOICE_RECORD_TIME = (AppiumBy.ID, f'{PACKAGE_ID}/voice_record_time')                        # 语音时长
    VOICE_PREVIEW_PLAY_ACTION = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_play_action')        # 播放按钮
    VOICE_PREVIEW_ROUTE_STATUS = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_route_status')      # 听筒或外放文案状态
    VOICE_PREVIEW_ROUTE_ACTION = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_route_action')      # 听筒或外放切换按钮
    VOICE_PREVIEW_ROUTE_LABEL = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_route_label')        # 听筒或外放按钮文字
    VOICE_PREVIEW_CANCEL_ACTION = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_cancel_action')    # 试听下取消按钮
    VOICE_PREVIEW_CANCEL_LABEL = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_cancel_label')      # 试听下取消按钮文字
    VOICE_PREVIEW_SEND_ACTION = (AppiumBy.ID, f'{PACKAGE_ID}/voice_preview_send_action')        # 试听下发送按钮
    VOICE_RECORD_OVERLAY = (AppiumBy.ID, f'{PACKAGE_ID}/voice_record_overlay')                  # 录音悬浮窗

    # 语音时长与状态
    VOICE_DURATION_ID = f'{PACKAGE_ID}/duration'
    VOICE_DURATION_ITEM = (AppiumBy.ID, VOICE_DURATION_ID)                                      # 语音时长
    VOICE_FAIL_MSG_ID = _ChatLocatorAndroid.FAIL_MSG_ID
    VOICE_FAIL_MSG = _ChatLocatorAndroid.FAIL_MSG                                               # 发送消息失败状态

    @classmethod
    def get_voice_message_locator(cls, text: str) -> Tuple[str, str]:
        """按语音提示或时长文本模糊定位。"""
        return (AppiumBy.XPATH, f'//*[contains(@text, "{text}")]')

    @classmethod
    def get_latest_voice_message_status_locator(cls, time_text: int) -> Tuple[str, str]:
        """定位指定时长语音消息的发送状态图标(红点)。"""
        xpath = (
            f'(//*[@resource-id="{cls.MESSAGES_LIST_ID}"]'
            f'//*[contains(@resource-id, "{cls.VOICE_DURATION_ID}") and contains(@text, "{time_text}")])[last()]'
            f'/following-sibling::*[@resource-id="{cls.FAIL_MSG_ID}"]'
        )
        return (AppiumBy.XPATH, xpath)


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatVoiceLocator(
    _ChatVoiceLocatorHos,
    _ChatVoiceLocatorAndroid,
    _ChatVoiceLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端语音消息与录音交互定位器（支持 IDE Ctrl+左键跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatVoiceLocatorAndroid
    _harmony_cls = _ChatVoiceLocatorHos
    _ios_cls = _ChatVoiceLocatorIos
