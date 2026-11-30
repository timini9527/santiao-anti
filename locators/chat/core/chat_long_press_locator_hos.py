# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台聊天长按菜单弹窗元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生高速直查，覆盖长按菜单项、媒体类型气泡映射及二次确认弹窗按钮。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.chat.core.chat_locator_hos import _ChatLocatorHos
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ChatLongPressLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台聊天长按菜单弹窗元素定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 长按菜单容器与菜单项（TODO: 需对照鸿蒙真机长按弹窗 ArkUI 树复核）
    # =========================================================================
    LONG_PRESS_MENU_CONTAINER = (                                                       # 长按菜单弹窗容器
        AppiumBy.XPATH,
        "//Text[@text='复制' or @text='收藏' or @text='转发' or @text='回复'"
        " or @text='撤回' or @text='删除' or @text='多选' or @text='添加表情']",
    )

    COPY = HosBy.type_text("Text", "复制")                                              # 复制
    TRANSLATE = HosBy.type_text("Text", "翻译")                                         # 翻译
    COLLECTION = HosBy.type_text("Text", "收藏")                                        # 收藏
    FORWARD = HosBy.type_text("Text", "转发")                                           # 转发
    REPLY = HosBy.type_text("Text", "回复")                                             # 回复
    REVOKE = HosBy.type_text("Text", "撤回")                                            # 撤回
    DELETE = HosBy.type_text("Text", "删除")                                            # 删除
    MULTI_SELECT = HosBy.type_text("Text", "多选")                                      # 多选
    ADD_EMOJI = HosBy.type_text("Text", "添加表情")                                     # 添加表情

    # =========================================================================
    # 2. 媒体类型气泡映射（复用鸿蒙聊天流定位器）
    # =========================================================================
    MEDIA_TYPE_MAP = {
        "text": _ChatLocatorHos.MESSAGE_CONTENT_ITEM,
        "image": _ChatLocatorHos.IMAGE_ITEM,
        "video": _ChatLocatorHos.VIDEO_PLAY_BUTTON_ITEM,
        "file": _ChatLocatorHos.FILE_CARD_ITEM,
        "card": _ChatLocatorHos.PROFILE_CARD_ITEM,
        "position": _ChatLocatorHos.LOCATION_CARD_ITEM,
    }

    # =========================================================================
    # 3. 二次确认弹窗按钮
    # =========================================================================
    BTN_CONFIRM = _CommonLocatorHos.DIALOG_CONFIRM_BTN                                  # 确定
    BTN_CANCEL = _CommonLocatorHos.DIALOG_CANCEL_BTN                                    # 取消

    @classmethod
    def get_menu_item_by_name(cls, name: str) -> Tuple[str, str]:
        """根据菜单名称动态生成鸿蒙长按菜单项定位器"""
        return HosBy.type_text("Text", str(name))
