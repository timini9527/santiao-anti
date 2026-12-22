# -*- coding: utf-8 -*-
"""
HarmonyOS NEXT 平台群管理、删除/选择成员、管理员、进群申请、禁言设置与群黑名单定位器 (ArkUI 架构，结构向 iOS 新版 UI 对齐)
顶栏导航与通用确认/取消按钮直接继承 _CommonLocatorHos。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _GroupManagerLocatorHos(_CommonLocatorHos):
    """HarmonyOS NEXT 平台群管理与成员选择/删除页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 群管理主页面容器与列表项
    # =========================================================================
    SCROLL_CONTENT = (AppiumBy.XPATH, "//NavDestinationContent//*[self::Scroll or self::List][1]")  # 群管理主滚动容器
    VIEW_UPDATE_GROUP = HosBy.type_text("Text", "升级群组")                             # 升级群组
    IMPROVE_GROUP_ACTIVITY = HosBy.type_text("Text", "提升群活跃")                      # 提升群活跃
    GROUP_ACTIVE_POINT_TITLE = IMPROVE_GROUP_ACTIVITY                                   # 提升群活跃标题
    GROUP_ACTIVITY_POINTS = (                                                           # 今日活跃点文本
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[@text='提升群活跃']]//Text[@text!='' and @text!='提升群活跃'][1]",
    )
    IT_GROUP_MANAGER = HosBy.text_regex(r"^(设置管理员|管理员)$", comp_type="Text")      # 设置管理员 / 管理员（向 iOS 新版 UI 对齐）
    ADD_GROUP_ASSISTANT = HosBy.text_regex(r"^(群助手|添加群助手)$", comp_type="Text")  # 群助手
    IT_GROUP_HANDS_TITLE = ADD_GROUP_ASSISTANT                                          # 群助手标题
    IT_GROUP_HANDS_STATUS = (                                                           # 群助手状态
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[@text='群助手' or @text='添加群助手']]//Text[@text!='' and @text!='群助手' and @text!='添加群助手'][1]",
    )
    JOIN_TO_GROUP_METHOD = HosBy.type_text("Text", "进群方式")                          # 进群方式入口行
    JOIN_TO_GROUP_METHOD_TITLE = JOIN_TO_GROUP_METHOD                                   # 进群方式标题
    JOIN_TO_GROUP_METHOD_VALUE = (                                                      # 进群方式当前值
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[@text='进群方式']]//Text[@text!='' and @text!='进群方式'][1]",
    )
    JOIN_TO_GROUP_APPLY = HosBy.type_text("Text", "进群申请")                           # 进群申请
    JOIN_TO_GROUP_APPLY_TITLE = JOIN_TO_GROUP_APPLY                                     # 进群申请标题
    JOIN_TO_GROUP_APPLY_BADGE = (                                                       # 进群申请红点数量
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[@text='进群申请']]//Text[@text!='' and @text!='进群申请'][1]",
    )
    IT_SPEECH_MANAGEMENT = HosBy.text_regex(r"^(群组基础功能|发言管理)$", comp_type="Text")  # 群组基础功能（旧版：发言管理）
    GROUP_MUTE_SETTINGS = HosBy.type_text("Text", "禁言设置")                           # 禁言设置入口

    # =========================================================================
    # 2. 禁言设置与底部操作项
    # =========================================================================
    ALL_MEMBER_MUTE = HosBy.type_text("Text", "全员禁言")                               # 全员禁言
    GROUP_MEMBER_MUTE = HosBy.type_text("Text", "指定成员禁言")                         # 指定成员禁言
    NEW_MEMBER_AUTO_MUTE = HosBy.text_contains("自动禁言", comp_type="Text")            # 新人进群自动禁言
    NEW_MEMBER_AUTO_MUTE_DURATION_VALUE = (                                             # 自动禁言持续时长值
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[contains(@text, '禁言时长')]]//Text[@text!='' and not(contains(@text, '禁言时长'))][1]",
    )
    OPTION_10M = HosBy.type_text("Text", "10分钟")                                      # 10分钟
    OPTION_30M = HosBy.type_text("Text", "30分钟")                                      # 30分钟
    OPTION_2H = HosBy.type_text("Text", "2小时")                                        # 2小时
    OPTION_24H = HosBy.type_text("Text", "24小时")                                      # 24小时

    GROUP_BLACK_MEMBER = HosBy.type_text("Text", "群黑名单")                            # 群黑名单
    GROUP_GIVE = HosBy.type_text("Text", "转让群主")                                    # 转让群主
    DISMISS_GROUP = HosBy.text_regex(r"^(解散群组|解散该群|解散群聊)$", comp_type="Text")  # 解散群组
    SWITCH_BTN = HosBy.type_only("Toggle")                                              # 通用开关

    # 具有 Switch 开关的配置项
    GROUP_RANK_SWITCH = HosBy.after_text("公开群", "Toggle")                            # 公开群开关
    GROUP_ID_SEARCH_SWITCH = HosBy.after_text("群ID搜索", "Toggle")                     # 群ID搜索开关
    JOIN_TO_GROUP_VERIFY_SWITCH = HosBy.after_text("进群验证", "Toggle")                # 进群验证开关
    ALL_MEMBER_MUTE_SWITCH = HosBy.after_text("全员禁言", "Toggle")                     # 全员禁言开关
    NEW_MEMBER_AUTO_MUTE_SWITCH = HosBy.after_text("新人进群自动禁言", "Toggle")        # 新成员进群自动禁言开关
    UN_ADD_FRIEND_EACH_OTHER_SWITCH = (                                                 # 禁止互加好友 / 禁止群成员互相加好友开关
        AppiumBy.XPATH,
        "//NavDestinationContent//*[(self::Row or self::Column) and .//Text[@text='禁止互加好友' or @text='禁止群成员互相加好友']]//Toggle[1]",
    )

    # =========================================================================
    # 3. 成员选择 / 删除成员 / 管理员列表相关
    # =========================================================================
    SEARCH_EDIT_TEXT = (AppiumBy.XPATH, "//NavDestinationContent//*[self::Search or self::TextInput][1]")  # 成员搜索输入框
    EDIT_SEARCH = SEARCH_EDIT_TEXT                                                      # 管理员搜索框
    MEMBER_TYPE = HosBy.text_regex(r"^(群主|群管理|管理员|群成员)$", comp_type="Text")  # 角色标签标识
    IT_ADD_FRIEND = HosBy.text_regex(r"^(添加管理员|新增管理员)$", comp_type="Text")    # 新增管理员按钮
    TV_FRIEND_NAME = (AppiumBy.XPATH, "//NavDestinationContent//List//ListItem//Text[@text!=''][1]")  # 成员名称
    TV_FRIEND_HEADER = TV_FRIEND_NAME                                                   # 成员头像/条目

    IC_LAYOUT = (AppiumBy.XPATH, "//NavDestinationContent//List//ListItem")             # 权限行容器
    SURE_BTN = HosBy.text_regex(r"^(移除管理员|取消管理员)$", comp_type="Text")         # 移除管理员按钮
    TV_CONTENT = HosBy.text_regex(r"^(移除管理员|移除|确认移除|确定|确认)$", comp_type="Text")  # 二次确认移除按钮（向 iOS 新版 UI 对齐）

    @classmethod
    def get_member_by_text(cls, name: str) -> Tuple[str, str]:
        """通过姓名在列表内定位目标成员"""
        safe_name = str(name).replace("'", "")
        return (
            AppiumBy.XPATH,
            f"//NavDestinationContent//List//ListItem//Text[@text='{safe_name}']",
        )

    @classmethod
    def get_switch_by_checked_value(cls, checked: str) -> Tuple[str, str]:
        """通过 checked 状态定位开关"""
        val = "true" if str(checked).strip().lower() in ("true", "1") else "false"
        return (AppiumBy.XPATH, f"//NavDestinationContent//Toggle[@checked='{val}']")

    # =========================================================================
    # 4. 进群验证/申请相关
    # =========================================================================
    ERROR_TIPS = HosBy.text_regex(r".*(错误|失败|失效).*", comp_type="Text")             # 错误信息
    ERROR_TIPS_TITLE = ERROR_TIPS
    GROUP_VERIFY_RV = (AppiumBy.XPATH, "//NavDestinationContent//List[1]")              # 进群申请列表
    GROUP_VERIFY_HEADER = TV_FRIEND_NAME                                                # 进群申请头像/条目
    GROUP_VERIFY_NAME = TV_FRIEND_NAME                                                  # 进群申请成员姓名
    GROUP_VERIFY_METHOD = (AppiumBy.XPATH, "//NavDestinationContent//List//ListItem//Text[@text!=''][2]")  # 进群申请方式
    GROUP_VERIFY_AGREE = HosBy.text_regex(r"^(同意|接受)$", comp_type="Text")           # 进群申请同意
    GROUP_VERIFY_DISAGREE = HosBy.type_text("Text", "拒绝")                             # 进群申请拒绝

    # =========================================================================
    # 5. 指定禁言页面相关
    # =========================================================================
    RECYCLE_VIEW_MEMBER = GROUP_VERIFY_RV                                               # 成员列表区域
    IMG_HEADER = TV_FRIEND_NAME                                                         # 群成员头像
    RECYCLE_VIEW_MEMBER_TV_NAME = TV_FRIEND_NAME                                        # 成员姓名
    RECYCLE_VIEW_MEMBER_TV_STATUS = GROUP_VERIFY_METHOD                                 # 禁言状态及时间
    TV_CANCEL_MUTE = HosBy.text_regex(r"^(解除禁言|移除|解禁)$", comp_type="Text")       # 解除禁言按钮
    MUTED_MEMBER = IC_LAYOUT                                                            # 已禁言项
    TV_DIALOG_MSG = (AppiumBy.XPATH, "//Dialog//Text[@text!=''][last()]")               # 二次弹窗内容
    CB_1 = HosBy.type_text("Text", "永久禁言")                                          # 永久禁言
    CB_2 = HosBy.type_text("Text", "临时禁言")                                          # 临时禁言
    TV_TIME = HosBy.text_contains("禁言时长", comp_type="Text")                         # 临时禁言时长
    ED_CONTENT = (AppiumBy.XPATH, "//NavDestinationContent//*[self::TextArea or self::TextInput][1]")  # 禁言原因输入框
    LOOP_SELECTOR = (AppiumBy.XPATH, "//TextPicker | //Picker")                         # 循环滚动选择器

    @classmethod
    def get_member_by_name(cls, name: str) -> Tuple[str, str]:
        """通过昵称定位到成员"""
        return cls.get_member_by_text(name)

    @classmethod
    def get_mute_status_by_name(cls, name: str) -> Tuple[str, str]:
        """通过昵称定位到其禁言状态元素"""
        safe_name = str(name).replace("'", "")
        return (
            AppiumBy.XPATH,
            f"//NavDestinationContent//List//ListItem[.//Text[@text='{safe_name}']]//Text[@text!='' and @text!='{safe_name}'][1]",
        )

    # =========================================================================
    # 6. 群黑名单与转让群主
    # =========================================================================
    ADD_MEMBER_LL = HosBy.text_regex(r"^(添加成员|添加黑名单)$", comp_type="Text")       # 添加成员行
    ADD_MEMBER = ADD_MEMBER_LL                                                          # 添加成员 + 号
    GROUP_BLACK_MEMBER_RV = GROUP_VERIFY_RV                                             # 群黑名单列表
    BLACK_REMOVE_MEMBER = HosBy.text_regex(r"^(移除|移出)$", comp_type="Text")          # 移除黑名单按钮
    TV_TRANSFER_OWNER_CONFIRM = _CommonLocatorHos.DIALOG_CONFIRM_BTN                    # 转让群主二次确认-确认按钮
    TV_TRANSFER_OWNER_CANCEL = _CommonLocatorHos.DIALOG_CANCEL_BTN                      # 转让群主二次确认-取消按钮

    @classmethod
    def get_black_remove_member(cls, name: str) -> Tuple[str, str]:
        """通过姓名获取移除黑名单按钮"""
        safe_name = str(name).replace("'", "")
        return (
            AppiumBy.XPATH,
            f"//NavDestinationContent//List//ListItem[.//Text[@text='{safe_name}']]//Text[@text='移除' or @text='移出']",
        )
