# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台个人资料子页与我的二维码页元素定位器 (HarmonyOS ArkUI 专享架构)
字段命名与口径统一向 iOS 新版 UI 对齐，待对照鸿蒙真机 XML 逐项复核。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _OtherLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台个人资料子页与二维码页定位器 (TOP_TV_TITLE / TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN / TOAST_MSG 直接继承 _CommonLocatorHos)"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 昵称编辑框
    EDIT_NICKNAME = HosBy.type_only("TextInput")

    # 三条ID 去修改按钮 / 编辑框
    CHANGE_ST_ID = HosBy.text_contains("修改")
    EDIT_ST_ID = HosBy.type_only("TextInput")

    # 我的二维码页面元素 (向 iOS 新版 UI 卡片结构对齐，待贴鸿蒙真机 XML 复核)
    ME_QRCODE_TITLE = HosBy.type_text("Text", "我的二维码")
    ME_TEXTS = HosBy.type_only("Text")
    ME_QRCODE_CARD = (AppiumBy.XPATH, "//NavDestinationContent//Column[.//Text[contains(@text, '扫描') and contains(@text, '二维码')]][last()]")
    ME_QRCODE = (AppiumBy.XPATH, "(//NavDestinationContent//Column[.//Text[contains(@text, '扫描') and contains(@text, '二维码')]][last()]//Image)[1]")
    ME_QRCODE_AVATAR = (AppiumBy.XPATH, "(//NavDestinationContent//Column[.//Text[contains(@text, '扫描') and contains(@text, '二维码')]][last()]//Row//Image)[1]")
    ME_QRCODE_NAME = (AppiumBy.XPATH, "(//NavDestinationContent//Column[.//Text[contains(@text, '扫描') and contains(@text, '二维码')]][last()]//Row//Text)[1]")
    ME_QRCODE_SEX = (AppiumBy.XPATH, "(//NavDestinationContent//Column[.//Text[contains(@text, '扫描') and contains(@text, '二维码')]][last()]//Row//Image)[last()]")
    ME_QRCODE_TIP = HosBy.type_text("Text", "扫描上面的二维码，加我好友")

    # 性别选择选项
    MALE = HosBy.type_text("Text", "男")
    FEMALE = HosBy.type_text("Text", "女")

    # 邮箱编辑框
    EDIT_EMAIL = HosBy.type_only("TextInput")

    # 所在地地区列表项名称
    AREA_NAME = (AppiumBy.XPATH, "//NavDestinationContent//List//ListItem//Text[1]")

