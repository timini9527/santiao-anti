# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台个人详情信息页面元素定位器 (HarmonyOS ArkUI 专享架构)
字段命名与口径统一向 iOS 新版 UI 对齐，待对照鸿蒙真机 XML 逐项复核。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _PersonalLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台个人详情信息页面定位器 (顶部通用操作按钮直接继承 _CommonLocatorHos)"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 输入框清空按钮 (TODO: 待贴鸿蒙编辑页真机 XML 复核)
    CLEAR = (AppiumBy.XPATH, "//TextInput//Image[last()] | //Row[./TextInput]//Image[last()]")

    # 个人详情页主列表与顶部背景图
    RECYCLER_DETAIL_VIEW = HosBy.type_only("List")
    ENTIRE_FRAME = RECYCLER_DETAIL_VIEW
    DETAIL_IV_BG = (AppiumBy.XPATH, "(//NavDestinationContent//Image)[1]")

    # 头像与昵称头部区域 (TODO: 待贴鸿蒙个人资料页真机 XML 复核)
    ME_INFO = (AppiumBy.XPATH, "(//NavDestinationContent//List//Image)[1]")
    ME_NICKNAME = (AppiumBy.XPATH, "(//NavDestinationContent//List//Text)[1]")
    ME_EDIT = (AppiumBy.XPATH, "(//NavDestinationContent//List//Image)[2]")

    # 详情行右侧值通用列表
    DETAIL_VALUE = (
        AppiumBy.XPATH,
        "//ListItem//Text[not(@text='手机号') and not(@text='三条ID') and not(@text='我的二维码')"
        " and not(@text='性别') and not(@text='邮箱') and not(@text='所在地')]",
    )

    # 手机号行眼睛图标按钮
    ME_PHONE_EYES = (AppiumBy.XPATH, "//ListItem[.//Text[@text='手机号']]//Image[last()]")

    # 各信息行标题入口 (原生 HosBy 文本直查)
    ME_PHONE_TEXT = HosBy.type_text("Text", "手机号")
    ME_ST_ID_TEXT = HosBy.type_text("Text", "三条ID")
    ME_ST_ID = (AppiumBy.XPATH, "//ListItem[.//Text[@text='三条ID']]//Text[@text!='三条ID'][1]")

    ME_QRCODE_TEXT = HosBy.type_text("Text", "我的二维码")
    ME_QRCODE = ME_QRCODE_TEXT

    ME_SEX_TEXT = HosBy.type_text("Text", "性别")
    ME_EMAIL_TEXT = HosBy.type_text("Text", "邮箱")
    ME_LOCATION_TEXT = HosBy.type_text("Text", "所在地")

    # 所在地地区列表项名称
    ME_AREA_PROVINCE = (AppiumBy.XPATH, "//NavDestinationContent//List//ListItem//Text[1]")

    @classmethod
    def get_detail_value_locator(cls, row_title: str) -> tuple[str, str]:
        """按行标题精准定位鸿蒙个人资料行右侧值"""
        return (
            AppiumBy.XPATH,
            f"//ListItem[.//Text[@text='{row_title}']]//Text[@text!='{row_title}'][1]",
        )

