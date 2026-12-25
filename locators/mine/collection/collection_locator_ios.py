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
from locators.chat.core.chat_panel_locator_ios import _ChatPanelLocatorIos
from locators.common.common_locator_ios import _CommonLocatorIos


class _CollectionLocatorIos(_CommonLocatorIos):
    """iOS 平台我的收藏页面元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID
    _TABLE_CHAIN = "**/XCUIElementTypeTable[`visible == 1`][-1]"
    _CELL_CHAIN = f"{_TABLE_CHAIN}/XCUIElementTypeCell[`visible == 1`]"
    # 发送收藏确认弹层根容器锚点（锁定包含「发送给」标题的最内层 Other 容器，隔离底层页面与全屏蒙层）
    _SEND_PANEL_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText'"
        " AND name == '发送给' AND visible == 1$][-1]"
    )
    # 键盘弹出态悬浮输入栏锚点（仅软键盘展开时存在唯一按钮 ic chat fav hide kb，彻底隔离键盘下方旧输入栏）
    _SEND_KB_BAR_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton'"
        " AND name == 'ic chat fav hide kb' AND visible == 1$][-1]"
    )
    # 供动态按类型 XPath 工厂使用（兼容「我的收藏」与「发送收藏」两类导航栏标题，防误命中首页列表）
    _TABLE_CELL_XPATH = (
        ".//XCUIElementTypeNavigationBar[contains(@name, '收藏') and @visible='true']"
        "/following-sibling::XCUIElementTypeOther//XCUIElementTypeTable[@visible='true']/XCUIElementTypeCell[@visible='true']"
    )

    # =========================================================================
    # 1. 页面顶部标题、入口与搜索栏（基于 iOS 真实 DOM 校准）
    # =========================================================================
    TV_COLLECTION_XPATH = (                                                             # 我的收藏 / 发送收藏顶部标题（排除“收藏详情”防返回列表页误判）
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[`name IN {'我的收藏', '发送收藏', '收藏'} AND visible == 1`]",
    )
    TOP_TV_TITLE = TV_COLLECTION_XPATH                                                  # 通用顶部标题
    SEARCH_INPUT = (                                                                    # 收藏页顶部搜索框
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND name == '搜索内容/昵称'",
    )

    CHAT_COLLECTION_BUTTON = _ChatPanelLocatorIos.BTN_COLLECTION                        # 聊天加号面板收藏入口（复核实机 DOM 为 StaticText '收藏'）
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
    COLL_CONTENT_TEXT = (                                                               # 纯文本收藏正文（排除图片占位“图片”及空媒体卡片）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CELL_CHAIN}/XCUIElementTypeStaticText[`name != '图片' AND name != ''`][3]",
    )
    COLL_CONTENT_IMAGE = (                                                              # 收藏图片卡片（iOS 实机 DOM 无 Image 子节点，以可见 StaticText '图片' 锁定卡片 Cell）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_CHAIN}/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND name == '图片' AND visible == 1$]",
    )
    # 单行 Cell 内子查找专用（供 find_child_elements 使用，避免重复向下匹配 Table）
    ROW_COLL_META = (AppiumBy.IOS_CLASS_CHAIN, "XCUIElementTypeStaticText[1]")          # 单行内来源昵称
    ROW_COLL_TIME = (AppiumBy.IOS_CLASS_CHAIN, "XCUIElementTypeStaticText[2]")          # 单行内收藏日期
    ROW_COLL_CONTENT_TEXT = (                                                           # 单行内纯文本收藏正文（排除图片占位“图片”及空媒体卡片）
        AppiumBy.IOS_CLASS_CHAIN,
        "XCUIElementTypeStaticText[`name != '图片' AND name != ''`][3]",
    )
    ROW_COLL_CONTENT_IMAGE = (                                                          # 单行内收藏图片占位标识（iOS 实机 DOM 为 StaticText '图片'）
        AppiumBy.IOS_CLASS_CHAIN,
        "XCUIElementTypeStaticText[`name == '图片' AND visible == 1`]",
    )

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
    # 4. 空状态与聊天发送收藏确认弹层（基于 iOS 真实「发送给」弹层 DOM 校准）
    #    弹层根容器 (_SEND_PANEL_CHAIN) 子节点结构：
    #      - StaticText('发送给') / Button('ic top left corner close') / Image(目标头像)
    #      - Other[1]/StaticText(目标昵称) / Other[2]/StaticText(文本预览气泡)
    #      - Other[3]/**/TextView(留言输入框) + Button('ic chat meme') + Button('发送')
    # =========================================================================
    EMPTY_LAYOUT = (                                                                    # 空状态提示容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '暂无' OR name CONTAINS '没有') AND visible == 1",
    )
    EMPTY_LAYOUT_TEXT = EMPTY_LAYOUT                                                    # 空状态提示文本

    DIALOG_CONTAINER = (AppiumBy.IOS_CLASS_CHAIN, _SEND_PANEL_CHAIN)                    # 发送收藏确认弹层根容器
    SEND_PANEL_TITLE = (                                                                # 弹层顶部标题 (“发送给”)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeStaticText[`name == '发送给' AND visible == 1`][1]",
    )
    IV_CLOSE = (                                                                        # 弹层右上角关闭按钮
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeButton[`name IN {{'ic top left corner close', '关闭', '取消'}} AND visible == 1`][1]",
    )
    CONTENT_AVATAR = (                                                                  # 弹层目标头像（隔离外层全屏蒙层 Image）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeImage[`visible == 1`][1]",
    )
    CONTENT_NICKNAME = (                                                                # 弹层目标昵称容器
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeOther[1]",
    )
    CONTENT_NICKNAME_ITEM = (                                                           # 弹层目标昵称文本
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeOther[1]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    CONTENT_TEXT_BUBBLE = (                                                             # 弹层文本内容预览气泡
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeOther[2]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    CONTENT_IMAGE_BUBBLE = (                                                            # 弹层图片内容预览（限定在预览区容器内）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/XCUIElementTypeOther[2]/**/XCUIElementTypeImage[`visible == 1`][1]",
    )
    CONTENT_INPUT = (                                                                   # 弹层留言输入框
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/**/XCUIElementTypeTextView[`visible == 1`][1]",
    )
    CONTENT_EMOJI = (                                                                   # 弹层表情按钮
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/**/XCUIElementTypeButton[`name == 'ic chat meme' AND visible == 1`][1]",
    )
    CONTENT_SEND = (                                                                    # 弹层底部发送按钮（键盘收起态）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_PANEL_CHAIN}/**/XCUIElementTypeButton[`name IN {{'发送', '确定'}} AND visible == 1`][1]",
    )
    IOS_KB_SEND_BTN = (                                                                 # 键盘弹出态悬浮输入栏最右侧发送按钮（无名胶囊按钮，排除收起键盘与表情图标）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_SEND_KB_BAR_CHAIN}/XCUIElementTypeButton"
        "[`visible == 1 AND (name == nil OR name == '' OR name IN {'发送', '确定'})`][-1]",
    )

    # =========================================================================
    # 4.1 收藏详情页（基于 iOS 真实文本「收藏详情」DOM 校准）
    #    - 顶栏：NavigationBar[@name='收藏详情'] -> [1] 返回、[StaticText] 标题、[-1] 右上角更多(...)
    #    - 正文区：ScrollView -> 头像 Image + 来源昵称 StaticText + 文本正文 Button + 底部“收藏于 xx月xx日” StaticText
    # =========================================================================
    _DETAIL_SCROLL_CHAIN = "**/XCUIElementTypeScrollView[`visible == 1`]"
    DETAIL_TITLE = (                                                                    # 收藏详情页顶部标题 (“收藏详情”)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[`name == '收藏详情' AND visible == 1`][1]",
    )
    DETAIL_MORE_BTN = (                                                                 # 收藏详情页右上角更多按钮 (...)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`name == '收藏详情' AND visible == 1`]/XCUIElementTypeButton[`visible == 1`][-1]",
    )
    DETAIL_AVATAR = (                                                                   # 收藏详情页来源头像
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_DETAIL_SCROLL_CHAIN}/**/XCUIElementTypeImage[`visible == 1`][1]",
    )
    DETAIL_NICKNAME = (                                                                 # 收藏详情页来源用户昵称
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_DETAIL_SCROLL_CHAIN}/**/XCUIElementTypeStaticText[`NOT (name BEGINSWITH '收藏于') AND visible == 1`][1]",
    )
    DETAIL_TEXT_CONTENT = (                                                             # 收藏详情页文本正文（iOS 实机 DOM 为具名 Button）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_DETAIL_SCROLL_CHAIN}/**/XCUIElementTypeButton[`name != '' AND visible == 1`][1]",
    )
    DETAIL_IMAGE_CONTENT = (                                                            # 收藏详情页图片正文（ScrollView 内第 2 个可见 Image，跳过第 1 个来源头像防文本详情误命中）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_DETAIL_SCROLL_CHAIN}/**/XCUIElementTypeImage[`visible == 1`][2]",
    )
    DETAIL_TIME = (                                                                     # 收藏详情页底部收藏时间 (“收藏于 12月25日”)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_DETAIL_SCROLL_CHAIN}/**/XCUIElementTypeStaticText[`name BEGINSWITH '收藏于' AND visible == 1`][1]",
    )

    # =========================================================================
    # 5. 相对父节点与按类型动态定位工厂
    # =========================================================================
    COLL_ITEM_PARENT = (AppiumBy.XPATH, "./..")                                         # 当前元素的直接父节点

    @classmethod
    def get_coll_item_by_type(cls, col_type: str = "text") -> Tuple[str, str]:
        """按收藏内容类型定位对应的卡片 Cell 容器"""
        if col_type == "text":
            return (
                AppiumBy.XPATH,
                f"{cls._TABLE_CELL_XPATH}[XCUIElementTypeStaticText[3][@name!='图片' and @name!='']]",
            )
        if col_type == "image":
            return (AppiumBy.XPATH, f"{cls._TABLE_CELL_XPATH}[XCUIElementTypeStaticText[@name='图片']]")
        raise ValueError(f"不支持的收藏类型: {col_type}")

    @classmethod
    def get_coll_item_parent_by_type(cls, col_type: str = "text", index: int = 0) -> Tuple[str, str]:
        """按收藏内容类型与索引定位第 index 条卡片容器"""
        by, expr = cls.get_coll_item_by_type(col_type)
        return (by, f"({expr})[{index + 1}]")
