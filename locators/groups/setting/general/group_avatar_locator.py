from appium.webdriver.common.appiumby import AppiumBy
from locators.common.album_locator import _CommonAlbumLocatorAndroid
from locators.common.common_locator import _CommonLoactroAndroid
from locators.groups.setting.general.group_setting_locator import _GroupSettingLocatorAndroid


class _GroupAvatarLocatorAndroid(_GroupSettingLocatorAndroid, _CommonAlbumLocatorAndroid):
    """Android 平台群头像设置页面定位器 (顶栏、底部弹窗 DESIGN_BOTTOM_SHEET 及取消按钮直接继承通用基类)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 群头像 (ACTION_TAKE_PHOTO / ACTION_PICK_GALLERY / ACTION_SAVE_IMAGE 直接继承 _GroupSettingLocatorAndroid)
    GROUP_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/group_header")

    # 选择相册页面
    RECYCLER = (AppiumBy.ID, f"{PACKAGE_ID}/recycler")                                  # 相册列表
    IMAGE_PICTURE = (AppiumBy.ID, f"{PACKAGE_ID}/ivPicture")                            # 图片
    LATEST_IMAGE_PICTURE = IMAGE_PICTURE                                                # 最新第 1 张图片 (Android 首项即最新)
    PREVIEW_CONFIRM_BTN = _CommonLoactroAndroid.TOP_IV_ACTION_BTN                       # 预览/裁剪确认按钮

    # 拍照内部
    BTN_CAPTURE = (AppiumBy.ID, f"{PACKAGE_ID}/btn_capture")                            # 拍照按钮
    IV_CAMERA_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/iv_camera_switch")                  # 切换镜头按钮
    IV_ARROW_DOWN = (AppiumBy.ID, f"{PACKAGE_ID}/iv_arrow_down")                        # 返回按钮
    IV_CONFIRM = (AppiumBy.ID, f"{PACKAGE_ID}/iv_confirm")                              # 确认按钮
    IV_CANCEL = (AppiumBy.ID, f"{PACKAGE_ID}/iv_cancel")                                # 取消按钮


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.groups.setting.general.group_avatar_locator_hos import _GroupAvatarLocatorHos
from locators.groups.setting.general.group_avatar_locator_ios import _GroupAvatarLocatorIos


class _GroupAvatarLocator(
    _GroupAvatarLocatorIos,
    _GroupAvatarLocatorAndroid,
    _GroupAvatarLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端群头像设置页面定位器代理"""

    _android_cls = _GroupAvatarLocatorAndroid
    _harmony_cls = _GroupAvatarLocatorHos
    _ios_cls = _GroupAvatarLocatorIos

