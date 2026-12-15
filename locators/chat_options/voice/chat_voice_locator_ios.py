# -*- coding: utf-8 -*-
"""
iOS 平台语音消息与录音交互元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（TODO: 需对照真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_ios import _ChatLocatorIos


class _ChatVoiceLocatorIos(_ChatLocatorIos):
    """iOS 平台语音消息与录音控制元素定位器"""

    PACKAGE_ID = _ChatLocatorIos.PACKAGE_ID

    # ==== 语音输入相关定位 ====
    VOICE_PRESS_BUTTON = (                                                                    # 按住说话按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND (name CONTAINS '按住' OR name CONTAINS '说话' OR label CONTAINS '按住')",
    )
    VOICE_RECORD_PREVIEW_ACTION = (AppiumBy.ACCESSIBILITY_ID, "试听")                         # 试听按钮
    VOICE_RECORD_CANCEL_ACTION = (AppiumBy.ACCESSIBILITY_ID, "取消")                          # 录制时取消按钮
    VOICE_RECORD_HINT = (                                                                     # 录制时提示文案
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '松开' OR name CONTAINS '取消' OR name CONTAINS '上滑')",
    )
    VOICE_RECORD_TIME = (                                                                     # 录制语音时长
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name MATCHES '\\\\d{1,2}:\\\\d{2}' OR name MATCHES '\\\\d+[\"″\\']')",
    )
    VOICE_PREVIEW_PLAY_ACTION = (                                                             # 播放按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND (name == '播放' OR name == '试听')",
    )
    VOICE_PREVIEW_ROUTE_STATUS = (                                                            # 听筒或外放文案状态
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} "
        "AND (name CONTAINS '听筒' OR name CONTAINS '扬声器' OR name CONTAINS '外放')",
    )
    VOICE_PREVIEW_ROUTE_ACTION = VOICE_PREVIEW_ROUTE_STATUS                                   # 听筒或外放切换按钮
    VOICE_PREVIEW_ROUTE_LABEL = VOICE_PREVIEW_ROUTE_STATUS                                    # 听筒或外放按钮文字
    VOICE_PREVIEW_CANCEL_ACTION = (AppiumBy.ACCESSIBILITY_ID, "取消")                         # 试听下取消按钮
    VOICE_PREVIEW_CANCEL_LABEL = VOICE_PREVIEW_CANCEL_ACTION                                  # 试听下取消按钮文字
    VOICE_PREVIEW_SEND_ACTION = (AppiumBy.ACCESSIBILITY_ID, "发送")                           # 试听下发送按钮
    VOICE_RECORD_OVERLAY = VOICE_RECORD_HINT                                                  # 录音悬浮窗锚点

    # 语音时长与状态
    VOICE_DURATION_ID = "voice_duration"
    VOICE_DURATION_ITEM = _ChatLocatorIos.AUDIO_BUBBLE                                        # 聊天流语音气泡 (与 AUDIO_BUBBLE 同源)
    VOICE_FAIL_MSG_ID = _ChatLocatorIos.FAIL_MSG_ID
    VOICE_FAIL_MSG = _ChatLocatorIos.FAIL_MSG                                                 # 发送消息失败状态

    @classmethod
    def get_voice_message_locator(cls, text: str) -> Tuple[str, str]:
        """按语音提示或时长文本匹配 iOS 元素（兼容 Button 语音气泡与 StaticText 文本）。"""
        safe = str(text).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeButton', 'XCUIElementTypeStaticText'}} AND (name CONTAINS '{safe}' OR label CONTAINS '{safe}')",
        )

    @classmethod
    def get_latest_voice_message_status_locator(cls, time_text: int) -> Tuple[str, str]:
        """定位指定时长最新语音消息的发送失败红点（iOS 聊天 Table 倒置，[1] 为最新一条匹配语音）。"""
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            "**/XCUIElementTypeTable[`visible == 1`][-1]"
            f"/XCUIElementTypeCell[$type == 'XCUIElementTypeButton' AND visible == 1 AND name BEGINSWITH '语音,' AND name CONTAINS '{time_text}'$][1]"
            f"/XCUIElementTypeButton[`name == '{cls.VOICE_FAIL_MSG_ID}'`]",
        )
