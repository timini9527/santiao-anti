# -*- coding: utf-8 -*-
"""
单聊设置页面（聊天信息）跨端元素定位器入口
包含 Android 原生实现 (_ChatSettingLocatorAndroid) 与三端透明代理 (ChatSettingLocator)。
"""
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.common.common_locator import _CommonLoactroAndroid
from locators.chat.setting.chat_setting_locator_hos import _ChatSettingLocatorHos
from locators.chat.setting.chat_setting_locator_ios import _ChatSettingLocatorIos


class _ChatSettingLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台单聊设置页面（聊天信息）元素定位器"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # =========================================================================
    # 1. 聊天对象信息区
    # =========================================================================
    SETTING_FRIEND_AVATAR = (AppiumBy.ID, f"{PACKAGE_ID}/setting_friend_header")        # 聊天对象头像
    SETTING_FRIEND_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/setting_friend_name")            # 聊天对象昵称
    SETTING_ADD_FRIEND = (AppiumBy.ID, f"{PACKAGE_ID}/setting_friend_add")              # 添加更多朋友（建群 "+"）

    # =========================================================================
    # 2. 查找聊天记录与群聊快捷操作
    # =========================================================================
    SEARCH_CHAT_RECORD = (AppiumBy.ID, f"{PACKAGE_ID}/setting_search_ChatMessage")      # 查找聊天记录条目
    SEARCH_CHAT_RECORD_TEXT = (                                                         # 查找聊天记录文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("查找聊天记录")',
    )

    GROUP_QUICK_SEARCH = (AppiumBy.ID, f"{PACKAGE_ID}/quick_search")                    # 群聊快捷搜索记录
    GROUP_QUICK_PIN = (AppiumBy.ID, f"{PACKAGE_ID}/quick_pin")                          # 群聊快捷置顶块
    GROUP_QUICK_PIN_TEXT = (AppiumBy.ID, f"{PACKAGE_ID}/quick_pin_text")                # 群聊快捷置顶文本（"置顶聊天"/"取消置顶"）

    # =========================================================================
    # 3. 开关控制项（私聊使用 CheckBox 开关）
    # =========================================================================
    SWITCH_BTN_ID = f"{PACKAGE_ID}/switch_btn"                                          # 通用开关 ID
    SWITCH_BTN = (AppiumBy.ID, SWITCH_BTN_ID)                                           # 通用开关控件

    # 置顶聊天
    SETTING_TOP_CHAT = (AppiumBy.ID, f"{PACKAGE_ID}/setting_chat_setTop")               # 置顶聊天条目
    SETTING_TOP_CHAT_TEXT = (                                                           # 置顶聊天文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("置顶聊天")',
    )
    SETTING_TOP_CHAT_BTN = (                                                            # 置顶聊天开关
        AppiumBy.XPATH,
        "//*[@text='置顶聊天']/following-sibling::android.widget.CheckBox",
    )

    # 消息免打扰
    SETTING_CHAT_REMIND = (AppiumBy.ID, f"{PACKAGE_ID}/setting_chat_dnd")               # 消息免打扰条目
    SETTING_CHAT_REMIND_TEXT = (                                                        # 消息免打扰文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("消息免打扰")',
    )
    SETTING_CHAT_REMIND_BTN = (                                                         # 消息免打扰开关（兼容群详情独立 ID group_dnd_switch_btn 与单聊 CheckBox）
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/group_dnd_switch_btn"]'
        ' | //*[@text="消息免打扰"]/following-sibling::android.widget.CheckBox',
    )

    # 聊天密码
    SETTING_CHAT_PWD = (AppiumBy.ID, f"{PACKAGE_ID}/setting_chat_pwd")                  # 聊天密码条目
    SETTING_CHAT_PWD_TEXT = (                                                           # 聊天密码文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("聊天密码")',
    )
    SETTING_CHAT_PWD_BTN = (                                                            # 聊天密码开关（兼容群详情独立 ID group_pwd_switch_btn 与单聊 CheckBox）
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/group_pwd_switch_btn"]'
        ' | //*[@text="聊天密码"]/following-sibling::android.widget.CheckBox',
    )

    # 截屏通知
    SETTING_CHAT_SCREEN_SHOT = (                                                        # 截屏通知条目
        AppiumBy.ID,
        f"{PACKAGE_ID}/setting_chat_screenshot_notification",
    )
    SETTING_CHAT_SCREEN_SHOT_TEXT = (                                                   # 截屏通知文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("截屏通知")',
    )
    SETTING_CHAT_SCREEN_SHOT_BTN = (                                                    # 截屏通知开关
        AppiumBy.XPATH,
        "//*[@text='截屏通知']/following-sibling::android.widget.CheckBox",
    )

    # 撤回通知
    SETTING_CHAT_REVOKE = (                                                             # 撤回通知条目
        AppiumBy.ID,
        f"{PACKAGE_ID}/setting_chat_unSend",
    )
    SETTING_CHAT_REVOKE_TEXT = (                                                        # 撤回通知文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("撤回通知")',
    )
    SETTING_CHAT_REVOKE_BTN = (                                                         # 撤回通知开关
        AppiumBy.XPATH,
        "//*[@text='撤回通知']/following-sibling::android.widget.CheckBox",
    )

    # =========================================================================
    # 4. 投诉、清空聊天记录与二次确认弹窗
    # =========================================================================
    SETTING_CHAT_REPORT = (AppiumBy.ID, f"{PACKAGE_ID}/setting_report")                 # 投诉条目
    SETTING_CHAT_REPORT_TEXT = (                                                        # 投诉文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("投诉")',
    )

    SETTING_CHAT_CLEAR = (AppiumBy.ID, f"{PACKAGE_ID}/setting_clear_chatMessage")       # 清空聊天记录条目
    SETTING_CHAT_CLEAR_TEXT = (                                                         # 清空聊天记录文本
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("清空聊天记录")',
    )

    # 未设置聊天密码提示弹窗 (二次确认弹窗确定/取消直接继承 _CommonLoactroAndroid.DIALOG_*)
    CHAT_PWD_UNSET_DIALOG_TITLE = (                                                     # 弹窗标题 ("还未设置聊天密码")
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("还未设置聊天密码")',
    )
    CHAT_PWD_UNSET_DIALOG_CONTENT = (                                                   # 弹窗提示文案 ("请前往“我的-隐私防护-聊天密码”中设置")
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().textContains("隐私防护-聊天密码")',
    )


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatSettingLocator(
    _ChatSettingLocatorIos,
    _ChatSettingLocatorAndroid,
    _ChatSettingLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端单聊设置页面（聊天信息）定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatSettingLocatorAndroid
    _harmony_cls = _ChatSettingLocatorHos
    _ios_cls = _ChatSettingLocatorIos
