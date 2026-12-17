from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator, _CommonLoactroAndroid


class _ScanLocator(CommonLocator):
    """通用扫一扫页面定位器 (主页加号菜单与添加好友/群页共用，已对照 Android 真机 XML 校准)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 1. 顶部导航栏 (TOP_IV_BACK_BTN / TOP_TV_TITLE 已收录 scan_back / scan_title，直接继承 CommonLocator)
    SCAN_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/scan_header")                     # 顶部导航栏容器

    # 2. 扫码预览与取景层
    VIEW_FINDER = (AppiumBy.ID, f"{PACKAGE_ID}/view_finder")                     # 相机预览容器
    SCAN_OVERLAY = (AppiumBy.ID, f"{PACKAGE_ID}/scan_overlay")                   # 扫码框遮罩层

    # 3. 底部操作面板 (相册 / 开灯 / 我的二维码)
    SCAN_ACTIONS_PANEL = (AppiumBy.ID, f"{PACKAGE_ID}/scan_actions_panel")       # 底部操作面板容器

    BTN_ALBUM = (AppiumBy.ID, f"{PACKAGE_ID}/ll_album")                          # 相册可点击容器
    IV_ALBUM = (AppiumBy.ID, f"{PACKAGE_ID}/iv_album")                           # 相册图标
    TV_ALBUM = (AppiumBy.ID, f"{PACKAGE_ID}/tv_album")                           # 相册文案 ("相册")

    BTN_FLASH = (AppiumBy.ID, f"{PACKAGE_ID}/ll_flash")                          # 开灯/手电筒可点击容器
    IV_FLASH = (AppiumBy.ID, f"{PACKAGE_ID}/iv_flash")                           # 开灯图标
    TV_FLASH = (AppiumBy.ID, f"{PACKAGE_ID}/tv_flash")                           # 开灯文案 ("开灯")

    BTN_QRCODE = (AppiumBy.ID, f"{PACKAGE_ID}/ll_qrcode")                        # 我的二维码可点击容器
    IV_QRCODE = (AppiumBy.ID, f"{PACKAGE_ID}/iv_qrcode")                         # 我的二维码图标
    TV_QRCODE = (AppiumBy.ID, f"{PACKAGE_ID}/tv_qrcode")                         # 我的二维码文案 ("二维码")
