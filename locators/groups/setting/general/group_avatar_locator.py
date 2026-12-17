from appium.webdriver.common.appiumby import AppiumBy
from locators.groups.setting.general.group_setting_locator import _GroupSettingLocator
from locators.common.album_locator import _CommonAlbumLocatorAndroid
from locators.common.common_locator import _CommonLoactroAndroid

class _GroupAvatarLocator(_GroupSettingLocator, _CommonAlbumLocatorAndroid):
    """群头像设置页面定位器 (顶栏、底部弹窗 DESIGN_BOTTOM_SHEET 及取消按钮直接继承通用基类)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 群头像 (ACTION_TAKE_PHOTO / ACTION_PICK_GALLERY / ACTION_SAVE_IMAGE 直接继承 _GroupSettingLocator)
    GROUP_HEADER = (AppiumBy.ID, f"{PACKAGE_ID}/group_header")


    # 选择相册页面
    RECYCLER = (AppiumBy.ID, f"{PACKAGE_ID}/recycler")          # 相册列表
    IMAGE_PICTURE = (AppiumBy.ID, f"{PACKAGE_ID}/ivPicture")    # 图片
    

    # 拍照内部
    BTN_CAPTURE = (AppiumBy.ID, f"{PACKAGE_ID}/btn_capture")                # 拍照按钮
    IV_CAMERA_SWITCH = (AppiumBy.ID, f"{PACKAGE_ID}/iv_camera_switch")      # 切换镜头按钮
    IV_ARROW_DOWN = (AppiumBy.ID, f"{PACKAGE_ID}/iv_arrow_down")            # 返回按钮
    IV_CONFIRM = (AppiumBy.ID, f"{PACKAGE_ID}/iv_confirm")                  # 确认按钮
    IV_CANCEL = (AppiumBy.ID, f"{PACKAGE_ID}/iv_cancel")                    # 取消按钮




