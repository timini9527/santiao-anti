# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天“+”号扩展面板元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生文本/类型直查（TODO: 二级通话弹层需对照真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatPanelLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台聊天页面“+”号扩展面板定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 扩展面板主容器
    INPUT_MORE_PAGER = HosBy.type_only("Swiper")                                         # 扩展面板分页容器
    LL_INPUT_MORE = HosBy.type_only("Grid")                                              # 扩展面板宫格容器
    MORE_ACTION_ROOT_ID = "__MoreActionRoot__"
    MORE_ACTION_ROOT = (AppiumBy.XPATH, "//GridItem | //Grid//Column[Text]")             # 面板按钮项根容器
    MORE_ACTION_TEXT_ID = "__MoreActionText__"
    MORE_ACTION_TEXT = (AppiumBy.XPATH, "//GridItem//Text | //Grid//Column/Text")        # 面板按钮项文本

    # 常用功能项（HosBy 原生文本直查）
    BTN_FILE = HosBy.type_text("Text", "文件")                                           # 文件入口
    BTN_VOTE = HosBy.type_text("Text", "投票")                                           # 投票入口
    BTN_SOLITAIRE = HosBy.type_text("Text", "接龙")                                      # 接龙入口
    BTN_COLLECTION = HosBy.type_text("Text", "收藏")                                     # 收藏入口
    BTN_CARD = HosBy.type_text("Text", "名片")                                           # 名片入口
    BTN_LOCATION = HosBy.type_text("Text", "位置")                                       # 位置入口
    BTN_VIDEO_CALL = HosBy.type_text("Text", "视频通话")                                 # 视频通话入口
    BTN_ALBUM = HosBy.text_regex("^(图片|相册)$", comp_type="Text")                       # 图片/相册入口
    BTN_CAMERA = HosBy.type_text("Text", "拍摄")                                         # 拍摄入口

    # 扩展面板二级弹窗（通话选择 ActionSheet）
    BTN_POP_DIALOG_MORE_ONE1 = HosBy.type_text("Text", "语音通话")                       # 语音通话容器
    POP_DIALOG_MORE_ONE_BTN1 = BTN_POP_DIALOG_MORE_ONE1                                  # 语音通话按钮
    BTN_POP_DIALOG_MORE_ONE2 = HosBy.type_text("Text", "视频通话")                       # 视频通话容器
    POP_DIALOG_MORE_ONE_BTN2 = BTN_POP_DIALOG_MORE_ONE2                                  # 视频通话按钮
    BTN_CANCEL = _CommonLocatorHos.DIALOG_CANCEL_BTN                                     # 弹窗取消按钮
    IV_HANGUP = HosBy.type_text("Text", "挂断")                                          # 通话挂断按钮（待真机复核）

    @classmethod
    def get_panel_item_by_text(cls, text: str) -> Tuple[str, str]:
        """根据动态文本原生直查“+”号扩展面板功能入口。"""
        return HosBy.type_text("Text", str(text))
