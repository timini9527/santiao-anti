# -*- coding: utf-8 -*-
"""
iOS 平台聊天会话核心页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织，
覆盖消息列表流、多类型消息气泡、顶栏导航、底部输入与加号面板、多选转发及系统通知。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatLocatorIos:
    """
    iOS 平台聊天会话核心页面元素定位器。
    注意：不直接继承 CommonLocator（平台专属实现类直接复用 _CommonLocatorIos 常量与规则）。
    """

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # ==================================================================================================================
    # 聊天页面基础列表与行容器
    # ==================================================================================================================
    MESSAGES_LIST_ITEM = (                                                              # 消息列表容器
        AppiumBy.IOS_PREDICATE,
        'type == "XCUIElementTypeTable"',
    )
    MESSAGE_LAYOUT_ITEM = (                                                             # 消息行容器 (限定顶层可见聊天 Table 直接子级 Cell，避开底层首页会话树)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][-1]/XCUIElementTypeCell[`visible == 1`]",
    )
    AVATAR_ITEM = (                                                                     # 消息头像候选 (匹配当前 Cell 直接子级全部 Image，由边缘坐标筛选真头像)
        AppiumBy.IOS_CLASS_CHAIN,
        "XCUIElementTypeImage",
    )
    READ_STATUS_ITEM = (                                                                # 已读未读状态控件
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'未读', '已读'}",
    )
    FAIL_MSG_ID = "ic chat failed to send"                                              # 失败红点标识 (供语音子定位器复用)
    FAIL_MSG = (                                                                        # 消息发送失败红点
        AppiumBy.ACCESSIBILITY_ID,
        FAIL_MSG_ID,
    )
    GROUP_CHAT_USER_NAME_ITEM = (                                                       # 群聊发送者昵称
        AppiumBy.XPATH,
        "//XCUIElementTypeCell/XCUIElementTypeImage/following-sibling::XCUIElementTypeStaticText",
    )

    # ==================================================================================================================
    # 核心消息类型定位器
    # ==================================================================================================================
    # 1. 文本 / Emoji 消息
    MESSAGE_CONTENT_ITEM = (                                                            # 全局文本内容 (限定顶层可见聊天 Table 直接子级 Cell 内 TextView，避开底层首页列表)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][-1]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeTextView",
    )
    ROW_MESSAGE_CONTENT_ITEM = (                                                        # 单行 Cell 内文本内容 (原生 Class Chain 直接子级查找，杜绝嵌套重复与慢 XPath)
        AppiumBy.IOS_CLASS_CHAIN,
        "XCUIElementTypeTextView",
    )
    TEXT_MESSAGE_VIEW_XPATH = MESSAGE_CONTENT_ITEM                                      # 文本消息节点 (与 MESSAGE_CONTENT_ITEM 同源)

    # 2. 图片 / 动态表情包 (气泡结构为 Cell/Other/Other/Image，去掉 Cell 层冗余 visible 避免 3 级联几何计算)
    IMAGE_ID = "message_image"                                                          # 图片消息标识 (供图片/表情子定位器引用)
    IMAGE_ITEM = (                                                                      # 全局图片/表情包 (限定前台 Table 内气泡双层 Other 下纯图节点，隔离头像与图标)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][-1]/XCUIElementTypeCell"
        "/XCUIElementTypeOther/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1`]",
    )
    ROW_IMAGE_ITEM = (                                                                  # 单行 Cell 内图片/表情包 ([1] 防止刚发完叠加图层在单行重复计数)
        AppiumBy.IOS_CLASS_CHAIN,
        "XCUIElementTypeOther/**/XCUIElementTypeImage[`visible == 1 AND (name == nil OR name == '')`][1]",
    )
    PREVIEW_IMAGE_ITEM = (                                                              # 大图预览图片
        AppiumBy.XPATH,
        "//XCUIElementTypeOther/XCUIElementTypeScrollView/XCUIElementTypeImage",
    )
    IV_DOWNLOAD_ITEM = (                                                                # 预览页下载/保存图标
        AppiumBy.ACCESSIBILITY_ID,
        "st photo browser down",
    )

    # 3. 视频消息 (真实 DOM 无独立播放按钮节点，Cell 内含头像 Image + 时长 StaticText，排除文本/语音/图片与无头像时间条)
    VIDEO_PLAY_BUTTON_ID = "video_cover"                                                # 视频封面标识 (供视频子定位器引用)
    _VIDEO_CELL_COND = "XCUIElementTypeImage and not(XCUIElementTypeTextView) and not(XCUIElementTypeButton) and not(XCUIElementTypeOther)"
    _VIDEO_DURATION_PRED = "XCUIElementTypeStaticText[contains(@name, ':') and @visible='true']"
    VIDEO_DURATION_ITEM = (                                                             # 视频时长 (双上下文兼容单行与全局，严格隔离时间分割条)
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_VIDEO_CELL_COND}]/{_VIDEO_DURATION_PRED}"
        f" | .//XCUIElementTypeCell[{_VIDEO_CELL_COND}]/{_VIDEO_DURATION_PRED}",
    )
    VIDEO_PLAY_BUTTON_ITEM = VIDEO_DURATION_ITEM                                        # 视频气泡入口 (iOS 时长节点即位于视频封面内，可点击播放)
    MEDIA_UPLOAD_PROGRESS = (                                                           # 媒体上传大小进度文本 (如 0.0M/360.4M)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name MATCHES '\\\\d+(\\\\.\\\\d+)?[Mm]/\\\\d+(\\\\.\\\\d+)?[Mm]' AND visible == 1",
    )
    MEDIA_SENDING_LOADING = (                                                           # 媒体发送中左侧转圈图标
        AppiumBy.ACCESSIBILITY_ID,
        "ic_msg_loading",
    )

    # 4. 语音消息 (真实 DOM 为 name="语音, 5\"" 的 Button，原生 Predicate 兼顾全局与单行 Cell 子查找)
    AUDIO_BUBBLE = (                                                                    # 语音气泡 (排除底部隐藏按钮“语音输入”，原生高速命中)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name BEGINSWITH '语音,' AND visible == 1",
    )

    # 5. 定位消息 (self:: 与 .// 互斥兼容单行 row 内与全局查找，防止 // 越权串行)
    _NON_STATUS_TEXT = "XCUIElementTypeStaticText[@name != '' and @name != '已读' and @name != '未读']"
    _LOCATION_CELL_COND = (
        "XCUIElementTypeImage and not(XCUIElementTypeTextView) and not(XCUIElementTypeOther)"
        f" and count({_NON_STATUS_TEXT}) = 2"
        " and not(XCUIElementTypeStaticText[contains(@name, '名片') or contains(@name, '聊天记录')"
        " or contains(@name, '轻触') or contains(@name, '发送成功') or contains(@name, '已下载') or contains(@name, '未下载')])"
    )
    LOCATION_CARD_ITEM = (                                                              # 定位卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_LOCATION_CELL_COND}] | .//XCUIElementTypeCell[{_LOCATION_CELL_COND}]",
    )
    LOCATION_MESSAGE_TITLE = (                                                          # 定位主标题 (如 "两江新区")
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[2]"
        f" | .//XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[2]",
    )
    LOCATION_MESSAGE_SUBTITLE = (                                                       # 定位副标题 / 详细地址
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[1]"
        f" | .//XCUIElementTypeCell[{_LOCATION_CELL_COND}]/{_NON_STATUS_TEXT}[1]",
    )

    # 6. 名片消息 (真实 DOM 兼容个人名片与群名片：[1] 昵称/群名、[2] 类型标签、[3] ST号/群分享副标题、[4] 已读/未读)
    _CHAT_TABLE_CHAIN = "**/XCUIElementTypeTable[`visible == 1`][-1]"
    _PROFILE_CARD_CELL_CHAIN = (
        f"{_CHAT_TABLE_CHAIN}/XCUIElementTypeCell"
        "[$type == 'XCUIElementTypeStaticText' AND name IN {'个人名片', '群名片'} AND visible == 1$]"
    )
    _CARD_TEXT_PRED = (
        "visible == 1 AND name != '' AND name != '个人名片' AND name != '群名片'"
        " AND name != '已读' AND name != '未读'"
    )
    _PROFILE_CARD_CELL_XPATH = (
        "//XCUIElementTypeTable[@visible='true'][last()]/XCUIElementTypeCell[@visible='true']"
        "[XCUIElementTypeStaticText[(@name='个人名片' or @name='群名片') and @visible='true']]"
    )
    _CARD_TEXT_XPATH_PRED = (
        "@visible='true' and @name != '' and @name != '个人名片' and @name != '群名片'"
        " and @name != '已读' and @name != '未读'"
    )
    PROFILE_CARD_ITEM = (                                                               # 全局名片卡片容器 (原生 Class Chain，兼容个人名片与群名片，隔离屏外历史行)
        AppiumBy.IOS_CLASS_CHAIN,
        _PROFILE_CARD_CELL_CHAIN,
    )
    CARD_NICKNAME_ITEM = (                                                              # 全局名片昵称 / 群名称 (支持同屏多张个人/群名片同时返回，排除标签与已读未读)
        AppiumBy.XPATH,
        f"{_PROFILE_CARD_CELL_XPATH}/XCUIElementTypeStaticText[{_CARD_TEXT_XPATH_PRED}][1]",
    )
    CARD_ST_ITEM = (                                                                    # 全局名片账号 / 群名片分享副标题 (支持同屏多张个人/群名片同时返回)
        AppiumBy.XPATH,
        f"{_PROFILE_CARD_CELL_XPATH}/XCUIElementTypeStaticText[{_CARD_TEXT_XPATH_PRED}][2]",
    )
    CARD_TAG = (                                                                        # 名片类型标签 (单行与全局双上下文兼容，限定可见防命中屏外历史名片)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'个人名片', '群名片'} AND visible == 1",
    )
    ROW_CARD_NICKNAME_ITEM = (                                                          # 单行名片 Cell 内昵称 / 群名称 (原生 Class Chain，需先经 CARD_TAG 确认名片行)
        AppiumBy.IOS_CLASS_CHAIN,
        f"XCUIElementTypeStaticText[`{_CARD_TEXT_PRED}`][1]",
    )
    ROW_CARD_ST_ITEM = (                                                                # 单行名片 Cell 内账号 / 群分享副标题 (原生 Class Chain，需先经 CARD_TAG 确认名片行)
        AppiumBy.IOS_CLASS_CHAIN,
        f"XCUIElementTypeStaticText[`{_CARD_TEXT_PRED}`][2]",
    )

    # 7. 文件消息 (真实 DOM 锚定含发送/下载状态的文件 Cell)
    _FILE_CARD_COND = "XCUIElementTypeStaticText[@name='发送成功' or @name='已下载' or @name='未下载' or @name='已发送']"
    _FILE_NAME_PRED = (
        "XCUIElementTypeStaticText[@name != '' and @name != '已读' and @name != '未读'"
        " and @name != '发送成功' and @name != '已下载' and @name != '未下载' and @name != '已发送'"
        " and not(contains(@name, ' B') or contains(@name, ' KB') or contains(@name, ' MB') or contains(@name, ' GB'))]"
    )
    _FILE_SIZE_PRED = (
        "XCUIElementTypeStaticText[contains(@name, ' B') or contains(@name, ' KB')"
        " or contains(@name, ' MB') or contains(@name, ' GB')]"
    )
    FILE_CARD_ITEM = (                                                                  # 文件卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}] | .//XCUIElementTypeCell[{_FILE_CARD_COND}]",
    )
    FILE_NAME_ITEM = (                                                                  # 文件名
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_NAME_PRED}"
        f" | .//XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_NAME_PRED}",
    )
    FILE_STATUS_ITEM = (                                                                # 文件状态
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'发送成功', '已下载', '未下载', '已发送'}",
    )
    FILE_SIZE_ITEM = (                                                                  # 文件大小 / 元数据
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_SIZE_PRED}"
        f" | .//XCUIElementTypeCell[{_FILE_CARD_COND}]/{_FILE_SIZE_PRED}",
    )

    # 8. 聊天记录（合并转发）卡片 (真实 DOM 顺序：[1] 预览正文、[2] "聊天记录"标签、[3] 标题)
    _MERGE_CARD_COND = "XCUIElementTypeStaticText[@name='聊天记录']"
    MERGE_CARD_MSG = (                                                                  # 合并转发卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_MERGE_CARD_COND}] | .//XCUIElementTypeCell[{_MERGE_CARD_COND}]",
    )
    MERGE_CARD_TITLE = (                                                                # 合并转发标题
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[3]"
        f" | .//XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[3]",
    )
    MERGE_CARD_PREVIEW = (                                                              # 合并转发预览文本
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[1]"
        f" | .//XCUIElementTypeCell[{_MERGE_CARD_COND}]/XCUIElementTypeStaticText[1]",
    )
    MERGE_CARD_KIND = (                                                                 # 合并转发类型底部标签
        AppiumBy.ACCESSIBILITY_ID,
        "聊天记录",
    )

    # 9. 停用账号 / 封禁提示
    DISABLE_MESSAGE_TIP = (                                                             # 停用账号/封禁提示
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '对方账号无法使用'",
    )

    # 10. 音视频通话记录卡片消息
    _CALL_CARD_COND = (
        "XCUIElementTypeStaticText[contains(@name, '轻触拨打') or contains(@name, '通话')"
        " or contains(@name, '来电') or contains(@name, '已取消') or contains(@name, '已拒绝')]"
    )
    CALL_CARD_ITEM = (                                                                  # 通话卡片容器
        AppiumBy.XPATH,
        f"self::XCUIElementTypeCell[{_CALL_CARD_COND}] | .//XCUIElementTypeCell[{_CALL_CARD_COND}]",
    )
    CALL_TITLE_ITEM = (                                                                 # 通话卡片主标题 (未接来电/已取消/已拒绝/通话时长)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '未接来电' OR name CONTAINS '已取消' OR name CONTAINS '已拒绝' OR name CONTAINS '通话时长')",
    )
    CALL_SUBTITLE_ITEM = (                                                              # 通话卡片副标题 (轻触拨打/轻触回拨/再次呼叫)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'轻触拨打', '轻触回拨', '再次呼叫'}",
    )

    # ==================================================================================================================
    # 聊天页面顶部元素定位 (自定义顶栏，以中间标题容器内唯一图标 ic_header_loading 为锚点)
    # ==================================================================================================================
    _HEADER_TITLE_BOX = "//XCUIElementTypeOther[XCUIElementTypeImage[@name='ic_header_loading']]"

    TOP_BACK_UNREAD_BG = (                                                              # 聊天页自定义顶栏返回按钮 (真实 DOM 为 name="返回" 的 Button)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '返回' AND visible == 1",
    )
    TOP_IV_BACK_BTN = (                                                                 # 通用返回按钮入口 (兼容聊天页 name="返回" 及地图详情页等原生 NavigationBar 空名返回键)
        AppiumBy.XPATH,
        "//XCUIElementTypeButton[@name='返回' and @visible='true']"
        " | //XCUIElementTypeNavigationBar[@visible='true']/XCUIElementTypeButton[@visible='true'][1]",
    )
    TOP_BACK_UNREAD_BADGE = (                                                           # 返回按钮未读数角标 (跳过内部空隐藏文本，直取“99+”等可见角标)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeButton[`name == '返回' AND visible == 1`]/XCUIElementTypeStaticText[`visible == 1 AND name != ''`]",
    )
    TOP_USER_NAME_XPATH = (                                                             # 聊天对象昵称 / 群名称
        AppiumBy.XPATH,
        f"({_HEADER_TITLE_BOX}//XCUIElementTypeStaticText)[1]",
    )
    TOP_TV_TITLE = TOP_USER_NAME_XPATH                                                  # 顶部标题通用入口
    TOP_SHORT_NUMBER = (                                                                # 群聊 ID
        AppiumBy.XPATH,
        f"{_HEADER_TITLE_BOX}//XCUIElementTypeStaticText[contains(@name, 'ID') or contains(@name, '群号')]",
    )
    GROUP_NUMBER_COUNT = (                                                              # 群聊人数
        AppiumBy.XPATH,
        f"{_HEADER_TITLE_BOX}//XCUIElementTypeStaticText[contains(@name, '(') and contains(@name, ')')]",
    )
    TOP_MORE_BUTTON = (                                                                 # 右上角更多按钮 (...)
        AppiumBy.XPATH,
        f"({_HEADER_TITLE_BOX}/following-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[last()]",
    )

    # ==================================================================================================================
    # 聊天页面底部元素定位 (以输入框包裹容器为唯一锚点，规避消息气泡 TextView 与悬浮按钮干扰)
    # ==================================================================================================================
    _INPUT_BOX_WRAPPER = "//XCUIElementTypeOther[XCUIElementTypeOther/XCUIElementTypeTextView]"

    CHAT_INPUT = (                                                                      # 底部聊天输入区域
        AppiumBy.XPATH,
        f"{_INPUT_BOX_WRAPPER}/parent::XCUIElementTypeOther",
    )
    TEXT_INPUT = (                                                                      # 聊天文本输入框
        AppiumBy.XPATH,
        f"{_INPUT_BOX_WRAPPER}/XCUIElementTypeOther/XCUIElementTypeTextView",
    )
    PASTE_MENU_ITEM = (                                                                 # 系统编辑菜单【粘贴】项（兼容 iOS 15-18）
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeMenuItem', 'XCUIElementTypeButton'} AND name IN {'粘贴', 'Paste'} AND visible == 1",
    )
    VOICE_BUTTON = (                                                                    # 语音/键盘切换按钮 (输入框左侧)
        AppiumBy.XPATH,
        f"({_INPUT_BOX_WRAPPER}/preceding-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[1]",
    )
    EMOJI_BUTTON = (                                                                    # 表情切换按钮 (输入框内嵌)
        AppiumBy.XPATH,
        f"{_INPUT_BOX_WRAPPER}/XCUIElementTypeButton[1]",
    )
    SEND_BUTTON = (                                                                     # 发送/加号按钮 (输入框右侧，[last()] 兼容有文本与空框)
        AppiumBy.XPATH,
        f"({_INPUT_BOX_WRAPPER}/following-sibling::XCUIElementTypeOther//XCUIElementTypeButton)[last()]",
    )
    ADD_BUTTON = (                                                                      # 展开加号面板按钮 (真实 DOM 具备唯一 Accessibility ID)
        AppiumBy.ACCESSIBILITY_ID,
        "ic chat more",
    )
    NEW_MESSAGE_INDICATOR = (                                                           # 导航到底部新消息提示
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name CONTAINS '新消息'",
    )

    # 禁言状态提示区域
    NOT_IN_INPUT_BOX = (                                                                # 禁言状态输入框提示
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '全员禁言' OR name CONTAINS '已被禁言')",
    )
    TV_NOT_IN_TIPS_TITLE = (                                                            # 禁言状态提示标题
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '禁言'",
    )
    TV_NOT_IN_TIPS = (                                                                  # 禁言时长提示
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '分钟' OR name CONTAINS '小时' OR name CONTAINS '解除')",
    )

    # 加号扩展面板
    INPUT_MORE_PAGER = (                                                                # 加号面板滑动区域 (原生 CollectionView，与聊天消息 Table 天然隔离)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCollectionView' AND visible == 1",
    )
    INPUT_MORE_SCROLLABLE_INDICATOR = (                                                 # 加号面板分页指示器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypePageIndicator' AND visible == 1",
    )

    # ==================================================================================================================
    # 聊天页面【多选菜单】与【聊天记录详情页】
    # ==================================================================================================================
    TV_SELECT_NUM = (                                                                   # 已勾选数量
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '已选择' OR name CONTAINS '项')",
    )
    BT_SELECT_NOT_FAIL = (                                                              # 可勾选消息复选框
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeButton[contains(@name, 'select') or contains(@name, 'check') or contains(@name, 'choice') or contains(@name, '选择')]",
    )
    IV_SHARE = (                                                                        # 多选转发按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '转发' OR name CONTAINS 'share')",
    )
    IV_DELETE = (                                                                       # 多选删除按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '删除' OR name CONTAINS 'delete')",
    )
    DESIGN_BOTTOM_SHEET = (                                                             # 转发方式底部弹窗
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeActionSheet', 'XCUIElementTypeSheet', 'XCUIElementTypeAlert'}",
    )
    TV_FORWARD_ONE_BY_ONE = (                                                           # 逐条转发
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS '逐条转发'",
    )
    TV_FORWARD_COMBINE = (                                                              # 合并转发
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS '合并转发'",
    )
    TV_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN                                   # 确认按钮
    TV_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN                                     # 取消按钮

    CHAT_HISTORY_TEXT_CONTENT = (                                                       # 聊天记录详情页文本/系统提示内容
        AppiumBy.XPATH,
        "//XCUIElementTypeCell//XCUIElementTypeStaticText[1]",
    )
    HISTORY_TITLE_LAYOUT = (                                                            # 聊天记录详情页顶部导航栏
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeNavigationBar'",
    )

    # ==================================================================================================================
    # 聊天页面【撤回 / 删除 / 通知横幅】
    # ==================================================================================================================
    CMD_MESSAGE_ITEM = (                                                                # 系统通知消息 (撤回/截屏/群变更等：限定前台 Table 内 StaticText/Button，兼容“重新编辑”且隔离时间条与普通消息)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][-1]/XCUIElementTypeCell[`visible == 1`]"
        "/*[`(type == 'XCUIElementTypeStaticText' OR type == 'XCUIElementTypeButton')"
        " AND visible == 1 AND ("
        "name CONTAINS '撤回' OR name CONTAINS '拍了拍' OR name CONTAINS '截屏'"
        " OR name CONTAINS '移出' OR name CONTAINS '移除' OR name CONTAINS '加入'"
        " OR name CONTAINS '邀请' OR name CONTAINS '进群' OR name CONTAINS '群名称'"
        " OR name CONTAINS '禁言' OR name CONTAINS '好友' OR name CONTAINS '管理员' OR name CONTAINS '群主'"
        ")`]",
    )
    TWO_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN                                  # 删除二次确认按钮
    TWO_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN                                    # 删除二次取消按钮
    TV_PREVIEW = (                                                                      # 横幅通知预览文本
        AppiumBy.XPATH,
        "//XCUIElementTypeBanner//XCUIElementTypeStaticText[2] | //XCUIElementTypeWindow[2]//XCUIElementTypeStaticText[2]",
    )
    NOTICE_ANNOUNCEMENT = (                                                             # 群公告横幅容器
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
    def get_message_item_by_text(cls, text: str) -> tuple[str, str]:
        """通过传入的文本内容精确定位消息气泡 (兼容外层 TextView 仅填充 value 的场景)"""
        safe_text = text.replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeStaticText', 'XCUIElementTypeTextView'}} AND (name CONTAINS '{safe_text}' OR value CONTAINS '{safe_text}')",
        )
