# -*- coding: utf-8 -*-
"""
iOS 平台朋友圈/好友动态页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
好友动态主信息流已对照真机 DOM 校准；发布编辑页、可见范围与标签子页待贴真机 XML 复核。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _MomentsLocatorIos(_CommonLocatorIos):
    """iOS 平台朋友圈/好友动态页面定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部自定义导航栏 (已对照真机 DOM 校准：非原生 NavigationBar，为含标题的 Other 容器)
    # =========================================================================
    _TOP_BAR_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText'"
        " AND label IN {'好友动态', '朋友圈', '动态'} AND visible == 1$][-1]"
    )
    TOP_TV_TITLE = (                                                                    # 动态页顶栏标题 ("好友动态"，不绑 visible==1 防相册模态关闭后误标 invisible)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label IN {'好友动态', '朋友圈', '动态'}",
    )
    TV_MOMENTS_XPATH = TOP_TV_TITLE
    # 顶栏返回(TOP_IV_BACK_BTN)与右上角操作(TOP_IV_ACTION_BTN)直接继承 _CommonLocatorIos；
    # 仅保留好友动态主页自定义顶栏独有的无名左返回与右相机按钮
    IV_FEED_BACK = (                                                                    # 好友动态主页左上角无名返回按钮 (自定义顶栏第 1 个可见 Button)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TOP_BAR_CHAIN}/XCUIElementTypeButton[`visible == 1`][1]",
    )
    IV_CAMERA = (                                                                       # 右上角发布相机按钮 (自定义顶栏第 2 个可见 Button)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TOP_BAR_CHAIN}/XCUIElementTypeButton[`visible == 1`][2]",
    )

    IV_BG = (                                                                           # 顶部封面背景图 (待真机封面区 DOM 复核)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeOther[1]/**/XCUIElementTypeImage[1]",
    )
    TV_NOT_BG = (                                                                       # 轻触更换封面提示
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} AND label CONTAINS '封面' AND visible == 1",
    )
    IV_AVATAR = (                                                                       # 列表内头像图片
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeImage[`visible == 1`][1]",
    )

    # =========================================================================
    # 2. 朋友圈主信息流列表及动态卡片 (已对照真机 DOM 校准)
    # =========================================================================
    RV_LIST = (                                                                         # 动态信息流 Table 容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]",
    )
    RV_LIST_MOMENT_CONTENT = (                                                          # 动态信息流条目 Cell 列表
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell",
    )

    # 动态发布者昵称 (排除时间文案特征，规避部分卡片中时间排在昵称之前的 DOM 顺序波动)
    TV_NAME_ID = "tv_name"
    TV_NAME = (
        AppiumBy.XPATH,
        "//XCUIElementTypeTable[@visible='true'][1]/XCUIElementTypeCell[@visible='true']"
        "/XCUIElementTypeStaticText[@visible='true' and @label!=''"
        " and not(contains(@label, ':')) and not(contains(@label, '前'))"
        " and not(contains(@label, '刚刚')) and not(contains(@label, '昨天'))]",
    )
    TV_NAME_XPATH = TV_NAME

    # 动态正文内容 (原生无 visible==1 的 IOS_CLASS_CHAIN 直查；
    # 因好友动态页 WDA 存在全屏 Toolbar 叠层导致的 stale element reference，配套提供 page_source 节点解析常量)
    TV_CONTENT = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell/XCUIElementTypeButton["
        "`label != '' AND label != '删除' AND label != '赞' AND label != '评论'"
        " AND label != '全文' AND label != '收起' AND label != '取消'"
        " AND NOT (label CONTAINS ' : ')`]",
    )
    SOURCE_CELL_XPATH = ".//XCUIElementTypeTable[1]/XCUIElementTypeCell"
    SOURCE_CONTENT_BTN_TAG = "XCUIElementTypeButton"
    SOURCE_MEDIA_TAGS = frozenset({"XCUIElementTypeImage", "XCUIElementTypeCollectionView"})
    SOURCE_ACTION_LABELS = frozenset({"赞", "评论"})
    SOURCE_IGNORE_LABELS = frozenset({"删除", "赞", "评论", "全文", "收起", "取消"})
    # 动态媒体区 (均使用相对路径以兼容 find_child_elements；排除编辑页加号 plus/添加 与行图标，过滤左侧 x<70 头像)
    CL_PIC = (AppiumBy.XPATH, ".//XCUIElementTypeCollectionView[@visible='true']")
    RV_PIC = CL_PIC
    IV_MEDIA = (
        AppiumBy.XPATH,
        ".//XCUIElementTypeCollectionView//XCUIElementTypeImage"
        "[@name!='plus' and @label!='添加']"
        " | .//XCUIElementTypeImage[@name!='plus' and @label!='添加'"
        " and @name!='ic_moments_post_visible_to' and @name!='chevron.right' and number(@x) >= 70]",
    )
    IV_SINGLE_PIC = IV_MEDIA
    TV_TIME = (                                                                         # 动态发布时间 (按时间文案特征匹配，不依赖 StaticText 序号)
        AppiumBy.XPATH,
        "//XCUIElementTypeTable[@visible='true'][1]/XCUIElementTypeCell[@visible='true']"
        "/XCUIElementTypeStaticText[@visible='true'"
        " and (contains(@label, ':') or contains(@label, '前') or contains(@label, '刚刚') or contains(@label, '昨天'))]",
    )
    TV_DELETE = (                                                                       # 自己动态卡片上的删除按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label == '删除' AND visible == 1",
    )
    BOTTOM_TEXT = (                                                                     # 列表底部触底提示
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label CONTAINS '没有更多' OR label CONTAINS '到底了' OR label CONTAINS '已加载全部')",
    )

    # 发布页已选图片/视频九宫格区域 (已对照发表动态页真机 DOM 校准：node_22 CollectionView + node_26/node_29 plus 添加格)
    RV_MEDIA_ID = "rv_media"
    RV_MEDIA = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeCollectionView[`visible == 1`]")
    RV_PIC_LAST_VIDEO_GROUP = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell"
        "[$type == 'XCUIElementTypeImage' AND (name == 'plus' OR label == '添加') AND visible == 1$]",
    )
    IV_VIDEO = (
        AppiumBy.XPATH,
        ".//XCUIElementTypeButton[@visible='true' and (contains(@name, 'play') or contains(@name, 'video'))]"
        " | .//XCUIElementTypeImage[@visible='true' and (contains(@name, 'play') or contains(@name, 'video'))]",
    )
    IV_PLAY = IV_VIDEO

    # 全文展开 / 收起按钮 (已对照真机 DOM 校准；Predicate 自动兼容 find_child_elements)
    TV_EXPEND_ID = "tv_expand"
    TV_EXPAND = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label IN {'全文', '收起'} AND visible == 1",
    )
    TV_EXPAND_TEXT_XPATH = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label == '全文' AND visible == 1",
    )
    TV_SHRINK_TEXT_XPATH = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label == '收起' AND visible == 1",
    )

    # 点赞与评论操作按钮 (已对照真机 DOM 校准)
    TV_LIKE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label == '赞' AND visible == 1",
    )
    TV_COMMENT_ID = "tv_comment"
    TV_COMMENT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label == '评论' AND visible == 1",
    )

    # 点赞与评论区展示元素 (已对照真机 DOM 校准：点赞按钮位于互动区缩进 x=102 >= 90 且位于赞/评论行下方，不含 ' : ' 且排除操作按钮)
    FB_LIKE_USER = (
        AppiumBy.XPATH,
        ".//XCUIElementTypeButton[@label!='' and @label!='删除' and @label!='全文' and @label!='收起' and @label!='取消'"
        " and not(XCUIElementTypeStaticText) and number(@x) >= 90 and not(contains(@label, ' : '))]",
    )
    CL_LIKE_USER = FB_LIKE_USER
    IV_LIKE_USER = FB_LIKE_USER
    TV_LIKE_USERNAME = FB_LIKE_USER

    # 评论与回复评论条目 (已对照真机 DOM 校准：普通评论 "昵称 : 内容" 与回复评论 "A 回复 B : 内容" 均为 Cell 直接叶 Button，均含 ' : ')
    FB_COMMENT_USER = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell/XCUIElementTypeButton[`label CONTAINS ' : '`]",
    )
    CL_COMMENT_USER = FB_COMMENT_USER
    IV_COMMENT_USER = FB_COMMENT_USER
    RV_COMMENT_USER_ID = "rv_comment_user"
    RV_COMMENT_USER = FB_COMMENT_USER
    RV_COMMENT_DETAIL = FB_COMMENT_USER

    # 发送评论输入区 (已对照真机 DOM 校准：node_261 输入栏内含 TextView、表情 Button[1]、无名纸飞机发送 Button[2])
    ET_COMMENT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextView' AND visible == 1",
    )
    TV_SEND = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeTextView' AND visible == 1$]"
        "/XCUIElementTypeButton[`visible == 1`][2]",
    )

    # 收到点赞或评论的新消息提醒 Tip (已对照真机 DOM 校准：Table 头部 Other[name='N条新消息'] > StaticText[value/name='N条新消息'])
    FB_NEW_MESSAGE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeOther' AND (name CONTAINS '条新消息' OR label CONTAINS '条新消息')",
    )
    TV_NEW_MESSAGE_TEXT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '条新消息' OR label CONTAINS '条新消息')",
    )
    IV_NEW_MESSAGE_AVATAR = TV_NEW_MESSAGE_TEXT

    # =========================================================================
    # 3. 发布弹窗与发布编辑页 (拍照/相册底部弹窗与发表动态页均已对照真机 DOM 校准)
    # =========================================================================
    CL_SHOOTING = (                                                                     # 底部弹窗「拍摄」整行 Cell (node_23)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'拍摄', '拍照'} AND visible == 1$]",
    )
    TV_GALLERY = (                                                                      # 底部弹窗「从相册选择」整行 Cell (node_26)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'从相册选择', '从手机相册选择', '相册'} AND visible == 1$]",
    )
    ET_TEXT = (                                                                         # 发表动态正文输入框 (node_19 TextView)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextView' AND visible == 1",
    )

    # =========================================================================
    # 4. 可见范围与标签选择页 (发表动态页「谁可以看」行已对照真机 DOM 校准；二级可见范围/标签页待贴 XML 复核)
    # =========================================================================
    CL_VISIBLE_USER = (                                                                 # 「谁可以看」整行容器 (node_40)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText'"
        " AND (label == '谁可以看' OR label == '可见范围') AND visible == 1$][-1]",
    )
    CL_PUBLIC = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label == '公开' AND visible == 1$][-1]",
    )
    IV_PUBLIC_CHECK = CL_PUBLIC
    TV_PUBLIC_TITLE = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeStaticText' AND label == '公开' AND visible == 1")
    TV_PUBLIC_SUBTITLE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label == '公开' AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )

    CL_PRIVATE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label == '私密' AND visible == 1$][-1]",
    )
    IV_PRIVATE_CHECK = CL_PRIVATE
    TV_PRIVATE_TITLE = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeStaticText' AND label == '私密' AND visible == 1")
    TV_PRIVATE_SUBTITLE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label == '私密' AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )

    LL_PARTIAL_CONTAINER = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label == '部分可见' AND visible == 1$][-1]",
    )
    IV_PARTIAL_CHECK = LL_PARTIAL_CONTAINER
    TV_PARTIAL_TITLE = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeStaticText' AND label == '部分可见' AND visible == 1")
    CL_PARTIAL_SELECT_TAG = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '从标签选择' AND visible == 1",
    )
    TV_PARTIAL_TAG_TITLE = CL_PARTIAL_SELECT_TAG
    TV_PARTIAL_TAG_SUBTITLE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '从标签选择' AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )
    CL_PARTIAL_SELECT_FRIEND = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '从通讯录选择' AND visible == 1",
    )
    TV_PARTIAL_FRIEND_TITLE = CL_PARTIAL_SELECT_FRIEND
    TV_PARTIAL_FRIEND_SUBTITLE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '从通讯录选择' AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )

    LL_EXCLUDE_CONTAINER = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND label IN {'不给谁看', '排除可见'} AND visible == 1$][-1]",
    )
    IV_EXCLUDE_CHECK = LL_EXCLUDE_CONTAINER
    TV_EXCLUDE_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label IN {'不给谁看', '排除可见'} AND visible == 1",
    )
    CL_EXCLUDE_SELECT_TAG = CL_PARTIAL_SELECT_TAG
    TV_EXCLUDE_TAG_TITLE = TV_PARTIAL_TAG_TITLE
    TV_EXCLUDE_TAG_SUBTITLE = TV_PARTIAL_TAG_SUBTITLE
    CL_EXCLUDE_SELECT_FRIEND = CL_PARTIAL_SELECT_FRIEND
    TV_EXCLUDE_FRIEND_TITLE = TV_PARTIAL_FRIEND_TITLE
    TV_EXCLUDE_FRIEND_SUBTITLE = TV_PARTIAL_FRIEND_SUBTITLE

    # 标签选择页面
    ET_SEARCH = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    RV_TAGS = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable[`visible == 1`]")
    CB_SELECT = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeButton[`visible == 1`][1]")
    TV_TAG_NAME = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[`visible == 1`][1]")
    TV_TAG_FRIENDS = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[`visible == 1`][2]")
    IV_MORE = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeButton[`visible == 1`][-1]")

    TV_ADD = (AppiumBy.IOS_PREDICATE, "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '添加' AND visible == 1")
    TV_REMOVE = (AppiumBy.IOS_PREDICATE, "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '删除' AND visible == 1")

    TV_VISIBLE_TITLE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND (label CONTAINS '谁可以看' OR label CONTAINS '可见范围') AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    TV_VISIBLE_FRIENDS = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND (label CONTAINS '谁可以看' OR label CONTAINS '可见范围') AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )

    # 删除底部展开页面
    CL_REMOVE = TV_REMOVE
    IV_ARROW_UP = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeButton' AND name CONTAINS 'arrow' AND visible == 1")
    IV_SELECT_AVATAR = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeCollectionView[`visible == 1`]/**/XCUIElementTypeImage[`visible == 1`]")
    FB_REMOVE = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeButton' AND label CONTAINS '删除' AND visible == 1")
    CB_ALL_SELECT = (AppiumBy.IOS_PREDICATE, "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label == '全选' AND visible == 1")

    @classmethod
    def get_tag_item_by_text(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位 iOS 标签行容器"""
        safe_name = str(tag_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
            f"[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '{safe_name}'$]",
        )

    @classmethod
    def get_tag_friends_by_name(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位 iOS 该标签下的好友名称文本"""
        safe_name = str(tag_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
            f"[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '{safe_name}'$]"
            "/XCUIElementTypeStaticText[`visible == 1`][2]",
        )

    @classmethod
    def get_tag_name_text_by_name(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位 iOS 标签名称文本"""
        safe_name = str(tag_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type == 'XCUIElementTypeStaticText' AND label CONTAINS '{safe_name}' AND visible == 1",
        )

    @classmethod
    def get_tag_more_btn_by_name(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位 iOS 标签右侧更多/编辑按钮"""
        safe_name = str(tag_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
            f"[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '{safe_name}'$]"
            "/XCUIElementTypeButton[`visible == 1`][-1]",
        )
