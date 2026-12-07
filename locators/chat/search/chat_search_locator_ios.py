# -*- coding: utf-8 -*-
"""
iOS 平台聊天记录检索页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织，
覆盖顶部搜索框、快速分类检索入口、文本搜索结果列表及日期/媒体/文件子页面。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatSearchLocatorIos(_CommonLocatorIos):
    """iOS 平台聊天记录检索页面元素定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID
    _TABLE_PREFIX = "**/XCUIElementTypeTable[`visible == 1`][-1]"

    # =========================================================================
    # 1. 顶部搜索栏与快速分类检索入口（基于 iOS 真实 DOM 校准）
    # =========================================================================
    SEARCH_INPUT = (                                                                    # 顶部搜索输入框
        AppiumBy.IOS_PREDICATE,
        'type == "XCUIElementTypeTextField"',
    )
    CANCEL_BTN = (                                                                      # 顶部右侧取消按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '取消'",
    )

    OPTION_DATE = (                                                                     # 按日期
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '日期'",
    )
    OPTION_IMAGE = (                                                                    # 按图片
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '图片'",
    )
    OPTION_VIDEO = (                                                                    # 按视频
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '视频'",
    )
    OPTION_FILE = (                                                                     # 按文件
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '文件'",
    )
    OPTION_GROUP_MEMBER = (                                                             # 按群成员
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '群成员'",
    )

    # =========================================================================
    # 2. 文本搜索结果列表（限定顶层 Table，规避误命中系统键盘候选栏 CollectionView）
    # =========================================================================
    TV_CONTENT = (                                                                      # 搜索结果条目（TODO: 需带结果 XML 复核）
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_PREFIX}/XCUIElementTypeCell[`visible == 1`]",
    )

    # =========================================================================
    # 3. 按日期查找相关元素（TODO: 需对照日历子页真实 XML 复核）
    # =========================================================================
    DAY_GRID = (                                                                        # 日历网格容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]",
    )

    @classmethod
    def get_month_title_locator(cls, year_month: str) -> Tuple[str, str]:
        """根据年月动态定位日历月份标题"""
        safe_ym = str(year_month).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type == 'XCUIElementTypeStaticText' AND name == '{safe_ym}'",
        )

    @classmethod
    def get_calendar_day_locator(cls, year_month: str, day: str) -> Tuple[str, str]:
        """根据年月与日期数字动态定位日历天项"""
        safe_ym = str(year_month).replace("'", "\\'")
        safe_day = str(day).replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeStaticText[@name='{safe_ym}']"
            f"/following::XCUIElementTypeStaticText[@name='{safe_day}'][1]",
        )

    # =========================================================================
    # 4. 按媒体与文件分类子页面（TODO: 需对照媒体/文件子页真实 XML 复核）
    # =========================================================================
    PICTURE_RV = (                                                                      # 媒体分类列表容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]",
    )
    IV_PIC = (                                                                          # 媒体网格项
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    PREVIEW_LOCATE_BTN = _CommonLocatorIos.get_element_by_text(                         # 预览页定位到聊天位置按钮
        "定位到聊天位置",
        exact=False,
    )

    BY_FILE_RV = (                                                                      # 文件分类列表容器
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TABLE_PREFIX}",
    )
    FILE_BY_NAME = (                                                                    # 文件发送者昵称
        AppiumBy.XPATH,
        "//XCUIElementTypeTable[@visible='true']//XCUIElementTypeCell//XCUIElementTypeStaticText[2]",
    )
    FILE_NAME = (                                                                       # 文件名称
        AppiumBy.XPATH,
        "//XCUIElementTypeTable[@visible='true']//XCUIElementTypeCell//XCUIElementTypeStaticText[1]",
    )
    EMPTY_STATE_TEXT = (                                                                # 空数据占位提示 (命中 DZNEmptyDataSet 固定标识 empty set title，并兜底“暂无”文案)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name == 'empty set title' OR value CONTAINS '无')",
    )
