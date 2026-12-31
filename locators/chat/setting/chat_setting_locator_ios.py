# -*- coding: utf-8 -*-
"""
iOS 平台单聊设置页面（聊天信息）元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织，
覆盖顶部好友信息区、查找聊天记录、置顶/免打扰/密码/截屏/撤回开关、投诉及清空记录弹窗。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatSettingLocatorIos(_CommonLocatorIos):
    """iOS 平台单聊设置页面（聊天信息）元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID
    _TABLE_PREFIX = "**/XCUIElementTypeTable[`visible == 1`][-1]"

    # =========================================================================
    # 1. 聊天对象信息区（基于 iOS 真实 DOM：首行 Cell 含昵称与加号按钮，未单独暴露头像 Image）
    # =========================================================================
    SETTING_FRIEND_NAME = (                                                             # 聊天对象昵称 (如 "A0110")
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_PREFIX}/XCUIElementTypeCell[1]/XCUIElementTypeStaticText[1]",
    )
    SETTING_FRIEND_AVATAR = SETTING_FRIEND_NAME                                         # 聊天对象头像入口（复用同卡片昵称节点）
    SETTING_ADD_FRIEND = (AppiumBy.ACCESSIBILITY_ID, "ic group add members default")    # 添加更多朋友（建群 "+"）

    # =========================================================================
    # 2. 查找聊天记录与群聊快捷操作
    # =========================================================================
    SEARCH_CHAT_RECORD = (AppiumBy.ACCESSIBILITY_ID, "查找聊天记录")                    # 查找聊天记录条目
    SEARCH_CHAT_RECORD_TEXT = SEARCH_CHAT_RECORD                                        # 查找聊天记录文本

    GROUP_QUICK_SEARCH = (AppiumBy.ACCESSIBILITY_ID, "搜索记录")                        # 群聊快捷搜索记录
    GROUP_QUICK_PIN = (                                                                 # 群聊快捷置顶块（排除单聊带开关行）
        AppiumBy.XPATH,
        "//XCUIElementTypeStaticText[(@name='置顶聊天' or @name='取消置顶')"
        " and not(following-sibling::XCUIElementTypeButton[@name='ic switch c'])]",
    )
    GROUP_QUICK_PIN_TEXT = GROUP_QUICK_PIN                                              # 群聊快捷置顶文本

    # =========================================================================
    # 3. 开关控制项（iOS 真实 DOM：Button[name='ic switch c']，开=value:'1'，关=value:''）
    # =========================================================================
    SWITCH_BTN = (AppiumBy.ACCESSIBILITY_ID, "ic switch c")                             # 通用开关控件

    # 置顶聊天
    SETTING_TOP_CHAT = (AppiumBy.ACCESSIBILITY_ID, "置顶聊天")                          # 置顶聊天条目
    SETTING_TOP_CHAT_TEXT = SETTING_TOP_CHAT                                            # 置顶聊天文本
    SETTING_TOP_CHAT_BTN = (                                                            # 置顶聊天开关
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_PREFIX}/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '置顶聊天'$]"
        "/XCUIElementTypeButton[`name == 'ic switch c'`]",
    )

    # 消息免打扰
    SETTING_CHAT_REMIND = (AppiumBy.ACCESSIBILITY_ID, "消息免打扰")                     # 消息免打扰条目
    SETTING_CHAT_REMIND_TEXT = SETTING_CHAT_REMIND                                      # 消息免打扰文本
    SETTING_CHAT_REMIND_BTN = (                                                         # 消息免打扰开关（兼容单聊 Button 'ic switch c/o' 与群详情原生 Switch，开启后 Switch name 追加“以下消息仍通知”子项文案）
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '消息免打扰' AND visible == 1$]"
        "/*[`visible == 1 AND ((type == 'XCUIElementTypeSwitch' AND name BEGINSWITH '消息免打扰') "
        "OR (type == 'XCUIElementTypeButton' AND name BEGINSWITH 'ic switch'))`]",
    )

    # 聊天密码
    SETTING_CHAT_PWD = (AppiumBy.ACCESSIBILITY_ID, "聊天密码")                          # 聊天密码条目
    SETTING_CHAT_PWD_TEXT = SETTING_CHAT_PWD                                            # 聊天密码文本
    SETTING_CHAT_PWD_BTN = (                                                            # 聊天密码开关（兼容单聊 Button 'ic switch c/o' 与群详情原生 Switch）
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '聊天密码' AND visible == 1$]"
        "/*[`visible == 1 AND ((type == 'XCUIElementTypeSwitch' AND name BEGINSWITH '聊天密码') "
        "OR (type == 'XCUIElementTypeButton' AND name BEGINSWITH 'ic switch'))`]",
    )

    # 截屏通知
    SETTING_CHAT_SCREEN_SHOT = (AppiumBy.ACCESSIBILITY_ID, "截屏通知")                  # 截屏通知条目
    SETTING_CHAT_SCREEN_SHOT_TEXT = SETTING_CHAT_SCREEN_SHOT                            # 截屏通知文本
    SETTING_CHAT_SCREEN_SHOT_BTN = (                                                    # 截屏通知开关
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_PREFIX}/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '截屏通知'$]"
        "/XCUIElementTypeButton[`name == 'ic switch c'`]",
    )

    # 撤回通知
    SETTING_CHAT_REVOKE = (AppiumBy.ACCESSIBILITY_ID, "撤回通知")                       # 撤回通知条目
    SETTING_CHAT_REVOKE_TEXT = SETTING_CHAT_REVOKE                                      # 撤回通知文本
    SETTING_CHAT_REVOKE_BTN = (                                                         # 撤回通知开关
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_PREFIX}/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '撤回通知'$]"
        "/XCUIElementTypeButton[`name == 'ic switch c'`]",
    )

    # =========================================================================
    # 4. 投诉、清空聊天记录与二次确认弹窗
    # =========================================================================
    SETTING_CHAT_REPORT = (AppiumBy.ACCESSIBILITY_ID, "投诉")                           # 投诉条目
    SETTING_CHAT_REPORT_TEXT = SETTING_CHAT_REPORT                                      # 投诉文本

    SETTING_CHAT_CLEAR = (AppiumBy.ACCESSIBILITY_ID, "清空聊天记录")                    # 清空聊天记录条目
    SETTING_CHAT_CLEAR_TEXT = SETTING_CHAT_CLEAR                                        # 清空聊天记录文本

    # 未设置聊天密码提示弹窗 (二次确认按钮直接继承 _CommonLocatorIos)
    CHAT_PWD_UNSET_DIALOG_TITLE = (AppiumBy.ACCESSIBILITY_ID, "还未设置聊天密码")       # 弹窗标题 ("还未设置聊天密码")
    CHAT_PWD_UNSET_DIALOG_CONTENT = (                                                   # 弹窗提示文案 ("请前往“我的-隐私防护-聊天密码”中设置")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND "
        "(name CONTAINS '隐私防护-聊天密码' OR label CONTAINS '隐私防护-聊天密码')",
    )
