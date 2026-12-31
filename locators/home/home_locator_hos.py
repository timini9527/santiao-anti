from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _HomeLocatorHos(_CommonLocatorHos):
    """
    鸿蒙 NEXT 平台主页元素定位器 (HarmonyOS ArkUI 专享架构)
    底层原生支持 ArkUI 控件标签 (Text, Button, Image, Search, TextInput, List, ListItem, Stack, Row, Column 等)
    全面覆盖顶部导航、搜索体系、底部页签、会话列表流及上下文操作。
    """

    # --------------------------------------------------------------------------
    # 1. 顶部全局导航栏 (Top Navigation Bar)
    # --------------------------------------------------------------------------

    # 顶部左上角抽屉菜单/个人中心头像入口 (基于列表前驱结构定位，稳定度 100%)
    LEFT_MENU = (AppiumBy.XPATH, "(//NavDestinationContent//Stack/__Common__//Row[2]/Column/Row/Stack/Image)[1]")

    # 顶部中间标题 (主页为 "三条" / 消息状态，切至好友/群聊/动态等 Tab 页时为带 id='title' 的页顶标题，隔离底栏同名 Tab)
    MIDDLE_TITLE = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Text[@id='title'] | //NavDestinationContent//Text[contains(@text, '三条')]",
    )
    TOP_TV_TITLE = HosBy.type_id("Text", "title")

    # 顶部右上角添加 "+" 功能菜单按钮 (完全脱离页面标题)
    RIGHT_MENU = (AppiumBy.XPATH, "(//NavDestinationContent//Stack/__Common__//Row[2]/Column/Image)[1]")

    # 展开菜单 - 发起群聊
    EXPAND_START_GROUP_CHAT = HosBy.type_text("Text", "发起群聊")

    # 展开菜单 - 添加朋友
    EXPAND_ADD_FRIEND = HosBy.type_text("Text", "加好友/群")

    # 展开菜单 - 扫一扫
    EXPAND_SCAN = HosBy.type_text("Text", "扫一扫")



    # --------------------------------------------------------------------------
    # 2. 搜索交互体系 (Search Bar & Overlay)
    # --------------------------------------------------------------------------

    # 主页全局搜索栏入口按钮（Search 组件内置搜索图标原生 id 直查）
    SEARCH = HosBy.id_only("__SearchField__Image__")

    # 搜索输入框（Search 组件内置 SearchField 原生 id 直查，直接返回原生 UiComponent 供输入）
    SEARCH_INPUT = HosBy.id_only("__SearchField__")

    # 搜索输入框内容一键清空按钮（仅在 __SearchField__ 有输入内容时才渲染的同级 Row/Image 清除图标）
    SEARCH_CLEAR = (
        AppiumBy.XPATH,
        "//Stack[Search/SearchField[@id='__SearchField__' and @text!='']]/Row/Image",
    )

    # 搜索取消/退出按钮 (主页搜索覆盖层右下角圆形 × 按钮，仅在存在同级搜索 Column 覆盖层时匹配，兼容子页文字"取消")
    SEARCH_CANCEL = (
        AppiumBy.XPATH,
        "//NavDestinationContent//RelativeContainer/Stack[__Common__ and Column]/Row/Stack[Search]/following-sibling::Stack"
    )



    # --------------------------------------------------------------------------
    # 3. 底部主导航栏与分类页签 (Bottom Navigation Tabs)
    # --------------------------------------------------------------------------

    # 底部主导航栏容器 (原生 Search 组件直查)
    BOTTOM = HosBy.type_only("Search")

    # 主页双特征合并锚点（单次 XPath 探测左上角抽屉菜单或底部 Search 栏，并严格排除同级搜索覆盖层 Column 防止误判）
    MAIN_PAGE_ANCHOR = (
        AppiumBy.XPATH,
        "(//NavDestinationContent//RelativeContainer/Stack[__Common__ and not(Column)]/__Common__//Row[2]/Column/Row/Stack/Image)[1]"
        " | //NavDestinationContent//RelativeContainer/Stack[__Common__ and not(Column)]/Row/Stack/Search",
    )

    # 底部展开分类菜单按钮 (未展开时跟在 Search 后的 Stack 节点)
    EXPAND_MENU = (
        AppiumBy.XPATH,
        "//Stack[Search]/following-sibling::Stack"
        " | //NavDestinationContent//Row/Row[.//Text[@text='好友'] or .//Text[@text='群聊']]/following-sibling::Stack[@clickable='true' and Image]",
    )

    # 底部收起/折叠分类菜单按钮 (展开后跟在分类页签后的圆形 × Stack 节点，避免误中搜索结果行右箭头)
    COLLAPSE_MENU = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Row/Row[.//Text[@text='好友'] or .//Text[@text='群聊']]/following-sibling::Stack[@clickable='true' and Image]"
        " | //Stack[Search]/following-sibling::Stack",
    )

    # 分类页签 - 好友 (限定底栏悬浮导航容器，避免与好友页顶栏标题 Text[@id='title' and @text='好友'] 冲突)
    FRIEND = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[following-sibling::Stack[@clickable='true' and Image]]//Column[@clickable='true' and Text[@text='好友']]",
    )

    # 分类页签 - 群聊 (限定底栏悬浮导航容器)
    GROUP = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[following-sibling::Stack[@clickable='true' and Image]]//Column[@clickable='true' and Text[@text='群聊']]",
    )

    # 分类页签 - 动态 (限定底栏悬浮导航容器)
    DYNAMIC = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[following-sibling::Stack[@clickable='true' and Image]]//Column[@clickable='true' and Text[@text='动态']]",
    )

    # 动态未读消息红点/数量徽标 (精准锚定底栏动态 Badge，避免误读好友 Badge)
    DYNAMIC_UNREAD_MSG = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[following-sibling::Stack[@clickable='true' and Image]]/Badge[Column/Text[@text='动态']]/Text",
    )

    # --------------------------------------------------------------------------
    # 3.5 好友/通讯录页面功能入口 (Contacts Tab Page，对照真机 XML 校准)
    # --------------------------------------------------------------------------
    LL_FRIEND_MOMENTS = DYNAMIC                                                                                     # 好友动态入口 (新版收口至底栏动态 Tab)
    FRIEND_MOMENTS = DYNAMIC                                                                                        # 好友动态入口
    NEW_FRIEND = (AppiumBy.XPATH, "//NavDestinationContent//Row[@clickable='true' and Text[@text='新的朋友']]")     # 新的朋友整行容器
    NEW_FRIEND_IV = (AppiumBy.XPATH, "//NavDestinationContent//Row[Text[@text='新的朋友']]/Image[1]")               # 新的朋友左侧图标
    NEW_FRIEND_TV = HosBy.type_text("Text", "新的朋友")                                                             # 新的朋友文本
    NEW_FRIEND_FB_BADGE_COUNT = (                                                                                   # 新的朋友未读数红点文本
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[Text[@text='新的朋友']]//Text[@text!='新的朋友' and @text!='']",
    )
    NEW_FRIEND_FB_BADGE_COUNT_XPATH = NEW_FRIEND_FB_BADGE_COUNT
    CATEGORY_MANAGER = (AppiumBy.XPATH, "//NavDestinationContent//Row[@clickable='true' and Text[@text='分组管理']]")  # 分组管理整行容器
    CATEGORY_MANAGER_IV = (AppiumBy.XPATH, "//NavDestinationContent//Row[Text[@text='分组管理']]/Image[1]")            # 分组管理左侧图标
    CATEGORY_MANAGER_TV = HosBy.type_text("Text", "分组管理")                                                          # 分组管理文本
    CONTACT_LIST = HosBy.type_only("List")                                                                             # 好友列表容器

    # --------------------------------------------------------------------------
    # 3.6 群聊页面元素 (Group Tab Page，对照真机 XML 校准)
    # --------------------------------------------------------------------------
    # 顶部右上角发起群聊图标按钮 (锚定带 id='title' 的顶栏右侧可点击按钮)
    GROUP_CREATE_BTN = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Stack[RelativeContainer/Text[@id='title']]/Row/Column[last()]/Row[@clickable='true']",
    )
    # 群聊页搜索框 (占位文案: "搜索群名称/群ID"，原生 hint 直查)
    GROUP_SEARCH_INPUT = HosBy.hint("搜索群名称/群ID", comp_type="TextInput")
    # 群聊分类页签 (兼容带「我」前缀与动态数字后缀，如 "我创建 21" / "我管理 0" / "我加入 90")
    GROUP_TAB_CATEGORY = HosBy.text_regex(r"^分组", comp_type="Text")
    GROUP_TAB_CREATED = HosBy.text_regex(r"^我?创建", comp_type="Text")
    GROUP_TAB_MANAGED = HosBy.text_regex(r"^我?管理", comp_type="Text")
    GROUP_TAB_JOINED = HosBy.text_regex(r"^我?加入", comp_type="Text")
    # 群聊列表容器、群条目卡片及名称/人数/群ID (限定 ListItemGroup 内，排除顶部搜索框 ListItem 与系统软键盘 List)
    GROUP_LIST = (AppiumBy.XPATH, "//NavDestinationContent//List[ListItemGroup]")
    GROUP_ITEM = (AppiumBy.XPATH, "//NavDestinationContent//ListItemGroup/ListItem/Column[@clickable='true']")
    GROUP_ITEM_NAME = (AppiumBy.XPATH, "//NavDestinationContent//ListItemGroup/ListItem/Column/Row/Column/Row[1]/Text")
    GROUP_ITEM_MEMBER_COUNT = (
        AppiumBy.XPATH,
        "//NavDestinationContent//ListItemGroup/ListItem/Column/Row/Column/Row[2]/Row[1]/Text",
    )
    GROUP_ITEM_ID = (
        AppiumBy.XPATH,
        "//NavDestinationContent//ListItemGroup/ListItem/Column/Row/Column/Row[2]/Row[2]/Text",
    )



    # --------------------------------------------------------------------------
    # 4. 会话列表与条目容器 (Conversation List & Item)
    # --------------------------------------------------------------------------

    # 会话列表外层可滚动大容器
    CONVERSATION_LIST = HosBy.type_only("List")

    # 单个会话卡片条目根容器
    CONVERSATION_ITEM = HosBy.type_only("ListItem")

    # 会话标题/联系人或群聊名称 (锁定 ListItem 标题区域首个 Text 节点，兼容 Flex 与直属结构)
    CONVERSATION_NAME = (AppiumBy.XPATH, "//ListItem//Row[2]//Flex/Text[1] | //ListItem//Flex/Text[1] | //ListItem//Text[1]")

    # 会话发送者和自己发送消息的内容
    CONVERSATION_SENDER = (AppiumBy.XPATH, "//ListItem//Row[2]//Row[2]//Row/Text[last()]")

    # 会话最新消息预览内容 (锁定第二行具有文本的有效内容，自动避开末尾空占位 Text)
    CONVERSATION_CONTENT = (AppiumBy.XPATH, "//ListItem//Row[2]//Text[@text][last()]")

    # 会话最后更新时间标签 (位于第一行右侧)
    CONVERSATION_TIME = (AppiumBy.XPATH, "//ListItem//Row[1]/Text[last()]")

    # 会话未读消息数量气泡/红点 (真机真实结构为 Badge 容器内的独立角标 Text，原生作用域直查)
    CONVERSATION_UNREAD_COUNT = HosBy.within_type("Badge", target_type="Text")

    # 置顶会话折叠入口容器与图标
    CONVERSATION_FOLD_ENTRY = (AppiumBy.XPATH, "//ListItem/Column/Row")

    # 置顶会话折叠数量文本
    CONVERSATION_FOLD_COUNT_TEXT = (AppiumBy.XPATH, "//ListItem/Column/Row/Text")

    # 会话状态标识：已停用/免打扰
    CONVERSATION_DISABLE = (AppiumBy.XPATH, "//ListItem//Flex/Image[2]")

    # 会话状态前缀标签 (公用支持: 草稿、未读/已读、进群申请、@所有人、有人@我；原生正则直查免整树 XPath)
    CONVERSATION_STATUS_TAG = HosBy.within_type(
        "ListItem",
        text=r"(草稿|未读|已读|进群申请|@所有人|@我|^\[@)",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )

    # 细分状态标签定位 (原生 ListItem 作用域直查)
    CONVERSATION_DRAFT = HosBy.within_type(
        "ListItem",
        text="草稿",
        target_type="Text",
        match_pattern=HosBy.MATCH_CONTAINS,
    )
    CONVERSATION_UNREAD = HosBy.within_type(
        "ListItem",
        text="(未读|已读)",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )
    CONVERSATION_REMIND_TAG = HosBy.within_type(
        "ListItem",
        text=r"(@所有人|有人@我|进群申请|^\[@)",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )



    # --------------------------------------------------------------------------
    # 5. 会话侧滑快捷动作与删除确认弹窗 (Swipe Actions & Confirmation)
    # --------------------------------------------------------------------------

    # 侧滑菜单 - 会话静音（首尾锚定精确文案，避免误中聊天预览正文）
    CONVERSATION_MUTE = HosBy.within_type(
        "ListItem",
        text="^(静音|取消静音)$",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )

    # 侧滑菜单 - 会话置顶 / 取消置顶
    CONVERSATION_TOP = HosBy.within_type(
        "ListItem",
        text="^(置顶|取消置顶)$",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )

    # 侧滑菜单 - 会话删除
    CONVERSATION_DELETE = HosBy.within_type("ListItem", text="删除", target_type="Text")

    # 删除会话弹窗 - 隐藏
    CONVERSATION_HIDE = (AppiumBy.XPATH, "//Dialog//Column[@clickable='true' and .//Text[@text='清空聊天记录']]")

    # 会话删除二次确认弹窗 - 清空聊天记录并隐藏
    CONVERSATION_DELETE_DIALOG_CLEAR_CHAT_RECORD = (AppiumBy.XPATH, "//Dialog//Column[@clickable='true' and .//Text[@text='确认删除']]")

    # 会话删除二次确认弹窗 - 确认删除（限定 Dialog 作用域，防点穿背景会话列表）
    CONVERSATION_DELETE_DIALOG_CONFIRM = HosBy.in_dialog_text(
        "^(删除|确定)$",
        match_pattern=HosBy.MATCH_REGEXP,
    )

    # 会话删除二次确认弹窗 - 取消操作 (锁定 Dialog 弹窗下的取消组件，避免底层会话列表干扰)
    CONVERSATION_DELETE_DIALOG_CANCEL = HosBy.in_dialog_text("取消", "Text")

    # --------------------------------------------------------------------------
    # 5.5 首次登录主页引导弹窗（选择你偏好的首页布局）TODO：HOS这里没有做
    # --------------------------------------------------------------------------

    # 引导弹窗标题（HypiumBy 原生直查，无弹窗时约 0.1s 返回，避免 XPath 全树扫描）
    HOME_LAYOUT_GUIDE_TITLE = HosBy.type_text("Text", "选择你偏好的首页布局")

    # 引导弹窗右上角关闭图标（仅在命中标题后触发，兼容 Stack/Row 标题栏与 Dialog 容器）
    HOME_LAYOUT_GUIDE_CLOSE = (
        AppiumBy.XPATH,
        "//Stack[Text[@text='选择你偏好的首页布局']]//Image"
        " | //Row[Text[@text='选择你偏好的首页布局']]//Image"
        " | //Dialog[.//Text[@text='选择你偏好的首页布局']]//Image[1]",
    )

    # --------------------------------------------------------------------------
    # 6. 聊天安全密码保护弹窗 (Chat Password Dialog)
    # --------------------------------------------------------------------------

    # 关闭窗口按钮
    CHAT_PASSWORD_DIALOG_CLOSE = (AppiumBy.XPATH, "//Dialog//Row/Image[@clickable='true']")

    # 输入聊天密码对话框标题
    CHAT_PASSWORD_DIALOG_TITLE = HosBy.type_text("Text", "请输入密码")

    # 聊天密码弹窗提示描述
    CHAT_PASSWORD_DIALOG_CONTENT = HosBy.type_text("Text", "聊天密码")

    # 忘记聊天密码入口
    CHAT_PASSWORD_TV_FORGOT_PASSWORD = HosBy.type_text("Text", "忘记密码")

    # 聊天密码输入框（ArkUI Dialog 弹窗内唯一 TextInput，6 个 Text 仅为视觉展示格子）
    CHAT_PASSWORD_VIEW_INPUT_CODE = HosBy.within_type("Dialog", target_type="TextInput")

    # --------------------------------------------------------------------------
    # 7. 动态参数化精准元素定位器工厂 (Parameterized Locators)
    # --------------------------------------------------------------------------

    @classmethod
    def get_conver_by_name(cls, name: str) -> tuple[str, str]:
        """按会话或联系人名称精准定位会话标题 Text 元素 (原生 HypiumBy 直查，点击可直接进入聊天会话)"""
        return HosBy.type_text("Text", name)

    @classmethod
    def get_contact_by_name(cls, name: str) -> tuple[str, str]:
        """好友页面按昵称精准定位好友条目（原生 HypiumBy 直查）"""
        return HosBy.type_text("Text", name)

    @classmethod
    def get_group_by_name(cls, name: str) -> tuple[str, str]:
        """群聊页面按群名称精准定位群聊条目（原生 HypiumBy 直查）"""
        return HosBy.type_text("Text", name)

    @classmethod
    def get_time_by_name(cls, name: str) -> tuple[str, str]:
        """通过会话名称获取右侧最新消息发送时间文本 (如 '18:59')"""
        return (AppiumBy.XPATH, f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row/Text[last()]")

    @classmethod
    def get_session_by_name(cls, name: str) -> tuple[str, str]:
        """通过会话名称反向向上获取该条目的外层 ListItem 根容器 (精准限定最近一级祖先 ListItem)"""
        return (AppiumBy.XPATH, f"//ListItem//Row[1]//Text[1][@text='{name}']/ancestor::ListItem[1]")

    @classmethod
    def get_prefix_by_name(cls, name: str) -> tuple[str, str]:
        """通过联系人/群名称精准获取其消息发送状态"""
        return (AppiumBy.XPATH, f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row[1]/following-sibling::Row//Image")

    @classmethod
    def get_message_by_name(cls, name: str) -> tuple[str, str]:
        """通过联系人/群名称精准获取其会话卡片内的最新消息预览内容 (锁定卡片第二行有效文本，自动避开状态标签与末尾空占位)"""
        return (AppiumBy.XPATH, f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row[1]/following-sibling::Row//Row/Text[@text][last()]")

    @classmethod
    def get_unread_count_by_name(cls, name: str) -> tuple[str, str]:
        """精准获取指定会话卡片上的未读消息计数气泡 (同时兼容 Badge 内部 Text 节点与其自带 text 属性)"""
        return (AppiumBy.XPATH, f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row[1]/following-sibling::Row//Text[@text][last()]")

    @classmethod
    def get_status_tag_by_name(cls, name: str, tag: str = "") -> tuple[str, str]:
        """
        获取指定会话的前缀状态标签 (公用统一支持: [草稿]、[未读]、[已读]、[进群申请]、[@所有人]、[@我])
        :param name: 会话或联系人名称
        :param tag: 可选指定特定标签过滤文本 (如 '草稿'、'未读'、'已读'、'进群申请'、'@所有人'、'@我')；留空则匹配任意状态标签
        """
        if tag:
            return (AppiumBy.XPATH, 
                    f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row[1]/following-sibling::Row//Row/Text[@text='{tag}']"
                    )
        return (
            AppiumBy.XPATH,
            f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row[1]/following-sibling::Row//Row/Text[@text]"
        )

    @classmethod
    def get_draft_by_name(cls, name: str) -> tuple[str, str]:
        """获取指定会话条目中的 '[草稿]' 标识 (公用底层通用状态标签定位)"""
        return cls.get_status_tag_by_name(name, tag="[草稿]")

    @classmethod
    def get_password_input_by_index(cls, index: int) -> tuple[str, str]:
        """获取聊天密码弹窗输入框（鸿蒙仅存在唯一一个 TextInput，整串输入复用同一控件）"""
        return cls.CHAT_PASSWORD_VIEW_INPUT_CODE

    @classmethod
    def get_remind_status_by_name(cls, name: str) -> tuple[str, str]:
        """精准获取指定会话的状态强提醒标签 (如 [@所有人], [有人@我], [进群申请]) (公用底层通用状态标签定位)"""
        return cls.get_status_tag_by_name(name)

    @classmethod
    def get_read_status_by_name(cls, name: str) -> tuple[str, str]:
        """精确获取某一个会话的消息阅读状态 (三端对称补齐，兼容 '[未读]'/'[已读]' 前缀与独立 '未读'/'已读' 节点)"""
        return (
            AppiumBy.XPATH,
            f"//ListItem//Row[1]//Text[1][@text='{name}']//ancestor::Row[1]/following-sibling::Row"
            "//Text[starts-with(@text, '[未读]') or starts-with(@text, '[已读]') or @text='未读' or @text='已读']",
        )
