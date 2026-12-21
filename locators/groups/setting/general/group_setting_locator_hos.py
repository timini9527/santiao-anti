# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台群聊设置/群详情页面元素定位器 (HarmonyOS ArkUI 专享架构)
字段命名、定位口径与结构设计统一向 iOS 新版 UI 对齐，优先使用 HosBy 原生直查；
无文本图标与局部布局 XPath 后续可结合鸿蒙真机 XML 进一步微调校准。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.setting.chat_setting_locator_hos import _ChatSettingLocatorHos
from locators.common.hos_by import HosBy


class _GroupSettingLocatorHos(_ChatSettingLocatorHos):
    """鸿蒙 NEXT 平台群聊设置/群详情页面定位器"""

    PACKAGE_ID = _ChatSettingLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (TOP_IV_BACK_BTN / TOP_TV_TITLE 直接继承 _CommonLocatorHos)
    # =========================================================================
    TOP_GROUP_CODE = (                                                                  # 顶部群二维码图标 (导航栏右侧倒数第 2 个图标)
        AppiumBy.XPATH,
        "(//NavDestinationContent//Stack[1]//Row/Column[last()]//Image[@clickable='true'])[1]"
        " | (//NavDestination//Row[1]//Image)[last()-1]",
    )
    TOP_GROUP_SHARE = (                                                                 # 顶部右上角群分享图标 (导航栏右侧末尾图标)
        AppiumBy.XPATH,
        "(//NavDestinationContent//Stack[1]//Row/Column[last()]//Image[@clickable='true'])[last()]"
        " | (//NavDestination//Row[1]//Image)[last()]",
    )

    # =========================================================================
    # 2. 成员区域 (群成员(N) 及成员网格)
    # =========================================================================
    GROUP_MEMBER_NUMBER = HosBy.text_starts_with("群成员", comp_type="Text")             # 群成员数量标题 (如 "群成员(7)")
    TO_MEMBER_LIST = GROUP_MEMBER_NUMBER                                                # 群成员列表入口
    MEMBER_LIST = (                                                                     # 群成员卡片容器
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::ListItem) and .//Text[starts-with(@text, '群成员')]]",
    )
    FRIEND_NAME = (                                                                     # 群成员名称列表 (排除 "群成员(N)" 标题)
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::ListItem) and .//Text[starts-with(@text, '群成员')]]"
        "//Text[@text!='' and not(starts-with(@text, '群成员'))]",
    )
    FRIEND_HEADER = (                                                                   # 群成员头像列表
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::ListItem) and .//Text[starts-with(@text, '群成员')]]"
        "//Image[@clickable='true']",
    )

    # =========================================================================
    # 3. 基础信息设置项 (群头像 / 群聊名称 / 群备注)
    # =========================================================================
    GROUP_HEADER = (                                                                    # 群头像入口
        AppiumBy.XPATH,
        "(//NavDestinationContent//Scroll//Image)[1] | (//NavDestinationContent//List//Image)[1]",
    )
    GROUP_NAME_ROW = (                                                                  # 群聊名称行/编辑入口
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[.//Text[@text='群聊名称']]"
        " | (//NavDestinationContent//Scroll//Row[Text and Image])[1]",
    )
    GROUP_NAME_HEADER = (                                                               # 群聊名称文本
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[.//Text[@text='群聊名称']]//Text[@text!='群聊名称'][1]"
        " | (//NavDestinationContent//Scroll//Row[Text and Image]/Text)[1]",
    )
    GROUP_REMARK_HEADER = HosBy.text_regex(r"^备注[:：]", comp_type="Text")              # 群备注文本 (如 "备注:未设置")
    GROUP_REMARK_ROW = GROUP_REMARK_HEADER                                              # 群备注点击入口

    # =========================================================================
    # 4. 快捷操作区域 (GROUP_QUICK_SEARCH / GROUP_QUICK_PIN / GROUP_QUICK_PIN_TEXT 直接继承 _ChatSettingLocatorHos)
    # =========================================================================
    GROUP_QUICK_MANAGE = HosBy.type_text("Text", "群管理")                               # 快捷操作：群管理
    GROUP_QUICK_MORE = HosBy.type_text("Text", "更多")                                   # 快捷操作：更多

    # =========================================================================
    # 5. 更多操作弹出项 (More Options)
    # =========================================================================
    GROUP_MORE_CLEAR_CHAT = _ChatSettingLocatorHos.SETTING_CHAT_CLEAR                   # 清空聊天记录
    GROUP_MORE_DELETE_EXIT = HosBy.text_regex(                                          # 删除并退出 / 退出群聊
        r"^(删除并退出|退出群聊|退出该群)$",
        comp_type="Text",
    )
    GROUP_MORE_REPORT = HosBy.text_regex(r"^(举报群聊|投诉|举报)$", comp_type="Text")    # 举报 / 投诉群聊

    # =========================================================================
    # 6. 公告与活跃度卡片
    # =========================================================================
    GROUP_ANNOUNCEMENT_CARD = (                                                         # 群公告整行入口
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::Row or self::ListItem) and .//Text[@text='群公告']]",
    )
    GROUP_ANNOUNCEMENT_TITLE = HosBy.type_text("Text", "群公告")                         # 群公告标题
    GROUP_ANNOUNCEMENT_DESC = (                                                         # 群公告内容摘要 (排除 "群公告" 标题自身)
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::Row or self::ListItem) and .//Text[@text='群公告']]"
        "//Text[@text!='' and @text!='群公告'][1]",
    )
    GROUP_ACTIVE_CARD = (                                                               # 群活跃度容器
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::Row or self::ListItem) and .//Text[contains(@text, '活跃')]]",
    )
    GROUP_ACTIVE_VALUE = (                                                              # 群活跃度值
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::Row or self::ListItem) and .//Text[contains(@text, '活跃')]]"
        "//Text[@text!='' and not(contains(@text, '活跃'))][1]",
    )

    # =========================================================================
    # 7. 开关与下方设置项 (复用 _ChatSettingLocatorHos 的 Toggle 定位)
    # =========================================================================
    GROUP_DND_TITLE_TV = _ChatSettingLocatorHos.SETTING_CHAT_REMIND                     # 消息免打扰标题
    GROUP_DND_SWITCH_BTN = _ChatSettingLocatorHos.SETTING_CHAT_REMIND_BTN               # 消息免打扰开关
    GROUP_PWD_TITLE_TV = _ChatSettingLocatorHos.SETTING_CHAT_PWD                        # 聊天密码标题
    GROUP_PWD_SWITCH_BTN = _ChatSettingLocatorHos.SETTING_CHAT_PWD_BTN                  # 聊天密码开关
    GROUP_CHAT_BG = HosBy.type_text("Text", "设置当前聊天背景")                          # 设置当前聊天背景
    GROUP_AUTO_CLEAR_TITLE = HosBy.type_text("Text", "定时清空聊天记录")                 # 定时清空聊天记录标题
    GROUP_AUTO_CLEAR_VALUE = (                                                          # 定时清空聊天记录当前状态值
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Column or self::Row or self::ListItem) and .//Text[@text='定时清空聊天记录']]"
        "//Text[@text!='' and @text!='定时清空聊天记录' and not(starts-with(@text, '退出或切换会话'))][1]",
    )

    GROUP_NAME_FORME_TITLE_TV = HosBy.text_contains("本群", comp_type="Text")           # 我在本群昵称容器/标题
    GROUP_NAME_FORME_SWITCH_BTN = GROUP_NAME_FORME_TITLE_TV                             # 我在本群昵称标题
    GROUP_NAME_FORME_NVA_TV = (                                                         # 我在本群昵称展示值
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[contains(@text, '本群')]]"
        "//Text[@text!='' and not(contains(@text, '本群'))][1]",
    )

    GROUP_SHOW_MEMBER_NAME_TITLE_TV = HosBy.text_contains("群成员昵称", comp_type="Text")  # 显示群成员昵称标题
    GROUP_SHOW_MEMBER_NAME_SWITCH_BTN = HosBy.after_text("显示群成员昵称", "Toggle")        # 显示群成员昵称开关

    # =========================================================================
    # 8. 群备注、群头像与群公告弹窗相关
    # =========================================================================
    REMARK_DIALOG_INPUT = (AppiumBy.XPATH, "//TextInput | //TextArea")                  # 群名称/群备注编辑输入框
    ACTION_TAKE_PHOTO = HosBy.type_text("Text", "拍照")                                 # 拍照
    ACTION_PICK_GALLERY = HosBy.text_regex(r"^(从相册选|从相册选择|从手机相册选择|相册)$", comp_type="Text")  # 从相册选 / 从相册选择
    ACTION_SAVE_IMAGE = HosBy.type_text("Text", "保存图片")                              # 保存图片
    TV_MESSAGE = (AppiumBy.XPATH, "//Dialog//Text[@text!=''][last()]")                  # 权限/异常弹窗内容提示
    TV_SECOND = TV_MESSAGE                                                              # 修改群公告弹窗内容提示
    LL_AT_ALL = HosBy.text_contains("所有人", comp_type="Text")                          # @所有人按钮

    # =========================================================================
    # 9. 动态定位器
    # =========================================================================
    @classmethod
    def get_member_avatar_by_name(cls, name: str) -> Tuple[str, str]:
        """通过成员名称在群成员网格内定位对应成员项"""
        return HosBy.text_contains(str(name), comp_type="Text")
