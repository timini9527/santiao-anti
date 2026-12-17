from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator, _CommonLoactroAndroid


""" 更新头像元素 """
class _AvatarLocator(CommonLocator):

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 拍照相关
    PHOTO_ID = (AppiumBy.ID, f'{PACKAGE_ID}/tv_take_photo')
    #

    # 从相册选择
    PHOTO_ALBUM_ID = (AppiumBy.ID, f'{PACKAGE_ID}/tv_select_from_album')
    # 每一张图片元素 (顶栏返回/标题及相册取消 ps_tv_cancel 直接继承 CommonLocator)
    IMAGE_ID = (AppiumBy.ID, f'{PACKAGE_ID}/ivPicture')
    # 右上角 剪裁
    RIGHT_CROP = (AppiumBy.ID, f'{PACKAGE_ID}/menu_crop')

    # 保存图片
    SAVE_IMAGE_ID = (AppiumBy.ID, f'{PACKAGE_ID}/tv_save_image')








