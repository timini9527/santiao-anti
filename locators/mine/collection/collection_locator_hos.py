# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台我的收藏页面元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查，覆盖收藏顶部标题、列表容器、文本/图片卡片及左滑操作。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_hos import _ChatLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _CollectionLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台我的收藏页面元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 页面顶部标题、入口与搜索栏（基于鸿蒙真机“我的收藏”ArkUI 树校准）
    # =========================================================================
    TV_COLLECTION_XPATH = HosBy.expr('BY.type("Text").id("title").text("我的收藏")')    # 我的收藏顶部标题 (限定 id='title'，避免误匹配侧边栏入口)
    TOP_TV_TITLE = TV_COLLECTION_XPATH                                                  # 通用顶部标题
    SEARCH_INPUT = HosBy.type_only("TextInput")                                         # 收藏页顶部搜索框 (hint='搜索内容/昵称/群名')

    CHAT_COLLECTION_BUTTON = HosBy.type_text("Text", "收藏")                            # 聊天加号面板收藏入口
    MENU_MINE = HosBy.type_text("Text", "我的")                                         # 底部导航我的入口
    MINE_COLLECTION_ENTRANCE = HosBy.type_text("Text", "我的收藏")                      # 侧栏/我的页面收藏入口

    # =========================================================================
    # 2. 收藏列表容器与卡片条目（精准区分文本正文、图片卡片、来源昵称与收藏时间）
    # =========================================================================
    COLL_RECYCLER_VIEW = HosBy.type_only("List")                                        # 收藏列表主容器
    COLL_CONTENT_CONTAINER = (AppiumBy.XPATH, "//List/ListItem")                        # 收藏卡片容器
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
    # 4. 空状态与聊天发送收藏确认弹层（TODO: 需对照鸿蒙真机 ArkUI 树复核）
    # =========================================================================
    EMPTY_LAYOUT = HosBy.text_contains("暂无", comp_type="Text")                         # 空状态提示容器
    EMPTY_LAYOUT_TEXT = EMPTY_LAYOUT                                                    # 空状态提示文本

    CONTENT = _CommonLocatorHos.DIALOG_CONTAINER                                        # 发送确认弹层容器
    CONTENT_AVATAR = _ChatLocatorHos.AVATAR_ITEM                                        # 弹层目标头像
    CONTENT_NICKNAME = (AppiumBy.XPATH, "//Dialog//Text[1]")                            # 弹层目标昵称
    CONTENT_NICKNAME_ITEM = CONTENT_NICKNAME                                            # 弹层目标昵称文本
    CONTENT_TEXT_BUBBLE = (AppiumBy.XPATH, "//Dialog//Text[2]")                         # 弹层文本内容预览
    CONTENT_IMAGE_BUBBLE = (AppiumBy.XPATH, "//Dialog//Image")                          # 弹层图片内容预览
    CONTENT_INPUT = (AppiumBy.XPATH, "//Dialog//TextInput | //Dialog//TextArea")        # 弹层留言输入框
    CONTENT_EMOJI = (AppiumBy.XPATH, "//Dialog//Image[last()]")                         # 弹层表情按钮
    CONTENT_SEND = HosBy.type_text("Text", "发送")                                      # 弹层发送按钮

    IV_CLOSE = HosBy.type_text("Text", "取消")                                          # 弹层关闭按钮
    TV_MSG_BUBBLE = CONTENT_TEXT_BUBBLE                                                 # 弹层选中的收藏内容
    TV_INPUT = CONTENT_INPUT                                                            # 弹层留言输入框
    IV_EMOJI = CONTENT_EMOJI                                                            # 弹层表情按钮
    IV_SEND = CONTENT_SEND                                                              # 弹层发送按钮

    # =========================================================================
    # 5. 相对父节点与按类型动态定位工厂
    # =========================================================================
    COLL_ITEM_PARENT = (AppiumBy.XPATH, "./..")                                         # 当前元素的直接父节点

    @classmethod
    def get_coll_item_by_type(cls, col_type: str = "text") -> Tuple[str, str]:
        """按收藏内容类型定位对应的卡片容器"""
        if col_type == "text":
            return (AppiumBy.XPATH, "//List/ListItem[./Column/Text[@text!='']]")
        if col_type == "image":
            return (AppiumBy.XPATH, "//List/ListItem[./Column/Row//__Common__//Image]")
        raise ValueError(f"不支持的收藏类型: {col_type}")

    @classmethod
    def get_coll_item_parent_by_type(cls, col_type: str = "text", index: int = 0) -> Tuple[str, str]:
        """按收藏内容类型与索引定位第 index 条卡片容器"""
        by, expr = cls.get_coll_item_by_type(col_type)
        return (by, f"({expr})[{index + 1}]")
