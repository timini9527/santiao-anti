# -*- coding: utf-8 -*-
"""
iOS 平台隐私防护页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
入口路径：首页侧边栏 -> 设置中心 (SettingsCenterPage) -> 隐私防护
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _PrivacyProtectionLocatorIos(_CommonLocatorIos):
    """iOS 平台隐私防护页面元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (复用全局通用定位)
    # =========================================================================
    TOP_IV_BACK_BTN = _CommonLocatorIos.TOP_IV_BACK_BTN                               # 左上角返回按钮
    TOP_TV_TITLE = _CommonLocatorIos.TOP_TV_TITLE                                     # 页面顶部标题 ("隐私防护")

    # =========================================================================
    # 2. 开关控制项 (兼容原生 XCUIElementTypeSwitch 与自定义开关 ic switch c)
    # =========================================================================
    @staticmethod
    def _get_switch_by_label(label: str) -> tuple[str, str]:
        """按左侧文案定位同行首个开关控件（兼容原生 Switch 与自定义 Button 开关）。"""
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeStaticText[@name='{label}' or @label='{label}']"
            "/following-sibling::*[self::XCUIElementTypeSwitch or self::XCUIElementTypeButton[@name='ic switch c']][1]",
        )

    # 允许手机号码搜索
    SWITCH_PHONE_SEARCH_TEXT = (AppiumBy.ACCESSIBILITY_ID, "允许手机号码搜索")        # 允许手机号码搜索文本
    SWITCH_PHONE_SEARCH = _get_switch_by_label("允许手机号码搜索")                    # 允许手机号码搜索开关

    # 允许三条ID搜索
    SWITCH_STID_SEARCH_TEXT = (AppiumBy.ACCESSIBILITY_ID, "允许三条ID搜索")           # 允许三条ID搜索文本
    SWITCH_STID_SEARCH = _get_switch_by_label("允许三条ID搜索")                       # 允许三条ID搜索开关

    # 群邀请确认
    SWITCH_GROUP_INVITE_CONFIRM_TEXT = (AppiumBy.ACCESSIBILITY_ID, "群邀请确认")      # 群邀请确认文本
    SWITCH_GROUP_INVITE_CONFIRM = _get_switch_by_label("群邀请确认")                  # 群邀请确认开关

    # 断网屏保
    SWITCH_OFFLINE_SCREENSAVER_TEXT = (AppiumBy.ACCESSIBILITY_ID, "断网屏保")         # 断网屏保文本
    SWITCH_OFFLINE_SCREENSAVER = _get_switch_by_label("断网屏保")                     # 断网屏保开关

    # =========================================================================
    # 3. 核心功能条目 (原生 ACCESSIBILITY_ID 极速直达)
    # =========================================================================
    ITEM_CHAT_PWD = (AppiumBy.ACCESSIBILITY_ID, "聊天密码")                           # 聊天密码条目
    ITEM_LOCK_PWD = (AppiumBy.ACCESSIBILITY_ID, "锁屏密码")                           # 锁屏密码条目
    ITEM_BLACKLIST = (AppiumBy.ACCESSIBILITY_ID, "黑名单")                            # 黑名单条目
    ITEM_TEEN_MODE = (AppiumBy.ACCESSIBILITY_ID, "青少年模式")                        # 青少年模式条目

    # =========================================================================
    # 4. 设置聊天密码页面（单聊未设密码弹窗点确定 / 隐私防护 -> 聊天密码 均进入此页）
    # =========================================================================
    CHAT_PWD_VERIFY_TITLE = (AppiumBy.ACCESSIBILITY_ID, "验证您的登录密码")           # 设置页主标题 ("验证您的登录密码")
    CHAT_PWD_LOGIN_INPUT = (                                                          # 三条登录密码输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSecureTextField', 'XCUIElementTypeTextField'} "
        "AND (placeholderValue == '请输入三条登录密码' OR value == '请输入三条登录密码')",
    )
    CHAT_PWD_NEW_INPUT = (                                                            # 新 6 位聊天密码输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSecureTextField', 'XCUIElementTypeTextField'} "
        "AND (placeholderValue == '请输入6位数字聊天密码' OR value == '请输入6位数字聊天密码')",
    )
    CHAT_PWD_CONFIRM_INPUT = (                                                        # 再次确认聊天密码输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSecureTextField', 'XCUIElementTypeTextField'} "
        "AND (placeholderValue == '再次输入6位数字聊天密码' OR value == '再次输入6位数字聊天密码')",
    )
    CHAT_PWD_SUBMIT_BTN = (                                                           # 底部确定提交按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND (name == '确定' OR label == '确定')",
    )
