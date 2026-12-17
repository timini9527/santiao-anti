from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator, _CommonLoactroAndroid

class _GroupNoticeLocator(CommonLocator):
    """群公告页面定位器 (TOP_TV_TITLE / TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN 直接继承 CommonLocator)"""
    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 编辑区域与列表
    NOTICE_CONTENT_INPUT = (AppiumBy.ID, f"{PACKAGE_ID}/announcement_et")                 # 群公告编辑框
    NOTICE_CONTENT_DISPLAY = (AppiumBy.ID, f"{PACKAGE_ID}/group_announcement_desc")       # 群公告显示文本
    
    