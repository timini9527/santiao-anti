# -*- coding: utf-8 -*-
"""
iOS 平台添加朋友页面元素定位器 (XCUITest / WebDriverAgent 原生架构，已对照真机 DOM 校准)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _AddFriendLocatorIos(_CommonLocatorIos):
    """iOS 平台添加朋友页面定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (NavigationBar name="添加朋友")
    # =========================================================================
    TOP_IV_BACK_BTN = (                                                                 # 返回按钮 (NavigationBar 首个可见按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][1]",
    )
    TOP_TV_TITLE = (                                                                    # 页面标题 ("添加朋友")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    TOP_IV_ACTION_BTN = _CommonLocatorIos.TOP_IV_ACTION_BTN                             # 右上角动作按钮
    IV_TITLE_QRCODE = (AppiumBy.ACCESSIBILITY_ID, "我的二维码")                         # 顶部我的二维码图标
    IV_TITLE_SCAN = (AppiumBy.ACCESSIBILITY_ID, "扫描二维码")                           # 顶部扫一扫图标

    # =========================================================================
    # 2. 搜索入口、输入框与搜索结果
    # =========================================================================
    SEARCH_ENTRY_ID = "三条ID/手机号/群ID"
    SEARCH_ENTRY_XPATH = (                                                              # 搜索入口提示文本
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '三条ID/手机号/群ID' AND visible == 1",
    )
    SEARCH_ENTRY = SEARCH_ENTRY_XPATH                                                   # 搜索入口点击区域

    ET_SEARCH = (                                                                       # 展开后的搜索输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTextField', 'XCUIElementTypeSearchField'} AND visible == 1",
    )
    TV_CANCEL = (                                                                       # 搜索取消按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '取消' AND visible == 1",
    )
    RV_SEARCH_RESULTS = (                                                               # 搜索结果区域容器 (真机为带分组标题的 Other 容器，兼容 Table)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeStaticText[@name='好友' or @name='群聊' or @name='用户' or @name='联系人']"
        " and XCUIElementTypeOther[XCUIElementTypeButton]]"
        " | //XCUIElementTypeTable[@visible='true']",
    )
    TV_SEARCH_KEY_MARK = (                                                              # 确认搜索行整行可点击按钮 (含 icon_search_l / "搜索："，文本被透明按钮遮挡故锚定外层 Button)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeImage[@name='icon_search_l'] or XCUIElementTypeStaticText[starts-with(@name, '搜索')]]/XCUIElementTypeButton[@visible='true']",
    )
    CL_ITEM = (                                                                         # 搜索结果行可点击整行按钮 (排除确认搜索行 icon_search_l 与顶栏取消按钮)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeButton[@visible='true'] and XCUIElementTypeImage and not(XCUIElementTypeImage[@name='icon_search_l'])]/XCUIElementTypeButton[@visible='true']",
    )
    RESULT_ITEM_TV_NAME = (                                                             # 搜索结果昵称 (被整行 Button 遮挡故 visible=false，需配合 presence 查找)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeButton[@visible='true'] and XCUIElementTypeImage and not(XCUIElementTypeImage[@name='icon_search_l'])]/XCUIElementTypeOther/XCUIElementTypeStaticText[@name!=''][1]",
    )
    RESULT_ITEM_TV_MESSAGE = (                                                          # 搜索结果副文本 / 无结果提示
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeButton[@visible='true'] and XCUIElementTypeImage and not(XCUIElementTypeImage[@name='icon_search_l'])]/XCUIElementTypeOther/XCUIElementTypeStaticText[@name!=''][2]"
        " | //XCUIElementTypeStaticText[@visible='true' and (contains(@name, '不存在') or contains(@name, '无结果') or contains(@name, '未找到'))]",
    )

    # =========================================================================
    # 3. 扫一扫 / 我的二维码入口 (兼容页顶图标)
    # =========================================================================
    SCAN_CL = IV_TITLE_SCAN
    IV_SCAN = IV_TITLE_SCAN
    TV_SCAN = IV_TITLE_SCAN
    TV_SCAN_FRIEND = IV_TITLE_SCAN

    QRCODE_CL = IV_TITLE_QRCODE
    IV_QRCODE_ICON = IV_TITLE_QRCODE
    TV_QRCODE = IV_TITLE_QRCODE
    TV_QRCODE_FRIEND = IV_TITLE_QRCODE

    MY_QRCODE_LAYOUT = IV_TITLE_QRCODE
    IV_QRCODE = IV_TITLE_QRCODE
    MY_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    MY_ID = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS 'ID' OR label CONTAINS 'ID') AND visible == 1",
    )

    # =========================================================================
    # 4. 好友申请验证页
    # =========================================================================
    INPUT_REMARK = (                                                                    # 验证备注输入框
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTextView', 'XCUIElementTypeTextField'} AND visible == 1",
    )
