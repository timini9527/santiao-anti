# -*- coding: utf-8 -*-
"""
iOS 平台个人详情信息页面元素定位器 (XCUITest / WebDriverAgent 原生架构)
个人信息主页及输入清空按钮已对照真机 DOM 校准；地区列表子页待贴对应子页 XML 复核。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _PersonalLocatorIos(_CommonLocatorIos):
    """iOS 平台个人详情信息页面定位器 (顶部通用操作按钮直接继承 _CommonLocatorIos)"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 输入框清空按钮 (已对照修改昵称页真机 XML node_307 校准，原生 ACCESSIBILITY_ID 直达)
    CLEAR = (AppiumBy.ACCESSIBILITY_ID, "清除文本")

    # 个人详情页主列表与顶部背景图 (node_298 / node_299)
    RECYCLER_DETAIL_VIEW = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]",
    )
    ENTIRE_FRAME = RECYCLER_DETAIL_VIEW
    DETAIL_IV_BG = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeImage[1]",
    )

    # 头部头像区域 (node_303：头像本体 Image 为 visible=false、ic change avatar 按钮为 enabled=false，锁定最内层包裹容器)
    ME_INFO = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND name == 'ic change avatar'$][-1]",
    )

    # 头部昵称文本与编辑按钮 (node_308 -> node_309 StaticText + node_310 Button[ic modify information])
    ME_NICKNAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND name == 'ic modify information' AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    ME_EDIT = (AppiumBy.ACCESSIBILITY_ID, "ic modify information")

    # 详情行右侧值通用列表 (排除 6 个固定行标题；按行精准取值优先走 get_detail_value_locator 规避「我的二维码」无值行导致的索引偏移)
    DETAIL_VALUE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeStaticText[`visible == 1 AND NOT (label IN {'手机号', '三条ID', '我的二维码', '性别', '邮箱', '所在地'})`]",
    )

    # 手机号行眼睛图标按钮 (node_315：闭眼态与睁眼态均复用 name="login pw show"，通过 value="1"/"" 区分状态)
    ME_PHONE_EYES = (AppiumBy.ACCESSIBILITY_ID, "login pw show")

    # 各信息行标题入口 (已对照真机 DOM 校准，原生 ACCESSIBILITY_ID 极速直达)
    ME_PHONE_TEXT = (AppiumBy.ACCESSIBILITY_ID, "手机号")
    ME_ST_ID_TEXT = (AppiumBy.ACCESSIBILITY_ID, "三条ID")
    ME_ST_ID = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
        "[$type == 'XCUIElementTypeStaticText' AND label == '三条ID' AND visible == 1$]"
        "/XCUIElementTypeStaticText[`label != '三条ID' AND visible == 1`][1]",
    )

    ME_QRCODE_TEXT = (AppiumBy.ACCESSIBILITY_ID, "我的二维码")
    ME_QRCODE = ME_QRCODE_TEXT

    ME_SEX_TEXT = (AppiumBy.ACCESSIBILITY_ID, "性别")
    ME_EMAIL_TEXT = (AppiumBy.ACCESSIBILITY_ID, "邮箱")
    ME_LOCATION_TEXT = (AppiumBy.ACCESSIBILITY_ID, "所在地")

    # 所在地地区列表项名称 (TODO: 待贴所在地选择页真机 XML 复核)
    ME_AREA_PROVINCE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )

    @classmethod
    def get_detail_value_locator(cls, row_title: str) -> tuple[str, str]:
        """按行标题精准定位 iOS 个人资料行右侧值（兼容部分行 value 排在 title 之前、以及空值行不串位）"""
        safe_title = str(row_title).replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
            f"[$type == 'XCUIElementTypeStaticText' AND label == '{safe_title}' AND visible == 1$]"
            f"/XCUIElementTypeStaticText[`label != '{safe_title}' AND visible == 1`][1]",
        )

