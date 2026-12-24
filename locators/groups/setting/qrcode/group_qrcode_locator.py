from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _GroupQrCodeLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台群二维码页面定位器 (顶栏返回/标题及修改有效期确定按钮 tv_sure 直接继承 _CommonLoactroAndroid)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    QR_CARD_LAYOUT = (AppiumBy.ID, f"{PACKAGE_ID}/qr_card_layout")                  # 二维码卡片布局
    GROUP_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/group_header")                      # 群聊头像
    GROUP_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/group_name")                          # 群聊名称
    GROUP_CODE = (AppiumBy.ID, f"{PACKAGE_ID}/group_code")                          # 群聊二维码
    SYSTEM_INFO = (AppiumBy.ID, f"{PACKAGE_ID}/system_info")                        # 系统信息
    QR_TIME_TIPS = (AppiumBy.ID, f"{PACKAGE_ID}/qr_time_tips")                      # 二维码有效时间

    LAYOUT_SELECT_TIME = (AppiumBy.ID, f"{PACKAGE_ID}/layout_select_time")          # 修改有效期布局

    CARD_DOWN = (AppiumBy.ID, f"{PACKAGE_ID}/card_down")                            # 二维码卡片下载
    CARD_SHARE = (AppiumBy.ID, f"{PACKAGE_ID}/card_share")                          # 二维码卡片分享

    # 操作按钮
    SAVE_QRCODE_BTN = (AppiumBy.ID, f"{PACKAGE_ID}/group_download_code")            # 保存群二维码到本地
    SHARE_QRCODE_BTN = (AppiumBy.ID, f"{PACKAGE_ID}/tv_share")                      # 分享群二维码

    # 修改有效期相关 (确定按钮 tv_sure 直接继承通用基类 DIALOG_CONFIRM_BTN)
    RECYCLER_VIEW = (AppiumBy.ID, f"{PACKAGE_ID}/recycler_view")                    # 有效期选项列表
    TV_CONTENT_ID = f"{PACKAGE_ID}/tv_content"
    TV_CONTENT = (AppiumBy.ID, TV_CONTENT_ID)                                       # 有效期内容

    @classmethod
    def validity_option_by_text(cls, value: str) -> tuple[str, str]:
        """根据有效期的值定位"""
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
        return (AppiumBy.XPATH, f"//android.widget.TextView[@resource-id='{cls.TV_CONTENT_ID}' and @text='{str_value}']")


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.groups.setting.qrcode.group_qrcode_locator_hos import _GroupQrCodeLocatorHos
from locators.groups.setting.qrcode.group_qrcode_locator_ios import _GroupQrCodeLocatorIos


class _GroupQrCodeLocator(
    _GroupQrCodeLocatorAndroid,
    _GroupQrCodeLocatorIos,
    _GroupQrCodeLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端群二维码页面定位器代理"""

    _android_cls = _GroupQrCodeLocatorAndroid
    _harmony_cls = _GroupQrCodeLocatorHos
    _ios_cls = _GroupQrCodeLocatorIos