# -*- coding: utf-8 -*-
"""
隐私防护页面跨端元素定位器入口
包含 Android 原生实现 (_PrivacyProtectionLocatorAndroid) 与三端透明代理 (PrivacyProtectionLocator)。
"""
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.common.common_locator import _CommonLoactroAndroid
from locators.home.left_menus.privacy_protection_locator_hos import _PrivacyProtectionLocatorHos
from locators.home.left_menus.privacy_protection_locator_ios import _PrivacyProtectionLocatorIos


class _PrivacyProtectionLocatorAndroid(_CommonLoactroAndroid):
    """
    Android 平台隐私防护页面元素定位器
    入口路径：首页侧边栏 -> 设置中心 (SettingsCenterPage) -> 隐私防护 (item_privacy_protection)
    """

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (复用全局通用定位)
    # =========================================================================
    TOP_IV_BACK_BTN = _CommonLoactroAndroid.TOP_IV_BACK_BTN                           # 左上角返回按钮 (iv_back)
    TOP_TV_TITLE = _CommonLoactroAndroid.TOP_TV_TITLE                                 # 页面顶部标题 ("隐私防护")

    # =========================================================================
    # 2. 开关控件 (基于业务文本锚点严格定位紧邻的首个 Switch，规避同名 switchWidget 冲突)
    # =========================================================================
    @staticmethod
    def _get_switch_text(text: str) -> tuple[str, str]:
        """获取开关左侧标题文本定位器"""
        return (AppiumBy.XPATH, f"//*[@resource-id='{_CommonLoactroAndroid.PACKAGE_ID}/tvTitle' and @text='{text}']")

    @staticmethod
    def _get_switch_next_sibling(text: str) -> tuple[str, str]:
        """获取开关左侧标题紧邻的首个 Switch 定位器"""
        return (
            AppiumBy.XPATH,
            f"//*[@text='{text}']/following-sibling::*[@resource-id='{_CommonLoactroAndroid.PACKAGE_ID}/switchWidget'][1]",
        )

    # 允许手机号码搜索
    SWITCH_PHONE_SEARCH_TEXT = _get_switch_text("允许手机号码搜索")                   # 允许手机号码搜索文本
    SWITCH_PHONE_SEARCH = _get_switch_next_sibling("允许手机号码搜索")                # 允许手机号码搜索开关

    # 允许三条ID搜索
    SWITCH_STID_SEARCH_TEXT = _get_switch_text("允许三条ID搜索")                      # 允许三条ID搜索文本
    SWITCH_STID_SEARCH = _get_switch_next_sibling("允许三条ID搜索")                   # 允许三条ID搜索开关

    # 群邀请确认
    SWITCH_GROUP_INVITE_CONFIRM_TEXT = _get_switch_text("群邀请确认")                 # 群邀请确认文本
    SWITCH_GROUP_INVITE_CONFIRM = _get_switch_next_sibling("群邀请确认")              # 群邀请确认开关

    # 断网屏保
    SWITCH_OFFLINE_SCREENSAVER_TEXT = _get_switch_text("断网屏保")                    # 断网屏保文本
    SWITCH_OFFLINE_SCREENSAVER = _get_switch_next_sibling("断网屏保")                 # 断网屏保开关

    # =========================================================================
    # 3. 核心功能条目容器 (FrameLayout 原生 ID 直达，完整点击热区且检索性能最优)
    # =========================================================================
    ITEM_CHAT_PWD = (AppiumBy.ID, f"{PACKAGE_ID}/itemChatPwd")                        # 聊天密码条目
    ITEM_LOCK_PWD = (AppiumBy.ID, f"{PACKAGE_ID}/itemLockPwd")                        # 锁屏密码条目
    ITEM_BLACKLIST = (AppiumBy.ID, f"{PACKAGE_ID}/itemBlacklist")                     # 黑名单条目
    ITEM_TEEN_MODE = (AppiumBy.ID, f"{PACKAGE_ID}/itemTeenMode")                      # 青少年模式条目

    # =========================================================================
    # 4. 设置聊天密码页面（单聊未设密码弹窗点确定 / 隐私防护 -> 聊天密码 均进入此页）
    # =========================================================================
    CHAT_PWD_VERIFY_TITLE = (                                                         # 设置页主标题 ("验证您的登录密码")
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("验证您的登录密码")',
    )
    CHAT_PWD_LOGIN_INPUT = (                                                          # 三条登录密码输入框
        AppiumBy.XPATH,
        "//android.widget.EditText[@hint='请输入三条登录密码' or @text='请输入三条登录密码']",
    )
    CHAT_PWD_NEW_INPUT = (                                                            # 新 6 位聊天密码输入框
        AppiumBy.XPATH,
        "//android.widget.EditText[@hint='请输入6位数字聊天密码' or @text='请输入6位数字聊天密码']",
    )
    CHAT_PWD_CONFIRM_INPUT = (                                                        # 再次确认聊天密码输入框
        AppiumBy.XPATH,
        "//android.widget.EditText[@hint='再次输入6位数字聊天密码' or @text='再次输入6位数字聊天密码']",
    )
    CHAT_PWD_SUBMIT_BTN = (                                                           # 底部确定提交按钮
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("确定")',
    )



# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class PrivacyProtectionLocator(
    _PrivacyProtectionLocatorHos,
    _PrivacyProtectionLocatorAndroid,
    _PrivacyProtectionLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端隐私防护页面定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _PrivacyProtectionLocatorAndroid
    _harmony_cls = _PrivacyProtectionLocatorHos
    _ios_cls = _PrivacyProtectionLocatorIos
