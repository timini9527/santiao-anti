from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _AddFriendLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台添加好友/群页面定位器 (已对照真机 XML 校准)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 1. 顶部导航栏元素 (TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN 直接继承 _CommonLoactroAndroid)
    TOP_TV_TITLE = (                                                            # 页面标题 (新版无 resource-id，兼容旧版 tv_title 及朋友验证页)
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/tv_title'"
            f" or @resource-id='{PACKAGE_ID}/title_tv'"
            f" or @resource-id='{PACKAGE_ID}/title'"
            f" or @resource-id='{PACKAGE_ID}/toolbar_title']"
            f" | //android.widget.TextView[@text='添加好友/群' or @text='添加朋友' or @text='添加好友' or @text='朋友验证']"
        ),
    )
    IV_TITLE_QRCODE = (AppiumBy.ID, f"{PACKAGE_ID}/iv_title_qrcode")            # 顶部二维码图标
    IV_TITLE_SCAN = (AppiumBy.ID, f"{PACKAGE_ID}/iv_title_scan")                # 顶部扫一扫图标

    # 2. 搜索框与搜索结果
    SEARCH_ENTRY_ID = f"{PACKAGE_ID}/cl_search"                                 # 搜索入口可点击容器 ID
    SEARCH_ENTRY = (AppiumBy.ID, SEARCH_ENTRY_ID)                               # 搜索入口可点击容器
    SEARCH_ENTRY_XPATH = (AppiumBy.ID, f"{PACKAGE_ID}/tv_search_hint")          # 搜索入口占位提示文本 ("三条ID/手机号/群")

    ET_SEARCH = (AppiumBy.ID, f"{PACKAGE_ID}/et_search")                        # 搜索框输入
    TV_CANCEL = _CommonLoactroAndroid.TV_CANCEL_BTN                             # 取消按钮
    RV_SEARCH_RESULTS = (AppiumBy.ID, f"{PACKAGE_ID}/rv_search_results")        # 搜索结果列表
    TV_SEARCH_KEY_MARK = (AppiumBy.ID, f"{PACKAGE_ID}/tv_search_key_mark")      # 确认搜索容器
    CL_ITEM = (AppiumBy.ID, f"{PACKAGE_ID}/cl_item")                            # 搜索结果 item
    RESULT_ITEM_TV_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/tv_name")                # 搜索结果 item 中的昵称
    RESULT_ITEM_TV_MESSAGE = (AppiumBy.ID, f"{PACKAGE_ID}/tv_message")          # 搜索结果提示信息

    # 3. 好友申请验证页
    INPUT_REMARK = (AppiumBy.ID, f"{PACKAGE_ID}/input_remark")                  # 验证备注输入框


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.friend.add_friend.add_friend_locator_hos import _AddFriendLocatorHos
from locators.friend.add_friend.add_friend_locator_ios import _AddFriendLocatorIos


class _AddFriendLocator(
    _AddFriendLocatorIos,
    _AddFriendLocatorAndroid,
    _AddFriendLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端添加朋友页面定位器代理"""

    _android_cls = _AddFriendLocatorAndroid
    _harmony_cls = _AddFriendLocatorHos
    _ios_cls = _AddFriendLocatorIos

    



