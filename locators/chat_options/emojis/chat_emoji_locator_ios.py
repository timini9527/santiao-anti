# -*- coding: utf-8 -*-
"""
iOS 平台表情面板、表情商店与表情包管理定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（TODO: 需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_ios import _ChatLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatEmojiLocatorIos(_ChatLocatorIos):
    """iOS 平台表情面板与表情商店元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 顶部菜单 Tab 栏
    EMOJI_TOP_MENU = (                                                                   # 顶部 Tab 容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]",
    )
    EMOJI_TOP_MENU_ITEM_ID = "emoji_tab_image"
    EMOJI_TOP_MENU_ITEM = (                                                              # 顶部 Tab 项列表
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]/XCUIElementTypeCell",
    )

    # 表情包商店 (Tab 0)
    EMOJI_STORE = (                                                                      # 表情商店入口
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]/XCUIElementTypeCell[1]",
    )
    TOP_IV_BACK_BTN = _CommonLocatorIos.TOP_IV_BACK_BTN                                  # 左上角返回按钮
    TOP_IV_ACTION_BTN = _CommonLocatorIos.TOP_IV_ACTION_BTN                              # 右上角设置按钮
    TOP_TV_TITLE = _CommonLocatorIos.TOP_TV_TITLE                                        # 表情包商店标题
    RANK_HOT = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeStaticText' AND name CONTAINS '热门'")
    EMOJI_PACKAGE_ID = "emoji_img"
    EMOJI_PACKAGE_IMG = (                                                                # 表情包封面图
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeImage[1]",
    )
    EMOJI_NAME_ID = "emoji_name"
    EMOJI_PACKAGE_NAME = (                                                               # 表情包标题名
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[1]",
    )
    EMOJI_PACKAGE_ROW = (                                                                # 表情包单行容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell",
    )
    EMOJI_PACKAGE_ADDED_ID = "已添加"
    EMOJI_PACKAGE_ADDED = (AppiumBy.ACCESSIBILITY_ID, "已添加")                           # 已添加标识
    EMOJI_PACKAGE_ADDED_BY_NAME = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@name='已添加'] or .//XCUIElementTypeButton[@name='已添加']]"
        "//*[@name='已添加']",
    )
    EMOJI_PACKAGE_NOT_ADDED_NAME = (
        AppiumBy.XPATH,
        "//XCUIElementTypeTable[@visible='true']/XCUIElementTypeCell"
        "[not(.//*[@name='已添加'])]/XCUIElementTypeStaticText[1]",
    )
    EMOJI_ADD_OR_DEL_ID = "edit_to"
    EMOJI_ADD_OR_DEL_BTN = (                                                             # 添加/已添加/移除按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name IN {'添加', '已添加', '移除'}",
    )
    EMOJI_SUB_NAME = (                                                                   # 表情包副标题
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[2]",
    )
    EMOJI_PACKAGE_DETAIL_IMG_ID = "emoji_detail_img"
    EMOJI_PACKAGE_DETAIL_IMG = (                                                         # 详情页贴图
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeImage",
    )
    EMOJI_PACKAGE_DETAIL_NAME_ID = "emoji_detail_name"
    EMOJI_PACKAGE_DETAIL_NAME = (                                                        # 详情页名称
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    ADD_SUCCESS_TOAST = _CommonLocatorIos.TOAST_MSG                                      # 添加成功提示
    MY_EMOJI = (AppiumBy.ACCESSIBILITY_ID, "我的表情")                                   # 我的表情入口

    # 收藏表情包管理 (Tab 1)
    EMOJI_MANAGE = (                                                                     # 收藏表情 Tab
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]/XCUIElementTypeCell[2]",
    )
    COLLECT_EMOJI_ID = "collect_image"
    COLLECT_EMOJI_PKG_ITEM = (                                                           # 收藏表情项
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]/XCUIElementTypeCell/XCUIElementTypeImage",
    )
    COLLECT_RECYCLER = (                                                                 # 收藏表情列表框
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]",
    )
    COLLECT_LIST_CONTAINER = COLLECT_RECYCLER                                            # 收藏管理容器
    COLLECT_RIGHT_BTN = (                                                                # 右上角整理/取消
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'整理', '完成', '取消'}",
    )
    COLLECT_MOVE_BTN = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeButton' AND name CONTAINS '移到'")
    COLLECT_DEL_BTN = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeButton' AND name BEGINSWITH '删除'")
    COLLECT_DEL_CONFIRM_BTN = _CommonLocatorIos.DIALOG_CONFIRM_BTN                       # 二次删除确认
    COLLECT_DEL_CANCEL_BTN = _CommonLocatorIos.DIALOG_CANCEL_BTN                         # 二次删除取消

    # 基础小表情 (Tab 2)
    EMOJI_BTN_ID = (                                                                     # 基础小表情 Tab
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][1]/XCUIElementTypeCell[3]",
    )
    EMOJI_PANEL_CONTAINER = (                                                            # 表情面板主容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]",
    )
    EMOJI_PANEL_OUT = EMOJI_PANEL_CONTAINER
    EMOJI_PANEL_IN = EMOJI_PANEL_CONTAINER
    EMOJI_ID = "iv_emoji"
    EMOJI_ITEM = (                                                                       # 单个表情图标
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]/XCUIElementTypeCell/XCUIElementTypeImage",
    )
    EMOJI_RECENT_ID = "history_emojis"
    EMOJI_RECENT = (AppiumBy.ACCESSIBILITY_ID, "最近使用")
    EMOJI_RECENT_ITEM_IN = EMOJI_ITEM
    EMOJI_RECENT_ITEM_OUT = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]/XCUIElementTypeCell",
    )
    EMOJI_ALL_ID = "all_emojis"
    EMOJI_ALL = EMOJI_PANEL_CONTAINER
    EMOJI_ALL_ITEM_OUT = EMOJI_RECENT_ITEM_OUT
    EMOJI_ALL_FIRST_ITEM_OUT = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]/XCUIElementTypeCell[1]",
    )
    EMOJI_ALL_ITEM_IN = EMOJI_ITEM
    EMOJI_PANEL_OUT_FRAME = EMOJI_ALL_ITEM_OUT
    EMOJI_DEL_BTN = (                                                                    # 删除表情按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS 'delete' OR name CONTAINS '删除')",
    )

    # 已下载表情包
    EMOJI_PACKAGE_ITEM = EMOJI_TOP_MENU_ITEM                                             # 顶部所有表情包 Tab
    EMOJI_PACKAGE_TITLE = (                                                              # 表情包标题
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`][-1]/XCUIElementTypeStaticText[1]",
    )
    EMOJI_PACKAGE_CONTAINER = EMOJI_PANEL_CONTAINER                                      # 表情包贴图容器

    # 聊天消息列表中的大表情包（与图片共用气泡定位）
    EMOJI_PACKAGE_MSG_ID = _ChatLocatorIos.IMAGE_ID
    CHAT_EMOJI_PACKAGE = _ChatLocatorIos.IMAGE_ITEM                                      # 表情包气泡列表
    CHAT_EMOJI_LAST_PACKAGE = (                                                          # 最后一条表情包气泡
        AppiumBy.XPATH,
        f"({_ChatLocatorIos.IMAGE_ITEM[1]})[last()]",
    )

    # 常量区
    _FIXED_TAB_COUNT = 3
    _SLIDE_TRIGGER_INDEX = 4
    _MAX_STALE_RETRIES = 2
