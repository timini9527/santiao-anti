from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _GroupNoticeLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台群公告子页面定位器 (TOP_TV_TITLE / TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN 直接继承 _CommonLoactroAndroid)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 群公告编辑框（群设置页的群公告摘要文本统一归属 _GroupSettingLocator.GROUP_ANNOUNCEMENT_DESC）
    NOTICE_CONTENT_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/announcement_et")


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.groups.setting.notice.group_notice_locator_hos import _GroupNoticeLocatorHos
from locators.groups.setting.notice.group_notice_locator_ios import _GroupNoticeLocatorIos


class _GroupNoticeLocator(
    _GroupNoticeLocatorAndroid,
    _GroupNoticeLocatorIos,
    _GroupNoticeLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端群公告子页面定位器代理"""

    _android_cls = _GroupNoticeLocatorAndroid
    _harmony_cls = _GroupNoticeLocatorHos
    _ios_cls = _GroupNoticeLocatorIos