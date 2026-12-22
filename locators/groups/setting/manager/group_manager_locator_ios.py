# -*- coding: utf-8 -*-
"""
iOS 平台群管理、删除/选择成员、管理员、进群申请、禁言设置与群黑名单定位器 (XCUITest / WebDriverAgent 原生架构)
群管理主页、群管理员列表页、设置管理员（权限配置）页与成员搜索/删除页均已对照真机 DOM 校准；其余二级子页按新版 iOS 规范对称补齐，后续可随真机 XML 微调。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _GroupManagerLocatorIos(_CommonLocatorIos):
    """iOS 平台群管理与成员选择/删除页面定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 群管理主页面容器与列表项
    # =========================================================================
    SCROLL_CONTENT = (                                                                  # 群管理主滚动容器
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTable', 'XCUIElementTypeScrollView'} AND visible == 1",
    )
    VIEW_UPDATE_GROUP = (AppiumBy.ACCESSIBILITY_ID, "升级群组")                          # 升级群组 (node_19)
    # 以下 IMPROVE_GROUP_ACTIVITY / GROUP_ACTIVE_* 在 iOS 新版群管理页已取消，保留字段维持三端对称
    IMPROVE_GROUP_ACTIVITY = (AppiumBy.ACCESSIBILITY_ID, "提升群活跃")                   # 提升群活跃 (兼容保留)
    GROUP_ACTIVE_POINT_TITLE = IMPROVE_GROUP_ACTIVITY                                   # 提升群活跃标题
    GROUP_ACTIVITY_POINTS = (                                                           # 今日活跃点文本
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '提升群活跃' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND name != '提升群活跃'`][1]",
    )
    IT_GROUP_MANAGER = (                                                                # 设置管理员 / 管理员 (node_21: "设置管理员")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'设置管理员', '管理员'} AND visible == 1",
    )
    ADD_GROUP_ASSISTANT = (                                                             # 群助手 / 添加群助手
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'群助手', '添加群助手'} AND visible == 1",
    )
    IT_GROUP_HANDS_TITLE = ADD_GROUP_ASSISTANT                                          # 群助手标题
    IT_GROUP_HANDS_STATUS = (                                                           # 群助手状态
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name IN {'群助手', '添加群助手'} AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND NOT (name IN {'群助手', '添加群助手'})`][1]",
    )
    JOIN_TO_GROUP_METHOD = (AppiumBy.ACCESSIBILITY_ID, "进群方式")                      # 进群方式入口行
    JOIN_TO_GROUP_METHOD_TITLE = JOIN_TO_GROUP_METHOD                                   # 进群方式标题
    JOIN_TO_GROUP_METHOD_VALUE = (                                                      # 进群方式当前值
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '进群方式' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND name != '进群方式'`][1]",
    )
    JOIN_TO_GROUP_APPLY = (AppiumBy.ACCESSIBILITY_ID, "进群申请")                       # 进群申请
    JOIN_TO_GROUP_APPLY_TITLE = JOIN_TO_GROUP_APPLY                                     # 进群申请标题
    JOIN_TO_GROUP_APPLY_BADGE = (                                                       # 进群申请红点数量
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '进群申请' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND name MATCHES '\\\\d+'`][1]",
    )
    IT_SPEECH_MANAGEMENT = (                                                            # 群组基础功能 / 发言管理
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'群组基础功能', '发言管理'} AND visible == 1",
    )
    GROUP_MUTE_SETTINGS = (AppiumBy.ACCESSIBILITY_ID, "禁言设置")                       # 禁言设置入口

    # =========================================================================
    # 2. 禁言设置二级页与自动禁言时长弹窗
    # =========================================================================
    ALL_MEMBER_MUTE = (AppiumBy.ACCESSIBILITY_ID, "全员禁言")                           # 全员禁言整行
    GROUP_MEMBER_MUTE = (AppiumBy.ACCESSIBILITY_ID, "指定成员禁言")                     # 指定成员禁言
    NEW_MEMBER_AUTO_MUTE = (                                                            # 新人进群自动禁言
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '自动禁言' AND visible == 1",
    )
    NEW_MEMBER_AUTO_MUTE_DURATION_VALUE = (                                             # 新成员进群自动禁言持续时长值
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name CONTAINS '禁言时长' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`visible == 1 AND NOT (name CONTAINS '禁言时长')`][1]",
    )
    OPTION_10M = (AppiumBy.ACCESSIBILITY_ID, "10分钟")                                  # 10分钟
    OPTION_30M = (AppiumBy.ACCESSIBILITY_ID, "30分钟")                                  # 30分钟
    OPTION_2H = (AppiumBy.ACCESSIBILITY_ID, "2小时")                                    # 2小时
    OPTION_24H = (AppiumBy.ACCESSIBILITY_ID, "24小时")                                  # 24小时

    GROUP_BLACK_MEMBER = (AppiumBy.ACCESSIBILITY_ID, "群黑名单")                        # 群黑名单
    GROUP_GIVE = (AppiumBy.ACCESSIBILITY_ID, "转让群主")                                # 转让群主
    DISMISS_GROUP = (                                                                   # 解散群组 / 解散该群
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'解散群组', '解散该群', '解散群聊'} AND visible == 1",
    )
    SWITCH_BTN = (                                                                      # 通用开关 (兼容原生 Switch 与群管理自定义 Button "ic switch c/o")
        AppiumBy.IOS_PREDICATE,
        "(type == 'XCUIElementTypeSwitch' OR (type == 'XCUIElementTypeButton' AND name BEGINSWITH 'ic switch')) AND visible == 1",
    )

    # 具有 Switch 开关的配置项 (iOS 群管理页已对照真机 DOM 校准：开关为自定义 XCUIElementTypeButton "ic switch c/o")
    GROUP_RANK_SWITCH = (                                                               # 公开群开关 (兼容保留)
        AppiumBy.XPATH,
        "//XCUIElementTypeSwitch[contains(@name, '公开群') and @visible='true']"
        " | //XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@name, '公开群')]]"
        "//*[(self::XCUIElementTypeSwitch or self::XCUIElementTypeButton) and @visible='true'][last()]",
    )
    GROUP_ID_SEARCH_SWITCH = (                                                          # 群ID搜索开关 (node_40: Button "ic switch c")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '群ID搜索'$]"
        "/XCUIElementTypeButton[`visible == 1`][-1]",
    )
    JOIN_TO_GROUP_VERIFY_SWITCH = (                                                     # 进群验证开关 (兼容保留)
        AppiumBy.XPATH,
        "//XCUIElementTypeSwitch[contains(@name, '进群验证') and @visible='true']"
        " | //XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@name, '进群验证')]]"
        "//*[(self::XCUIElementTypeSwitch or self::XCUIElementTypeButton) and @visible='true'][last()]",
    )
    ALL_MEMBER_MUTE_SWITCH = (                                                          # 全员禁言开关 (兼容原生 Switch 与自定义 Button 开关)
        AppiumBy.XPATH,
        "//XCUIElementTypeSwitch[@name='全员禁言' and @visible='true']"
        " | //XCUIElementTypeCell[.//XCUIElementTypeStaticText[@name='全员禁言']]"
        "//*[(self::XCUIElementTypeSwitch or self::XCUIElementTypeButton) and @visible='true'][last()]",
    )
    NEW_MEMBER_AUTO_MUTE_SWITCH = (                                                     # 新成员进群自动禁言开关 (兼容原生 Switch 与自定义 Button 开关)
        AppiumBy.XPATH,
        "//XCUIElementTypeSwitch[contains(@name, '自动禁言') and @visible='true']"
        " | //XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@name, '自动禁言')]]"
        "//*[(self::XCUIElementTypeSwitch or self::XCUIElementTypeButton) and @visible='true'][last()]",
    )
    UN_ADD_FRIEND_EACH_OTHER_SWITCH = (                                                 # 禁止互加好友开关 (node_49: Button "ic switch c")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND (name == '禁止互加好友' OR name CONTAINS '互加好友')$]"
        "/XCUIElementTypeButton[`visible == 1`][-1]",
    )

    # =========================================================================
    # 3. 成员选择 / 删除成员 / 群管理员列表相关 (已对照真机【删除成员】与【群管理员】XML 校准)
    # =========================================================================
    SEARCH_EDIT_TEXT = (                                                                # 搜索群成员/管理员输入框 (TextField "搜索群成员"/"搜索")
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    EDIT_SEARCH = SEARCH_EDIT_TEXT                                                      # 管理员搜索框 (node_18: TextField "搜索")
    MEMBER_TYPE = (                                                                     # 角色标签标识 (node_29: "群主", node_35/41: "群管理")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'群主', '群管理', '管理员', '群成员'} AND visible == 1",
    )
    IT_ADD_FRIEND = (                                                                   # 添加/新增管理员入口 (node_24: "添加管理员"，自动跳过 node_43 不可见副本)
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'添加管理员', '新增管理员'} AND visible == 1",
    )
    TV_FRIEND_NAME = (                                                                  # 列表成员名称 (每行 Cell 内非角色标签的可见 StaticText；不加末尾 [1] 避免 WDA Class Chain 全局截断为单条)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
        "/XCUIElementTypeStaticText[`NOT (name IN {'群主', '群管理', '管理员', '群成员'}) AND visible == 1`]",
    )
    TV_FRIEND_HEADER = TV_FRIEND_NAME                                                   # 成员头像/条目 (兼容【群管理员】与【删除成员】两页统一点击)

    # 管理员内部权限管理 (已对照真机【设置管理员】XML 校准：权限项均为原生 XCUIElementTypeSwitch value="1"/"0")
    IC_LAYOUT = (                                                                       # 权限条目容器 (node_26~node_53 可见 Cell)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    SURE_BTN = (                                                                        # 底部固定【移除管理员】按钮 (node_90: Button bounds=[24,758][366,802])
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'移除管理员', '取消管理员'} AND visible == 1",
    )
    TV_CONTENT = (                                                                      # 二次确认底部面板【移除管理员】项 (Table/Cell/StaticText "移除管理员"，严格隔离底层固定 Button)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
        "/XCUIElementTypeStaticText[`name IN {'移除管理员', '移除', '确认移除'} AND visible == 1`][-1]",
    )

    @classmethod
    def get_member_by_text(cls, name: str) -> Tuple[str, str]:
        """通过姓名在成员/管理员列表 Table/Cell 内精准定位目标成员（隔离顶部搜索框、添加管理员头与右侧索引栏）"""
        safe_name = str(name).replace("\\", "\\\\").replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
            f"/XCUIElementTypeStaticText[`(name == '{safe_name}' OR label == '{safe_name}') AND visible == 1`]",
        )

    @classmethod
    def get_switch_by_checked_value(cls, checked: str) -> Tuple[str, str]:
        """通过开关值状态定位开关（兼容原生 XCUIElementTypeSwitch 与自定义 ic switch c/o 按钮）"""
        is_on = str(checked).strip().lower() in ("true", "1")
        if is_on:
            return (
                AppiumBy.IOS_PREDICATE,
                "((type == 'XCUIElementTypeSwitch' AND value == '1') "
                "OR (type == 'XCUIElementTypeButton' AND name IN {'ic switch o', 'ic switch open', 'ic switch on', 'ic_switch_o'})) "
                "AND visible == 1",
            )
        return (
            AppiumBy.IOS_PREDICATE,
            "((type == 'XCUIElementTypeSwitch' AND value == '0') "
            "OR (type == 'XCUIElementTypeButton' AND name IN {'ic switch c', 'ic_switch_c'})) "
            "AND visible == 1",
        )

    # =========================================================================
    # 4. 进群验证/申请相关
    # =========================================================================
    ERROR_TIPS = (                                                                      # 进群申请错误提示
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '错误' OR name CONTAINS '失败' OR name CONTAINS '失效') AND visible == 1",
    )
    ERROR_TIPS_TITLE = ERROR_TIPS
    GROUP_VERIFY_RV = (                                                                 # 进群申请列表
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTable' AND visible == 1",
    )
    GROUP_VERIFY_HEADER = TV_FRIEND_NAME                                                # 进群申请成员头像/条目
    GROUP_VERIFY_NAME = TV_FRIEND_NAME                                                  # 进群申请成员姓名
    GROUP_VERIFY_METHOD = (                                                             # 进群申请方式/理由
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][2]",
    )
    GROUP_VERIFY_AGREE = (                                                              # 进群申请同意按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'同意', '接受'} AND visible == 1",
    )
    GROUP_VERIFY_DISAGREE = (                                                           # 进群申请拒绝按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '拒绝' AND visible == 1",
    )

    # =========================================================================
    # 5. 指定禁言页面相关
    # =========================================================================
    RECYCLE_VIEW_MEMBER = GROUP_VERIFY_RV                                               # 成员列表区域
    IMG_HEADER = TV_FRIEND_NAME                                                         # 群成员头像
    RECYCLE_VIEW_MEMBER_TV_NAME = TV_FRIEND_NAME                                        # 成员姓名
    RECYCLE_VIEW_MEMBER_TV_STATUS = GROUP_VERIFY_METHOD                                 # 禁言状态及时间
    TV_CANCEL_MUTE = (                                                                  # 解除禁言按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'解除禁言', '移除', '解禁'} AND visible == 1",
    )
    MUTED_MEMBER = IC_LAYOUT                                                            # 已禁言列表项
    TV_DIALOG_MSG = (                                                                   # 解除禁言二次弹窗提示内容
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeAlert[`visible == 1`]/**/XCUIElementTypeStaticText[`visible == 1`][-1]",
    )
    CB_1 = (AppiumBy.ACCESSIBILITY_ID, "永久禁言")                                      # 永久禁言
    CB_2 = (AppiumBy.ACCESSIBILITY_ID, "临时禁言")                                      # 临时禁言
    TV_TIME = (                                                                         # 临时禁言时长
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '禁言时长' AND visible == 1",
    )
    ED_CONTENT = (                                                                      # 禁言原因输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTextView', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    LOOP_SELECTOR = (                                                                   # 时长滚动选择器
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypePicker', 'XCUIElementTypePickerWheel'} AND visible == 1",
    )

    @classmethod
    def get_member_by_name(cls, name: str) -> Tuple[str, str]:
        """通过昵称定位到成员"""
        return cls.get_member_by_text(name)

    @classmethod
    def get_mute_status_by_name(cls, name: str) -> Tuple[str, str]:
        """通过昵称定位到其禁言状态元素"""
        safe_name = str(name).replace("\\", "\\\\").replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]"
            f"/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '{safe_name}' AND visible == 1$]"
            f"/XCUIElementTypeStaticText[`visible == 1 AND name != '{safe_name}'`][1]",
        )

    # =========================================================================
    # 6. 群黑名单与转让群主
    # =========================================================================
    ADD_MEMBER_LL = (                                                                   # 添加黑名单成员入口行
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND name IN {'添加成员', '添加黑名单'} AND visible == 1",
    )
    ADD_MEMBER = ADD_MEMBER_LL                                                          # 添加成员 + 号
    GROUP_BLACK_MEMBER_RV = GROUP_VERIFY_RV                                             # 群黑名单列表
    BLACK_REMOVE_MEMBER = (                                                             # 移除黑名单按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name IN {'移除', '移出'} AND visible == 1",
    )
    TV_TRANSFER_OWNER_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN                    # 转让群主二次确认-确认按钮
    TV_TRANSFER_OWNER_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN                      # 转让群主二次确认-取消按钮

    @classmethod
    def get_black_remove_member(cls, name: str) -> Tuple[str, str]:
        """通过姓名获取黑名单移除按钮"""
        safe_name = str(name).replace("\\", "\\\\").replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]"
            f"/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '{safe_name}' AND visible == 1$]"
            "/XCUIElementTypeButton[`visible == 1`][-1]",
        )
