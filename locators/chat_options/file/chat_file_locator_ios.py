# -*- coding: utf-8 -*-
"""
iOS 平台聊天文件选择器定位器 (XCUITest / WebDriverAgent 原生架构)
已对照真机 UIDocumentPickerViewController（Browse View (Picker)）DOM 校准。
"""
import os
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

    # 系统文件选择器顶部导航与搜索（FullDocumentManagerViewControllerNavigationBar）
    DOC_PACKAGE_ID = "com.apple.DocumentsApp"
    GOOGLE_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    COLOROS_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    OPLUS_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    DOC_OR_GOO = "//*[@name='{0}']"

    TOP_BAR_XPATH = "//XCUIElementTypeNavigationBar[@name='FullDocumentManagerViewControllerNavigationBar' and @visible='true']"
    NAV_BACK_BTN = (                                                                     # 顶栏返回上一级目录按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == 'DOC.navBarButton.backInHistory' AND visible == 1",
    )
    DRAWER_MENU_BTN = (                                                                  # 底部“浏览”标签入口
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '浏览' AND visible == 1",
    )
    TOOLBAR_DIR_NAME = (                                                                 # 顶栏当前目录标题按钮（如“Edge, 操作菜单”）
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`name == 'FullDocumentManagerViewControllerNavigationBar' AND visible == 1`]"
        "/XCUIElementTypeButton[`name CONTAINS '操作菜单' AND visible == 1`]",
    )
    SEARCH_BTN = (                                                                       # 顶栏系统搜索栏（UIDocumentPicker 直接展示 SearchField）
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeSearchField' AND (name == '搜索' OR label == '搜索' OR name == 'Search') AND visible == 1",
    )
    MORE_OPTIONS_BTN = (                                                                 # 右上角更多按钮（name=TopOverflowBarButtonItem, label=更多）
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name == 'TopOverflowBarButtonItem' OR label == '更多' OR label == 'More') AND visible == 1",
    )

    # 文件列表容器与条目（CollectionView[name='File View'] 下每个 Cell 直接承载 name/label，无子 StaticText/Image）
    DIR_LIST_XPATH = "//XCUIElementTypeCollectionView[@name='File View' and @visible='true']"
    DIR_LIST = (                                                                         # 文件网格/列表容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCollectionView' AND name == 'File View' AND visible == 1",
    )
    DIR_LIST_ITEM_XPATH = "//XCUIElementTypeCollectionView[@name='File View' and @visible='true']/XCUIElementTypeCell[@visible='true']"
    DIR_LIST_ITEM = (                                                                    # 文件/目录条目 Cell
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`name == 'File View' AND visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    DRAWER_MENU_FILE_ITEM = DIR_LIST                                                     # 菜单选项列表
    CONTAINER_ROOTS_XPATH = DIR_LIST_XPATH
    CONTAINER_ROOTS = DIR_LIST                                                           # 根目录容器
    TITLE_ID = "name"
    DIR_NAME = DIR_LIST_ITEM                                                             # 文件/目录名称节点（信息直接在 Cell 的 name/label 上）
    FOLDER_NAME = DIR_LIST_ITEM                                                          # 文件夹名称节点
    FOLDER_ICON = DIR_LIST_ITEM                                                          # 文件/目录图标节点（无独立 Image 子节点）
    PREVIEW_ICON_XPATH = DIR_LIST_ITEM_XPATH
    PREVIEW_ICON = DIR_LIST_ITEM                                                         # 预览图标节点
    LINE2_INFO = DIR_LIST_ITEM                                                           # 文件详细信息（label 含日期与大小）
    METADATA_XPATH = DIR_LIST_ITEM_XPATH
    METADATA = DIR_LIST_ITEM                                                             # 文件元数据

    # 分类与底部标签页（DOC.browsingModeTabBar）
    ALL_FILES_ENTRY = (                                                                  # 我的iPhone / 浏览入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeCell', 'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} "
        "AND (name CONTAINS '我的iPhone' OR name CONTAINS '我的 iPhone' OR name == '浏览') AND visible == 1",
    )
    TAB_RECENT = (                                                                       # 底部“最近项目”标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '最近项目' AND visible == 1",
    )
    TAB_SHARED = (                                                                       # 底部“共享”标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '共享' AND visible == 1",
    )
    TAB_FILE = DRAWER_MENU_BTN                                                           # 底部“浏览”标签

    # 视图控制与面包屑
    BREADCRUMB_TEXT = TOOLBAR_DIR_NAME                                                   # 当前目录面包屑
    SEARCH_CHIP_GROUP_XPATH = "//XCUIElementTypeScrollView[@visible='true']"
    SEARCH_CHIP_GROUP = (                                                                # 筛选标签容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeScrollView' AND visible == 1",
    )
    SEARCH_CHIP = (                                                                      # 筛选芯片
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/XCUIElementTypeButton[`visible == 1`]",
    )
    HEADER_TITLE = TOOLBAR_DIR_NAME                                                      # 头部标题
    VIEW_SWITCH_BTN = MORE_OPTIONS_BTN                                                   # 视图切换入口（更多菜单）
    NETWORK_VIEW = (                                                                     # 图标/网格视图
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeCell'} AND (name == '图标' OR label == '图标') AND visible == 1",
    )
    LIST_VIEW = (                                                                        # 列表视图
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeCell'} AND (name == '列表' OR label == '列表') AND visible == 1",
    )
    VIEW_NAME = VIEW_SWITCH_BTN                                                          # 视图名称

    # 取消 / 确认与多选状态（显式限定 Button + visible，避开隐藏的 Other[name='取消']）
    ACTION_MODE_CLOSE_BUTTON = (                                                         # 顶栏“取消”按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name == '取消' OR label == '取消') AND visible == 1",
    )
    ACTION_BAR_TITLE = TOOLBAR_DIR_NAME                                                  # 顶栏标题
    ACTION_MENU_SELECT = (                                                               # 打开/完成确认按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'打开', '完成', '确定', '发送', 'Open'} AND visible == 1",
    )
    ICON_CHECK = (                                                                       # 已选勾选图标
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND (name CONTAINS 'checkmark' OR name CONTAINS 'selected') AND visible == 1",
    )

    # 搜索输入框
    SEARCH_INPUT = (                                                                     # 搜索输入框
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeSearchField' AND visible == 1",
    )

    @classmethod
    def get_recently_page_top_nav_bar(cls, title: str = "图片") -> Tuple[str, str]:
        """底部标签或目录分类入口定位。"""
        safe = str(title).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeButton', 'XCUIElementTypeCell', 'XCUIElementTypeStaticText'}} "
            f"AND (name == '{safe}' OR label == '{safe}') AND visible == 1",
        )

    @classmethod
    def get_file_by_name(cls, file_name: str) -> Tuple[str, str]:
        """
        根据完整或部分文件名定位 iOS File View 中的文件条目。
        兼容 UIDocumentPicker 将 `IMG_0075.MOV` 展示为 `name="IMG_0075, MOV"` 的逗号分隔格式，并排除同名文件夹。
        """
        raw = str(file_name).strip()
        stem, ext = os.path.splitext(raw)
        safe_full = raw.replace("'", "\\'")
        if ext and stem:
            safe_stem = stem.replace("'", "\\'")
            predicate = (
                f"visible == 1 AND NOT name ENDSWITH ', Folder' AND NOT name ENDSWITH ', 文件夹' AND ("
                f"name == '{safe_full}' OR name BEGINSWITH[c] '{safe_full},' "
                f"OR name BEGINSWITH[c] '{safe_stem}, ')"
            )
        else:
            predicate = (
                f"visible == 1 AND (name CONTAINS[c] '{safe_full}' OR label CONTAINS[c] '{safe_full}')"
            )
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeCollectionView[`name == 'File View' AND visible == 1`]"
            f"/XCUIElementTypeCell[`{predicate}`]",
        )
