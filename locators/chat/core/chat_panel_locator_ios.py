# -*- coding: utf-8 -*-
"""
iOS 平台聊天“+”号扩展面板元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（TODO: 需对照真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ChatPanelLocatorIos(_CommonLocatorIos):
    """iOS 平台聊天页面“+”号扩展面板定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 扩展面板主容器
    INPUT_MORE_PAGER = (                                                                 # 扩展面板分页容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCollectionView' AND visible == 1",
    )
    LL_INPUT_MORE = INPUT_MORE_PAGER                                                     # 扩展面板功能区容器
    MORE_ACTION_ROOT_ID = "more_action_root"
    MORE_ACTION_ROOT = (                                                                 # 面板按钮项根容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    MORE_ACTION_TEXT_ID = "more_action_text"
    MORE_ACTION_TEXT = (                                                                 # 面板按钮项文本 (Cell -> Other -> StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeOther/XCUIElementTypeStaticText[`visible == 1`]",
    )

    # 常用功能项（原生 ACCESSIBILITY_ID / PREDICATE 直查）
    BTN_FILE = (AppiumBy.ACCESSIBILITY_ID, "文件")                                       # 文件入口
    BTN_VOTE = (AppiumBy.ACCESSIBILITY_ID, "投票")                                       # 投票入口
    BTN_SOLITAIRE = (AppiumBy.ACCESSIBILITY_ID, "接龙")                                  # 接龙入口
    BTN_COLLECTION = (AppiumBy.ACCESSIBILITY_ID, "收藏")                                 # 收藏入口
    BTN_CARD = (AppiumBy.ACCESSIBILITY_ID, "名片")                                       # 名片入口
    BTN_LOCATION = (AppiumBy.ACCESSIBILITY_ID, "位置")                                   # 位置入口
    BTN_VIDEO_CALL = (AppiumBy.ACCESSIBILITY_ID, "视频通话")                             # 视频通话入口
    BTN_ALBUM = (                                                                        # 图片/相册入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} AND (name == '图片' OR name == '相册') AND visible == 1",
    )
    BTN_CAMERA = (AppiumBy.ACCESSIBILITY_ID, "拍摄")                                     # 拍摄入口

    # 扩展面板二级弹窗（通话选择 ActionSheet）
    BTN_POP_DIALOG_MORE_ONE1 = (AppiumBy.ACCESSIBILITY_ID, "语音通话")                   # 语音通话容器
    POP_DIALOG_MORE_ONE_BTN1 = BTN_POP_DIALOG_MORE_ONE1                                  # 语音通话按钮
    BTN_POP_DIALOG_MORE_ONE2 = (AppiumBy.ACCESSIBILITY_ID, "视频通话")                   # 视频通话容器
    POP_DIALOG_MORE_ONE_BTN2 = BTN_POP_DIALOG_MORE_ONE2                                  # 视频通话按钮
    BTN_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN                                     # 弹窗取消按钮
    IV_HANGUP = (AppiumBy.ACCESSIBILITY_ID, "挂断")                                      # 通话挂断按钮（待真机复核）

    @classmethod
    def get_panel_item_by_text(cls, text: str) -> Tuple[str, str]:
        """根据动态文本原生直查 iOS “+”号扩展面板功能入口。"""
        return (AppiumBy.ACCESSIBILITY_ID, str(text))
