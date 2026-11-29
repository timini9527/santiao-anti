# -*- coding: utf-8 -*-
"""
iOS 平台聊天会话核心页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
全面规范化为 Apple 官方 XCUIElementType* 元素类型与高效定位策略 (Predicate / Class Chain / Accessibility ID)
与 _ChatLocatorAndroid 保持 100% 接口、字段与注释对齐，覆盖消息列表流、多类型消息气泡、输入与加号面板、多选转发及详情页。
核心原则：有 name 属性就不冗余使用 label，保持表达式最纯粹高效。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatLocatorIos:
    """
    iOS 平台聊天会话核心页面元素定位器 (XCUITest / WebDriverAgent 原生架构)

    定位策略优先级 (按 XCUITest 原生性能与稳定性排序)：
    1. ACCESSIBILITY_ID：对应 accessibilityIdentifier，哈希索引直达，最稳定首选；
    2. IOS_PREDICATE：NSPredicate 原生谓词，组合 XCUIElementType 与 name 过滤，不依赖视图层级；
    3. IOS_CLASS_CHAIN：原生层级链，用于精准父子/后代遍历；
    4. XPATH：规范使用 XCUIElementType* 前缀，仅用于复杂祖先/跨分支反向锚定场景。

    注意：本类不继承 CommonLocator。DynamicLocatorProxy 在类定义阶段解析基类，
    若继承会固化为 Android 基类，导致 iOS 页面继承到 resource-id 定位器。
    """

    # iOS 应用 Bundle ID
    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 静态文本类控件类型集合
    _TEXT_TYPES = "{'XCUIElementTypeStaticText', 'XCUIElementTypeTextView'}"
    # 可点击类控件类型集合
    _BUTTON_TYPES = "{'XCUIElementTypeButton'}"

    # ==================================================================================================================
    # 聊天页面基础列表与行容器
    # ==================================================================================================================
    MESSAGES_LIST_ID = "messages"                                                       # 消息列表 RecyclerView (iOS 对应 Table)
    MESSAGES_LIST_ITEM = (                                                              # 消息列表
        AppiumBy.IOS_PREDICATE,
        'type == "XCUIElementTypeTable"',
    )

    # 消息行容器 (RecyclerView 下的各个 android.view.ViewGroup 消息行 / iOS 对应 Cell 单元格)
    MESSAGE_LAYOUT_XPATH = "//XCUIElementTypeCell"
    MESSAGE_LAYOUT_ITEM = (                                                             # 消息行容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCell'",
    )

    # 头像相关
    AVATAR_ID = "avatar"
    AVATAR_ITEM = (                                                                     # 统一头像 (仅匹配当前 Cell 直接子级，规避嵌套图片封面)
        AppiumBy.IOS_CLASS_CHAIN,
        "XCUIElementTypeImage[-1]",
    )

    # 已读未读标识
    READ_STATUS_ID = "read_status"                                                      # 新版已读未读状态 ID
    READ_STATUS_ITEM = (                                                                # 已读未读状态控件
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'未读', '已读'}",
    )

    # 发送状态/失败红点
    FAIL_MSG_ID = "delivery_status"
    FAIL_MSG = (                                                                        # 消息发送状态/失败红点
        AppiumBy.ACCESSIBILITY_ID,
        "ic chat failed to send",
    )

    # 群聊页面显示用户昵称
    GROUP_CHAT_USER_NAME_ID = "sender_name"
    GROUP_CHAT_USER_NAME_ITEM = (                                                       # 用户名
        AppiumBy.XPATH,
        "//XCUIElementTypeCell/XCUIElementTypeImage/following-sibling::XCUIElementTypeStaticText",
    )

    # ==================================================================================================================
    # 核心消息类型定位器（一物一元组）
    # ==================================================================================================================
    # 1. 文本 / Emoji 消息
    MESSAGE_CONTENT_ID = "message_text"
    MESSAGE_CONTENT_ITEM = (                                                            # 文本内容 (兼容全局与单行 Cell 内查找，取完整外层 TextView)
        AppiumBy.XPATH,
        ".//XCUIElementTypeCell/XCUIElementTypeTextView | ./XCUIElementTypeTextView",
    )
    TEXT_MESSAGE_VIEW_XPATH = MESSAGE_CONTENT_ITEM

    # 2. 图片 / 动态表情包
    IMAGE_ID = "message_image"
    IMAGE_ITEM = (                                                                      # 图片/表情包 (排除视频图标与 Cell 头像直接子级)
        AppiumBy.XPATH,
        ".//XCUIElementTypeCell/XCUIElementTypeOther//XCUIElementTypeImage[not(starts-with(@name, 'ic_'))] | ./XCUIElementTypeOther//XCUIElementTypeImage[not(starts-with(@name, 'ic_'))]",
    )
    PREVIEW_IMAGE_ID = "preview_image"
    PREVIEW_IMAGE_ITEM = (                                                              # 预览图片
        AppiumBy.XPATH,
        "//XCUIElementTypeOther/XCUIElementTypeScrollView/XCUIElementTypeImage",
    )
    IV_DOWNLOAD_ID = "iv_download"
    IV_DOWNLOAD_ITEM = (                                                                # 下载图标
        AppiumBy.ACCESSIBILITY_ID,
        "st photo browser down",
    )

    # 3. 视频消息
    VIDEO_PLAY_BUTTON_ID = "video_cover"
    VIDEO_PLAY_BUTTON_ITEM = (                                                          # 视频播放按钮 / 封面
        AppiumBy.ACCESSIBILITY_ID,
        "ic_chat_video_thumbnail_play",
    )
    VIDEO_DURATION_ID = "duration"
    VIDEO_DURATION_ITEM = (                                                             # 视频时长 (如 03:32 / 00:09)
        AppiumBy.XPATH,
        ".//XCUIElementTypeImage[@name='ic_chat_video_thumbnail_play']/following-sibling::XCUIElementTypeStaticText",
    )

    # 4. 语音消息 (排除合并转发与时间条，self:: 与 .// 互斥兼容单行 row 内与全局查找)
    _AUDIO_CELL_COND = "XCUIElementTypeImage and not(XCUIElementTypeOther) and not(XCUIElementTypeStaticText[@name='聊天记录'])"
    _AUDIO_TEXT_PRED = "XCUIElementTypeStaticText[contains(@name, ':') or contains(@name, '\"')]"
    AUDIO_BUBBLE_ID = "audio_bubble"
    AUDIO_BUBBLE = (                                                                    # 语音气泡 (匹配含 00:02 冒号或双引号的语音时长文本)
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_AUDIO_CELL_COND}]/{_AUDIO_TEXT_PRED} | .//XCUIElementTypeCell[{_AUDIO_CELL_COND}]/{_AUDIO_TEXT_PRED}",
    )

    # 5. 定位消息 (self:: 与 .// 互斥兼容单行 row 内与全局查找，防止 // 越权串行)
    _NON_STATUS_TEXT = "XCUIElementTypeStaticText[@name != '' and @name != '已读' and @name != '未读']"
    _LOCATION_CELL_COND = (
        "XCUIElementTypeImage and not(XCUIElementTypeTextView) and not(XCUIElementTypeOther)"
        f" and count({_NON_STATUS_TEXT}) = 2"
        " and not(XCUIElementTypeStaticText[contains(@name, '名片') or contains(@name, '聊天记录') or contains(@name, '轻触') or contains(@name, '发送成功') or contains(@name, '已下载') or contains(@name, '未下载')])"
    )
    LOCATION_CARD_XPATH = f"self::XCUIElementTypeCell[{_LOCATION_CELL_COND}] | .//XCUIElementTypeCell[{_LOCATION_CELL_COND}]"
    LOCATION_CARD_ITEM = (                                                              # 定位卡片容器
        AppiumBy.XPATH,
        LOCATION_CARD_XPATH,
    )
    LOCATION_MESSAGE_TITLE_ID = "location_title"
    LOCATION_MESSAGE_TITLE = (                                                          # 定位主标题 (如 "两江新区")
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[2] | .//XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[2]",
    )
    LOCATION_MESSAGE_SUBTITLE_ID = "location_subtitle"
    LOCATION_MESSAGE_SUBTITLE = (                                                       # 定位副标题/详细地址
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[1] | .//XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[1]",
    )

    # 6. 名片消息 (真实 DOM 顺序：[1] 昵称/群名、[2] 类型标签、[3] ST号/群副标题)
    _PROFILE_CARD_COND = "XCUIElementTypeStaticText[@name='个人名片' or @name='群名片']"
    PROFILE_CARD_ID = "profile_card"
    PROFILE_CARD_ITEM = (                                                               # 名片卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_PROFILE_CARD_COND}] | .//XCUIElementTypeCell[{_PROFILE_CARD_COND}]",
    )
    CARD_NICKNAME_ID = "card_title"
    CARD_NICKNAME_ITEM = (                                                              # 名片昵称/标题
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_PROFILE_CARD_COND}]/XCUIElementTypeStaticText[1] | .//XCUIElementTypeCell[{_PROFILE_CARD_COND}]/XCUIElementTypeStaticText[1]",
    )
    CARD_ST_ID = "card_subtitle"
    CARD_ST_ITEM = (                                                                    # 名片账号/ST号或群副标题
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_PROFILE_CARD_COND}]/XCUIElementTypeStaticText[3] | .//XCUIElementTypeCell[{_PROFILE_CARD_COND}]/XCUIElementTypeStaticText[3]",
    )
    CARD_TAG_ID = "card_kind"
    CARD_TAG = (                                                                        # 名片类型标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'个人名片', '群名片'}",
    )

    # 7. 文件消息 (真实 DOM 锚定含发送/下载状态的文件 Cell)
    _FILE_CARD_COND = "XCUIElementTypeStaticText[@name='发送成功' or @name='已下载' or @name='未下载' or @name='已发送']"
    _FILE_NAME_PRED = "XCUIElementTypeStaticText[@name != '' and @name != '已读' and @name != '未读' and @name != '发送成功' and @name != '已下载' and @name != '未下载' and @name != '已发送' and not(contains(@name, ' B') or contains(@name, ' KB') or contains(@name, ' MB') or contains(@name, ' GB'))]"
    _FILE_SIZE_PRED = "XCUIElementTypeStaticText[contains(@name, ' B') or contains(@name, ' KB') or contains(@name, ' MB') or contains(@name, ' GB')]"
    FILE_CARD_ID = "file_card"
    FILE_CARD_ITEM = (                                                                  # 文件卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}] | .//XCUIElementTypeCell[{_FILE_CARD_COND}]",
    )
    FILE_NAME_ID = "file_name"
    FILE_NAME_ITEM = (                                                                  # 文件名
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_NAME_PRED} | .//XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_NAME_PRED}",
    )
    FILE_STATUS_ID = "file_status"
    FILE_STATUS_ITEM = (                                                                # 文件状态
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'发送成功', '已下载', '未下载', '已发送'}",
    )
    FILE_SIZE_ID = "file_meta"
    FILE_SIZE_ITEM = (                                                                  # 文件大小/元数据
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_SIZE_PRED} | .//XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_SIZE_PRED}",
    )
    FILE_LINE_ID = "file_line"
    FILE_LINE_ITEM = (                                                                  # 分隔线
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}]//XCUIElementTypeOther[1] | .//XCUIElementTypeCell[{_FILE_CARD_COND}]//XCUIElementTypeOther[1]",
    )

    # 8. 聊天记录（合并转发）卡片 (真实 DOM 顺序：[1] 预览正文、[2] "聊天记录"标签、[3] 标题)
    _MERGE_CARD_COND = "XCUIElementTypeStaticText[@name='聊天记录']"
    MERGE_CARD_ID = "merge_card"
    MERGE_CARD_MSG = (                                                                  # 合并转发卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_MERGE_CARD_COND}] | .//XCUIElementTypeCell[{_MERGE_CARD_COND}]",
    )
    MERGE_CARD_TITLE = (                                                                # 合并转发标题
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[3] | .//XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[3]",
    )
    MERGE_CARD_PREVIEW = (                                                              # 合并转发预览文本
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[1] | .//XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[1]",
    )
    MERGE_CARD_KIND = (                                                                 # 合并转发类型底部标签文本
        AppiumBy.ACCESSIBILITY_ID,
        "聊天记录",
    )

    # 9. 停用账号/封禁提示
    DISABLE_MESSAGE_TIP = (                                                             # 停用账号/封禁提示
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '对方账号无法使用'",
    )

    # 10. 音视频通话记录卡片消息 (Call Card)
    _CALL_CARD_COND = "XCUIElementTypeStaticText[contains(@name, '轻触拨打') or contains(@name, '通话') or contains(@name, '来电') or contains(@name, '已取消') or contains(@name, '已拒绝')]"
    CALL_CARD_ID = "call_card"
    CALL_CARD_ITEM = (                                                                  # 通话卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_CALL_CARD_COND}] | .//XCUIElementTypeCell[{_CALL_CARD_COND}]",
    )
    CALL_TITLE_ID = "call_title"
    CALL_TITLE_ITEM = (                                                                 # 通话卡片主标题 (如 "未接来电" / "已取消" / "已拒绝" / "通话时长 00:03")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '未接来电' OR name CONTAINS '已取消' OR name CONTAINS '已拒绝' OR name CONTAINS '通话时长')",
    )
    CALL_SUBTITLE_ID = "call_subtitle"
    CALL_SUBTITLE_ITEM = (                                                              # 通话卡片副标题 (如 "轻触拨打" / "轻触回拨")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'轻触拨打', '轻触回拨', '再次呼叫'}",
    )

    # ==================================================================================================================
    # 聊天页面顶部元素定位 (自定义顶栏，以中间标题容器内唯一图标 ic_header_loading 为锚点)
    # ==================================================================================================================
    _HEADER_TITLE_BOX = "//XCUIElementTypeOther[XCUIElementTypeImage[@name='ic_header_loading']]"

    TOP_BACK_UNREAD_BG = (                                                              # 返回按钮
        AppiumBy.XPATH,
        f"({_HEADER_TITLE_BOX}/preceding-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[1]",
    )
    TOP_IV_BACK_BTN = TOP_BACK_UNREAD_BG
    TOP_BACK_BUTTON = TOP_BACK_UNREAD_BG                                                # 返回按钮
    TOP_BACK_BNT = TOP_BACK_UNREAD_BG                                                   # 返回按钮
    TOP_BACK_UNREAD_BADGE = (                                                           # 返回按钮未读数角标
        AppiumBy.XPATH,
        f"({_HEADER_TITLE_BOX}/preceding-sibling::XCUIElementTypeOther//XCUIElementTypeStaticText)[1]",
    )
    TOP_USER_NAME_ID = "title"
    TOP_USER_NAME = (                                                                   # 聊天对象昵称/群名称
        AppiumBy.XPATH,
        f"({_HEADER_TITLE_BOX}//XCUIElementTypeStaticText)[1]",
    )
    TOP_TITLE = TOP_USER_NAME                                                           # 顶部会话标题
    TOP_USER_NAME_XPATH = TOP_USER_NAME                                                 # 聊天对象昵称 XPath
    TOP_TV_TITLE = TOP_USER_NAME
    TOP_SHORT_NUMBER = (                                                                # 群聊ID
        AppiumBy.XPATH,
        f"{_HEADER_TITLE_BOX}//XCUIElementTypeStaticText[contains(@name, 'ID') or contains(@name, '群号')]",
    )
    GROUP_NUMBER_COUNT = (                                                              # 群聊人数
        AppiumBy.XPATH,
        f"{_HEADER_TITLE_BOX}//XCUIElementTypeStaticText[contains(@name, '(') and contains(@name, ')')]",
    )
    TOP_MORE_BUTTON = (                                                                 # 更多按钮 (右上角 ...)
        AppiumBy.XPATH,
        f"({_HEADER_TITLE_BOX}/following-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[last()]",
    )

    # ==================================================================================================================
    # 聊天页面底部元素定位 (以输入框包裹容器为唯一锚点，规避消息气泡 TextView 与悬浮按钮干扰)
    # ==================================================================================================================
    _INPUT_BOX_WRAPPER = "//XCUIElementTypeOther[XCUIElementTypeOther/XCUIElementTypeTextView]"

    CHAT_INPUT = (                                                                      # 聊天输入区域
        AppiumBy.XPATH,
        f"{_INPUT_BOX_WRAPPER}/parent::XCUIElementTypeOther",
    )
    CHAT_INPUT_CONTENT = (                                                              # 聊天输入框
        AppiumBy.XPATH,
        f"{_INPUT_BOX_WRAPPER}/XCUIElementTypeOther/XCUIElementTypeTextView",
    )
    CHAT_INPUT_BOX = CHAT_INPUT_CONTENT                                                 # 聊天输入框
    VOICE_BUTTON = (                                                                    # 语音键盘切换按钮 (输入框左侧按钮)
        AppiumBy.XPATH,
        f"({_INPUT_BOX_WRAPPER}/preceding-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[1]",
    )
    TEXT_INPUT = CHAT_INPUT_CONTENT                                                     # 输入框
    EMOJI_BUTTON = (                                                                    # 表情按钮 (输入框内嵌表情切换按钮)
        AppiumBy.XPATH,
        f"{_INPUT_BOX_WRAPPER}/XCUIElementTypeButton[1]",
    )
    VOICE_BUTTON1 = (                                                                   # 语音输入按钮
        AppiumBy.ACCESSIBILITY_ID,
        "语音输入",
    )
    SEND_BUTTON = (                                                                     # 发送/加号按钮 (输入框右侧按钮，[last()] 兼顾有文本时语音钮排在前的场景与空框时的加号钮)
        AppiumBy.XPATH,
        f"({_INPUT_BOX_WRAPPER}/following-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[last()]",
    )
    NEW_MESSAGE_INDICATOR = (                                                           # 导航到底部新消息提示
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name CONTAINS '新消息'",
    )

    # 禁言状态输入框
    NOT_IN_INPUT_BOX = (                                                                # 禁言状态输入框
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '全员禁言' OR name CONTAINS '已被禁言')",
    )
    TPV_1 = VOICE_BUTTON                                                                # 禁言状态语音按钮
    TV_NOT_IN_TIPS_TITLE = (                                                            # 禁言状态提示标题
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '禁言'",
    )
    TV_NOT_IN_TIPS = (                                                                  # 禁言状态禁言时长
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '分钟' OR name CONTAINS '小时' OR name CONTAINS '解除')",
    )
    TPV_2 = EMOJI_BUTTON                                                                # 禁言状态表情按钮
    TPV_3 = SEND_BUTTON                                                                 # 禁言状态加号按钮

    # 点击 + 按钮展开其它功能元素
    ADD_BUTTON = SEND_BUTTON                                                            # 添加按钮(+号按钮)
    INPUT_MORE_PAGER = (                                                                # 加号面板滑动区域
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView | //XCUIElementTypeScrollView[.//XCUIElementTypeButton]",
    )
    INPUT_MORE_SCROLLABLE_INDICATOR = (                                                 # 可滑动标识
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypePageIndicator'",
    )

    # ==================================================================================================================
    # 聊天页面【多选菜单】元素定位
    # ==================================================================================================================
    TV_SELECT_NUM = (                                                                   # 勾选数量
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '已选择' OR name CONTAINS '项')",
    )
    BT_SLEECT_ID = "message_selection"
    BT_SELECT = (                                                                       # 勾选消息按钮
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeButton[contains(@name, 'select') or contains(@name, 'check') or contains(@name, 'choice') or contains(@name, '选择')]",
    )
    BT_SELECT_NOT_FAIL = BT_SELECT
    IV_SHARE = (                                                                        # 转发按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '转发' OR name CONTAINS 'share')",
    )
    IV_DELETE = (                                                                       # 删除按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '删除' OR name CONTAINS 'delete')",
    )

    DESIGN_BOTTOM_SHEET = (                                                             # 转发弹窗
        AppiumBy.XPATH,
        "//XCUIElementTypeActionSheet | //XCUIElementTypeSheet | //XCUIElementTypeAlert",
    )
    TV_FORWARD_ONE_BY_ONE = (                                                           # 逐条转发
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS '逐条转发'",
    )
    TV_FORWARD_COMBINE = (                                                              # 合并转发
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS '合并转发'",
    )
    TV_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN                                    # 确定按钮
    TV_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN                                      # 取消按钮

    # ==================================================================================================================
    # 聊天页面【聊天记录（合并转发）详情页】内部元素定位
    # ==================================================================================================================
    CHAT_HISTORY_RECYCLER_ID = "recycler"
    CHAT_HISTORY_RECYCLER_VIEW = (                                                      # 聊天记录列表容器
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTable', 'XCUIElementTypeCollectionView', 'XCUIElementTypeScrollView'}",
    )

    CHAT_HISTORY_TIME_ID = "tvTime"
    CHAT_HISTORY_TIME = (                                                               # 聊天记录时间
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[contains(@name, ':')]",
    )

    # 聊天记录详情页 - 文本/提示内容
    CHAT_HISTORY_TEXT_ID = "tv_message_text_content"
    CHAT_HISTORY_TEXT_CONTENT = (                                                       # 文本/系统提示内容
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[1]",
    )

    # 聊天记录详情页 - 位置消息
    CHAT_HISTORY_TITLE_ID = "tvTitle"
    CHAT_HISTORY_TITLE = (                                                              # 位置主标题
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[1]",
    )
    CHAT_HISTORY_SUBTITLE_ID = "tvSubTitle"
    CHAT_HISTORY_SUBTITLE = (                                                           # 位置副标题
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[2]",
    )

    # 聊天记录详情页 - 名片消息
    CHAT_HISTORY_CARD_NAME_ID = "tvName"
    CHAT_HISTORY_CARD_NAME = (                                                          # 名片昵称
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[1]",
    )
    CHAT_HISTORY_CARD_SUB_NAME_ID = "tvSubName"
    CHAT_HISTORY_CARD_SUB_NAME = (                                                      # 名片账号
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[2]",
    )
    CHAT_HISTORY_CARD_TAG_ID = "tvTag"
    CHAT_HISTORY_CARD_TAG = (                                                           # 名片标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'个人名片', '群名片'}",
    )

    # 聊天记录详情页 - 文件消息
    CHAT_HISTORY_FILE_NAME_ID = "tvFileName"
    CHAT_HISTORY_FILE_NAME = (                                                          # 文件名称
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[1]",
    )
    CHAT_HISTORY_FILE_STATUS_ID = "tvStatus"
    CHAT_HISTORY_FILE_STATUS = (                                                        # 文件状态/大小
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[2]",
    )

    HISTORY_TITLE_LAYOUT = (                                                            # 聊天记录详情页顶部标题栏
        AppiumBy.XPATH,
        "//XCUIElementTypeNavigationBar",
    )

    # ==================================================================================================================
    # 聊天页面【撤回和删除 / 通知】相关元素定位
    # ==================================================================================================================
    # CMD 系统通知消息（如截屏、撤回通知、移除群聊等居中系统提示，特征：无头像且排除 HH:MM 时间条）
    CMD_MESSAGE_ITEM = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[not(.//XCUIElementTypeImage)]//XCUIElementTypeStaticText[@name != '' and not(string-length(@name) = 5 and contains(@name, ':'))]",
    )

    # 删除操作二次确认和取消
    TWO_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN
    TWO_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN

    ALERT_TITLE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeAlert//XCUIElementTypeStaticText[1]",
    )
    BUTTON2 = _CommonLocatorIos.DIALOG_CANCEL_BTN
    BUTTON1 = _CommonLocatorIos.DIALOG_CONFIRM_BTN

    # 横幅通知消息定位器
    TV_NAME = (                                                                         # 横幅通知发送者名称
        AppiumBy.XPATH,
        "//XCUIElementTypeBanner//XCUIElementTypeStaticText[1] | //XCUIElementTypeWindow[2]//XCUIElementTypeStaticText[1]",
    )
    TV_PREVIEW = (                                                                      # 横幅通知文本
        AppiumBy.XPATH,
        "//XCUIElementTypeBanner//XCUIElementTypeStaticText[2] | //XCUIElementTypeWindow[2]//XCUIElementTypeStaticText[2]",
    )

    # 群公告/邀请人消息横幅
    NOTICE_ANNOUNCEMENT = (
        AppiumBy.XPATH,
        "//*[contains(@name, '公告') or contains(@name, '群公告')]",
    )
    NOTICE_TEXT = (                                                                     # 群公告详细文本
        AppiumBy.XPATH,
        "//*[contains(@name, '公告') or contains(@name, '群公告')]//XCUIElementTypeStaticText",
    )

    # ==================================================================================================================
    # 辅助工具方法
    # ==================================================================================================================
    @classmethod
    def get_message_item_by_text(cls, text: str) -> Tuple[str, str]:
        """通过传入的文本内容精确定位消息气泡 (兼容外层 TextView 仅填充 value 的场景)"""
        safe_text = text.replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeStaticText', 'XCUIElementTypeTextView'}} AND (name CONTAINS '{safe_text}' OR value CONTAINS '{safe_text}')",
        )
