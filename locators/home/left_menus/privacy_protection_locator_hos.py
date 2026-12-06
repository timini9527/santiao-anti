# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台隐私防护页面元素定位器 (HarmonyOS ArkUI 专享架构)
入口路径：首页侧边栏 -> 设置中心 (SettingsCenterPage) -> 隐私防护
优先使用 HosBy 原生高速直查（Text / Toggle / isAfter），不依赖易重复的通用状态属性。
"""
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _PrivacyProtectionLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台隐私防护页面元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (复用全局通用定位)
    # =========================================================================
    TOP_IV_BACK_BTN = _CommonLocatorHos.TOP_IV_BACK_BTN                               # 左上角返回按钮
    TOP_TV_TITLE = _CommonLocatorHos.TOP_TV_TITLE                                     # 页面顶部标题 ("隐私防护")

    # =========================================================================
    # 2. 开关控制项 (ArkUI Toggle 原生 isAfter 锚定)
    # =========================================================================
    # 允许手机号码搜索
    SWITCH_PHONE_SEARCH_TEXT = HosBy.type_text("Text", "允许手机号码搜索")            # 允许手机号码搜索文本
    SWITCH_PHONE_SEARCH = HosBy.after_text("允许手机号码搜索", "Toggle")              # 允许手机号码搜索开关

    # 允许三条ID搜索
    SWITCH_STID_SEARCH_TEXT = HosBy.type_text("Text", "允许三条ID搜索")               # 允许三条ID搜索文本
    SWITCH_STID_SEARCH = HosBy.after_text("允许三条ID搜索", "Toggle")                 # 允许三条ID搜索开关

    # 群邀请确认
    SWITCH_GROUP_INVITE_CONFIRM_TEXT = HosBy.type_text("Text", "群邀请确认")          # 群邀请确认文本
    SWITCH_GROUP_INVITE_CONFIRM = HosBy.after_text("群邀请确认", "Toggle")            # 群邀请确认开关

    # 断网屏保
    SWITCH_OFFLINE_SCREENSAVER_TEXT = HosBy.type_text("Text", "断网屏保")             # 断网屏保文本
    SWITCH_OFFLINE_SCREENSAVER = HosBy.after_text("断网屏保", "Toggle")               # 断网屏保开关

    # =========================================================================
    # 3. 核心功能条目 (HosBy 原生文本直查，物理点击自动冒泡至整行容器)
    # =========================================================================
    ITEM_CHAT_PWD = HosBy.type_text("Text", "聊天密码")                               # 聊天密码条目
    ITEM_LOCK_PWD = HosBy.type_text("Text", "锁屏密码")                               # 锁屏密码条目
    ITEM_BLACKLIST = HosBy.type_text("Text", "黑名单")                                # 黑名单条目
    ITEM_TEEN_MODE = HosBy.type_text("Text", "青少年模式")                            # 青少年模式条目

    # =========================================================================
    # 4. 设置聊天密码页面（单聊未设密码弹窗点确定 / 隐私防护 -> 聊天密码 均进入此页）
    # =========================================================================
    CHAT_PWD_VERIFY_TITLE = HosBy.type_text("Text", "验证您的登录密码")                         # 设置页主标题 ("验证您的登录密码")
    CHAT_PWD_LOGIN_INPUT = HosBy.hint("请输入三条登录密码", comp_type="TextInput")              # 三条登录密码输入框
    CHAT_PWD_NEW_INPUT = HosBy.hint("请输入6位数字聊天密码", comp_type="TextInput")             # 新 6 位聊天密码输入框
    CHAT_PWD_CONFIRM_INPUT = HosBy.hint("再次输入6位数字聊天密码", comp_type="TextInput")       # 再次确认聊天密码输入框
    CHAT_PWD_SUBMIT_BTN = HosBy.type_text("Text", "确定")                                     # 底部确定提交按钮
