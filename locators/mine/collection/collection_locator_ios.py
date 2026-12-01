# -*- coding: utf-8 -*-
"""
iOS 平台我的收藏页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
基于真实 iOS「我的收藏」页面 DOM 校准：
  - 顶部导航栏：XCUIElementTypeNavigationBar[@name='我的收藏']
  - 列表容器：前台可见 XCUIElementTypeTable（严格隔离底层隐藏首页会话 Table）
  - 文本收藏卡片 Cell 内 StaticText 顺序：[1] 来源昵称、[2] 收藏时间、[3] 收藏正文内容
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_ios import _ChatLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _CollectionLocatorIos(_CommonLocatorIos):
    """iOS 平台我的收藏页面元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID
    _TABLE_CHAIN = "**/XCUIElementTypeTable[`visible == 1`][-1]"
    _CELL_CHAIN = f"{_TABLE_CHAIN}/XCUIElementTypeCell[`visible == 1`]"
    # 供动态按类型 XPath 工厂使用（带「我的收藏」导航栏锚点，防误命中首页列表）
    _TABLE_CELL_XPATH = (
        ".//XCUIElementTypeNavigationBar[@name='我的收藏' and @visible='true']"
        "/following-sibling::XCUIElementTypeOther//XCUIElementTypeTable[@visible='true']/XCUIElementTypeCell[@visible='true']"
    )

    # =========================================================================
    # 1. 页面顶部标题、入口与搜索栏（基于 iOS 真实 DOM 校准）
    # =========================================================================
    TV_COLLECTION_XPATH = (                                                             # 我的收藏顶部标题
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[`name CONTAINS '收藏' AND visible == 1`]",
    )
    TOP_TV_TITLE = TV_COLLECTION_XPATH                                                  # 通用顶部标题
    SEARCH_INPUT = (                                                                    # 收藏页顶部搜索框
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND name == '搜索内容/昵称'",
    )

    CHAT_COLLECTION_BUTTON = (                                                          # 聊天加号面板收藏入口（TODO: 需面板 XML 复核）
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name == '收藏' AND visible == 1",
    )
    MENU_MINE = (                                                                       # 底部导航我的入口（兼容旧链路）
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name == '我的' AND visible == 1",
    )
    MINE_COLLECTION_ENTRANCE = (AppiumBy.ACCESSIBILITY_ID, "我的收藏")                  # 侧栏/我的页面收藏入口

    # =========================================================================
    # 2. 收藏列表容器与卡片条目（原生 IOS_CLASS_CHAIN 极速直查，规避 XPath 15s 整树序列化）
    # =========================================================================
    COLL_RECYCLER_VIEW = (AppiumBy.IOS_CLASS_CHAIN, _TABLE_CHAIN)                       # 收藏列表主容器 Table
    COLL_CONTENT_CONTAINER = (AppiumBy.IOS_CLASS_CHAIN, _CELL_CHAIN)                    # 收藏列表可见卡片 Cell
    COLL_META = (                                                                       # 收藏来源用户昵称 (Cell 内第 1 个 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CELL_CHAIN}/XCUIElementTypeStaticText[1]",
    )
    COLL_TIME = (                                                                       # 收藏日期时间 (Cell 内第 2 个 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CELL_CHAIN}/XCUIElementTypeStaticText[2]",
    )
    COLL_CONTENT_TEXT = (                                                               # 收藏文本正文 (Cell 内第 3 个 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CELL_CHAIN}/XCUIElementTypeStaticText[3]",
    )
    COLL_CONTENT_IMAGE = (                                                              # 收藏图片内容（TODO: 需含图片收藏 XML 复核）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CELL_CHAIN}/**/XCUIElementTypeImage",
    )
    # 单行 Cell 内子查找专用（供 find_child_elements 使用，避免重复向下匹配 Table）
    ROW_COLL_META = (AppiumBy.IOS_CLASS_CHAIN, "XCUIElementTypeStaticText[1]")          # 单行内来源昵称
    ROW_COLL_TIME = (AppiumBy.IOS_CLASS_CHAIN, "XCUIElementTypeStaticText[2]")          # 单行内收藏日期
    ROW_COLL_CONTENT_TEXT = (AppiumBy.IOS_CLASS_CHAIN, "XCUIElementTypeStaticText[3]")  # 单行内收藏文本正文
    ROW_COLL_CONTENT_IMAGE = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeImage")      # 单行内收藏图片内容

    # =========================================================================
    # 3. 卡片左滑操作菜单（基于 iOS 真实 DOM 校准：Table 直接子级无名图标 Button）
    #    视觉从左到右：[分享 x=270..320] [删除 x=330..380]；
    #    DOM 顺序从右到左：[1] 最右侧删除、[2] 左侧分享；过滤掉底部“已经全部加载完毕”文字按钮
    # =========================================================================
    SWIPE_RIGHT_DELETE_ITEM = (                                                         # 左滑删除按钮 (最右侧 x=330..380)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_CHAIN}/XCUIElementTypeButton[`(name == nil OR name == '') AND visible == 1`][1]",
    )
    SWIPE_RIGHT_SHARE_ITEM = (                                                          # 左滑分享按钮 (次右侧 x=270..320)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_CHAIN}/XCUIElementTypeButton[`(name == nil OR name == '') AND visible == 1`][2]",
    )

    # =========================================================================
    # 4. 空状态与聊天发送收藏确认弹层（TODO: 需对照真实子页/弹层 XML 复核）
    # =========================================================================
    EMPTY_LAYOUT = (                                                                    # 空状态提示容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '暂无' OR name CONTAINS '没有') AND visible == 1",
    )
    EMPTY_LAYOUT_TEXT = EMPTY_LAYOUT                                                    # 空状态提示文本

    CONTENT = _CommonLocatorIos.DIALOG_CONTAINER                                        # 发送确认弹层容器
    CONTENT_AVATAR = _ChatLocatorIos.AVATAR_ITEM                                        # 弹层目标头像
    CONTENT_NICKNAME = (                                                                # 弹层目标昵称
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND visible == 1",
    )
    CONTENT_NICKNAME_ITEM = CONTENT_NICKNAME                                            # 弹层目标昵称文本
    CONTENT_TEXT_BUBBLE = (                                                             # 弹层文本内容预览
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeTextView'} AND visible == 1",
    )
    CONTENT_IMAGE_BUBBLE = (                                                            # 弹层图片内容预览
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND visible == 1",
    )
    CONTENT_INPUT = (                                                                   # 弹层留言输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTextField', 'XCUIElementTypeTextView'} AND visible == 1",
    )
    CONTENT_EMOJI = (                                                                   # 弹层表情按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS 'emoji' AND visible == 1",
    )
    CONTENT_SEND = (                                                                    # 弹层发送按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'发送', '确定'} AND visible == 1",
    )

    IV_CLOSE = (                                                                        # 弹层关闭按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name IN {'关闭', '取消'} OR name CONTAINS 'close') AND visible == 1",
    )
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
        """按收藏内容类型定位对应的卡片 Cell 容器"""
        if col_type == "text":
            return (AppiumBy.XPATH, f"{cls._TABLE_CELL_XPATH}[XCUIElementTypeStaticText[3]]")
        if col_type == "image":
            return (AppiumBy.XPATH, f"{cls._TABLE_CELL_XPATH}[.//XCUIElementTypeImage]")
        raise ValueError(f"不支持的收藏类型: {col_type}")

    @classmethod
    def get_coll_item_parent_by_type(cls, col_type: str = "text", index: int = 0) -> Tuple[str, str]:
        """按收藏内容类型与索引定位第 index 条卡片容器"""
        by, expr = cls.get_coll_item_by_type(col_type)
        return (by, f"({expr})[{index + 1}]")
