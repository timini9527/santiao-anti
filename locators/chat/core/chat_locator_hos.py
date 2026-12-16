from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatLocatorHos:
    """
    鸿蒙 NEXT 平台聊天会话核心页面定位器 (HarmonyOS ArkUI 专享架构)
    底层原生支持 ArkUI 控件标签 (Text, Button, Image, List, ListItem, TextInput, TextArea, Row, Column, Stack, Flex, NavDestination 等)
    全面覆盖聊天页面消息流、输入交互、多媒体气泡、顶部导航、加号面板与长按上下文操作。
    """

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID
    TOP_IV_BACK_BTN = _CommonLocatorHos.TOP_IV_BACK_BTN
    TOP_TV_TITLE = _CommonLocatorHos.TOP_TV_TITLE
    TOP_TITLE = _CommonLocatorHos.TOP_TV_TITLE

    # ==================================================================================================================
    # 1. 聊天页面基础列表与行容器 (Message List & Item Rows)
    # ==================================================================================================================
    # 消息列表主滚动容器 (ArkUI List 组件，原生 type 直查)
    MESSAGES_LIST_ID = "__ChatMessagesList__"
    MESSAGES_LIST_ITEM = HosBy.type_only("List")

    # 消息单行容器 (含头像 Stack//Image 的 ListItem：自动排除居中系统提示，兼容无时间戳的连续消息)
    MESSAGE_LAYOUT_XPATH = "//ListItem[./Column/Column/Row/Stack//Image]"
    MESSAGE_LAYOUT_ITEM = (AppiumBy.XPATH, MESSAGE_LAYOUT_XPATH)

    # 消息行内头像 (精准命中每条消息的真实头像 Image，兼容无时间戳行及无头像挂件用户，不混入头像框挂件)
    AVATAR_ID = "__MessageAvatar__"
    AVATAR_ITEM = (AppiumBy.XPATH, "//ListItem/Column/Column/Row/Stack/Stack/__Common__/Image")

    # 已读未读标识 (ListItem 作用域内原生正则直查，兼容有无时间戳行且不触发全树 XPath)
    READ_STATUS_ID = "__MessageReadStatus__"
    READ_STATUS_ITEM = HosBy.within_type(
        "ListItem",
        text="^(未读|已读)$",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )

    # 发送状态 / 发送失败叹号红点
    FAIL_MSG_ID = "__MessageDeliveryFail__"
    FAIL_MSG = (
        AppiumBy.XPATH,
        "//ListItem//Row/Column/Row/Image"
    )

    # 群聊页面显示发送者用户昵称 (气泡上方显示的用户名文本，兼容无时间戳行)
    GROUP_CHAT_USER_NAME_ID = "__MessageSenderName__"
    GROUP_CHAT_USER_NAME_ITEM = (AppiumBy.XPATH, "//ListItem/Column/Column/Row[./Stack//Image]//Column/Row/Text")


    # ==================================================================================================================
    # 2. 核心消息类型定位器（一物一元组，严格映射各类型气泡）
    # ==================================================================================================================
    # 2.1 文本 / Emoji 消息
    MESSAGE_CONTENT_ID = "__TextMessageContent__"
    MESSAGE_CONTENT_ITEM = (
        AppiumBy.XPATH,
        "//ListItem//Row//JsView/Column//Text"
    )
    ROW_MESSAGE_CONTENT_ITEM = MESSAGE_CONTENT_ITEM                                     # 单行消息容器内文本内容
    TEXT_MESSAGE_VIEW_XPATH = MESSAGE_CONTENT_ITEM
    BUBBLE_EMOJI_IMAGE = (                                                              # 基础小表情气泡内富文本图标节点
        AppiumBy.XPATH,
        "//ListItem//Row//JsView/Column//Text/Image",
    )

    # 2.2 图片 / 动态表情包
    IMAGE_ID = "__ImageMessageContent__"
    IMAGE_ITEM = (AppiumBy.XPATH, "//ListItem/Column/Column/Row[./Stack//Image]//Stack//__Common__/Stack/Image")
    ROW_IMAGE_ITEM = IMAGE_ITEM                                                         # 单行消息容器内图片/表情包
    PREVIEW_IMAGE_ID = "__ImagePreview__"
    PREVIEW_IMAGE_ITEM = (AppiumBy.XPATH, "//ListItem//Row//Stack/Stack/__Common__/Image")
    # 预览图片保存按钮 (原生 SaveButton 组合直查)
    IV_DOWNLOAD_ID = "__ImageDownload__"
    IV_DOWNLOAD_ITEM = HosBy.type_text("SaveButton", "保存")
    # 预览图片顶部数字（如 1/6）
    IV_IMAGE_PAGE_TEXT = (AppiumBy.XPATH, "//Dialog//Stack/Row/Text")

    # 2.3 视频消息与时长
    VIDEO_PLAY_BUTTON_ID = "__VideoPlayButton__"
    VIDEO_PLAY_BUTTON_ITEM = (
        AppiumBy.XPATH,
        "//ListItem/Column/Column/Row[./Stack//Image]//Stack/Stack[2]"
    )
    VIDEO_DURATION_ID = "__VideoDuration__"
    VIDEO_DURATION_ITEM = (AppiumBy.XPATH, "//ListItem/Column/Column/Row[./Stack//Image]//Stack/Stack/Row/Text")
    MEDIA_UPLOAD_PROGRESS = (AppiumBy.XPATH, "//ListItem//Text[contains(@text, 'M/')]")  # 媒体上传大小进度文本
    MEDIA_SENDING_LOADING = FAIL_MSG                                                    # 媒体发送中状态图标
    # 2.4 取消视频上传按钮
    VDIEO_UPLAOD_CANCLE = (AppiumBy.XPATH, "//ListItem/Column/Column/Row[./Stack//Image]//Stack/Stack//Row/Image")

    # 2.4 语音消息 (语音气泡内时长文本，依托独有的 ImageAnimator 波形动画精准隔离文本/时间戳/未读)
    AUDIO_BUBBLE_ID = "__AudioBubble__"
    AUDIO_BUBBLE = (
        AppiumBy.XPATH,
        "//ListItem//Row[ImageAnimator]/Text"
    )

    # 2.5 定位消息 (位置卡片容器、标题与副标题)
    LOCATION_CARD_ID = "__LocationCard__"
    LOCATION_CARD_ITEM = (AppiumBy.XPATH, "//ListItem//Row//Row/Stack/Column/Stack")
    LOCATION_MESSAGE_TITLE_ID = "__LocationTitle__"
    LOCATION_MESSAGE_TITLE = (AppiumBy.XPATH, "//ListItem//Row//Row/Stack/Column/Stack/Row/following-sibling::Column/Text[1]")
    LOCATION_MESSAGE_SUBTITLE_ID = "__LocationSubtitle__"
    LOCATION_MESSAGE_SUBTITLE = (AppiumBy.XPATH, "//ListItem//Row//Row/Stack/Column/Stack/Row/following-sibling::Column/Text[2]")

    # 2.6 名片消息 (个人名片卡片容器、昵称与ST账号)
    PROFILE_CARD_ID = "__ProfileCard__"
    PROFILE_CARD_ITEM = (AppiumBy.XPATH, "//ListItem//Row//__Common__/Column")
    CARD_NICKNAME_ID = "__CardNickname__"
    CARD_NICKNAME_ITEM = (AppiumBy.XPATH, "//ListItem//Row//__Common__/Column//Row/Column/Row[1]/Text")
    ROW_CARD_NICKNAME_ITEM = CARD_NICKNAME_ITEM                                         # 单行消息容器内名片昵称/标题
    CARD_ST_ID = "__CardSTNumber__"
    CARD_ST_ITEM = (AppiumBy.XPATH, "//ListItem//Row//__Common__/Column//Row/Column/Row[2]/Text")
    ROW_CARD_ST_ITEM = CARD_ST_ITEM                                                     # 单行消息容器内名片账号/ST号
    CARD_TAG_ID = "__CardTag__"
    CARD_TAG = (AppiumBy.XPATH, "//ListItem//Row//__Common__/Column/Row/Text")

    # 2.7 文件消息 (文件卡片容器、文件名、文件大小、状态、分割线、文件图标)
    FILE_CARD_ID = "__FileCard__"
    FILE_CARD_ITEM = (AppiumBy.XPATH, "//ListItem//Row/Column/Row//Stack//Stack/Column/Row/Column")
    FILE_NAME_ID = "__FileName__"
    FILE_NAME_ITEM = (AppiumBy.XPATH, "//ListItem//Row/Column/Row//Stack//Stack/Column/Row/Column/Text")
    FILE_STATUS_ID = "__FileStatus__"
    FILE_STATUS_ITEM = (AppiumBy.XPATH, "//ListItem//Row/Column/Row//Stack//Stack/Column/Row/Column/Text")
    FILE_SIZE_ID = "__FileSize__"
    FILE_SIZE_ITEM = (AppiumBy.XPATH, "//ListItem//Row/Column/Row//Stack//Stack/Column/Row/Column/Row/Text[last()]")
    FILE_LINE_ID = "__FileLine__"
    FILE_LINE_ITEM = (AppiumBy.XPATH, "//ListItem//Row/Column/Row//Stack//Stack/Column/Row/Column/Row/Divider")
    FILE_ICON_ID = "__FileIcon__"
    FILE_ICON_ITEM = (AppiumBy.XPATH, "//ListItem//Row/Column/Row//Stack//Stack/Column/Row/Image")

    # 2.8 聊天记录（合并转发）卡片（排除 JsView 普通文本气泡，避免含“聊天记录”字样的文本误命中）
    MERGE_CARD_ID = "__MergeCard__"
    MERGE_CARD_MSG = (AppiumBy.XPATH, "//ListItem//Row//Column[not(ancestor::JsView)]/Text[contains(@text, '的聊天记录')]/parent::Column")
    MERGE_CARD_TITLE = HosBy.within_type(
        "ListItem",
        text="的聊天记录",
        target_type="Text",
        match_pattern=HosBy.MATCH_CONTAINS,
    )
    MERGE_CARD_PREVIEW = (AppiumBy.XPATH, "//ListItem//Column//Text[contains(@text, '的聊天记录')]/following-sibling::Text")
    MERGE_CARD_KIND = (AppiumBy.XPATH, "//ListItem//Column//Text[contains(@text, '的聊天记录')]/following-sibling::Text[last()]")

    # 2.9 停用账号 / 封禁提示 (原生 HypiumBy 文本直查)
    DISABLE_MESSAGE_TIP = HosBy.type_text("Text", "对方账号已无法使用 详情")

    # 2.10 音视频通话记录卡片 (Call Card) TODO：鸿蒙还没有做，等待优化
    CALL_CARD_ID = "__CallCard__"
    CALL_CARD_ITEM = (
        AppiumBy.XPATH,
        "//ListItem//Row//Stack/Text"
    )
    CALL_TITLE_ID = "__CallTitle__"
    CALL_TITLE_ITEM = HosBy.within_type(
        "ListItem",
        text="(通话|未接|已取消|已拒绝)",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )
    CALL_SUBTITLE_ID = "__CallSubtitle__"
    CALL_SUBTITLE_ITEM = HosBy.within_type(
        "ListItem",
        text="(轻触回拨|再次呼叫)",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )


    # ==================================================================================================================
    # 3. 聊天页面顶部全局导航栏 (Top Navigation Bar)
    # ==================================================================================================================
    # 顶部左侧返回按钮 (NavDestination 标题栏首个图标)
    TOP_BACK_BUTTON = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/Stack/__Common__//Row//Row/Image"
    )
    TOP_BACK_BNT = TOP_BACK_BUTTON

    # 顶部返回按钮未读数背景与角标文本
    TOP_BACK_UNREAD_BG = (AppiumBy.XPATH, "//NavDestinationTitleBar//Badge | //Row[1]//Badge")
    TOP_BACK_UNREAD_BADGE = (AppiumBy.XPATH, "//NavDestination//Stack/Stack/__Common__//Row//Row/Text")

    # 顶部聊天对象昵称 / 群名称
    TOP_USER_NAME_ID = "__TopUserName__"
    TOP_USER_NAME = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/Stack/__Common__/Stack/Column/Row/Text"
    )
    TOP_USER_NAME_XPATH = TOP_USER_NAME

    # 顶部群聊短号 / 群 ID 文本
    TOP_SHORT_NUMBER = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/Stack/__Common__/Stack/Column/Text"
    )

    # 顶部群聊人数统计 (如 "大群(40)")
    GROUP_NUMBER_COUNT = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/Stack/__Common__/Stack/Column/Row/Text"
    )

    # 顶部右上角更多 "..." 菜单入口按钮 (单聊/群聊信息设置中心)
    TOP_MORE_BUTTON = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/Stack/__Common__/Stack/Row/Column//Stack/Image"
    )


    # ==================================================================================================================
    # 4. 聊天页面底部输入交互区域 (Bottom Input Bar)
    # ==================================================================================================================
    # 底部输入整行容器
    CHAT_INPUT = (AppiumBy.XPATH, "//NavDestination//Stack/__Common__//Column/Stack/Column/Row")

    # 文本输入框 (ArkUI RichEditor 原生 id/type 直查)
    CHAT_INPUT_CONTENT = (AppiumBy.XPATH, "")
    CHAT_INPUT_BOX = HosBy.type_id("RichEditor", "inputText")
    TEXT_INPUT = HosBy.type_only("RichEditor")
    INPUT_EMOJI_IMAGE = (AppiumBy.XPATH, "//RichEditor[@id='inputText']//Image")         # 输入框内已键入的富文本小表情图标
    PASTE_MENU_ITEM = HosBy.text("粘贴")                                                # 输入框长按系统菜单【粘贴】项

    # 语音 / 键盘切换按钮
    VOICE_BUTTON = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/__Common__//Column/Stack/Column/Row/Column/Stack/Image"
    )

    # 表情按钮 (位于 RichEditor 同级 Row 右侧的唯一可点击图标)
    EMOJI_BUTTON = (
        AppiumBy.XPATH,
        "//Row[./RichEditor]//Image"
    )

    # 扩展 "+" 号更多功能面板展开按钮
    ADD_BUTTON = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/__Common__//Column/Stack/Column/Row/Stack/Image"
    )
    # “+”号扩展面板图文网格容器（纯结构定位，兼容单聊/群聊/多分页，不依赖具体菜单文案，并隔离表情面板 Swiper/Scroll）
    INPUT_MORE_PAGER = (AppiumBy.XPATH, "//NavDestination//Swiper/Grid[GridItem/Column[Image and Text]]")
    INPUT_MORE_SCROLLABLE_INDICATOR = HosBy.type_only("Swiper")

    # 发送按钮 (文本变动后显示为 "发送")
    SEND_BUTTON = (
        AppiumBy.XPATH,
        "//NavDestination//Stack/__Common__//Column/Stack/Column/Row/Row//Row/Stack/Image"
    )

    # 底部新消息悬浮定位提示 (如 "X 条新消息" 气泡)
    NEW_MESSAGE_INDICATOR = (
        AppiumBy.XPATH,
        "//NavDestination//Stack//__Common__/Stack/Stack/Stack/Image"
    )

    # 禁言状态输入区域
    NOT_IN_INPUT_BOX = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Column/Row/Row")
    TV_NOT_IN_TIPS = HosBy.text_contains("禁言", comp_type="Text")
    TV_NOT_IN_TIPS_TITLE = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Column/Row/Row/Text")
    TPV_1 = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Column/Row/Stack")
    TPV_2 = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Column/Row/Row/Image")
    TPV_3 = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Column/Row/Stack[last()]")


    # ==================================================================================================================
    # 5. 聊天页面【多选模式】底部操作栏 (Multi-Select Menu)
    # ==================================================================================================================
    # 已勾选消息计数文本 (如 "已选择 2 项")
    TV_SELECT_CANCLE = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Row/Column/Row/Text")
    TV_SELECT_NUM = (AppiumBy.XPATH, "//NavDestination//Stack//__Common__/Stack/Row/Column[2]/Row/Text")
    

    # 列表单行勾选圈选复选框
    BT_SLEECT_ID = "__MessageSelectionCheckbox__"
    BT_SELECT = (AppiumBy.XPATH, "//ListItem/Column/Column/Row/Image")
    BT_SELECT_NOT_FAIL = BT_SELECT

    # 底部合并转发与删除按钮
    IV_SHARE = (AppiumBy.XPATH, "//NavDestinationContent/Stack/Column/Stack/Column/Row/Image")
    IV_DELETE = (AppiumBy.XPATH, "//NavDestinationContent/Stack/Column/Stack/Column/Row/Image[2]")

    # 转发方式底部弹窗 (ActionSheet / Dialog)
    DESIGN_BOTTOM_SHEET = HosBy.type_only("Dialog")
    TV_FORWARD_ONE_BY_ONE = HosBy.type_text("Text", "逐条转发")
    TV_FORWARD_COMBINE = HosBy.type_text("Text", "合并转发")
    TV_CONFIRM = _CommonLocatorHos.TV_CONFIRM_BTN
    TV_CANCEL = _CommonLocatorHos.TV_CANCEL_BTN

    # ==================================================================================================================
    # 6. 聊天记录（合并转发）详情页内部结构 (Chat History Detail Page)
    # ==================================================================================================================
    CHAT_HISTORY_RECYCLER_ID = "__ChatHistoryList__"
    CHAT_HISTORY_RECYCLER_VIEW = HosBy.type_only("List")

    CHAT_HISTORY_TIME_ID = "__ChatHistoryTime__"
    CHAT_HISTORY_TIME = HosBy.within_type(
        "ListItem",
        text=":",
        target_type="Text",
        match_pattern=HosBy.MATCH_CONTAINS,
    )

    # 详情页文本与系统通知内容
    CHAT_HISTORY_TEXT_ID = "__ChatHistoryText__"
    CHAT_HISTORY_TEXT_CONTENT = HosBy.within_type("ListItem", target_type="Text")

    # 详情页位置消息
    CHAT_HISTORY_TITLE_ID = "__ChatHistoryTitle__"
    CHAT_HISTORY_TITLE = (AppiumBy.XPATH, "//ListItem//Text[1]")
    CHAT_HISTORY_SUBTITLE_ID = "__ChatHistorySubTitle__"
    CHAT_HISTORY_SUBTITLE = (AppiumBy.XPATH, "//ListItem//Text[2]")

    # 详情页名片消息
    CHAT_HISTORY_CARD_NAME_ID = "__ChatHistoryCardName__"
    CHAT_HISTORY_CARD_NAME = (AppiumBy.XPATH, "//ListItem//Column/Text[1]")
    CHAT_HISTORY_CARD_SUB_NAME_ID = "__ChatHistoryCardSubName__"
    CHAT_HISTORY_CARD_SUB_NAME = (AppiumBy.XPATH, "//ListItem//Column/Text[2]")
    CHAT_HISTORY_CARD_TAG_ID = "__ChatHistoryCardTag__"
    CHAT_HISTORY_CARD_TAG = (AppiumBy.XPATH, "//ListItem//Column/Text[last()]")

    # 详情页文件消息
    CHAT_HISTORY_FILE_NAME_ID = "__ChatHistoryFileName__"
    CHAT_HISTORY_FILE_NAME = (AppiumBy.XPATH, "//ListItem//Column/Text[1]")
    CHAT_HISTORY_FILE_STATUS_ID = "__ChatHistoryFileStatus__"
    CHAT_HISTORY_FILE_STATUS = (AppiumBy.XPATH, "//ListItem//Column/Text[last()]")

    # 详情页顶部标题栏
    HISTORY_TITLE_LAYOUT = (AppiumBy.XPATH, "//NavDestinationTitleBar | //Row[1]")

    # ==================================================================================================================
    # 7. 撤回、删除与系统通知消息 (CMD Messages & Alerts)
    # ==================================================================================================================
    # 居中系统通知（ListItem 作用域内原生正则直查，覆盖撤回、拍一拍、截屏、群管理等提示）
    CMD_MESSAGE_ITEM = HosBy.within_type(
        "ListItem",
        text="(撤回|拍了拍|截屏|移出|移除|加入|邀请|进群|群名称|禁言|加好友|管理员|群主)",
        target_type="Text",
        match_pattern=HosBy.MATCH_REGEXP,
    )

    # 二次确认弹窗按钮 (复用 CommonLocator 公共弹窗定位器，保持三端一致)
    TWO_CONFIRM = _CommonLocatorHos.DIALOG_CONFIRM_BTN
    TWO_CANCEL = _CommonLocatorHos.DIALOG_CANCEL_BTN

    ALERT_TITLE = _CommonLocatorHos.DIALOG_CONFIRM_TITLE
    BUTTON1 = TWO_CONFIRM
    BUTTON2 = TWO_CANCEL

    # 横幅系统通知
    TV_NAME = (AppiumBy.XPATH, "//Row[contains(@id, 'banner')]//Text[1]")
    TV_PREVIEW = (AppiumBy.XPATH, "//Row[contains(@id, 'banner')]//Text[2]")

    # 群公告横幅
    NOTICE_ANNOUNCEMENT = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '公告')]]")
    NOTICE_TEXT = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '公告')]]//Text[last()]")

    # ==================================================================================================================
    # 8. 动态参数化精准元素定位器工厂 (Parameterized Factory Methods)
    # ==================================================================================================================
    @classmethod
    def get_message_item_by_text(cls, text: str) -> tuple[str, str]:
        """通过传入的文本内容精确定位消息气泡（原生 HypiumBy 直查，避免长消息流整树 XPath 扫描）"""
        return HosBy.type_text("Text", text)

    @classmethod
    def get_bubble_by_text(cls, text: str) -> tuple[str, str]:
        """通过消息文本反向定位其所属的整行 ListItem 容器"""
        return (AppiumBy.XPATH, f"//ListItem[.//Text[@text='{text}']]")

    @classmethod
    def get_avatar_by_text(cls, text: str) -> tuple[str, str]:
        """定位特定文本消息旁侧对应的发送者头像"""
        return (AppiumBy.XPATH, f"//ListItem[.//Text[@text='{text}']]//Image[1]")

    @classmethod
    def get_read_status_by_text(cls, text: str) -> tuple[str, str]:
        """定位特定文本消息旁侧的已读/未读状态文本"""
        return (
            AppiumBy.XPATH,
            f"//ListItem[.//Text[@text='{text}']]//Text[contains(@text, '已读') or contains(@text, '未读')]"
        )
