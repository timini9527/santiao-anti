# -*- coding: utf-8 -*-
"""
iOS 平台新版群聊设置/群详情页面元素定位器 (XCUITest / WebDriverAgent 原生架构，已对照真机 DOM 校准)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.setting.chat_setting_locator_ios import _ChatSettingLocatorIos


class _GroupSettingLocatorIos(_ChatSettingLocatorIos):
    """iOS 平台新版群聊设置/群详情页面定位器 (SanTiaoTalk.STGroupDetail)"""

    PACKAGE_ID = _ChatSettingLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (TOP_IV_BACK_BTN / TOP_TV_TITLE 直接继承 _CommonLocatorIos)
    # =========================================================================
    TOP_GROUP_CODE = (AppiumBy.ACCESSIBILITY_ID, "ic group detail qrcode")              # 顶部群二维码按钮
    TOP_GROUP_SHARE = (                                                                 # 顶部右上角群分享按钮 (NavigationBar 末尾可见按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][-1]",
    )

    # =========================================================================
    # 2. 成员区域 (群成员(N) 及成员网格 Cell)
    # =========================================================================
    GROUP_MEMBER_NUMBER = (                                                             # 群成员数量标题 (如 "群成员(7)")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name BEGINSWITH '群成员' AND visible == 1",
    )
    TO_MEMBER_LIST = GROUP_MEMBER_NUMBER                                                # 群成员列表入口
    MEMBER_LIST = (                                                                     # 群成员卡片 Cell 容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name BEGINSWITH '群成员' AND visible == 1$]",
    )
    FRIEND_NAME = (                                                                     # 群成员名称列表 (排除 "群成员(N)" 标题)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name BEGINSWITH '群成员'$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND NOT (name BEGINSWITH '群成员')`]",
    )
    FRIEND_HEADER = FRIEND_NAME                                                         # 群成员网格条目 (iOS 成员 Cell 仅暴露 StaticText 节点)

    # =========================================================================
    # 3. 基础信息设置项 (群头像 / 群聊名称 / 群备注)
    # =========================================================================
    GROUP_HEADER = (                                                                    # 群头像大圆容器 (点圆心进入大图预览页，避开右下角 ic avatar camera 角标；放宽内层角标 visible 约束防止刷新重绘误报 404)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND name == 'ic avatar camera'$][-1]",
    )
    GROUP_NAME_ROW = (AppiumBy.ACCESSIBILITY_ID, "ic slide mine edit profile")          # 群聊名称编辑图标入口
    GROUP_NAME_HEADER = (                                                               # 群聊名称文本 (优先紧邻编辑图标的同级 StaticText，兜底头像容器下一兄弟容器以兼容普通成员视角)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeButton[@name='ic slide mine edit profile']]"
        "/XCUIElementTypeStaticText[@visible='true'][1]"
        " | //XCUIElementTypeOther[XCUIElementTypeButton[@name='ic avatar camera']]"
        "/following-sibling::XCUIElementTypeOther[1]/XCUIElementTypeStaticText[@visible='true'][1]",
    )
    GROUP_REMARK_HEADER = (                                                             # 群备注文本 (如 "备注:未设置")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name BEGINSWITH '备注:' OR name BEGINSWITH '备注：') AND visible == 1",
    )
    GROUP_REMARK_ROW = GROUP_REMARK_HEADER                                              # 群备注点击入口

    # =========================================================================
    # 4. 快捷操作区域 (GROUP_QUICK_SEARCH / GROUP_QUICK_PIN / GROUP_QUICK_PIN_TEXT 直接继承 _ChatSettingLocatorIos)
    # =========================================================================
    GROUP_QUICK_MANAGE = (AppiumBy.ACCESSIBILITY_ID, "群管理")                           # 快捷操作：群管理
    GROUP_QUICK_MORE = (AppiumBy.ACCESSIBILITY_ID, "更多")                              # 快捷操作：更多

    # =========================================================================
    # 5. 更多操作弹出项 (More Options)
    # =========================================================================
    GROUP_MORE_CLEAR_CHAT = (                                                           # 清空聊天记录
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name == '清空聊天记录' AND visible == 1",
    )
    GROUP_MORE_DELETE_EXIT = (                                                          # 删除并退出 / 退出群聊
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'删除并退出', '退出群聊', '退出该群'} AND visible == 1",
    )
    GROUP_MORE_REPORT = (                                                               # 举报 / 投诉群聊
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'举报群聊', '投诉', '举报'} AND visible == 1",
    )

    # =========================================================================
    # 6. 公告与活跃度卡片
    # =========================================================================
    GROUP_ANNOUNCEMENT_CARD = (                                                         # 群公告整行 Cell 入口
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '群公告' AND visible == 1$]",
    )
    GROUP_ANNOUNCEMENT_TITLE = (AppiumBy.ACCESSIBILITY_ID, "群公告")                    # 群公告标题
    GROUP_ANNOUNCEMENT_DESC = (                                                         # 群公告内容摘要 (排除 "群公告" 标题自身)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '群公告' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND name != '群公告'`][1]",
    )
    # 以下 GROUP_ACTIVE_* 在 iOS 新版群详情页已取消，保留字段以维持 Android/鸿蒙兼容与三端对称
    GROUP_ACTIVE_CARD = (                                                               # 群活跃度容器 (兼容保留)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name CONTAINS '活跃' AND visible == 1$]",
    )
    GROUP_ACTIVE_VALUE = (                                                              # 群活跃度值 (兼容保留)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name CONTAINS '活跃' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND NOT (name CONTAINS '活跃')`][1]",
    )

    # =========================================================================
    # 7. 开关与下方设置项 (群详情页采用原生 XCUIElementTypeSwitch)
    # =========================================================================
    GROUP_DND_TITLE_TV = _ChatSettingLocatorIos.SETTING_CHAT_REMIND                     # 消息免打扰标题
    GROUP_DND_SWITCH_BTN = (                                                            # 消息免打扰开关（开启后展开“以下消息仍通知”等子项，name 追加为“消息免打扰, ...”，用 BEGINSWITH 兼容开/关双态）
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeSwitch' AND name BEGINSWITH '消息免打扰' AND visible == 1",
    )
    GROUP_PWD_TITLE_TV = _ChatSettingLocatorIos.SETTING_CHAT_PWD                        # 聊天密码标题
    GROUP_PWD_SWITCH_BTN = (                                                            # 聊天密码开关（用 BEGINSWITH 兼容文案扩展）
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeSwitch' AND name BEGINSWITH '聊天密码' AND visible == 1",
    )
    GROUP_CHAT_BG = (AppiumBy.ACCESSIBILITY_ID, "设置当前聊天背景")                     # 设置当前聊天背景
    GROUP_AUTO_CLEAR_TITLE = (AppiumBy.ACCESSIBILITY_ID, "定时清空聊天记录")            # 定时清空聊天记录标题
    GROUP_AUTO_CLEAR_VALUE = (                                                          # 定时清空聊天记录当前状态值
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '定时清空聊天记录'$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND name != '定时清空聊天记录' AND NOT (name BEGINSWITH '退出或切换会话')`][1]",
    )

    # 以下 GROUP_NAME_FORME_* / GROUP_SHOW_MEMBER_NAME_* 在 iOS 新版群详情页已取消，保留字段以维持 Android/鸿蒙兼容与三端对称
    GROUP_NAME_FORME_TITLE_TV = (                                                       # 我在本群昵称容器 (兼容保留)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name CONTAINS '本群' AND visible == 1$]",
    )
    GROUP_NAME_FORME_SWITCH_BTN = (                                                     # 我在本群昵称标题
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '本群' AND visible == 1",
    )
    GROUP_NAME_FORME_NVA_TV = (                                                         # 我在本群昵称展示值
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name CONTAINS '本群' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND NOT (name CONTAINS '本群')`][1]",
    )

    GROUP_SHOW_MEMBER_NAME_TITLE_TV = (                                                 # 显示群成员昵称标题
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '群成员昵称' AND visible == 1",
    )
    GROUP_SHOW_MEMBER_NAME_SWITCH_BTN = (                                               # 显示群成员昵称开关
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeSwitch' AND name CONTAINS '群成员昵称' AND visible == 1",
    )

    # =========================================================================
    # 8. 群备注、群头像与群公告弹窗相关
    # =========================================================================
    DIALOG_CONFIRM_TITLE = (                                                            # 群名称/群备注等自定义弹窗标题 (兼容带输入框双层弹窗、无输入框确认弹窗与系统 Alert)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeTextField[@visible='true']]/XCUIElementTypeStaticText[@visible='true'][1]"
        " | //XCUIElementTypeOther[XCUIElementTypeOther[XCUIElementTypeButton[@name='取消' and @visible='true']]]"
        "/XCUIElementTypeOther[1]/XCUIElementTypeStaticText[@visible='true'][1]"
        " | //XCUIElementTypeAlert[@visible='true']//XCUIElementTypeStaticText[@visible='true'][1]",
    )
    REMARK_DIALOG_INPUT = (                                                             # 群名称/群备注编辑输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTextField', 'XCUIElementTypeTextView'} AND visible == 1",
    )
    ACTION_TAKE_PHOTO = (                                                               # 拍照
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name == '拍照' AND visible == 1",
    )
    ACTION_PICK_GALLERY = (                                                             # 从相册选 / 从相册选择
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'从相册选', '从相册选择', '从手机相册选择', '相册'} AND visible == 1",
    )
    ACTION_SAVE_IMAGE = (                                                               # 保存图片
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name == '保存图片' AND visible == 1",
    )
    TV_MESSAGE = (                                                                      # 权限/异常弹窗内容提示
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeOther[XCUIElementTypeButton[(@name='取消' or @name='确定') and @visible='true']]]"
        "/XCUIElementTypeOther[1]/XCUIElementTypeStaticText[@visible='true'][last()]"
        " | //XCUIElementTypeAlert[@visible='true']//XCUIElementTypeStaticText[@visible='true'][last()]",
    )
    TV_SECOND = (                                                                       # 修改群名称/群公告弹窗说明提示文案
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeTextField[@visible='true']]/XCUIElementTypeStaticText[@visible='true'][2]"
        " | //XCUIElementTypeAlert[@visible='true']//XCUIElementTypeStaticText[@visible='true'][last()]",
    )
    LL_AT_ALL = (                                                                       # @所有人按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name CONTAINS '所有人' AND visible == 1",
    )

    # =========================================================================
    # 9. 动态定位器
    # =========================================================================
    @classmethod
    def get_member_avatar_by_name(cls, name: str) -> Tuple[str, str]:
        """通过成员名称在群成员网格内定位对应成员项"""
        safe_name = str(name).replace("\\", "\\\\").replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name BEGINSWITH '群成员'$]"
            f"/XCUIElementTypeStaticText[`name CONTAINS '{safe_name}' AND visible == 1`]",
        )
