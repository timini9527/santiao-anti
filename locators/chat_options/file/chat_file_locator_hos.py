# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天文件选择器定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查（TODO: 系统 FilePicker 组件树需对照鸿蒙真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_hos import _ChatPanelLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatFileLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台聊天文件选择与搜索定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 聊天页“+”号面板入口
    FILE_BTN = _ChatPanelLocatorHos.BTN_FILE                                             # 文件入口按钮
    FILE_ROOT_ID = _ChatPanelLocatorHos.MORE_ACTION_ROOT_ID
    FILE_CONTENT_ID = _ChatPanelLocatorHos.MORE_ACTION_TEXT_ID
    FILE_ROOT = _ChatPanelLocatorHos.BTN_FILE                                            # 文件入口容器

    # 系统文件选择器顶部导航与搜索
    DOC_PACKAGE_ID = "com.ohos.filepicker"
    GOOGLE_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    COLOROS_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    OPLUS_DOC_PACKAGE_ID = DOC_PACKAGE_ID
    DOC_OR_GOO = "//*[@id='{0}']"

    TOP_BAR_XPATH = "//NavDestination//Row[1]"
    DRAWER_MENU_BTN = HosBy.text_regex("^(浏览|根目录|目录)$", comp_type="Text")           # 目录切换按钮
    TOOLBAR_DIR_NAME = _CommonLocatorHos.TOP_TV_TITLE                                    # 当前目录标题
    SEARCH_BTN = HosBy.id_only("top_search")                                             # 搜索入口外层可点击容器（内部 Search 为 disabled）
    MORE_OPTIONS_BTN = _CommonLocatorHos.RIGHT_TOP_BUTTON_ID                             # 右上角更多按钮

    # 分类与抽屉目录入口
    DRAWER_MENU_FILE_ITEM = HosBy.type_only("List")                                      # 菜单选项容器
    CONTAINER_ROOTS_XPATH = "//List"
    CONTAINER_ROOTS = HosBy.type_only("List")                                            # 根目录容器
    FOLDER_ICON = (AppiumBy.XPATH, "//ListItem//Image[1]")                               # 文件夹/文件图标
    TITLE_ID = "title"
    FOLDER_NAME = (AppiumBy.XPATH, "//ListItem//Text[1]")                                # 文件夹名称
    ALL_FILES_ENTRY = HosBy.text_regex("^(全部文件|内部存储|我的手机|浏览)$", comp_type="Text")  # 全部文件入口
    TAB_RECENT = HosBy.type_text("Text", "最近")                                         # 最近标签
    TAB_FILE = HosBy.type_text("Text", "文件")                                           # 文件标签

    # 文件列表与视图控制
    BREADCRUMB_TEXT = (AppiumBy.XPATH, "//NavDestination//Row//Text[1]")                 # 面包屑目录名
    SEARCH_CHIP_GROUP_XPATH = "//Row"
    SEARCH_CHIP_GROUP = (AppiumBy.XPATH, "//Scroll/Row")                                 # 筛选标签容器
    SEARCH_CHIP = (AppiumBy.XPATH, "//Scroll/Row//Text")                                 # 筛选芯片
    HEADER_TITLE = _CommonLocatorHos.TOP_TV_TITLE                                        # 头部标题
    VIEW_SWITCH_BTN = HosBy.text_regex("^(列表视图|网格视图|视图)$", comp_type="Text")    # 视图切换按钮
    NETWORK_VIEW = HosBy.text_contains("网格", comp_type="Text")                         # 网格视图
    LIST_VIEW = HosBy.text_contains("列表", comp_type="Text")                            # 列表视图
    VIEW_NAME = VIEW_SWITCH_BTN                                                          # 视图名称

    DIR_LIST_XPATH = "//List"
    DIR_LIST = HosBy.type_only("List")                                                   # 目录列表
    DIR_LIST_ITEM_XPATH = "//List/ListItem"
    DIR_LIST_ITEM = (AppiumBy.XPATH, "//List/ListItem")                                  # 列表项
    DIR_NAME = (AppiumBy.XPATH, "//List/ListItem//Text[1]")                              # 文件/目录名
    PREVIEW_ICON_XPATH = "//List/ListItem//Image[1]"
    PREVIEW_ICON = (AppiumBy.XPATH, "//List/ListItem//Image[1]")                         # 预览图标
    LINE2_INFO = (AppiumBy.XPATH, "//List/ListItem//Text[2]")                            # 文件详细信息
    METADATA_XPATH = "//List/ListItem//Text[2]"
    METADATA = LINE2_INFO                                                                # 文件元数据

    # 多选状态
    ACTION_MODE_CLOSE_BUTTON = HosBy.type_text("Text", "取消")                           # 退出多选按钮
    ACTION_BAR_TITLE = _CommonLocatorHos.TOP_TV_TITLE                                    # 多选标题
    ACTION_MENU_SELECT = (                                                               # 底部确认/完成按钮（已选 X/N 右侧可用态）
        AppiumBy.XPATH,
        "//ModalPage//Row[./Text[contains(@text, '已选')]]/following-sibling::Row[@clickable='true']/Button[@enabled='true']",
    )
    ICON_CHECK = HosBy.type_only("Checkbox")                                             # 已选复选框

    # 搜索输入框
    SEARCH_INPUT = HosBy.type_only("SearchField")                                        # 搜索输入框（ArkUI SearchField）

    @classmethod
    def get_recently_page_top_nav_bar(cls, title: str = "图片") -> Tuple[str, str]:
        """最近页面顶部导航分类标签原生直查。"""
        return HosBy.type_text("Text", str(title))

    @classmethod
    def get_file_by_name(cls, file_name: str) -> Tuple[str, str]:
        """在系统文件选择器 ModalPage 的 List 结果区域内精确匹配文件名（兼容 List/Row 与 List/ListItem），隔离搜索栏、搜索建议与底层聊天记录。"""
        return (
            AppiumBy.XPATH,
            f"//ModalPage//List//Text[@text='{file_name}']",
        )
