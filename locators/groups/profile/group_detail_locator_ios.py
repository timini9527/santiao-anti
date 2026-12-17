# -*- coding: utf-8 -*-
"""
iOS 平台群资料页面元素定位器 (XCUITest / WebDriverAgent 原生架构，已对照真机 DOM 校准)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _GroupDetailLocatorIos(_CommonLocatorIos):
    """iOS 平台群资料页面定位器 (点击群名片进入的群资料页)"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏 (NavigationBar name="群资料")
    # =========================================================================
    TOP_IV_BACK_BTN = (                                                                 # 返回按钮 (NavigationBar 首个可见按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeButton[`visible == 1`][1]",
    )
    TOP_TV_TITLE = (                                                                    # 页面标题 ("群资料")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )

    # =========================================================================
    # 2. 页面内容区域 (群头像 / 群名称 / 群 ID / 群标签)
    # =========================================================================
    CONTENT_SCROLL = (                                                                  # 主内容容器 (包含群 ID 按钮的可见区域)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND name BEGINSWITH '群ID' AND visible == 1$][1]",
    )
    GROUP_NAME = (                                                                      # 群名称 (排除导航栏标题与底部操作按钮文案)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther/XCUIElementTypeStaticText["
        "`visible == 1 AND name != '' AND name != '群资料' AND name != '发送消息'"
        " AND name != '发消息' AND name != '加入群聊' AND name != '进入群聊'`][1]",
    )

    # 群 ID 区域 (Button: "群ID：xxxxxxxxx" + Button: "拷贝")
    GROUP_ID_ROW = (                                                                    # 群 ID 容器行
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton' AND name BEGINSWITH '群ID' AND visible == 1$][-1]",
    )
    GROUP_ID_TEXT = (                                                                   # 群 ID 文本 (如 "群ID：873190341")
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'}"
        " AND (name BEGINSWITH '群ID' OR label BEGINSWITH '群ID') AND visible == 1",
    )
    GROUP_ID_COPY = (                                                                   # 复制群 ID 按钮 ("拷贝")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'拷贝', '复制'} AND visible == 1",
    )

    # 群标签区域 (无标签时返回空集合，隔离群名称/标题/底部按钮)
    GROUP_TAGS = (                                                                      # 群标签容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]",
    )
    GROUP_TAG_ITEMS = (                                                                 # 群标签文本集合
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/**/XCUIElementTypeStaticText[`visible == 1`]",
    )

    # =========================================================================
    # 3. 底部主操作按钮 (仅命中外层 Button，避免与内部同名 StaticText 重复)
    # =========================================================================
    GROUP_ADD = (                                                                       # 底部大按钮 ("发送消息" / "加入群聊")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'发送消息', '发消息', '加入群聊', '进入群聊'} AND visible == 1",
    )

    GROUP_ID = GROUP_ID_TEXT
    IV_COPY_ID = GROUP_ID_COPY
    BTN_ACTION = GROUP_ADD
