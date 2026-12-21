# -*- coding: utf-8 -*-
"""
HarmonyOS NEXT 平台群头像大图预览与修改页面元素定位器 (ArkUI 架构，结构向 iOS 新版 UI 对齐)
底部操作项（拍照/从相册选/保存图片/取消）直接继承 _GroupSettingLocatorHos，相册网格复用 _CommonAlbumLocatorHos。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.album_locator_hos import _CommonAlbumLocatorHos
from locators.common.hos_by import HosBy
from locators.groups.setting.general.group_setting_locator_hos import _GroupSettingLocatorHos


class _GroupAvatarLocatorHos(_GroupSettingLocatorHos):
    """HarmonyOS NEXT 平台群头像大图预览与修改页面定位器"""

    PACKAGE_ID = _GroupSettingLocatorHos.PACKAGE_ID

    # 1. 群头像大图预览页 (顶栏返回/标题直接继承 _CommonLocatorHos)
    GROUP_HEADER = (                                                                    # 群头像大图 Image
        AppiumBy.XPATH,
        "//NavDestinationContent[.//Text[@text='群头像']]//Image[last()]",
    )

    # 2. 底部操作面板
    DESIGN_BOTTOM_SHEET = (                                                             # 底部操作面板容器
        AppiumBy.XPATH,
        "//Dialog[.//Text[@text='拍照' or @text='保存图片']] | //SheetPage[.//Text[@text='拍照' or @text='保存图片']] | //ModalPage[.//Text[@text='拍照' or @text='保存图片']]",
    )

    # 3. 相册选择与预览确认页面 (直接复用 _CommonAlbumLocatorHos)
    RECYCLER = _CommonAlbumLocatorHos.PHOTO_CONTAINER                                   # 相册网格列表
    IMAGE_PICTURE = _CommonAlbumLocatorHos.PHOTO_ITEM                                   # 相册图片项
    LATEST_IMAGE_PICTURE = IMAGE_PICTURE                                                # 最新第 1 张图片 (鸿蒙首项即最新)
    PREVIEW_CONFIRM_BTN = _CommonAlbumLocatorHos.PHOTO_SEND_CONTAINER                   # 选图预览/裁剪页【完成】按钮

    # 4. 拍照内部
    BTN_CAPTURE = HosBy.text_regex(r"^(拍照|拍摄)$", comp_type="Button")                 # 拍照按钮
    IV_CAMERA_SWITCH = HosBy.text_regex(r"^(切换摄像头|翻转镜头)$", comp_type="Button")   # 切换镜头按钮
    IV_ARROW_DOWN = HosBy.text_regex(r"^(返回|取消)$", comp_type="Text")                 # 返回按钮
    IV_CONFIRM = HosBy.text_regex(r"^(确定|完成|使用照片)$", comp_type="Text")           # 确认按钮
    IV_CANCEL = HosBy.text_regex(r"^(重拍|取消)$", comp_type="Text")                     # 取消按钮
