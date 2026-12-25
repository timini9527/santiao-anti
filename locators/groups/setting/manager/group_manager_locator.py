from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _GroupManagerLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台群管理页面定位器 (顶部导航栏、底部弹窗容器与通用确认/取消按钮直接继承 _CommonLoactroAndroid)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 页面容器与列表项
    SCROLL_CONTENT = (AppiumBy.ID, f"{PACKAGE_ID}/scroll_content")                                       # 群管理主滚动容器
    VIEW_UPDATE_GROUP = (AppiumBy.ID, f"{PACKAGE_ID}/view_update_group")                                 # 升级群组
    IMPROVE_GROUP_ACTIVITY = (AppiumBy.ID, f"{PACKAGE_ID}/group_active_point")                           # 提升群活跃
    GROUP_ACTIVE_POINT_TITLE = (AppiumBy.ID, f"{PACKAGE_ID}/group_active_point_title")                   # 提升群活跃标题
    GROUP_ACTIVITY_POINTS = (AppiumBy.ID, f"{PACKAGE_ID}/group_active_point_value")                      # 今日活跃点文本
    IT_GROUP_MANAGER = (AppiumBy.ID, f"{PACKAGE_ID}/it_group_manager")                                   # 管理员
    ADD_GROUP_ASSISTANT = (AppiumBy.ID, f"{PACKAGE_ID}/it_group_hands")                                  # 添加群助手
    IT_GROUP_HANDS_TITLE = (AppiumBy.ID, f"{PACKAGE_ID}/it_group_hands_title")                           # 添加群助手标题
    IT_GROUP_HANDS_STATUS = (AppiumBy.ID, f"{PACKAGE_ID}/it_group_hands_status")                         # 添加群助手状态
    JOIN_TO_GROUP_METHOD = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_method")                           # 进群方式入口行（新版替换进群验证开关）
    JOIN_TO_GROUP_METHOD_TITLE = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_method_title")               # 进群方式标题
    JOIN_TO_GROUP_METHOD_VALUE = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_method_value")               # 进群方式当前值（如：允许任何人）
    JOIN_TO_GROUP_APPLY = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_apply")                             # 进群申请
    JOIN_TO_GROUP_APPLY_TITLE = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_apply_title")                 # 进群申请标题
    JOIN_TO_GROUP_APPLY_BADGE = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_apply_value")                 # 进群申请红点数量
    IT_SPEECH_MANAGEMENT = (AppiumBy.ID, f"{PACKAGE_ID}/lay_speech_management")                          # 群组基础功能（旧版：发言管理）
    GROUP_MUTE_SETTINGS = (AppiumBy.ID, f"{PACKAGE_ID}/group_mute_settings")                             # 禁言设置入口（新版收口全员/指定/自动禁言）

    # 禁言设置二级页（旧版平铺在群管理页，ID 完全一致）
    ALL_MEMBER_MUTE = (AppiumBy.ID, f"{PACKAGE_ID}/all_member_mute")                                     # 全员禁言整行容器
    GROUP_MEMBER_MUTE = (AppiumBy.ID, f"{PACKAGE_ID}/group_member_mute")                                 # 指定成员禁言
    NEW_MEMBER_AUTO_MUTE = (AppiumBy.ID, f"{PACKAGE_ID}/new_member_auto_mute")                           # 新人进群自动禁言
    # 新成员进群自动禁言持续时长 (底部弹窗容器 DESIGN_BOTTOM_SHEET 与 BTN_CANCEL 直接继承 CommonLocator)
    NEW_MEMBER_AUTO_MUTE_DURATION_VALUE = (AppiumBy.ID, f"{PACKAGE_ID}/new_member_auto_mute_duration_value")
    # 新成员进群自动禁言持续时长选项：10分钟、30分钟、2小时、24小时
    OPTION_10M = (AppiumBy.ID, f"{PACKAGE_ID}/option_10m")
    OPTION_30M = (AppiumBy.ID, f"{PACKAGE_ID}/option_30m")
    OPTION_2H = (AppiumBy.ID, f"{PACKAGE_ID}/option_2h")
    OPTION_24H = (AppiumBy.ID, f"{PACKAGE_ID}/option_24h")

    GROUP_BLACK_MEMBER = (AppiumBy.ID, f"{PACKAGE_ID}/group_black_member")                               # 群黑名单
    GROUP_GIVE = (AppiumBy.ID, f"{PACKAGE_ID}/group_give")                                               # 转让群主
    DISMISS_GROUP = (AppiumBy.ID, f"{PACKAGE_ID}/setting_chat_groupDismiss")                             # 解散群组
    SWITCH_BTN_ID = f"{PACKAGE_ID}/switch_btn"
    SWITCH_BTN = (AppiumBy.ID, SWITCH_BTN_ID)                                                            # Switch 开关


    # 具有 Switch 开关的配置项及其对应的开关按钮
    GROUP_RANK_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/group_rank_switch_btn")                        # 公开群开关
    GROUP_ID_SEARCH_SWITCH = (AppiumBy.ID,  f"{PACKAGE_ID}/group_id_search_btn")                    # 群ID搜索开关
    JOIN_TO_GROUP_VERIFY_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/join_to_group_verify_btn")           # 进群验证开关
    ALL_MEMBER_MUTE_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/all_member_mute_btn")                     # 全员禁言开关
    NEW_MEMBER_AUTO_MUTE_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/new_member_auto_mute_btn")           # 新成员进群自动禁言开关
    UN_ADD_FRIEND_EACH_OTHER_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/all_member_un_add_friend_btn")   # 禁止群成员互相加好友开关



    # ===================================================================================
    # 管理员列表相关
    # ===================================================================================
    EDIT_SEARCH = (AppiumBy.ID, f"{PACKAGE_ID}/edit_search")                                    # 管理员搜索框
    MEMBER_TYPE = (AppiumBy.ID, f"{PACKAGE_ID}/member_type")                                    # 管理员/群成员标签标识
    IT_ADD_FRIEND = (AppiumBy.ID, f"{PACKAGE_ID}/lt_add_friend")                                # 新增管理员按钮
    TV_FRIEND_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/friend_header")                             # 成员头像
    TV_FRIEND_NAME_ID = f"{PACKAGE_ID}/friend_name"
    TV_FRIEND_NAME = (AppiumBy.ID, TV_FRIEND_NAME_ID)                                           # 成员名称
    SEARCH_EDIT_TEXT = (AppiumBy.ID, f"{PACKAGE_ID}/search_edit_text")                          # 搜索框编辑框

    # 管理员内部权限管理
    IC_LAYOUT = (AppiumBy.ID, f"{PACKAGE_ID}/ic_layout")                                        # 权限 LAYOUT
    SURE_BTN = (AppiumBy.ID, f"{PACKAGE_ID}/sure")                                              # 移除管理员按钮
    TV_CONTENT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_content")                                      # 二次弹窗移除按钮

    
    # 通过姓名获取成员
    @classmethod
    def get_member_by_text(cls, name: str) -> tuple:
        """通过姓名获取成员"""
        return (AppiumBy.XPATH, f"//*[@resource-id='{cls.TV_FRIEND_NAME_ID}' and @text='{name}']")

    # 通过 checked 状态定位到switch：false/true状态的开关
    @classmethod
    def get_switch_by_checked_value(cls, checked: str) -> tuple:
        """通过 checked 状态定位到 switch：false/true状态的开关"""
        return (AppiumBy.XPATH, f"//*[@resource-id='{cls.SWITCH_BTN_ID}' and @checked='{checked}']")

    # ===================================================================================
    # 进群验证/申请相关（管理员操作+普通成员操作）
    # ===================================================================================
    ERROR_TIPS_ID = f"{PACKAGE_ID}/error"
    ERROR_TIPS = (AppiumBy.ID, ERROR_TIPS_ID)                                               # 错误信息
    ERROR_TIPS_TITLE = (AppiumBy.XPATH, f"//*[@resource-id='{ERROR_TIPS_ID}']//android.widget.TextView")
    GROUP_VERIFY_RV = (AppiumBy.ID, f"{PACKAGE_ID}/group_verify_rv")                        # 进群申请列表
    GROUP_VERIFY_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/group_verify_header")                # 进群申请列表头部
    GROUP_VERIFY_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/group_verify_name")                    # 进群申请成员姓名
    GROUP_VERIFY_METHOD = (AppiumBy.ID, f"{PACKAGE_ID}/group_verify_method")                # 进群申请方式
    GROUP_VERIFY_AGREE = (AppiumBy.ID, f"{PACKAGE_ID}/group_verify_yes")                     # 进群申请同意
    GROUP_VERIFY_DISAGREE = (AppiumBy.ID, f"{PACKAGE_ID}/group_verify_no")                 # 进群申请拒绝


    # ===================================================================================
    # 指定禁言页面相关
    # ===================================================================================
    RECYCLER_ID = f"{PACKAGE_ID}/recycler"
    RECYCLE_VIEW_MEMBER = (AppiumBy.ID, RECYCLER_ID)                                        # 成员列表区域
    IMG_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/img_header")                                  # 群成员头像
    TV_NAME_ID = f"{PACKAGE_ID}/tv_name"
    RECYCLE_VIEW_MEMBER_TV_NAME = (AppiumBy.ID, TV_NAME_ID)                                 # 成员姓名
    TV_STATUS_ID = f"{PACKAGE_ID}/tv_status"
    RECYCLE_VIEW_MEMBER_TV_STATUS = (AppiumBy.ID, TV_STATUS_ID)                             # 禁言状态及时间
    TV_CANCEL_MUTE = (AppiumBy.ID, f"{PACKAGE_ID}/tv_remove")                               # 解除禁言按钮

    # 已禁言 Item（包含头像、名称、状态、操作按钮）
    MUTED_MEMBER = (AppiumBy.XPATH, f"//*[@resource-id='{RECYCLER_ID}']/android.view.ViewGroup//android.view.ViewGroup")

    # 移除禁言后的二次弹窗 (确认/取消按钮 positiveButton / negativeButton 直接继承 CommonLocator)
    TV_DIALOG_MSG = (AppiumBy.ID, f"{PACKAGE_ID}/message")                                  # 弹窗内容

    # 禁言设置页面 (确认/取消按钮 tv_sure 与 DIALOG_* 直接继承 CommonLocator)
    CB_1 = (AppiumBy.ID, f"{PACKAGE_ID}/cb_1")                                              # 永久禁言
    CB_2 = (AppiumBy.ID, f"{PACKAGE_ID}/cb_2")                                              # 临时禁言
    TV_TIME = (AppiumBy.ID, f"{PACKAGE_ID}/tv_time")                                        # 临时禁言时长
    ED_CONTENT = (AppiumBy.ID, f"{PACKAGE_ID}/et_content")                                  # 禁言原因输入框
    LOOP_SELECTOR = (AppiumBy.ID, f"{PACKAGE_ID}/loop")                                     # 循环滚动选择器

    
    # 通过昵称定位到成员
    @classmethod
    def get_member_by_name(cls, name: str) -> tuple:
        """通过昵称定位到成员"""
        return (AppiumBy.XPATH, f"//*[@resource-id='{cls.TV_NAME_ID}' and @text='{name}']")
        # return (AppiumBy.XPATH, f"//*[@resource-id='{cls.RECYCLER_ID}']//*[@resource-id='{cls.RECYCLE_VIEW_MEMBER_TV_NAME}'][contains(@text, '{name}')]/ancestor::android.view.ViewGroup[1]")

    # 通过昵称定位到其禁言状态元素
    @classmethod
    def get_mute_status_by_name(cls, name: str) -> tuple:
        """通过昵称定位到其禁言状态元素"""
        return (AppiumBy.XPATH, f"//*[@resource-id='{cls.TV_NAME_ID}' and @text='{name}']/following-sibling::*[@resource-id='{cls.TV_STATUS_ID}']")


    # ==================================================================================
    # 群黑名单
    # ==================================================================================
    ADD_MEMBER_LL = (AppiumBy.ID, f"{PACKAGE_ID}/add_member_ll")                            # 添加成员行
    ADD_MEMBER = (AppiumBy.ID, f"{PACKAGE_ID}/add_member")                                  # 添加成员 + 号
    GROUP_BLACK_MEMBER_RV = (AppiumBy.ID, f"{PACKAGE_ID}/group_black_member_rv")            # 群黑名单列表
    BLACK_REMOVE_MEMBER_ID = f"{PACKAGE_ID}/black_remove_member"
    BLACK_REMOVE_MEMBER = (AppiumBy.ID, BLACK_REMOVE_MEMBER_ID)                             # 移除黑名单按钮

    TV_TRANSFER_OWNER_CONFIRM = (AppiumBy.ID, f"{PACKAGE_ID}/tv_transfer_owner_confirm")    # 转让群主二次确认-确认按钮
    TV_TRANSFER_OWNER_CANCEL = (AppiumBy.ID, f"{PACKAGE_ID}/tv_transfer_owner_cancel")      # 转让群主二次确认-取消按钮

    # 根据昵称定位黑名单移除按钮
    @classmethod
    def get_black_remove_member(cls, name: str) -> tuple:
        """通过姓名获取移除黑名单按钮"""
        return (AppiumBy.XPATH, f"//*[@resource-id='{cls.TV_FRIEND_NAME_ID}' and @text='{name}']/following-sibling::*[@resource-id='{cls.BLACK_REMOVE_MEMBER_ID}']")


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.groups.setting.manager.group_manager_locator_hos import _GroupManagerLocatorHos
from locators.groups.setting.manager.group_manager_locator_ios import _GroupManagerLocatorIos


class _GroupManagerLocator(
    _GroupManagerLocatorIos,
    _GroupManagerLocatorAndroid,
    _GroupManagerLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端群管理与成员选择/删除页面定位器代理"""

    _android_cls = _GroupManagerLocatorAndroid
    _harmony_cls = _GroupManagerLocatorHos
    _ios_cls = _GroupManagerLocatorIos
