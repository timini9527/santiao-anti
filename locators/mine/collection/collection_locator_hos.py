# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台我的收藏页面元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查，覆盖收藏顶部标题、列表容器、文本/图片卡片及左滑操作。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_panel_locator_hos import _ChatPanelLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _CollectionLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台我的收藏页面元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID
    # 发送收藏确认弹层根容器锚点（页内 Stack 遮罩层下的底部卡片 Column，非 Dialog）
    _SEND_PANEL_XPATH = "//Column[./Row/Text[@text='发送给']]"

    # =========================================================================
    # 1. 页面顶部标题、入口与搜索栏（基于鸿蒙真机“我的收藏”ArkUI 树校准）
    # =========================================================================
    TV_COLLECTION_XPATH = HosBy.expr(                                                   # 收藏顶部标题 (限定 id='title'，兼容“我的收藏”与“发送收藏”)
        f'BY.type("Text").id("title").text("收藏", {HosBy.MATCH_CONTAINS})'
    )
    TOP_TV_TITLE = TV_COLLECTION_XPATH                                                  # 通用顶部标题
    SEARCH_INPUT = HosBy.hint_contains("搜索", comp_type="TextInput")                   # 收藏页顶部搜索框 (hint='搜索内容/昵称/群名')

    CHAT_COLLECTION_BUTTON = _ChatPanelLocatorHos.BTN_COLLECTION                        # 聊天加号面板收藏入口
    MENU_MINE = HosBy.type_text("Text", "我的")                                         # 底部导航我的入口
    MINE_COLLECTION_ENTRANCE = HosBy.type_text("Text", "我的收藏")                      # 侧栏/我的页面收藏入口

    # =========================================================================
    # 2. 收藏列表容器与卡片条目（精准区分文本正文、图片卡片、来源昵称与收藏时间）
    # =========================================================================
    COLL_RECYCLER_VIEW = HosBy.type_only("List")                                        # 收藏列表主容器
    COLL_CONTENT_CONTAINER = HosBy.type_only("ListItem")                                # 收藏卡片容器 (原生 uitest 直查，免整树 XML 序列化)
    COLL_CONTENT_TEXT = (AppiumBy.XPATH, "//List/ListItem/Column/Text[@text!='']")      # 收藏文本正文（排除纯表情空 Text 及底部昵称/日期）
    COLL_CONTENT_IMAGE = (AppiumBy.XPATH, "//List/ListItem/Column/Row//__Common__//Image")  # 收藏图片内容（排除左滑图标与内嵌表情）
    COLL_META = (AppiumBy.XPATH, "//List/ListItem/Column/Row/Row/Text")                 # 收藏来源用户昵称
    COLL_TIME = (AppiumBy.XPATH, "//List/ListItem/Column/Row/Text")                     # 收藏时间
    ROW_COLL_META = COLL_META                                                           # 单行内来源昵称（由 BasePage 按父容器边界过滤）
    ROW_COLL_TIME = COLL_TIME                                                           # 单行内收藏时间（由 BasePage 按父容器边界过滤）
    ROW_COLL_CONTENT_TEXT = COLL_CONTENT_TEXT                                           # 单行内收藏文本正文
    ROW_COLL_CONTENT_IMAGE = COLL_CONTENT_IMAGE                                         # 单行内收藏图片内容

    # =========================================================================
    # 3. 卡片左滑操作菜单（鸿蒙左滑露出 ListItem 直接子级 Row 下两个可点击图标：转发 / 删除）
    # =========================================================================
    SWIPE_RIGHT_SHARE_ITEM = (AppiumBy.XPATH, "//List/ListItem/Row/Image[1]")           # 左滑分享/转发图标
    SWIPE_RIGHT_DELETE_ITEM = (AppiumBy.XPATH, "//List/ListItem/Row/Image[2]")          # 左滑删除图标

    # =========================================================================
    # 4. 空状态与聊天发送收藏确认弹层（基于鸿蒙真机「发送给」弹层 ArkUI 树校准）
    #    弹层根容器 (_SEND_PANEL_XPATH) 子节点结构：
    #      - Row[./Text[@text='发送给']] -> Text('发送给') + Image(clickable, 关闭)
    #      - following-sibling::Row[1] -> __Common__/Image(头像) + Text(目标昵称)
    #      - following-sibling::*[2] -> 选中的收藏预览区 (Image 或 Text)
    #      - Row[.//RichEditor[@id='send_favorite_textarea']] -> RichEditor(留言) + Image(表情)
    #      - Button[@text='发送']
    # =========================================================================
    EMPTY_LAYOUT = HosBy.text_contains("暂无", comp_type="Text")                         # 空状态提示容器
    EMPTY_LAYOUT_TEXT = EMPTY_LAYOUT                                                    # 空状态提示文本

    DIALOG_CONTAINER = (AppiumBy.XPATH, _SEND_PANEL_XPATH)                              # 发送收藏确认弹层根容器
    SEND_PANEL_TITLE = HosBy.type_text("Text", "发送给")                                 # 弹层顶部标题 (“发送给”)
    IV_CLOSE = (                                                                        # 弹层右上角关闭按钮
        AppiumBy.XPATH,
        f"{_SEND_PANEL_XPATH}/Row[./Text[@text='发送给']]/Image[@clickable='true']",
    )
    CONTENT_AVATAR = (                                                                  # 弹层目标头像
        AppiumBy.XPATH,
        f"{_SEND_PANEL_XPATH}/Row[./Text[@text='发送给']]/following-sibling::Row[1]//Image",
    )
    CONTENT_NICKNAME = (                                                                # 弹层目标昵称
        AppiumBy.XPATH,
        f"{_SEND_PANEL_XPATH}/Row[./Text[@text='发送给']]/following-sibling::Row[1]/Text",
    )
    CONTENT_NICKNAME_ITEM = CONTENT_NICKNAME                                            # 弹层目标昵称文本
    CONTENT_TEXT_BUBBLE = (                                                             # 弹层文本内容预览
        AppiumBy.XPATH,
        f"{_SEND_PANEL_XPATH}/Row[./Text[@text='发送给']]/following-sibling::*[2]//Text",
    )
    CONTENT_IMAGE_BUBBLE = (                                                            # 弹层图片内容预览
        AppiumBy.XPATH,
        f"{_SEND_PANEL_XPATH}/Row[./Text[@text='发送给']]/following-sibling::*[2]//Image",
    )
    CONTENT_INPUT = HosBy.type_id("RichEditor", "send_favorite_textarea")               # 弹层留言输入框 (带句话~)
    CONTENT_EMOJI = (                                                                   # 弹层表情按钮
        AppiumBy.XPATH,
        f"{_SEND_PANEL_XPATH}/Row[.//RichEditor[@id='send_favorite_textarea']]/Image[@clickable='true']",
    )
    CONTENT_SEND = HosBy.type_text("Button", "发送")                                     # 弹层发送按钮

    # =========================================================================
    # 4.1 收藏详情页（与 iOS 新版 UI 属性对齐，待鸿蒙真机详情 XML 复核校准）
    # =========================================================================
    DETAIL_TITLE = HosBy.expr('BY.type("Text").id("title").text("收藏详情")')            # 收藏详情页顶部标题
    DETAIL_MORE_BTN = _CommonLocatorHos.RIGHT_TOP_BUTTON_ID                             # 收藏详情页右上角更多按钮
    DETAIL_AVATAR = (AppiumBy.XPATH, "//NavDestinationContent//Scroll//Image[1]")       # 收藏详情页来源头像
    DETAIL_NICKNAME = (                                                                 # 收藏详情页来源用户昵称
        AppiumBy.XPATH,
        "//NavDestinationContent//Scroll//Text[not(starts-with(@text, '收藏于'))][1]",
    )
    DETAIL_TEXT_CONTENT = (                                                             # 收藏详情页文本正文
        AppiumBy.XPATH,
        "//NavDestinationContent//Scroll//Text[not(starts-with(@text, '收藏于'))][2]",
    )
    DETAIL_IMAGE_CONTENT = (AppiumBy.XPATH, "//NavDestinationContent//Scroll//Image[2]")  # 收藏详情页图片正文（跳过第 1 个来源头像）
    DETAIL_TIME = HosBy.text_starts_with("收藏于", comp_type="Text")                     # 收藏详情页底部收藏时间

    # =========================================================================
    # 5. 相对父节点与按类型动态定位工厂
    # =========================================================================
    COLL_ITEM_PARENT = (AppiumBy.XPATH, "./..")                                         # 当前元素的直接父节点

    @classmethod
    def get_coll_item_by_type(cls, col_type: str = "text") -> Tuple[str, str]:
        """按收藏内容类型定位对应的可点击卡片容器 Column"""
        if col_type == "text":
            return (AppiumBy.XPATH, "//List/ListItem/Column[./Text[@text!='']]")
        if col_type == "image":
            return (AppiumBy.XPATH, "//List/ListItem/Column[./Row//__Common__//Image]")
        raise ValueError(f"不支持的收藏类型: {col_type}")

    @classmethod
    def get_coll_item_parent_by_type(cls, col_type: str = "text", index: int = 0) -> Tuple[str, str]:
        """按收藏内容类型与索引定位第 index 条卡片容器"""
        by, expr = cls.get_coll_item_by_type(col_type)
        return (by, f"({expr})[{index + 1}]")
