from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _HomeLocatorAndroid(_CommonLoactroAndroid):
    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 顶部左上角菜单
    LEFT_MENU = (AppiumBy.ID, f'{PACKAGE_ID}/iv_menu')

    # 顶部中间标题（兼容消息主页 tv_state、好友页 tv_title、通话页 tv_all_calls 与群聊页 title_bar 内无 ID 标题）
    MIDDLE_TITLE = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/tv_state"'
        f' or @resource-id="{PACKAGE_ID}/tv_title"'
        f' or @resource-id="{PACKAGE_ID}/tv_all_calls"]'
        f' | //*[@resource-id="{PACKAGE_ID}/title_bar"]//android.widget.TextView',
    )

    # 顶部右上角菜单 + 按钮
    RIGHT_MENU = (AppiumBy.ID, f'{PACKAGE_ID}/iv_plus')
    # 展开 发起群聊（外层 clickable="true" 整行容器）
    EXPAND_START_GROUP_CHAT = (AppiumBy.ID, f'{PACKAGE_ID}/cl_create_group_section')
    # 展开 添加朋友（外层 clickable="true" 整行容器）
    EXPAND_ADD_FRIEND = (AppiumBy.ID, f'{PACKAGE_ID}/cl_add_friends')
    # 展开 扫一扫（外层 clickable="true" 整行容器）
    EXPAND_SCAN = (AppiumBy.ID, f'{PACKAGE_ID}/cl_scan')

    # 底部
    BOTTOM_ID = f'{PACKAGE_ID}/compose_bottom_bar'
    BOTTOM = (AppiumBy.ID, BOTTOM_ID)
    # 底部搜索入口（限定在 compose_bottom_bar 内，防止误点会话列表中同名文本）
    SEARCH = (AppiumBy.XPATH, f'//*[@resource-id="{BOTTOM_ID}"]//android.widget.EditText')
    SEARCH_INPUT = (AppiumBy.CLASS_NAME, "android.widget.EditText")           # 搜索输入框
    # SEARCH_INPUT = (AppiumBy.XPATH, "//android.widget.EditText[.//android.widget.TextView[@text='搜索']]")
    SEARCH_CLEAR = (AppiumBy.ACCESSIBILITY_ID, "清除")                        # 搜索清除按钮（Compose 原生 content-desc）
    SEARCH_CANCEL = (AppiumBy.ACCESSIBILITY_ID, "取消")                       # 搜索取消/关闭按钮（Compose 原生 content-desc）
    SEARCH_CONTAINER_ID = f"{PACKAGE_ID}/search_container"                    # 搜索结果浮层容器 ID
    SEARCH_CONTAINER = (                                                      # 搜索结果浮层内容（仅在 SearchFragment 挂载时命中）
        AppiumBy.ANDROID_UIAUTOMATOR,
        f'new UiSelector().resourceId("{SEARCH_CONTAINER_ID}").childSelector(new UiSelector())',
    )
    SEARCH_RESULT_LIST_ID = f"{PACKAGE_ID}/rv_search_results"                 # 搜索结果列表 ID
    SEARCH_RESULT_LIST = (AppiumBy.ID, SEARCH_RESULT_LIST_ID)                 # 搜索结果列表容器


    # 底部展开聊天类型菜单（优先匹配新版原生底部栏右侧可点击按钮，并兼容旧版 Compose 结构）
    EXPAND_MENU = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{BOTTOM_ID}"]/android.widget.LinearLayout'
        f'/android.widget.FrameLayout[not(.//android.widget.EditText)]'
        f'/android.widget.FrameLayout[@clickable="true"]'
        f' | //*[@resource-id="{BOTTOM_ID}"]/android.view.View/android.view.View[2]',
    )
    # 底部收起/返回聊天按钮（展开态右侧可点击容器，图标 content-desc="聊天"）
    COLLAPSE_MENU = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{BOTTOM_ID}"]//android.widget.FrameLayout[@clickable="true" '
        f'and .//android.widget.ImageView[@content-desc="聊天"]]',
    )
    # 好友（限定底栏内可点击 Tab 容器，并兼容旧版 Compose 结构）
    FRIEND = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{BOTTOM_ID}"]//android.widget.LinearLayout[@clickable="true" '
        f'and (.//android.widget.TextView[@text="好友"] or .//android.widget.ImageView[@content-desc="好友"])]'
        f' | //*[@resource-id="{BOTTOM_ID}"]/android.view.View//*[@content-desc="好友"]',
    )
    # 群聊（新版文案为"群聊"，限定底栏内可点击 Tab 容器，并兼容旧版"群主"）
    GROUP = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{BOTTOM_ID}"]//android.widget.LinearLayout[@clickable="true" '
        f'and (.//android.widget.TextView[@text="群聊"] or .//android.widget.ImageView[@content-desc="群聊"])]'
        f' | //*[@resource-id="{BOTTOM_ID}"]/android.view.View//*[@content-desc="群聊" or @content-desc="群主"]',
    )
    # 通话（新版底栏第 3 个页签，对齐 iOS TELL）
    TELL = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{BOTTOM_ID}"]//android.widget.LinearLayout[@clickable="true" '
        f'and (.//android.widget.TextView[@text="通话"] or .//android.widget.ImageView[@content-desc="通话"])]',
    )
    # 动态（新版已迁移至好友页顶部 ll_friend_moments，同时兼容旧版底栏 content-desc="动态"）
    DYNAMIC = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/ll_friend_moments" or @content-desc="动态"]',
    )

    # 动态未读消息红点（兼容旧版数字角标与新版好友页动态红点/最新动态头像）
    DYNAMIC_UNREAD_MSG = (AppiumBy.XPATH, f'//*[@content-desc="动态"]/following-sibling::android.view.View/android.widget.TextView')
    DYNAMIC_NEW_CONTENT = (AppiumBy.ID, f'{PACKAGE_ID}/iv_moment_latest_avatar')
    MOMENTS_RED_DOT = (AppiumBy.ID, f'{PACKAGE_ID}/view_moments_red_dot')


    # 好友页面
    LL_FRIEND_MOMENTS = (AppiumBy.ID, f'{PACKAGE_ID}/ll_friend_moments')    # 朋友圈/好友动态可点击行容器
    FRIEND_MOMENTS = LL_FRIEND_MOMENTS
    NEW_FRIEND = (AppiumBy.ID, f'{PACKAGE_ID}/ll_new_friends')              # 新的朋友容器
    NEW_FRIEND_IV = (AppiumBy.ID, f'{PACKAGE_ID}/new_friends_iv')           # 新的朋友图标
    NEW_FRIEND_TV = (AppiumBy.ID, f'{PACKAGE_ID}/new_friends_tv')           # 新的朋友文本
    NEW_FRIEND_FB_BADGE_COUNT_ID = f'{PACKAGE_ID}/fb_badge_count'
    NEW_FRIEND_FB_BADGE_COUNT = (AppiumBy.ID, NEW_FRIEND_FB_BADGE_COUNT_ID)     # 新的朋友未读消息数
    NEW_FRIEND_FB_BADGE_COUNT_XPATH = (AppiumBy.XPATH, f'//*[@resource-id="{NEW_FRIEND_FB_BADGE_COUNT_ID}"]/android.widget.TextView')     # 新的朋友未读消息数文本
    
    # 分组管理下的分类标签
    CATEGORY_MANAGER_ROOT_ID = f"{PACKAGE_ID}/ll_category"
    CATEGORY_MANAGER = (AppiumBy.ID, CATEGORY_MANAGER_ROOT_ID)                  # 分组管理容器
    CATEGORY_MANAGER_IV = (AppiumBy.XPATH, f'//*[@resource-id="{CATEGORY_MANAGER_ROOT_ID}"]/android.widget.ImageView')  # 分组管理图标
    # 分组管理名称
    CATEGORY_MANAGER_TV = (AppiumBy.XPATH, f'//*[@resource-id="{CATEGORY_MANAGER_ROOT_ID}"]//android.widget.TextView')  # 分组管理文本
    # 好友列表容器
    CONTACT_LIST_ID = f"{PACKAGE_ID}/rv_contact"
    CONTACT_LIST = (AppiumBy.ID, CONTACT_LIST_ID)

    # 群聊页面元素 (Group Tab Page，对照 Android 真机 XML 校准并与 iOS/鸿蒙命名对齐)
    GROUP_CREATE_BTN = (AppiumBy.ID, f"{PACKAGE_ID}/group_new")                         # 右上角发起群聊图标按钮
    GROUP_SEARCH_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/group_search_input")              # 群聊页搜索框（搜索群名称/群ID）
    GROUP_TAB_LAYOUT_ID = f"{PACKAGE_ID}/group_tab_layout"
    GROUP_TAB_CATEGORY = (                                                              # 分类页签：分组
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_TAB_LAYOUT_ID}"]/android.widget.TextView[starts-with(@text, "分组")]',
    )
    GROUP_TAB_CREATED = (                                                               # 分类页签：创建 / 我创建
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_TAB_LAYOUT_ID}"]/android.widget.TextView[contains(@text, "创建")]',
    )
    GROUP_TAB_MANAGED = (                                                               # 分类页签：管理 / 我管理
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_TAB_LAYOUT_ID}"]/android.widget.TextView[contains(@text, "管理")]',
    )
    GROUP_TAB_JOINED = (                                                                # 分类页签：加入 / 我加入
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_TAB_LAYOUT_ID}"]/android.widget.TextView[contains(@text, "加入")]',
    )
    GROUP_LIST_ID = f"{PACKAGE_ID}/rv_group"
    GROUP_LIST = (AppiumBy.ID, GROUP_LIST_ID)                                           # 群聊列表容器
    GROUP_ITEM = (                                                                      # 单个群聊可点击卡片
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_LIST_ID}"]/android.view.ViewGroup[@clickable="true"]',
    )
    GROUP_ITEM_NAME = (                                                                 # 群聊卡片名称
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/friend_name"]',
    )
    GROUP_ITEM_MEMBER_COUNT = (                                                         # 群聊卡片人数
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/tv_count"]',
    )
    GROUP_ITEM_ID = (                                                                   # 群聊卡片群ID
        AppiumBy.XPATH,
        f'//*[@resource-id="{GROUP_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/tv_id"]',
    )

    # 通话页面元素 (Call Tab Page，对照 Android 真机 XML 校准并与 iOS 命名对齐)
    CALL_TAB_ALL = (AppiumBy.ID, f"{PACKAGE_ID}/tv_all_calls")                          # 顶部页签：所有通话
    CALL_TAB_MISSED = (AppiumBy.ID, f"{PACKAGE_ID}/tv_missed_calls")                    # 顶部页签：未接通话
    CALL_ADD_BTN = (AppiumBy.ID, f"{PACKAGE_ID}/btn_add_call")                          # 左上角发起通话按钮
    CALL_CLEAR_BTN = (AppiumBy.ID, f"{PACKAGE_ID}/btn_clear_calls")                     # 右上角清空通话记录按钮
    CALL_SEARCH_ENTRY = (                                                               # 通话页顶部搜索框（限定容器避免与选人页冲突）
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/call_record_search_container"]//*[@resource-id="{PACKAGE_ID}/et_search"]',
    )
    CALL_LIST_ID = f"{PACKAGE_ID}/rv_call_records"
    CALL_LIST = (AppiumBy.ID, CALL_LIST_ID)                                             # 通话记录列表容器
    CALL_ITEM = (                                                                       # 单条通话记录可点击卡片
        AppiumBy.XPATH,
        f'//*[@resource-id="{CALL_LIST_ID}"]/android.widget.FrameLayout[@clickable="true"]',
    )
    CALL_ITEM_NAME = (                                                                  # 通话记录联系人名称
        AppiumBy.XPATH,
        f'//*[@resource-id="{CALL_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/tv_name"]',
    )
    CALL_ITEM_STATUS = (                                                                # 通话记录状态/时长描述
        AppiumBy.XPATH,
        f'//*[@resource-id="{CALL_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/tv_description"]',
    )
    CALL_ITEM_TIME = (                                                                  # 通话记录时间
        AppiumBy.XPATH,
        f'//*[@resource-id="{CALL_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/tv_time"]',
    )
    CALL_ITEM_DETAIL_BTN = (                                                            # 通话记录右侧详情按钮
        AppiumBy.XPATH,
        f'//*[@resource-id="{CALL_LIST_ID}"]//*[@resource-id="{PACKAGE_ID}/iv_info"]',
    )
    



    # 会话列表整个框
    CONVERSATION_LIST = (AppiumBy.ID, f"{PACKAGE_ID}/rv_conversation")
    # 会话
    CONVERSATION_ID = f'{PACKAGE_ID}/cl_item'
    CONVERSATION_ITEM = (AppiumBy.ID, CONVERSATION_ID)
    # 会话名称
    CONVERSATION_NAME_ID = f"{PACKAGE_ID}/tv_name"
    CONVERSATION_NAME = (AppiumBy.ID, CONVERSATION_NAME_ID)

    # 返回不同会话定位（限定 TextView，避免误匹配底部搜索 EditText）
    @classmethod
    def get_conver_by_name(cls, name: str) -> tuple[str, str]:
        return (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().className("android.widget.TextView").text("{name}")')

    # 搜索结果列表中按名称定位候选标题节点（限定在 rv_search_results 内，兼容群聊 TextView 与 VIP 联系人 LinearLayout/TextView）
    @classmethod
    def get_search_result_by_name(cls, name: str) -> tuple[str, str]:
        """在搜索结果列表作用域内按包含关系定位候选标题节点（规避 VIP 联系人末尾 \\ufffc 占位符），由上层 clean_ui_text 精确比对。"""
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.SEARCH_RESULT_LIST_ID}"]'
            f'//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and contains(@text, "{name}")]'
            f' | //*[@resource-id="{cls.SEARCH_RESULT_LIST_ID}"]'
            f'//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[contains(@text, "{name}")]',
        )

    # 会话时间
    CONVERSATION_TIME = (AppiumBy.ID, f"{PACKAGE_ID}/tv_time")
    # 会话内容
    CONVERSATION_CONTENT_ID = f"{PACKAGE_ID}/tv_message"
    CONVERSATION_CONTENT = (AppiumBy.ID, CONVERSATION_CONTENT_ID)
    # 会话未读消息数外部容器（避免与下方 CONVERSATION_UNREAD_COUNT 同名覆盖）
    CONVERSATION_UNREAD_CONTAINER = (AppiumBy.ID, f"{PACKAGE_ID}/fb_msg_unread_count")
    # 会话未读消息数内部
    CONVERSATION_UNREAD_COUNT_INNER = (AppiumBy.ID, f"{PACKAGE_ID}/tv_unread_count")

    # 会话静音整个容器
    CONVERSATION_MUTE = (AppiumBy.ID, f"{PACKAGE_ID}/ll_swipe_mute")
    # 会话静音图标
    CONVERSATION_MUTE_ICON = (AppiumBy.ID, f"{PACKAGE_ID}/iv_swipe_mute")
    # 会话静音文本
    CONVERSATION_MUTE_TEXT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_swipe_mute")

    # 会话置顶整个容器
    CONVERSATION_TOP = (AppiumBy.ID, f"{PACKAGE_ID}/ll_swipe_top")
    # 会话置顶图标
    CONVERSATION_TOP_ICON = (AppiumBy.ID, f"{PACKAGE_ID}/iv_swipe_top")
    # 会话置顶文本
    CONVERSATION_TOP_TEXT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_swipe_top")

    # 会话删除整个容器
    CONVERSATION_DELETE = (AppiumBy.ID, f"{PACKAGE_ID}/ll_swipe_delete")
    # 会话删除图标
    CONVERSATION_DELETE_ICON = (AppiumBy.ID, f"{PACKAGE_ID}/iv_swipe_delete")
    # 会话删除文本
    CONVERSATION_DELETE_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("删除")')
    # 会话隐藏
    CONVERSATION_HIDE = (AppiumBy.ID, f"{PACKAGE_ID}/tv_hide_conversation")
    # 会话删除弹窗 清空聊天记录并隐藏
    CONVERSATION_DELETE_DIALOG_CLEAR_CHAT_RECORD = (AppiumBy.ID, f"{PACKAGE_ID}/tv_clear_history_and_hide")
    # 会话删除弹窗 二次确认确定按钮 (真机为 tv_confirm，与 iOS 对齐直接复用通用弹窗确认按钮)
    CONVERSATION_DELETE_DIALOG_CONFIRM = _CommonLoactroAndroid.DIALOG_CONFIRM_BTN
    # 会话删除弹窗 取消 (iOS/鸿蒙特化，Android 侧复用通用弹窗取消按钮)
    CONVERSATION_DELETE_DIALOG_CANCEL = _CommonLoactroAndroid.DIALOG_CANCEL_BTN

    # 置顶折叠入口 图标
    CONVERSATION_FOLD_ENTRY = (AppiumBy.ID, f"{PACKAGE_ID}/iv_fold")
    # 置顶折叠数量文本
    CONVERSATION_FOLD_COUNT_TEXT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_fold_count")
    # 置顶折叠入口整个元素 ViewGroup (直接父级，防止 ancestor 遍历命中外层大容器)
    CONVERSATION_FOLD_VIEWGROUP = (AppiumBy.XPATH,
                                   f"//*[@resource-id='{PACKAGE_ID}/tv_fold_count']/parent::android.view.ViewGroup")

    # 会话草稿状态
    CONVERSATION_DRAFT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_msg_status")
    # 会话停用状态
    CONVERSATION_DISABLE = (AppiumBy.ID, f"{PACKAGE_ID}/iv_deactivate")
    # 会话未读状态
    CONVERSATION_UNREAD = (AppiumBy.ID, f"{PACKAGE_ID}/tvIsRead")
    # 会话未读消息数
    CONVERSATION_UNREAD_COUNT = (AppiumBy.XPATH, f"//*[@resource-id='{PACKAGE_ID}/fb_msg_unread_count']/android.widget.TextView")

    # 会话封禁状态 - 待完善
    # 会话发送消息状态=发送中，待完善
    # 会话发送消息状态=发送失败图标
    CONVERSATION_SEND_FAILED = (AppiumBy.ID, f"{PACKAGE_ID}/iv_msg_send_failed")


    # 首次登录主页引导弹窗（选择你偏好的首页布局）
    HOME_LAYOUT_GUIDE_TITLE = (
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("选择你偏好的首页布局")',
    )
    # 首次登录主页引导弹窗关闭按钮 (Android 侧复用通用 IV_CLOSE，保留字段名兼容三端)
    HOME_LAYOUT_GUIDE_CLOSE = _CommonLoactroAndroid.IV_CLOSE

    # 聊天密码
    # 输入聊天密码弹窗 (iOS/鸿蒙按文案特化，Android 侧复用通用弹窗标题)
    CHAT_PASSWORD_DIALOG_TITLE = _CommonLoactroAndroid.DIALOG_CONFIRM_TITLE                 # 请输入密码标题
    CHAT_PASSWORD_DIALOG_CONTENT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_dialog_content")         # 聊天密码
    CHAT_PASSWORD_TV_FORGOT_PASSWORD = (AppiumBy.ID, f"{PACKAGE_ID}/tv_forgot_password")    # 忘记密码
    # 输入6位数字聊天密码框
    CHAT_PASSWORD_VIEW_INPUT_CODE_ID = f"{PACKAGE_ID}/view_input_code"
    CHAT_PASSWORD_VIEW_INPUT_CODE = (AppiumBy.ID, CHAT_PASSWORD_VIEW_INPUT_CODE_ID)          
    # 密码单个输入框
    CHAT_PASSWORD_VIEW_INPUT_CODE_LIST = (AppiumBy.XPATH, f"//*[@resource-id='{CHAT_PASSWORD_VIEW_INPUT_CODE_ID}']/android.widget.EditText") 


    # 通过好友昵称获取他的会话下面消息的定位
    @classmethod
    def get_message_by_name(cls, name: str):
        return (AppiumBy.XPATH, f'//*[@resource-id="{cls.CONVERSATION_ID}" '
                f' and .//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]]'
                f'//*[@resource-id="{cls.CONVERSATION_CONTENT_ID}"]')

    # 通过会话名称精确获取对应的会话整行容器（限定 tv_name 及其子节点，兼容 VIP 昵称容器且避免误命中 tv_message）
    @classmethod
    def get_session_by_name(cls, name: str) -> tuple[str, str]:
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.CONVERSATION_ID}" and '
            f'(.//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]'
            f' or .//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[@text="{name}"])]',
        )

    # 精确获取某一个会话的免打扰静音标识图标（iv_mute，兼容普通 tv_name 与 VIP 昵称容器）
    @classmethod
    def get_mute_icon_by_name(cls, name: str) -> tuple[str, str]:
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.CONVERSATION_ID}" and '
            f'(.//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]'
            f' or .//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[@text="{name}"])]'
            f'//*[@resource-id="{cls.PACKAGE_ID}/iv_mute"]',
        )

    # 精确获取某一个会话的停用状态
    @classmethod
    def get_disable_by_name(cls, name: str) -> tuple[str, str]:
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.CONVERSATION_ID}" and '
            f'(.//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]'
            f' or .//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[@text="{name}"])]'
            f'//*[@resource-id="{cls.PACKAGE_ID}/iv_deactivate"]',
        )

    # 精确获取某一个会话的未读消息数
    @classmethod
    def get_unread_count_by_name(cls, name: str) -> tuple[str, str]:
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.CONVERSATION_ID}" and '
            f'(.//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]'
            f' or .//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[@text="{name}"])]'
            f'//*[@resource-id="{cls.PACKAGE_ID}/fb_msg_unread_count"]/android.widget.TextView',
        )

    # 精确获取某一个会话的消息阅读状态 (未读/已读)
    @classmethod
    def get_read_status_by_name(cls, name: str) -> tuple[str, str]:
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.CONVERSATION_ID}" and '
            f'(.//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]'
            f' or .//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[@text="{name}"])]'
            f'//*[@resource-id="{cls.PACKAGE_ID}/tvIsRead"]',
        )

    # 获取某一个聊天密码输入框
    @classmethod
    def get_password_input_by_index(cls, index: int):
        return (AppiumBy.XPATH, 
                f'//*[@resource-id="{cls.CHAT_PASSWORD_VIEW_INPUT_CODE_ID}"]/android.widget.EditText[{index+1}]')

    # 会话强提醒前缀标签 ID (@人的消息、进群验证消息，如 [有人@我], [@所有人], [进群申请])
    CONVERSATION_USER_NAME_ID = f"{PACKAGE_ID}/tv_user_name"
    CONVERSATION_USER_NAME = (AppiumBy.ID, CONVERSATION_USER_NAME_ID)

    # 精确获取某一个会话的状态提醒标签 (@人的消息、进群验证消息，如 [有人@我], [@所有人], [进群申请])
    @classmethod
    def get_remind_status_by_name(cls, name: str):
        return (AppiumBy.XPATH, 
                f'//*[@resource-id="{cls.CONVERSATION_ID}" and .//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and contains(@text, "{name}")]]'
                f'//*[@resource-id="{cls.CONVERSATION_USER_NAME_ID}"]')

    # 好友页面：按好友昵称精确获取好友条目（限定在 rv_contact 内，兼容 VIP 昵称容器）
    @classmethod
    def get_contact_by_name(cls, name: str) -> tuple[str, str]:
        """好友页面按昵称定位好友条目"""
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.CONTACT_LIST_ID}"]'
            f'//*[@resource-id="{cls.CONVERSATION_NAME_ID}" and @text="{name}"]'
            f' | //*[@resource-id="{cls.CONTACT_LIST_ID}"]'
            f'//*[@resource-id="{cls.CONVERSATION_NAME_ID}"]//*[@text="{name}"]',
        )

    # 好友页面：UiAutomator2 原生容器内滚动直达目标好友（单次驱动请求完成全表查找并自动触底停止）
    @classmethod
    def get_contact_scroll_locator(cls, name: str, max_swipes: int = 25) -> tuple[str, str]:
        """好友页面通过 UiScrollable 在 rv_contact 容器内原生滚动定位指定昵称好友"""
        safe_name = name.replace("\\", "\\\\").replace('"', '\\"')
        return (
            AppiumBy.ANDROID_UIAUTOMATOR,
            f'new UiScrollable(new UiSelector().resourceId("{cls.CONTACT_LIST_ID}"))'
            f'.setMaxSearchSwipes({max_swipes})'
            f'.scrollIntoView(new UiSelector().text("{safe_name}"))',
        )

    # 群聊页面：按群名称精确获取群聊条目（限定在 rv_group 内，兼容 VIP/嵌套节点）
    @classmethod
    def get_group_by_name(cls, name: str) -> tuple[str, str]:
        """群聊页面按群名称精准定位群聊条目"""
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.GROUP_LIST_ID}"]'
            f'//*[@resource-id="{cls.PACKAGE_ID}/friend_name" and @text="{name}"]',
        )


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.home.home_locator_hos import _HomeLocatorHos
from locators.home.home_locator_ios import _HomeLocatorIos


class HomeLocator(_HomeLocatorIos, _HomeLocatorAndroid, _HomeLocatorHos, metaclass=DynamicLocatorMeta):
    """跨端主页与会话列表定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _HomeLocatorAndroid
    _harmony_cls = _HomeLocatorHos
    _ios_cls = _HomeLocatorIos
