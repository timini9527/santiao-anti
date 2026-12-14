# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台表情面板、表情商店与表情包管理定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查（TODO: 表情面板 Tab 栏及表情网格结构需对照鸿蒙真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_hos import _ChatLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatEmojiLocatorHos(_ChatLocatorHos):
    """鸿蒙 NEXT 平台表情面板与表情商店元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 顶部菜单 Tab 栏（兼容固定 Tab 的 Image 与已下载表情包 Tab 的 Stack 占位）
    EMOJI_TOP_MENU = (AppiumBy.XPATH, "//NavDestination//Scroll/Row")                               # 表情面板顶部 Tab 容器
    EMOJI_TOP_MENU_ITEM_ID = "__EmojiTabItem__"
    EMOJI_TOP_MENU_ITEM = (AppiumBy.XPATH, "//NavDestination//Scroll/Row/Column[@clickable='true']") # 顶部全部 Tab 项列表

    # 表情包商店 (Tab 0)
    EMOJI_STORE = (AppiumBy.XPATH, "(//NavDestination//Scroll/Row/Column[@clickable='true'])[1]")   # 表情商店入口
    TOP_IV_BACK_BTN = _CommonLocatorHos.TOP_IV_BACK_BTN                                  # 左上角返回按钮
    TOP_IV_ACTION_BTN = _CommonLocatorHos.TOP_IV_ACTION_BTN                              # 右上角设置按钮
    TOP_TV_TITLE = _CommonLocatorHos.TOP_TV_TITLE                                        # 表情包商店标题
    RANK_HOT = HosBy.text_contains("热门", comp_type="Text")                             # 热门排行
    EMOJI_PACKAGE_ID = "__EmojiPkgImg__"
    EMOJI_PACKAGE_IMG = (AppiumBy.XPATH, "//List/ListItem//Image[1]")                    # 表情包封面图
    EMOJI_NAME_ID = "__EmojiPkgName__"
    EMOJI_PACKAGE_NAME = (AppiumBy.XPATH, "//List/ListItem//Text[1]")                    # 表情包标题名
    EMOJI_PACKAGE_ROW = (AppiumBy.XPATH, "//List/ListItem")                              # 表情包单行容器
    EMOJI_PACKAGE_ADDED_ID = "__EmojiPkgAdded__"
    EMOJI_PACKAGE_ADDED = HosBy.type_text("Text", "已添加")                              # 已添加标识
    EMOJI_PACKAGE_ADDED_BY_NAME = (AppiumBy.XPATH, "//List/ListItem[.//Text[@text='已添加']]//Text[@text='已添加']")
    EMOJI_PACKAGE_NOT_ADDED_NAME = (AppiumBy.XPATH, "//List/ListItem[not(.//Text[@text='已添加'])]//Text[1]")
    EMOJI_ADD_OR_DEL_ID = "__EmojiAddOrDel__"
    EMOJI_ADD_OR_DEL_BTN = HosBy.text_regex("^(添加|已添加|移除)$", comp_type="Text")     # 添加/已添加/移除按钮
    EMOJI_SUB_NAME = (AppiumBy.XPATH, "//List/ListItem//Text[2]")                        # 表情包副标题
    EMOJI_PACKAGE_DETAIL_IMG_ID = "__EmojiDetailImg__"
    EMOJI_PACKAGE_DETAIL_IMG = (AppiumBy.XPATH, "//Grid/GridItem//Image")                # 详情页贴图
    EMOJI_PACKAGE_DETAIL_NAME_ID = "__EmojiDetailName__"
    EMOJI_PACKAGE_DETAIL_NAME = (AppiumBy.XPATH, "//NavDestination//Column/Text[1]")     # 详情页名称
    ADD_SUCCESS_TOAST = _CommonLocatorHos.TOAST_MSG                                      # 添加成功提示
    MY_EMOJI = HosBy.type_text("Text", "我的表情")                                       # 我的表情入口

    # 收藏表情包管理 (Tab 1)
    EMOJI_MANAGE = (AppiumBy.XPATH, "(//NavDestination//Scroll/Row/Column[@clickable='true'])[2]")  # 收藏表情 Tab
    COLLECT_EMOJI_ID = "__CollectEmoji__"
    COLLECT_EMOJI_PKG_ITEM = (AppiumBy.XPATH, "//Grid/GridItem//Image")                  # 收藏表情项
    COLLECT_RECYCLER = HosBy.type_only("Grid")                                           # 收藏表情列表框
    COLLECT_LIST_CONTAINER = HosBy.type_only("Grid")                                     # 收藏管理容器
    COLLECT_RIGHT_BTN = HosBy.text_regex("^(整理|完成|取消)$", comp_type="Text")          # 右上角整理/取消
    COLLECT_MOVE_BTN = HosBy.text_contains("移到", comp_type="Text")                     # 移到最前按钮
    COLLECT_DEL_BTN = HosBy.text_starts_with("删除", comp_type="Text")                   # 删除按钮
    COLLECT_DEL_CONFIRM_BTN = _CommonLocatorHos.DIALOG_CONFIRM_BTN                       # 二次删除确认
    COLLECT_DEL_CANCEL_BTN = _CommonLocatorHos.DIALOG_CANCEL_BTN                         # 二次删除取消

    # 基础小表情 (Tab 2)
    EMOJI_BTN_ID = (AppiumBy.XPATH, "(//NavDestination//Scroll/Row/Column[@clickable='true'])[3]")  # 基础小表情 Tab
    EMOJI_PANEL_CONTAINER = HosBy.type_only("Swiper")                                               # 表情面板主容器
    EMOJI_PANEL_OUT = EMOJI_PANEL_CONTAINER                                                         # 外部框
    EMOJI_PANEL_IN = (AppiumBy.XPATH, "//Swiper//Scroll")                                           # 内部滚动框（隔离顶部 Tab Scroll）
    EMOJI_ID = "__EmojiItem__"
    EMOJI_ITEM = (AppiumBy.XPATH, "//Swiper//Grid/GridItem")                                        # 单个表情/贴图项（兼容贴图 Stack 占位与基础表情 Image）
    EMOJI_RECENT_ID = "__HistoryEmojis__"
    EMOJI_RECENT = (AppiumBy.XPATH, "//Text[@text='最近使用']/following-sibling::Grid[1]")          # 最近使用框
    EMOJI_RECENT_ITEM_IN = (AppiumBy.XPATH, "//Text[@text='最近使用']/following-sibling::Grid[1]/GridItem/Image")
    EMOJI_RECENT_ITEM_OUT = (AppiumBy.XPATH, "//Text[@text='最近使用']/following-sibling::Grid[1]/GridItem")
    EMOJI_ALL_ID = "__AllEmojis__"
    EMOJI_ALL = (AppiumBy.XPATH, "//Text[@text='所有表情']/following-sibling::Grid[1]")             # 所有表情框
    EMOJI_ALL_ITEM_OUT = (AppiumBy.XPATH, "//Text[@text='所有表情']/following-sibling::Grid[1]/GridItem")
    EMOJI_ALL_FIRST_ITEM_OUT = (AppiumBy.XPATH, "(//Text[@text='所有表情']/following-sibling::Grid[1]/GridItem)[1]")
    EMOJI_ALL_ITEM_IN = (AppiumBy.XPATH, "//Text[@text='所有表情']/following-sibling::Grid[1]/GridItem/Image")
    EMOJI_PANEL_OUT_FRAME = EMOJI_ALL_ITEM_OUT
    EMOJI_DEL_BTN = (AppiumBy.XPATH, "//Swiper/Stack/Row[@clickable='true']")                       # 悬浮删除表情按钮

    # 已下载表情包
    EMOJI_PACKAGE_ITEM = EMOJI_TOP_MENU_ITEM                                             # 顶部所有表情包 Tab
    EMOJI_PACKAGE_TITLE = (AppiumBy.XPATH, "//Swiper//Column/Text[1]")                   # 表情包标题
    EMOJI_PACKAGE_CONTAINER = HosBy.type_only("Grid")                                    # 表情包贴图容器

    # 聊天消息列表中的大表情包（独立于普通图片 __Common__/Stack/Image 与头像双层 Stack，兼容收发双侧）
    EMOJI_PACKAGE_MSG_ID = "__EmojiPackageBubble__"
    CHAT_EMOJI_PACKAGE = (                                                                          # 表情包气泡列表
        AppiumBy.XPATH,
        "//ListItem/Column/Column/Row[./Stack//Image]/Column//Stack[@clickable='true']/Stack/Stack/__Common__/Image",
    )
    CHAT_EMOJI_LAST_PACKAGE = (                                                                     # 最后一条表情包气泡
        AppiumBy.XPATH,
        f"({CHAT_EMOJI_PACKAGE[1]})[last()]",
    )

    # 常量区
    _FIXED_TAB_COUNT = 3
    _SLIDE_TRIGGER_INDEX = 4
    _MAX_STALE_RETRIES = 2
