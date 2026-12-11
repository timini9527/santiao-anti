# -*- coding: utf-8 -*-
"""
iOS 平台聊天文件选择器定位器 (XCUITest / WebDriverAgent 原生架构)
兼容 iOS 系统 UIDocumentPickerViewController（TODO: 需对照真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_ios import _ChatPanelLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatFileLocatorIos(_CommonLocatorIos):
    """iOS 平台聊天文件选择与搜索定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 聊天页“+”号面板入口
    FILE_BTN = _ChatPanelLocatorIos.BTN_FILE                                             # 文件入口按钮
    FILE_ROOT_ID = _ChatPanelLocatorIos.MORE_ACTION_ROOT_ID
    FILE_CONTENT_ID = _ChatPanelLocatorIos.MORE_ACTION_TEXT_ID
    FILE_ROOT = _ChatPanelLocatorIos.BTN_FILE                                            # 文件入口容器

    # 系统文件选择器顶部导航与搜索
    DOC_PACKAGE_ID = "com.apple.DocumentsApp"
    GOOGLE_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    COLOROS_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    OPLUS_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    DOC_OR_GOO = "//*[@name='{0}']"

    TOP_BAR_XPATH = "//XCUIElementTypeNavigationBar"
    DRAWER_MENU_BTN = (AppiumBy.ACCESSIBILITY_ID, "浏览")                                # 浏览/目录切换
    TOOLBAR_DIR_NAME = _CommonLocatorIos.TOP_TV_TITLE                                    # 当前目录标题
    SEARCH_BTN = (                                                                       # 搜索框/搜索按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeButton'} AND (name CONTAINS '搜索' OR name CONTAINS 'Search')",
    )
    MORE_OPTIONS_BTN = (                                                                 # 右上角更多按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '更多' OR name CONTAINS 'More')",
    )

    # 分类与目录入口
    DRAWER_MENU_FILE_ITEM = (                                                            # 菜单选项列表
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeCollectionView', 'XCUIElementTypeTable'} AND visible == 1",
    )
    CONTAINER_ROOTS_XPATH = "//XCUIElementTypeTable | //XCUIElementTypeCollectionView"
    CONTAINER_ROOTS = DRAWER_MENU_FILE_ITEM                                              # 根目录容器
    FOLDER_ICON = (                                                                      # 文件/目录图标
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell/XCUIElementTypeImage[1]",
    )
    TITLE_ID = "name"
    FOLDER_NAME = (                                                                      # 文件夹名称
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell/XCUIElementTypeStaticText[1]",
    )
    ALL_FILES_ENTRY = (                                                                  # 全部文件/我的 iPhone 入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeCell'} "
        "AND (name CONTAINS '我的 iPhone' OR name CONTAINS '浏览' OR name CONTAINS '全部文件')",
    )
    TAB_RECENT = (AppiumBy.ACCESSIBILITY_ID, "最近项目")                                 # 最近标签
    TAB_FILE = (AppiumBy.ACCESSIBILITY_ID, "浏览")                                       # 文件标签

    # 文件列表与视图控制
    BREADCRUMB_TEXT = _CommonLocatorIos.TOP_TV_TITLE                                     # 当前目录面包屑
    SEARCH_CHIP_GROUP_XPATH = "//XCUIElementTypeScrollView"
    SEARCH_CHIP_GROUP = (AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeScrollView'")   # 筛选标签容器
    SEARCH_CHIP = (                                                                      # 筛选芯片
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView/XCUIElementTypeButton",
    )
    HEADER_TITLE = _CommonLocatorIos.TOP_TV_TITLE                                        # 头部标题
    VIEW_SWITCH_BTN = MORE_OPTIONS_BTN                                                   # 视图切换按钮
    NETWORK_VIEW = (AppiumBy.ACCESSIBILITY_ID, "图标")                                   # 网格视图
    LIST_VIEW = (AppiumBy.ACCESSIBILITY_ID, "列表")                                      # 列表视图
    VIEW_NAME = VIEW_SWITCH_BTN                                                          # 视图名称

    DIR_LIST_XPATH = "//XCUIElementTypeCollectionView | //XCUIElementTypeTable"
    DIR_LIST = DRAWER_MENU_FILE_ITEM                                                     # 目录列表
    DIR_LIST_ITEM_XPATH = "//XCUIElementTypeCell[@visible='true']"
    DIR_LIST_ITEM = (                                                                    # 列表项
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCell' AND visible == 1",
    )
    DIR_NAME = FOLDER_NAME                                                               # 文件/目录名
    PREVIEW_ICON_XPATH = "//XCUIElementTypeCell/XCUIElementTypeImage[1]"
    PREVIEW_ICON = FOLDER_ICON                                                           # 预览图标
    LINE2_INFO = (                                                                       # 文件详细信息
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCell/XCUIElementTypeStaticText[2]",
    )
    METADATA_XPATH = "//XCUIElementTypeCell/XCUIElementTypeStaticText[2]"
    METADATA = LINE2_INFO                                                                # 文件元数据

    # 多选状态
    ACTION_MODE_CLOSE_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "取消")                       # 关闭多选按钮
    ACTION_BAR_TITLE = _CommonLocatorIos.TOP_TV_TITLE                                    # 多选标题
    ACTION_MENU_SELECT = (                                                               # 打开/完成按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'打开', '完成', '确定', '发送', 'Open'}",
    )
    ICON_CHECK = (                                                                       # 已选勾选图标
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND (name CONTAINS 'checkmark' OR name CONTAINS 'selected')",
    )

    # 搜索输入框
    SEARCH_INPUT = (                                                                     # 搜索输入框
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeSearchField' AND visible == 1",
    )

    @classmethod
    def get_recently_page_top_nav_bar(cls, title: str = "图片") -> Tuple[str, str]:
        """最近页面顶部导航分类标签定位。"""
        return (AppiumBy.ACCESSIBILITY_ID, str(title))

    @classmethod
    def get_file_by_name(cls, file_name: str) -> Tuple[str, str]:
        """根据完整或部分文件名定位 iOS 文件条目。"""
        safe = str(file_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeStaticText', 'XCUIElementTypeCell'}} "
            f"AND (name CONTAINS '{safe}' OR label CONTAINS '{safe}')",
        )
