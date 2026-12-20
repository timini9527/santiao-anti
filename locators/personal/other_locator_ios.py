# -*- coding: utf-8 -*-
"""
iOS 平台个人资料子页与我的二维码页元素定位器 (XCUITest / WebDriverAgent 原生架构)
修改昵称页与个人二维码页已对照真机 DOM 校准；三条ID / 性别弹窗 / 邮箱 / 所在地子页待贴真机 XML 复核。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _OtherLocatorIos(_CommonLocatorIos):
    """iOS 平台个人资料子页与二维码页定位器 (TOP_TV_TITLE / TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN / TOAST_MSG 直接继承 _CommonLocatorIos)"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 昵称编辑框 (已对照「设置昵称」页真机 XML node_306 校准，本页唯一可见 TextField)
    EDIT_NICKNAME = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )

    # 三条ID 去修改按钮 / 编辑框 (TODO: 待贴三条ID子页真机 XML 复核)
    CHANGE_ST_ID = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label CONTAINS '修改' AND visible == 1",
    )
    EDIT_ST_ID = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )

    # 我的二维码页面元素 (已对照「我的二维码」页真机 XML node_298~node_312 校准，全端个人二维码通用)
    # 卡片容器以固定按钮「保存二维码」(node_310) 向上锁定最内层卡片 Other (node_303)
    _QRCODE_CARD_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND name == '保存二维码' AND visible == 1$][-1]"
    )
    ME_QRCODE_TITLE = (AppiumBy.ACCESSIBILITY_ID, "我的二维码")                          # 标题 (node_302)
    ME_TEXTS = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND visible == 1",
    )
    ME_QRCODE_CARD = (AppiumBy.IOS_CLASS_CHAIN, _QRCODE_CARD_CHAIN)                     # 二维码卡片容器 (node_303)
    ME_QRCODE = (                                                                       # 二维码图片 (node_304，卡片直系 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_QRCODE_CARD_CHAIN}/XCUIElementTypeImage[`visible == 1`][1]",
    )
    ME_QRCODE_AVATAR = (                                                                # 头像图片 (node_307，排除挂件与性别图标的无名 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_QRCODE_CARD_CHAIN}/XCUIElementTypeOther[`visible == 1`][1]"
        "/XCUIElementTypeImage[`visible == 1 AND (name == nil OR name == '')`][1]",
    )
    ME_QRCODE_NAME = (                                                                  # 昵称文本 (node_308，用户信息行唯一 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_QRCODE_CARD_CHAIN}/XCUIElementTypeOther[`visible == 1`][1]"
        "/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    ME_QRCODE_SEX = (                                                                   # 性别图标 (node_309: ic_girl，同步兼容男态图标命名)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND name IN {'ic_girl', 'ic_boy', 'ic_female', 'ic_male'} AND visible == 1",
    )
    ME_QRCODE_TIP = (AppiumBy.ACCESSIBILITY_ID, "扫描上面的二维码，加我好友")             # 底部扫码引导文案 (node_312)

    # 性别选择选项 (TODO: 待贴性别选择弹窗真机 XML 复核)
    MALE = (AppiumBy.ACCESSIBILITY_ID, "男")
    FEMALE = (AppiumBy.ACCESSIBILITY_ID, "女")

    # 邮箱编辑框 (TODO: 待贴设置邮箱页真机 XML 复核)
    EDIT_EMAIL = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )

    # 所在地地区列表项名称 (TODO: 待贴所在地选择页真机 XML 复核)
    AREA_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )

