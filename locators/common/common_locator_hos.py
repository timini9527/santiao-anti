
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.hos_by import HosBy


class _CommonLocatorHos:
    """
    鸿蒙 NEXT 平台通用公共元素定位器 (HarmonyOS ArkUI 专享架构)
    底层深度原生对齐 ArkUI 组件树标签 (Navigation, NavDestination, Stack, Column, Row, Text, Button, Image, Dialog 等)
    全面覆盖顶部导航条、全局返回键、主页/子页面标题、操作按钮、系统与业务弹窗确认/取消、Toast 提示及动态参数化定位工厂。
    """
    
    PACKAGE_ID = 'com.santiaohms.im'

    # --------------------------------------------------------------------------
    # 1. 顶部全局导航栏与通用返回键 (Top Navigation Bar & Back Actions)
    # --------------------------------------------------------------------------

    # 顶部左上角全局返回按钮 (兼顾 Navigation / NavDestination 容器与多级嵌套树)
    # (//NavDestinationContent/Stack/Column/Row/Image)[1] | (//NavDestinationContent/Column/__Common__/Stack/Row/Column/Row/Stack/Image)[1] | (//NavDestinationContent/Stack/__Common__/Stack/Row/Column/Row/Stack/Image)[1] | (//NavDestinationContent/Stack/Column/Stack/Row/Column/Row/Stack/Image)[1] | (//NavDestinationContent/Stack/Row/Image)[1] | (//NavDestinationContent/Column/Stack/Row/Column/Row/Stack/Image)[1] | (//NavDestinationContent/Stack/Stack/__Common__/Stack/Row/Column/Row/Image)[1]
    LEFT_TOP_BUTTON_ID = (
        AppiumBy.XPATH,
        (
            "(//NavDestinationContent/Stack/Column/Row/Image)[1]"
            " | (//NavDestinationContent/Column/__Common__/Stack/Row/Column/Row/Stack/Image)[1]"
            " | (//NavDestinationContent/Stack/__Common__/Stack/Row/Column/Row/Stack/Image)[1]"
            " | (//NavDestinationContent/Stack/Column/Stack/Row/Column/Row/Stack/Image)[1]"
            " | (//NavDestinationContent/Stack/Row/Image)[1]"
            " | (//NavDestinationContent/Column/Stack/Row/Column/Row/Stack/Image)[1]"
            " | (//NavDestinationContent/Stack/Stack/__Common__/Stack/Row/Column/Row/Image)[1]"
        ),
    )

    # 通用左上角返回图标 (子页面与标准导航栏统一映射)
    TOP_IV_BACK_BTN = LEFT_TOP_BUTTON_ID
    TOP_BACK_BTN = LEFT_TOP_BUTTON_ID
    TOP_BAR_BACK_BTN = LEFT_TOP_BUTTON_ID

    # --------------------------------------------------------------------------
    # 2. 顶部标题体系 (Top Header Titles)
    # --------------------------------------------------------------------------

    # 主页顶部中间标题 (应用名 "三条" 或会话状态，Navigation 作用域原生直查)
    TOP_MIDDLE_TITLE_HOME = HosBy.within_type(
        "Navigation",
        text="三条",
        target_type="Text",
        match_pattern=HosBy.MATCH_CONTAINS,
    )
    # 主页中间标题消息总条数
    TOP_MESSAGE_COUNT_TEXT = (
        AppiumBy.XPATH,
        "//Navigation//Text[@text='三条']/following-sibling::Text",
    )

    # 子页面/通用页面顶部标题 (如 "聊天信息"、"联系人详情"、"设置中心")
    TOP_TV_TITLE = (
        AppiumBy.XPATH,
        "(//NavDestination//Swiper//RelativeContainer/Text)[1] | //*[@id='title']",
    )
    TOP_BAR_TITLE_TV = TOP_TV_TITLE

    # --------------------------------------------------------------------------
    # 3. 顶部右上角功能/操作按钮 (Top Right Action Buttons)
    # --------------------------------------------------------------------------

    # 顶部右上角通用功能按钮 (如发送、完成、保存、更多菜单等)
    # (//NavDestination//Row[1]//Image)[last()] | (//Navigation//Row[1]//Image)[last()] | //NavDestinationContent//Stack/Row//Text[@text='确定']
    RIGHT_TOP_BUTTON_ID = (
        AppiumBy.XPATH,
        "(//NavDestination//Row[1]//Image)[last()] "
        "| (//Navigation//Row[1]//Image)[last()] "
        "| //NavDestinationContent//Stack/Row//Text[@text='确定'] "
        "| //NavDestinationContent//*[(self::Text or self::Button) and @text='保存二维码']",
    )
    TOP_IV_CONFIRM_BTN = RIGHT_TOP_BUTTON_ID
    TOP_IV_ACTION_BTN = RIGHT_TOP_BUTTON_ID
    TOP_FB_ACTION_BTN = RIGHT_TOP_BUTTON_ID
    TOP_BAR_EDIT_TO_BTN = RIGHT_TOP_BUTTON_ID


    # --------------------------------------------------------------------------
    # 4. 通用弹窗与对话框交互 (Dialogs & Confirm/Cancel Buttons)
    # --------------------------------------------------------------------------
    # 顶层浮层容器原生类型直查（用于归位退栈前识别模态遮挡，避免误点底层返回键）
    DIALOG_OVERLAY = HosBy.type_only("Dialog")
    MODAL_OVERLAY = HosBy.type_only("ModalPage")

    # 二次弹窗
    DIALOG_ID = "//Dialog/Column/Stack/Column"
    DIALOG_CONTAINER = (AppiumBy.XPATH, f"//Dialog/Column/Stack/Column")

    # 二次弹窗标题 (Dialog 作用域内原生直查首个 Text)
    DIALOG_CONFIRM_TITLE = HosBy.within_type("Dialog", target_type="Text")
    # 二次弹窗确认按钮 (Dialog 作用域内原生正则直查，对齐 iOS 新版 UI 常见确认文案)
    DIALOG_CONFIRM_BTN = HosBy.in_dialog_text(
        "^(确定|确认|确认退出|删除|确认删除|退出|退出登录|清空|放弃|不保存)$",
        match_pattern=HosBy.MATCH_REGEXP,
    )
    BTN_CONFIRM = DIALOG_CONFIRM_BTN
    TV_CONFIRM_BTN = DIALOG_CONFIRM_BTN

    # 二次弹窗取消按钮 (Dialog 作用域内原生正则直查，兼容取消/关闭)
    DIALOG_CANCEL_BTN = HosBy.in_dialog_text(
        "^(取消|关闭)$",
        match_pattern=HosBy.MATCH_REGEXP,
    )
    CANCEL_BUTTON_ID = DIALOG_CANCEL_BTN
    BTN_CANCEL = DIALOG_CANCEL_BTN
    TV_CANCEL_BTN = DIALOG_CANCEL_BTN


    # --------------------------------------------------------------------------
    # 5. 全局轻量浮层与 Toast 提示 (Toast & PromptAction)
    # --------------------------------------------------------------------------

    # 鸿蒙 ArkUI 原生 Toast / PromptAction 提示信息
    TOAST_MSG = (
        AppiumBy.XPATH,
        "//PromptAction//Text | //Toast//Text | //*[@type='PromptAction' or @type='Toast']//Text | //*[@id='toast_message']",
    )

    # --------------------------------------------------------------------------
    # 6. 动态参数化精准元素定位器工厂 (Parameterized Locators)
    # --------------------------------------------------------------------------

    @classmethod
    def get_element_by_text(cls, text: str, exact: bool = True) -> Tuple[str, str]:
        """按可见文本动态构造鸿蒙原生直查定位器（exact=True 走 HosBy.text，False 走 HosBy.text_contains）。"""
        return HosBy.text(text) if exact else HosBy.text_contains(text)

    @classmethod
    def get_title_by_text(cls, title_text: str) -> Tuple[str, str]:
        """
        根据指定标题文本精准定位导航栏或页面中的标题 Text 元素（原生 HypiumBy 直查）
        :param title_text: 页面标题文本内容
        :return: (strategy, selector)
        """
        return HosBy.type_text("Text", title_text)

    @classmethod
    def get_button_by_text(cls, btn_text: str) -> Tuple[str, str]:
        """
        根据文本精准定位通用按钮（原生 text 直查，同时兼容 Button 与可点击 Text 组件）
        :param btn_text: 按钮显示文本
        :return: (strategy, selector)
        """
        return HosBy.text(btn_text)

    @classmethod
    def get_dialog_action_by_text(cls, action_text: str) -> Tuple[str, str]:
        """
        精准定位指定弹窗 (Dialog) 内部的操作按钮或文本，避免误触底层页面元素（原生 HypiumBy 直查）
        :param action_text: 操作项文本 (如 '清空聊天记录', '确认删除')
        :return: (strategy, selector)
        """
        return HosBy.in_dialog_text(action_text)

    @classmethod
    def get_dynamic_toast_msg(cls, expected_toast: str) -> Tuple[str, str]:
        """
        根据预期文本动态模糊匹配鸿蒙 Toast / PromptAction 提示内容（原生 uitest 文本包含直查）
        :param expected_toast: 预期的 Toast 文本片段
        :return: (strategy, selector)
        """
        return HosBy.text_contains(expected_toast)











