from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _OtherLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台个人资料子页与二维码页定位器 (TOP_TV_TITLE / TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN / TOAST_MSG 直接继承 _CommonLoactroAndroid)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 昵称编辑框
    EDIT_NICKNAME = (AppiumBy.ID, f'{PACKAGE_ID}/edit_name')

    # 三条ID 去修改按钮
    CHANGE_ST_ID = (AppiumBy.ID, f'{PACKAGE_ID}/go_modify')
    # 三条ID 编辑框
    EDIT_ST_ID = (AppiumBy.ID, f'{PACKAGE_ID}/edit_id')

    # 我的二维码页面元素 (已对照 Android 真机 XML 校准)
    ME_QRCODE_TITLE = (AppiumBy.XPATH, f'//*[@resource-id="{PACKAGE_ID}/tv_title" and @text="我的二维码"]')  # 标题
    ME_TEXTS = (AppiumBy.XPATH, '//android.widget.TextView')
    ME_QRCODE_CARD = (AppiumBy.ID, f'{PACKAGE_ID}/cl_qrcode')                    # 二维码卡片容器
    ME_QRCODE = (AppiumBy.ID, f'{PACKAGE_ID}/iv_qrcode')                         # 二维码图片
    ME_QRCODE_AVATAR = (AppiumBy.ID, f'{PACKAGE_ID}/iv_avatar')                  # 头像
    ME_QRCODE_NAME = (                                                           # 昵称 (新版 tv_name 为外层 LinearLayout，文本在子 TextView；兼容旧版直接 TextView)
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/tv_name']//android.widget.TextView"
            f" | //*[@resource-id='{PACKAGE_ID}/tv_name' and @class='android.widget.TextView']"
        ),
    )
    ME_QRCODE_SEX = (AppiumBy.ID, f'{PACKAGE_ID}/iv_gender')                     # 性别图标
    ME_QRCODE_TIP = (                                                            # 底部扫码引导文案 ("扫描上面的二维码，加我好友")
        AppiumBy.XPATH,
        f"//*[@resource-id='{PACKAGE_ID}/cl_qrcode']//android.widget.TextView[contains(@text, '扫描') and contains(@text, '二维码')]",
    )

    # 性别元素
    MALE = (AppiumBy.ID, f'{PACKAGE_ID}/tv_male')   # 男
    FEMALE = (AppiumBy.ID, f'{PACKAGE_ID}/tv_female') # 女

    # 邮箱编辑框
    EDIT_EMAIL = (AppiumBy.ID, f'{PACKAGE_ID}/edit_email')

    # 所在地地区列表项名称
    AREA_NAME = (AppiumBy.ID, f'{PACKAGE_ID}/area_name')


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.personal.other_locator_hos import _OtherLocatorHos
from locators.personal.other_locator_ios import _OtherLocatorIos


class _OtherLocator(
    _OtherLocatorIos,
    _OtherLocatorAndroid,
    _OtherLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端个人资料子页与二维码页定位器 (自动代理至 Android / 鸿蒙 / iOS 实现类)"""

    _android_cls = _OtherLocatorAndroid
    _harmony_cls = _OtherLocatorHos
    _ios_cls = _OtherLocatorIos


