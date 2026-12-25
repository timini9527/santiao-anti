# -*- coding: utf-8 -*-
"""
我的收藏页面跨端元素定位器入口
包含 Android 原生实现 (_CollectionLocatorAndroid) 与三端透明代理 (CollectionLocator)。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.chat.core.chat_locator import _ChatLocatorAndroid
from locators.chat.core.chat_panel_locator import _ChatPanelLocatorAndroid
from locators.common.common_locator import _CommonLoactroAndroid
from locators.mine.collection.collection_locator_hos import _CollectionLocatorHos
from locators.mine.collection.collection_locator_ios import _CollectionLocatorIos


class _CollectionLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台我的收藏页面元素定位器"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # =========================================================================
    # 1. 页面顶部标题与收藏入口（基于 Android 真机「我的收藏」XML 校准）
    # =========================================================================
    TV_COLLECTION_XPATH = (                                                             # 收藏顶部标题（兼容新版 view_title 容器及旧版 tv_title）
        AppiumBy.XPATH,
        (
            f'(//*[@resource-id="{PACKAGE_ID}/view_title"]//android.widget.TextView'
            f' | //*[@resource-id="{_CommonLoactroAndroid.TOP_TV_TITLE_ID}"])[contains(@text, "收藏")]'
        ),
    )
    CHAT_COLLECTION_BUTTON = _ChatPanelLocatorAndroid.BTN_COLLECTION                     # 聊天页面：收藏入口
    MENU_MINE = (AppiumBy.ID, "lottie_mine")                                            # 底部导航我的入口（兼容旧链路）
    MINE_COLLECTION_ENTRANCE = (                                                        # 我的页面收藏入口
        AppiumBy.ANDROID_UIAUTOMATOR,
        'new UiSelector().text("收藏")',
    )
    SEARCH_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/et_collection_search")                  # 收藏页顶部搜索框

    # =========================================================================
    # 2. 收藏列表容器与卡片条目
    #    注：图片收藏卡片也带 tv_text_content(text="图片") 与同级 tv_image_content，
    #    文本收藏定位须排除同级含 tv_image_content 的占位标签，防止误判/误删图片收藏。
    # =========================================================================
    COLL_RECYCLER_VIEW = (AppiumBy.ID, f"{PACKAGE_ID}/recyclerView")                    # 收藏列表容器

    COLL_CONTENT_CONTAINER_ID = f"{PACKAGE_ID}/content_container"
    COLL_CONTENT_CONTAINER = (AppiumBy.ID, COLL_CONTENT_CONTAINER_ID)                   # 收藏 Item 容器
    COLL_CONTENT_TEXT_ID = f"{PACKAGE_ID}/tv_text_content"
    COLL_CONTENT_IMAGE_ID = f"{PACKAGE_ID}/tv_image_content"
    COLL_CONTENT_TEXT = (                                                               # 纯文本收藏正文（排除图片卡片的“图片”标签）
        AppiumBy.XPATH,
        f'//*[@resource-id="{COLL_CONTENT_TEXT_ID}" and not(following-sibling::*[@resource-id="{COLL_CONTENT_IMAGE_ID}"])]',
    )
    COLL_CONTENT_IMAGE = (AppiumBy.ID, COLL_CONTENT_IMAGE_ID)                           # 收藏图片
    COLL_META = (AppiumBy.ID, f"{PACKAGE_ID}/tv_meta")                                  # 收藏的用户昵称
    COLL_TIME = (                                                                       # 收藏日期/时间（兼容新版 tv_date 与旧版 tv_time）
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/tv_date" or @resource-id="{PACKAGE_ID}/tv_time"]',
    )
    ROW_COLL_META = COLL_META                                                           # 单行内来源昵称
    ROW_COLL_TIME = (                                                                   # 单行内收藏日期/时间（相对子查找）
        AppiumBy.XPATH,
        f'.//*[@resource-id="{PACKAGE_ID}/tv_date" or @resource-id="{PACKAGE_ID}/tv_time"]',
    )
    ROW_COLL_CONTENT_TEXT = (                                                           # 单行内纯文本收藏正文（相对子查找，排除图片卡片）
        AppiumBy.XPATH,
        f'.//*[@resource-id="{COLL_CONTENT_TEXT_ID}" and not(following-sibling::*[@resource-id="{COLL_CONTENT_IMAGE_ID}"])]',
    )
    ROW_COLL_CONTENT_IMAGE = COLL_CONTENT_IMAGE                                         # 单行内收藏图片

    # =========================================================================
    # 3. 发送板块与聊天收藏弹层 (弹层容器与关闭按钮直接继承 _CommonLoactroAndroid)
    # =========================================================================
    SEND_PANEL_TITLE = _CommonLoactroAndroid.TOP_TV_TITLE                               # 弹层顶部标题 (“发送给”)
    CONTENT_AVATAR = _ChatLocatorAndroid.AVATAR_ITEM                                    # 头像
    CONTENT_NICKNAME_ID = f"{PACKAGE_ID}/tv_nickname"                                   # 昵称 ID
    CONTENT_NICKNAME = (AppiumBy.ID, CONTENT_NICKNAME_ID)                               # 昵称容器
    CONTENT_NICKNAME_ITEM = (                                                           # 昵称文本项
        AppiumBy.XPATH,
        f'//*[@resource-id="{CONTENT_NICKNAME_ID}"]/android.widget.TextView',
    )
    CONTENT_TEXT_BUBBLE = (AppiumBy.ID, f"{PACKAGE_ID}/tv_msg_bubble")                  # 文本内容气泡
    CONTENT_IMAGE_BUBBLE = (AppiumBy.ID, f"{PACKAGE_ID}/iv_msg_bubble")                 # 图片内容
    CONTENT_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_input")                             # 输入框
    CONTENT_EMOJI = (AppiumBy.ID, f"{PACKAGE_ID}/input_expression_bnt")                 # 表情按钮
    CONTENT_SEND = (AppiumBy.ID, f"{PACKAGE_ID}/send_bnt")                              # 发送按钮

    # =========================================================================
    # 4. 卡片左滑菜单项与空状态
    # =========================================================================
    SWIPE_RIGHT = f"{PACKAGE_ID}/swipe_right"
    SWIPE_RIGHT_SHARE_ITEM = (                                                          # 左滑分享按钮
        AppiumBy.XPATH,
        f'(//*[@resource-id="{SWIPE_RIGHT}"]//android.widget.ImageView)[1]',
    )
    SWIPE_RIGHT_DELETE_ITEM = (                                                         # 左滑删除按钮
        AppiumBy.XPATH,
        f'(//*[@resource-id="{SWIPE_RIGHT}"]//android.widget.ImageView)[2]',
    )

    EMPTY_LAYOUT = (AppiumBy.ID, f"{PACKAGE_ID}/layout_empty")                          # 空状态页面容器
    EMPTY_LAYOUT_TEXT = (                                                               # 空状态页面文字
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/layout_empty"]//android.widget.TextView',
    )

    # 弹层关闭与发送控件 (IV_CLOSE 直接继承 _CommonLoactroAndroid，iOS/鸿蒙在各自子类覆盖)
    TV_MSG_BUBBLE = (AppiumBy.ID, f"{PACKAGE_ID}/tv_msg_bubble")                        # 选择的收藏内容
    TV_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_input")                                  # 留言输入框(带句话~)
    IV_EMOJI = (AppiumBy.ID, f"{PACKAGE_ID}/input_expression_bnt")                      # 表情按钮
    IV_SEND = (AppiumBy.ID, f"{PACKAGE_ID}/send_bnt")                                   # 发送按钮

    # =========================================================================
    # 4.1 收藏详情页（与 iOS 对齐三端属性，待 Android 真机详情 XML 复核校准）
    # =========================================================================
    DETAIL_TITLE = (                                                                    # 收藏详情页顶部标题
        AppiumBy.XPATH,
        (
            f'(//*[@resource-id="{PACKAGE_ID}/view_title"]//android.widget.TextView'
            f' | //*[@resource-id="{_CommonLoactroAndroid.TOP_TV_TITLE_ID}"])[contains(@text, "详情")]'
        ),
    )
    DETAIL_MORE_BTN = _CommonLoactroAndroid.RIGHT_TOP_BUTTON_ID                         # 收藏详情页右上角更多按钮
    DETAIL_AVATAR = _ChatLocatorAndroid.AVATAR_ITEM                                     # 收藏详情页来源头像
    DETAIL_NICKNAME = (AppiumBy.ID, f"{PACKAGE_ID}/tv_meta")                            # 收藏详情页来源用户昵称
    DETAIL_TEXT_CONTENT = (AppiumBy.ID, COLL_CONTENT_TEXT_ID)                           # 收藏详情页文本正文
    DETAIL_IMAGE_CONTENT = (AppiumBy.ID, COLL_CONTENT_IMAGE_ID)                         # 收藏详情页图片正文
    DETAIL_TIME = (                                                                     # 收藏详情页底部收藏时间
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/tv_date" or @resource-id="{PACKAGE_ID}/tv_time" or starts-with(@text, "收藏于")]',
    )

    # =========================================================================
    # 5. 相对父节点与按类型动态定位工厂
    # =========================================================================
    COLL_ITEM_PARENT = (AppiumBy.XPATH, "./..")                                         # 当前元素的直接父节点

    @classmethod
    def get_coll_item_by_type(cls, col_type: str = "text") -> Tuple[str, str]:
        """按收藏内容类型定位对应的卡片容器（text 严格排除含图片控件的卡片）"""
        if col_type == "text":
            return (
                AppiumBy.XPATH,
                f'//*[@resource-id="{cls.COLL_CONTENT_CONTAINER_ID}"'
                f' and .//*[@resource-id="{cls.COLL_CONTENT_TEXT_ID}"]'
                f' and not(.//*[@resource-id="{cls.COLL_CONTENT_IMAGE_ID}"])]',
            )
        if col_type == "image":
            return (
                AppiumBy.XPATH,
                f'//*[@resource-id="{cls.COLL_CONTENT_CONTAINER_ID}"'
                f' and .//*[@resource-id="{cls.COLL_CONTENT_IMAGE_ID}"]]',
            )
        raise ValueError(f"不支持的收藏类型: {col_type}")

    @classmethod
    def get_coll_item_parent_by_type(cls, col_type: str = "text", index: int = 0) -> Tuple[str, str]:
        """按收藏内容类型与索引定位第 index 条卡片容器"""
        by, expr = cls.get_coll_item_by_type(col_type)
        return (by, f"({expr})[{index + 1}]")


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class CollectionLocator(
    _CollectionLocatorIos,
    _CollectionLocatorAndroid,
    _CollectionLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端我的收藏页面定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _CollectionLocatorAndroid
    _harmony_cls = _CollectionLocatorHos
    _ios_cls = _CollectionLocatorIos
