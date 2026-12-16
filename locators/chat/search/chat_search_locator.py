# -*- coding: utf-8 -*-
"""
聊天记录检索页面跨端元素定位器入口
包含 Android 原生实现 (_ChatSearchLocatorAndroid) 与三端透明代理 (ChatSearchLocator)。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from core.locator_manager import DynamicLocatorMeta
from locators.common.common_locator import _CommonLoactroAndroid
from locators.chat.search.chat_search_locator_hos import _ChatSearchLocatorHos
from locators.chat.search.chat_search_locator_ios import _ChatSearchLocatorIos


class _ChatSearchLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台聊天记录检索页面元素定位器"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # =========================================================================
    # 1. 顶部搜索栏与快速分类检索入口
    # =========================================================================
    SEARCH_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/search_edit_text")                      # 顶部搜索输入框

    OPTION_DATE = (AppiumBy.ID, f"{PACKAGE_ID}/search_date")                            # 按日期
    OPTION_IMAGE = (AppiumBy.ID, f"{PACKAGE_ID}/search_picture")                        # 按图片
    OPTION_VIDEO = (AppiumBy.ID, f"{PACKAGE_ID}/search_video")                          # 按视频
    OPTION_FILE = (AppiumBy.ID, f"{PACKAGE_ID}/search_file")                            # 按文件
    OPTION_GROUP_MEMBER = (AppiumBy.ID, f"{PACKAGE_ID}/search_group_member")            # 按群成员

    # =========================================================================
    # 2. 文本搜索结果列表
    # =========================================================================
    TV_CONTENT = (AppiumBy.ID, f"{PACKAGE_ID}/tv_content")                              # 搜索结果消息内容

    # =========================================================================
    # 3. 按日期查找相关元素
    # =========================================================================
    MONTH_TITLE_ID = f"{PACKAGE_ID}/month_title"                                        # 月份标题 ID
    DAY_GRID_ID = f"{PACKAGE_ID}/day_grid"                                              # 日历网格 ID
    DAY_GRID = (AppiumBy.ID, DAY_GRID_ID)                                               # 日历网格容器

    @classmethod
    def get_calendar_day_locator(cls, year_month: str, day: str) -> Tuple[str, str]:
        """根据日期数字动态生成定位器"""
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.MONTH_TITLE_ID}" and @text="{year_month}"]'
            f'/following-sibling::*[@resource-id="{cls.DAY_GRID_ID}"]//*[@text="{day}"]',
        )

    @classmethod
    def get_month_title_locator(cls, year_month: str) -> Tuple[str, str]:
        """根据年月动态生成定位器"""
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.MONTH_TITLE_ID}" and @text="{year_month}"]',
        )

    # =========================================================================
    # 4. 按媒体与文件分类子页面
    # =========================================================================
    PICTURE_RV = (AppiumBy.ID, f"{PACKAGE_ID}/picture_rv")                              # 媒体分类列表容器
    IV_PIC = (AppiumBy.ID, f"{PACKAGE_ID}/iv_pic")                                      # 媒体列表项
    PREVIEW_LOCATE_BTN = _CommonLoactroAndroid.get_element_by_text(                     # 预览页定位到聊天位置按钮
        "定位到聊天位置",
        exact=False,
    )

    BY_FILE_RV = (AppiumBy.ID, f"{PACKAGE_ID}/byFile_rv")                               # 文件分类列表容器
    FILE_BY_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/file_by_name")                          # 文件发送者昵称
    FILE_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/file_name")                                # 文件名称
    EMPTY_STATE_TEXT = (AppiumBy.XPATH, "//android.widget.TextView[contains(@text, '暂无')]")  # 空数据占位提示


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
class ChatSearchLocator(
    _ChatSearchLocatorHos,
    _ChatSearchLocatorAndroid,
    _ChatSearchLocatorIos,
    metaclass=DynamicLocatorMeta,
):
    """跨端聊天记录检索页面定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _ChatSearchLocatorAndroid
    _harmony_cls = _ChatSearchLocatorHos
    _ios_cls = _ChatSearchLocatorIos
