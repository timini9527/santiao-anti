# -*- coding: utf-8 -*-
"""
iOS 平台群二维码页面元素定位器 (XCUITest / WebDriverAgent 原生架构，已对照真机 DOM 校准)
顶栏返回/标题及修改有效期确认按钮直接继承 _CommonLocatorIos。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _GroupQrCodeLocatorIos(_CommonLocatorIos):
    """iOS 平台群二维码页面定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    _CARD_BODY_CHAIN = (
        "**/XCUIElementTypeOther["
        "$type == 'XCUIElementTypeStaticText' AND name == '扫描上方二维码加入群聊' AND visible == 1$"
        "][-1]"
    )

    # 1. 二维码卡片主体与基础信息
    QR_CARD_LAYOUT = (AppiumBy.IOS_CLASS_CHAIN, _CARD_BODY_CHAIN)                       # 二维码卡片布局
    GROUP_HEADER = (                                                                    # 群聊头像 (卡片外层容器内位于主体上方的头像 Image)
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeOther/XCUIElementTypeStaticText[@name='扫描上方二维码加入群聊']]"
        "/XCUIElementTypeImage[@visible='true'][1]",
    )
    GROUP_NAME = (                                                                      # 群聊名称 (卡片内首个可见 StaticText)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CARD_BODY_CHAIN}/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    GROUP_CODE = (                                                                      # 群聊二维码图片 (卡片内直属 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CARD_BODY_CHAIN}/XCUIElementTypeImage[`visible == 1`][1]",
    )
    SYSTEM_INFO = (AppiumBy.ACCESSIBILITY_ID, "扫描上方二维码加入群聊")                  # 系统提示文案
    QR_TIME_TIPS = (                                                                    # 二维码有效期提示 (如 "该二维码永久有效")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '有效' OR name CONTAINS '过期') AND visible == 1",
    )

    # 2. 操作入口与按钮 (iOS 真机按钮 name 含前导空格 "  保存图片" / "  立即分享"，使用 CONTAINS 精准兼容)
    LAYOUT_SELECT_TIME = (                                                              # 更改有效期按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '更改有效期' AND visible == 1",
    )
    SAVE_QRCODE_BTN = (                                                                 # 保存群二维码到本地
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS '保存图片' AND visible == 1",
    )
    CARD_DOWN = SAVE_QRCODE_BTN                                                         # 二维码卡片下载
    SHARE_QRCODE_BTN = (                                                                # 分享群二维码
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '立即分享' OR name CONTAINS '分享') AND visible == 1",
    )
    CARD_SHARE = SHARE_QRCODE_BTN                                                       # 二维码卡片分享

    # 3. 修改有效期弹窗相关
    RECYCLER_VIEW = (                                                                   # 有效期选项列表容器
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTable', 'XCUIElementTypePicker', 'XCUIElementTypeCollectionView'} AND visible == 1",
    )
    TV_CONTENT = (                                                                      # 有效期选项文本
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} "
        "AND (name CONTAINS '分钟' OR name CONTAINS '小时' OR name CONTAINS '天' OR name CONTAINS '永久') "
        "AND visible == 1",
    )

    @classmethod
    def validity_option_by_text(cls, value: str) -> Tuple[str, str]:
        """根据有效期键值定位对应选项"""
        mapping = {
            "30m": "30分钟",
            "2h": "2小时",
            "24h": "24小时",
            "7d": "7天内",
            "30d": "30天内",
            "90d": "90天内",
            "forever": "永久有效",
        }
        str_value = mapping.get(value)
        if str_value is None:
            raise ValueError(f"不支持的有效期: {value}")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeStaticText', 'XCUIElementTypeButton'}} "
            f"AND name CONTAINS '{str_value}' AND visible == 1",
        )
