# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天记录检索页面元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生高速直查，覆盖顶部搜索框、快速分类检索入口及结果/子页面。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatSearchLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台聊天记录检索页面元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部搜索栏与快速分类检索入口（TODO: 需对照鸿蒙真机 ArkUI 树复核）
    # =========================================================================
    SEARCH_INPUT = (AppiumBy.XPATH, "//Search | //TextInput")                           # 顶部搜索输入框
    CANCEL_BTN = HosBy.type_text("Text", "取消")                                        # 顶部右侧取消按钮

    OPTION_DATE = HosBy.type_text("Text", "日期")                                       # 按日期
    OPTION_IMAGE = HosBy.type_text("Text", "图片")                                      # 按图片
    OPTION_VIDEO = HosBy.type_text("Text", "视频")                                      # 按视频
    OPTION_FILE = HosBy.type_text("Text", "文件")                                       # 按文件
    OPTION_GROUP_MEMBER = HosBy.type_text("Text", "群成员")                             # 按群成员

    # =========================================================================
    # 2. 文本搜索结果列表（TODO: 需对照鸿蒙搜索结果 ArkUI 树复核）
    # =========================================================================
    TV_CONTENT = (AppiumBy.XPATH, "//List/ListItem")                                    # 搜索结果条目

    # =========================================================================
    # 3. 按日期查找相关元素（TODO: 需对照鸿蒙日历子页 ArkUI 树复核）
    # =========================================================================
    DAY_GRID = HosBy.type_only("Grid")                                                  # 日历网格容器

    @classmethod
    def get_month_title_locator(cls, year_month: str) -> Tuple[str, str]:
        """根据年月动态定位日历月份标题"""
        return HosBy.type_text("Text", str(year_month))

    @classmethod
    def get_calendar_day_locator(cls, year_month: str, day: str) -> Tuple[str, str]:
        """根据年月与日期数字动态定位日历天项"""
        return (
            AppiumBy.XPATH,
            f"//Text[@text='{year_month}']/following::Text[@text='{day}'][1]",
        )

    # =========================================================================
    # 4. 按媒体与文件分类子页面（TODO: 需对照鸿蒙媒体/文件子页 ArkUI 树复核）
    # =========================================================================
    PICTURE_RV = HosBy.type_only("Grid")                                                # 媒体分类列表容器
    IV_PIC = (AppiumBy.XPATH, "//Grid/GridItem")                                        # 媒体网格项
    PREVIEW_LOCATE_BTN = _CommonLocatorHos.get_element_by_text(                         # 预览页定位到聊天位置按钮
        "定位到聊天位置",
        exact=False,
    )

    BY_FILE_RV = HosBy.type_only("List")                                                # 文件分类列表容器
    FILE_BY_NAME = (AppiumBy.XPATH, "//List/ListItem//Text[2]")                         # 文件发送者昵称
    FILE_NAME = (AppiumBy.XPATH, "//List/ListItem//Text[1]")                            # 文件名称
    EMPTY_STATE_TEXT = HosBy.text_contains("暂无", comp_type="Text")                    # 空数据占位提示（如“暂无内容”）
