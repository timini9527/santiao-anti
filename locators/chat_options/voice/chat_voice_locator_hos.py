# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台语音消息与录音交互元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查（TODO: 录音悬浮窗及试听区部分图标需对照真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_hos import _ChatLocatorHos
from locators.common.hos_by import HosBy


class _ChatVoiceLocatorHos(_ChatLocatorHos):
    """鸿蒙 NEXT 平台语音消息与录音控制元素定位器"""

    PACKAGE_ID = _ChatLocatorHos.PACKAGE_ID

    # ==== 语音输入相关定位（已对照鸿蒙真机录音悬浮层 XML 校准）====
    # 不限定 comp_type（兼容 ArkUI Button / Text），避免正则 \s 在设备端引擎异常
    VOICE_PRESS_BUTTON = HosBy.text_regex("^(按住说话|松开发送)$")                             # 按住说话按钮
    VOICE_RECORD_CANCEL_ACTION = (                                                            # 录制时左侧取消图标（双图标行第 1 项）
        AppiumBy.XPATH,
        "//Column[.//Circle]/Row[count(Image)=2]/Image[1]",
    )
    VOICE_RECORD_PREVIEW_ACTION = (                                                           # 录制时右侧试听图标（双图标行第 2 项）
        AppiumBy.XPATH,
        "//Column[.//Circle]/Row[count(Image)=2]/Image[2]",
    )
    VOICE_RECORD_HINT = HosBy.text_regex("(松开|取消|试听|说话)", comp_type="Text")            # 录制时提示文案（如“松开 发送”）
    VOICE_RECORD_TIME = HosBy.text_regex("^[0-9]{1,2}:[0-9]{2}$|^[0-9]+\"$", comp_type="Text")  # 录制语音时长（如 00:36）
    VOICE_PREVIEW_PLAY_ACTION = HosBy.text_regex("^(播放|暂停|试听)$", comp_type="Text")       # 播放按钮（试听态待真机复核）
    VOICE_PREVIEW_ROUTE_STATUS = HosBy.text_regex("(听筒|扬声器|外放)", comp_type="Text")      # 听筒或外放文案状态
    VOICE_PREVIEW_ROUTE_ACTION = VOICE_PREVIEW_ROUTE_STATUS                                   # 听筒或外放切换按钮
    VOICE_PREVIEW_ROUTE_LABEL = VOICE_PREVIEW_ROUTE_STATUS                                    # 听筒或外放按钮文字
    VOICE_PREVIEW_CANCEL_ACTION = HosBy.type_text("Text", "取消")                             # 试听下取消按钮
    VOICE_PREVIEW_CANCEL_LABEL = VOICE_PREVIEW_CANCEL_ACTION                                  # 试听下取消按钮文字
    VOICE_PREVIEW_SEND_ACTION = HosBy.type_text("Text", "发送")                               # 试听下发送按钮
    VOICE_RECORD_OVERLAY = (                                                                  # 录音悬浮层容器（含波形 Circle）
        AppiumBy.XPATH,
        "//NavDestinationContent//Column[.//Text[contains(@text, '松开') or contains(@text, '取消') or contains(@text, '试听')] and .//Circle]",
    )

    # 语音时长与状态（已对照鸿蒙真机语音气泡 XML 校准）
    VOICE_DURATION_ID = _ChatLocatorHos.AUDIO_BUBBLE_ID
    VOICE_DURATION_ITEM = _ChatLocatorHos.AUDIO_BUBBLE                                        # 聊天流语音时长文本（如 1" / 5"）
    VOICE_FAIL_MSG_ID = _ChatLocatorHos.FAIL_MSG_ID
    VOICE_FAIL_MSG = _ChatLocatorHos.FAIL_MSG                                                 # 发送消息失败状态

    @classmethod
    def get_voice_message_locator(cls, text: str) -> Tuple[str, str]:
        """按语音提示或时长文本模糊直查对应节点。"""
        return HosBy.text_contains(str(text), comp_type="Text")

    @classmethod
    def get_latest_voice_message_status_locator(cls, time_text: int) -> Tuple[str, str]:
        """定位指定时长最新语音消息的发送失败红点（TODO: 需对照鸿蒙真机弱网失败语音气泡 DOM 复核）。"""
        return (
            AppiumBy.XPATH,
            f"(//ListItem[.//Row[ImageAnimator]/Text[contains(@text, '{time_text}')]])[last()]"
            f"//Image[@id='{cls.VOICE_FAIL_MSG_ID}']",
        )
