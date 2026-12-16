# -*- coding: utf-8 -*-
"""
iOS 平台表情面板、表情搜索、表情商店、详情页与表情包管理定位器 (XCUITest / WebDriverAgent 原生架构，全链路页面已对照真机 DOM 校准)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_ios import _ChatLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatEmojiLocatorIos(_ChatLocatorIos):
    """iOS 平台表情面板与表情商店元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 顶部菜单 Tab 栏 (node_219: CollectionView -> Cell -> Other -> Other -> Image)
    EMOJI_TOP_MENU = (                                                                   # 顶部 Tab 容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]",
    )
    EMOJI_TOP_MENU_ITEM_ID = "emoji_tab_image"
    EMOJI_TOP_MENU_ITEM = (                                                              # 顶部 Tab 项列表 (3 个固定入口 + 已下载表情包)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`]",
    )

    # 表情包商店/搜索 (Tab 0: ic_emoticon_search；新版点击后先弹出表情搜索半屏页)
    EMOJI_STORE = (AppiumBy.ACCESSIBILITY_ID, "ic_emoticon_search")                      # 表情商店/搜索入口
    # 新版表情搜索半屏页 (node_267 为最内层半屏容器)
    _SEARCH_SHEET_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND name == '表情搜索' AND visible == 1$][-1]"
    )
    EMOJI_SEARCH_SHEET = (AppiumBy.IOS_CLASS_CHAIN, _SEARCH_SHEET_CHAIN)                 # 表情搜索半屏容器
    EMOJI_SEARCH_CLOSE = (AppiumBy.ACCESSIBILITY_ID, "ic collapse input")                # 关闭表情搜索按钮 (左上角收起箭头)
    EMOJI_SEARCH_TITLE = (AppiumBy.ACCESSIBILITY_ID, "表情搜索")                         # 表情搜索标题
    EMOJI_SEARCH_INPUT = (                                                               # 表情搜索输入框
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )
    EMOJI_SEARCH_STORE_BTN = (                                                           # 右侧表情商店入口按钮 (排除左上角关闭按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEARCH_SHEET_CHAIN}/XCUIElementTypeButton[`visible == 1 AND name != 'ic collapse input'`]",
    )
    EMOJI_SEARCH_CONTENT = (                                                             # 表情搜索结果内容区
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEARCH_SHEET_CHAIN}/XCUIElementTypeCollectionView[`visible == 1`]",
    )
    EMOJI_SEARCH_RESULT_ITEM = (                                                         # 表情搜索结果贴图项 (3 列网格 Cell)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEARCH_SHEET_CHAIN}/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    TOP_IV_BACK_BTN = (                                                                  # 左上角返回按钮 (原生导航栏首按钮，隔离后台隐藏页)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][1]",
    )
    TOP_IV_ACTION_BTN = (                                                                # 右上角设置按钮 (原生导航栏末按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][-1]",
    )
    TOP_TV_TITLE = (                                                                     # 表情包商店/子页标题
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    RANK_HOT = (AppiumBy.ACCESSIBILITY_ID, "热门排行")                                   # 热门排行标题 (node_272)
    EMOJI_PACKAGE_ID = "emoji_img"
    EMOJI_PACKAGE_IMG = (                                                                # 商店 3 列网格卡片封面图 (排除已添加角标图标)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1 AND name != 'ic_emoticons_store_added'`]",
    )
    EMOJI_NAME_ID = "emoji_name"
    EMOJI_PACKAGE_NAME = (                                                               # 表情包标题名 (兼容 find_child_elements 行内子查找与卡片标题)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND visible == 1",
    )
    EMOJI_PACKAGE_ROW = (                                                                # 表情包单行容器 (我的表情管理设置页)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    EMOJI_PACKAGE_ADDED_ID = "ic_emoticons_store_added"
    EMOJI_PACKAGE_ADDED = (AppiumBy.ACCESSIBILITY_ID, "ic_emoticons_store_added")        # 已添加角标图标 (node_322)
    EMOJI_PACKAGE_ADDED_BY_NAME = (                                                      # 含可见标题卡片中的已添加角标
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND visible == 1$]"
        "/XCUIElementTypeImage[`name == 'ic_emoticons_store_added' AND visible == 1`]",
    )
    EMOJI_PACKAGE_NOT_ADDED_NAME = (                                                     # 商店未添加且标题在屏内的表情包名称 (过滤已添加角标及底边不可见行)
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell[@visible='true']"
        "[not(.//XCUIElementTypeImage[@name='ic_emoticons_store_added'])]"
        "/XCUIElementTypeOther/XCUIElementTypeStaticText[@visible='true'][1]",
    )
    EMOJI_ADD_OR_DEL_ID = "edit_to"
    _DETAIL_HEADER_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND visible == 1 "
        "AND name IN {'添加', '已添加', '移除', '删除'}$][-1]"
    )
    EMOJI_ADD_OR_DEL_BTN = (                                                             # 添加/已添加/移除按钮 (仅命中 Button，排除内部同名 StaticText 重复)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND visible == 1 AND name IN {'添加', '已添加', '移除', '删除'}",
    )
    EMOJI_SUB_NAME = (                                                                   # 表情包详情页副标题/简介 (头部容器第 2 个可见文本)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_DETAIL_HEADER_CHAIN}/XCUIElementTypeStaticText[`visible == 1`][2]",
    )
    EMOJI_PACKAGE_DETAIL_IMG_ID = "emoji_detail_img"
    EMOJI_PACKAGE_DETAIL_IMG = (                                                         # 详情页 4 列网格贴图 (CollectionView -> Cell -> Other -> Image)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1`]",
    )
    EMOJI_PACKAGE_DETAIL_NAME_ID = "emoji_detail_name"
    EMOJI_PACKAGE_DETAIL_NAME = (                                                        # 详情页 4 列网格贴图名称 (与贴图一一对应，隔离头部标题与简介)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeOther/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    ADD_SUCCESS_TOAST = _CommonLocatorIos.TOAST_MSG                                      # 添加成功提示
    MY_EMOJI = (                                                                         # 我的表情标题 (限定 StaticText，避免与 NavigationBar 同名歧义)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '我的表情' AND visible == 1",
    )
    MY_EMOJI_CUSTOMIZE_ENTRY = (                                                         # 我的表情页-添加的单个表情入口按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '添加的单个表情' AND visible == 1",
    )

    # 表情隐私设置页 (我的表情 -> 隐私设置)
    EMOJI_PRIVACY_ENTRY = (                                                              # 我的表情页-隐私设置入口按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '隐私设置' AND visible == 1",
    )
    EMOJI_PRIVACY_TITLE = (                                                              # 隐私设置页标题 (限定 StaticText，隔离同名 NavigationBar)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '隐私设置' AND visible == 1",
    )
    EMOJI_PRIVACY_TIP = (                                                                # 隐私设置说明文案
        AppiumBy.ACCESSIBILITY_ID,
        "关闭后，输入文字时仅展示已下载/收藏的表情",
    )
    EMOJI_PRIVACY_RECOMMEND_BTN = (                                                      # 输入文字时推荐未添加表情开关行按钮 (隔离内部同名 StaticText)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '输入文字时推荐未添加表情' AND visible == 1",
    )

    # 收藏表情包管理 (Tab 1: ic_emoticons_customize；node_246 ScrollView -> node_247 CollectionView -> Cell[0]=ic_sticker_favorite_add_btn, Cell[1+]=自定义表情)
    EMOJI_MANAGE = (AppiumBy.ACCESSIBILITY_ID, "ic_emoticons_customize")                 # 收藏表情 Tab
    COLLECT_EMOJI_ID = "collect_image"
    COLLECT_EMOJI_PKG_ITEM = (                                                           # 收藏表情格子 Cell (index 0 为添加/管理入口，index 1+ 为已添加表情；兼容底部面板与独立管理页)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]/XCUIElementTypeCell[`visible == 1`]",
    )
    COLLECT_RECYCLER = (                                                                 # 底部收藏表情列表容器 (限定在分页 ScrollView 内，隔离顶部 Tab 栏)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/XCUIElementTypeCollectionView[`visible == 1`][-1]",
    )
    COLLECT_LIST_CONTAINER = (                                                           # 独立收藏管理页列表容器 (node_277 全屏 CollectionView，无外层分页 ScrollView)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]",
    )
    COLLECT_RIGHT_BTN = (                                                                # 右上角整理/完成/取消 (node_272，限定 visible 隔离后台页)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND visible == 1 AND name IN {'整理', '完成', '取消'}",
    )
    COLLECT_MOVE_BTN = (                                                                 # 移到最前按钮 (限定 visible 隔离后台页)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND visible == 1 AND name CONTAINS '移到'",
    )
    COLLECT_DEL_BTN = (                                                                  # 删除按钮 (限定 visible，防止命中后台「我的表情」页删除按钮)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND visible == 1 AND name BEGINSWITH '删除'",
    )
    COLLECT_DEL_CONFIRM_BTN = _CommonLocatorIos.DIALOG_CONFIRM_BTN                       # 二次删除确认
    COLLECT_DEL_CANCEL_BTN = _CommonLocatorIos.DIALOG_CANCEL_BTN                         # 二次删除取消

    # 基础小表情 (Tab 2: ic_emoticons；内容网格为 ScrollView -> CollectionView -> Cell -> Other -> Image)
    EMOJI_BTN_ID = (AppiumBy.ACCESSIBILITY_ID, "ic_emoticons")                           # 基础小表情 Tab
    EMOJI_PANEL_CONTAINER = (                                                            # 表情面板主容器 (限定在分页 ScrollView 内，隔离顶部 Tab 栏)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/XCUIElementTypeCollectionView[`visible == 1`][-1]",
    )
    EMOJI_PANEL_OUT = EMOJI_PANEL_CONTAINER
    EMOJI_PANEL_IN = EMOJI_PANEL_CONTAINER
    EMOJI_ID = "iv_emoji"
    EMOJI_ITEM = (                                                                       # 单个表情/贴图图标 (去掉外层冗余 visible 与 [-1]，仅终节点判可见，隔离屏外相邻 Tab 并提速)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView/XCUIElementTypeCollectionView"
        "/XCUIElementTypeCell/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1`]",
    )
    EMOJI_RECENT_ID = "history_emojis"
    EMOJI_RECENT = (AppiumBy.ACCESSIBILITY_ID, "最近使用")
    EMOJI_RECENT_ITEM_IN = EMOJI_ITEM
    EMOJI_RECENT_ITEM_OUT = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/XCUIElementTypeCollectionView[`visible == 1`][-1]"
        "/XCUIElementTypeCell[`visible == 1`]",
    )
    EMOJI_ALL_ID = "all_emojis"
    EMOJI_ALL = EMOJI_PANEL_CONTAINER
    EMOJI_ALL_ITEM_OUT = EMOJI_RECENT_ITEM_OUT
    EMOJI_ALL_FIRST_ITEM_OUT = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/XCUIElementTypeCollectionView[`visible == 1`][-1]"
        "/XCUIElementTypeCell[`visible == 1`][1]",
    )
    EMOJI_ALL_ITEM_IN = EMOJI_ITEM
    EMOJI_PANEL_OUT_FRAME = EMOJI_ALL_ITEM_OUT
    EMOJI_DEL_BTN = (AppiumBy.ACCESSIBILITY_ID, "delete face")                           # 删除表情按钮 (真实 DOM 精确 ID)

    # 已下载表情包
    EMOJI_PACKAGE_ITEM = EMOJI_TOP_MENU_ITEM                                             # 顶部所有表情包 Tab
    EMOJI_PACKAGE_TITLE = (                                                              # 表情包分组标题 (仅在最终 StaticText 判可见，自动屏蔽屏外相邻 Tab 缓存并提速)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView/**/XCUIElementTypeStaticText[`visible == 1 AND name != ''`][1]",
    )
    EMOJI_PACKAGE_CONTAINER = EMOJI_PANEL_CONTAINER                                      # 表情包贴图容器

    # 聊天消息列表中的大表情包（与图片共用气泡结构；iOS 倒序列表 Cell[1] 即最新一条，直达 Other/Other/Image 免扫全表）
    EMOJI_PACKAGE_MSG_ID = _ChatLocatorIos.IMAGE_ID
    CHAT_EMOJI_PACKAGE = _ChatLocatorIos.IMAGE_ITEM                                      # 表情包气泡列表
    CHAT_EMOJI_LAST_PACKAGE = (                                                          # 最后一条表情包气泡 (锁定最新行 Cell[1]，精准命中大表情 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][-1]/XCUIElementTypeCell[1]"
        "/XCUIElementTypeOther/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1`]",
    )

    # 常量区
    _FIXED_TAB_COUNT = 3
    _SLIDE_TRIGGER_INDEX = 4
    _MAX_STALE_RETRIES = 2
