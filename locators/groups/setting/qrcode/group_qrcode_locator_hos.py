# -*- coding: utf-8 -*-
"""
HarmonyOS NEXT 平台群二维码页面元素定位器 (ArkUI 架构，结构向 iOS 新版 UI 对齐)
顶栏返回/标题及修改有效期确认按钮直接继承 _CommonLocatorHos。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _GroupQrCodeLocatorHos(_CommonLocatorHos):
    """HarmonyOS NEXT 平台群二维码页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    _CARD_XPATH = "//NavDestinationContent//*[(self::Column or self::Stack) and .//Text[@text='扫描上方二维码加入群聊']][last()]"

    # 1. 二维码卡片主体与基础信息
    QR_CARD_LAYOUT = (AppiumBy.XPATH, _CARD_XPATH)                                      # 二维码卡片布局
    GROUP_HEADER = (                                                                    # 群聊头像
        AppiumBy.XPATH,
        f"{_CARD_XPATH}//Image[1]",
    )
    GROUP_NAME = (                                                                      # 群聊名称
        AppiumBy.XPATH,
        f"{_CARD_XPATH}//Text[@text!='' and not(contains(@text, '群ID')) and @text!='扫描上方二维码加入群聊' and not(contains(@text, '有效'))][1]",
    )
    GROUP_CODE = (                                                                      # 群聊二维码图片
        AppiumBy.XPATH,
        f"{_CARD_XPATH}//Image[last()]",
    )
    SYSTEM_INFO = HosBy.type_text("Text", "扫描上方二维码加入群聊")                      # 系统提示文案
    QR_TIME_TIPS = HosBy.text_regex(r".*(有效|过期).*", comp_type="Text")               # 二维码有效期提示

    # 2. 操作入口与按钮
    LAYOUT_SELECT_TIME = HosBy.type_text("Text", "更改有效期")                          # 更改有效期入口
    SAVE_QRCODE_BTN = HosBy.text_regex(r".*保存图片.*", comp_type="Text")               # 保存群二维码到本地
    CARD_DOWN = SAVE_QRCODE_BTN                                                         # 二维码卡片下载
    SHARE_QRCODE_BTN = HosBy.text_regex(r".*(立即分享|分享).*", comp_type="Text")       # 分享群二维码
    CARD_SHARE = SHARE_QRCODE_BTN                                                       # 二维码卡片分享

    # 3. 修改有效期弹窗相关
    RECYCLER_VIEW = (                                                                   # 有效期选项列表
        AppiumBy.XPATH,
        "//Dialog//List | //SheetPage//List | //NavDestinationContent//List",
    )
    TV_CONTENT = HosBy.text_regex(r".*(分钟|小时|天|永久).*", comp_type="Text")          # 有效期选项文本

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
        return HosBy.text_contains(str_value, comp_type="Text")
