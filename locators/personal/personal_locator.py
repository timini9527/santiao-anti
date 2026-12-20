from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


""" 个人详情信息页面 """
class _PersonalLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台个人详情信息页面定位器 (顶部通用操作按钮直接继承 _CommonLoactroAndroid)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 公用清空按钮 (TOP_IV_ACTION_BTN / TOP_IV_BACK_BTN / TV_CONFIRM_BTN 直接继承 _CommonLoactroAndroid)
    CLEAR = (AppiumBy.ID, f'{PACKAGE_ID}/btn_clear')   # 清空

    # 个人详情页的列表容器
    RECYCLER_DETAIL_VIEW = (AppiumBy.ID, f'{PACKAGE_ID}/recycler_detail_view')
    # 详情页背景图片
    DETAIL_IV_BG = (AppiumBy.ID, f'{PACKAGE_ID}/detail_iv_bg')

    # 头像
    ME_INFO = (AppiumBy.ID, f'{PACKAGE_ID}/detail_iv_avatar')

    # 昵称
    ME_NICKNAME = (AppiumBy.ID, f'{PACKAGE_ID}/detail_tv_nickname')
    # 编辑昵称按钮
    ME_EDIT = (AppiumBy.ID, f'{PACKAGE_ID}/detail_iv_change_nickname')

    # 整个框 The entire frame
    ENTIRE_FRAME = (AppiumBy.ID, f'{PACKAGE_ID}/root_layout')
    # 详细值 0-手机号，1-三条ID，2-二维码，3-性别，4-邮箱，5-所在地
    DETAIL_VALUE = (AppiumBy.ID, f'{PACKAGE_ID}/tv_value')
    # 图标按钮包含：手机号眼睛是否隐藏、二维码
    ME_PHONE_EYES = (AppiumBy.ID, f'{PACKAGE_ID}/iv_extra_icon')

    # 手机号
    ME_PHONE_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("手机号")')

    # 三条ID
    ME_ST_ID_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("三条ID")')
    ME_ST_ID = (AppiumBy.ID, f'{PACKAGE_ID}/my_id')

    # 我的二维码
    ME_QRCODE_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("我的二维码")')
    ME_QRCODE = (AppiumBy.ID, f'{PACKAGE_ID}/iv_qrcode')

    # 性别
    ME_SEX_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("性别")')

    # 邮箱
    ME_EMAIL_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("邮箱")')

    # 所在地
    ME_LOCATION_TEXT = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("所在地")')
    ME_AREA_PROVINCE = (AppiumBy.ID, f'{PACKAGE_ID}/area_name') # 省区

    @classmethod
    def get_detail_value_locator(cls, row_title: str) -> tuple[str, str]:
        """按行标题定位对应行内的 tv_value 值节点（与 iOS / 鸿蒙保持三端对称）"""
        return (
            AppiumBy.XPATH,
            f'//*[@text="{row_title}"]/..//*[@resource-id="{cls.PACKAGE_ID}/tv_value"]',
        )


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.personal.personal_locator_hos import _PersonalLocatorHos
from locators.personal.personal_locator_ios import _PersonalLocatorIos


class _PersonalLocator(
    _PersonalLocatorIos,
    _PersonalLocatorAndroid,
    _PersonalLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端个人详情信息页面定位器 (自动代理至 Android / 鸿蒙 / iOS 实现类)"""

    _android_cls = _PersonalLocatorAndroid
    _harmony_cls = _PersonalLocatorHos
    _ios_cls = _PersonalLocatorIos
