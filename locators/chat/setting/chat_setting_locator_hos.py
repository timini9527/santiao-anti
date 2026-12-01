# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台单聊设置页面（聊天信息）元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生高速直查（Text / Toggle / isAfter），规避全树 XML Dump 开销。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatSettingLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台单聊设置页面（聊天信息）元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 聊天对象信息区（全量 HosBy 原生高速直查，零 XML Dump）
    # =========================================================================
    SETTING_FRIEND_AVATAR = HosBy.expr(                                                 # 聊天对象头像（区间内唯一可点击 __Common__）
        'BY.isAfter(BY.text("聊天信息")).isBefore(BY.text("查找聊天记录"))'
        '.type("__Common__").clickable(true)'
    )
    SETTING_FRIEND_NAME = HosBy.between_texts("聊天信息", "查找聊天记录", "Text")       # 聊天对象昵称
    SETTING_ADD_FRIEND = HosBy.expr(                                                    # 添加更多朋友（头像后、查找聊天记录前唯一可点击 Stack）
        'BY.isAfter(BY.type("__Common__").clickable(true))'
        '.isBefore(BY.text("查找聊天记录")).type("Stack").clickable(true)'
    )

    # =========================================================================
    # 2. 查找聊天记录与群聊快捷操作
    # =========================================================================
    SEARCH_CHAT_RECORD = HosBy.type_text("Text", "查找聊天记录")                        # 查找聊天记录条目
    SEARCH_CHAT_RECORD_TEXT = SEARCH_CHAT_RECORD                                        # 查找聊天记录文本

    GROUP_QUICK_SEARCH = HosBy.type_text("Text", "搜索记录")                            # 群聊快捷搜索记录
    GROUP_QUICK_PIN = (                                                                 # 群聊快捷置顶块（排除单聊带开关行）
        AppiumBy.XPATH,
        "//Text[(@text='置顶聊天' or @text='取消置顶') and not(following-sibling::Toggle)]",
    )
    GROUP_QUICK_PIN_TEXT = GROUP_QUICK_PIN                                              # 群聊快捷置顶文本

    # =========================================================================
    # 3. 开关控制项（ArkUI Toggle 原生 isAfter 锚定）
    # =========================================================================
    SWITCH_BTN = HosBy.type_only("Toggle")                                              # 通用开关控件

    # 置顶聊天
    SETTING_TOP_CHAT = HosBy.type_text("Text", "置顶聊天")                              # 置顶聊天条目
    SETTING_TOP_CHAT_TEXT = SETTING_TOP_CHAT                                            # 置顶聊天文本
    SETTING_TOP_CHAT_BTN = HosBy.after_text("置顶聊天", "Toggle")                       # 置顶聊天开关

    # 消息免打扰
    SETTING_CHAT_REMIND = HosBy.type_text("Text", "消息免打扰")                         # 消息免打扰条目
    SETTING_CHAT_REMIND_TEXT = SETTING_CHAT_REMIND                                      # 消息免打扰文本
    SETTING_CHAT_REMIND_BTN = HosBy.after_text("消息免打扰", "Toggle")                  # 消息免打扰开关

    # 聊天密码
    SETTING_CHAT_PWD = HosBy.type_text("Text", "聊天密码")                              # 聊天密码条目
    SETTING_CHAT_PWD_TEXT = SETTING_CHAT_PWD                                            # 聊天密码文本
    SETTING_CHAT_PWD_BTN = HosBy.after_text("聊天密码", "Toggle")                       # 聊天密码开关

    # 截屏通知
    SETTING_CHAT_SCREEN_SHOT = HosBy.type_text("Text", "截屏通知")                      # 截屏通知条目
    SETTING_CHAT_SCREEN_SHOT_TEXT = SETTING_CHAT_SCREEN_SHOT                            # 截屏通知文本
    SETTING_CHAT_SCREEN_SHOT_BTN = HosBy.after_text("截屏通知", "Toggle")               # 截屏通知开关

    # 撤回通知
    SETTING_CHAT_REVOKE = HosBy.type_text("Text", "撤回通知")                           # 撤回通知条目
    SETTING_CHAT_REVOKE_TEXT = SETTING_CHAT_REVOKE                                      # 撤回通知文本
    SETTING_CHAT_REVOKE_BTN = HosBy.after_text("撤回通知", "Toggle")                    # 撤回通知开关

    # =========================================================================
    # 4. 投诉、清空聊天记录与二次确认弹窗
    # =========================================================================
    SETTING_CHAT_REPORT = HosBy.type_text("Text", "投诉")                               # 投诉条目
    SETTING_CHAT_REPORT_TEXT = SETTING_CHAT_REPORT                                      # 投诉文本

    SETTING_CHAT_CLEAR = HosBy.type_text("Text", "清空聊天记录")                        # 清空聊天记录条目
    SETTING_CHAT_CLEAR_TEXT = SETTING_CHAT_CLEAR                                        # 清空聊天记录文本

    TWO_CONFIRM = _CommonLocatorHos.TV_CONFIRM_BTN                                      # 二次确认弹窗-确认
    TWO_CANCEL = _CommonLocatorHos.TV_CANCEL_BTN                                        # 二次确认弹窗-取消
