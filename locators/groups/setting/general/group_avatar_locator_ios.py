# -*- coding: utf-8 -*-
"""
iOS 平台群头像大图预览与修改页面元素定位器 (XCUITest / WebDriverAgent 原生架构，已对照真机 DOM 校准)
底部操作项（拍照/从相册选/保存图片/取消）直接继承 _GroupSettingLocatorIos，相册网格复用 _CommonAlbumLocatorIos。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.album_locator_ios import _CommonAlbumLocatorIos
from locators.groups.setting.general.group_setting_locator_ios import _GroupSettingLocatorIos


class _GroupAvatarLocatorIos(_GroupSettingLocatorIos):
    """iOS 平台群头像大图预览与修改页面定位器"""

    PACKAGE_ID = _GroupSettingLocatorIos.PACKAGE_ID

    # 1. 群头像大图预览页 (锚定 NavigationBar[@name='群头像']，避免过场期误命中群设置页残留图片；顶栏返回键直接继承 _CommonLocatorIos)
    GROUP_HEADER = (                                                                    # 群头像大图 Image (bounds=[16,243][374,601])
        AppiumBy.XPATH,
        "//XCUIElementTypeNavigationBar[@name='群头像']/following-sibling::XCUIElementTypeOther"
        "//XCUIElementTypeImage[@visible='true'][1]",
    )
    TOP_IV_ACTION_BTN = (                                                               # 右上角无文案更多按钮 ("...")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`name == '群头像' AND visible == 1`]/XCUIElementTypeButton[`visible == 1`][-1]",
    )

    # 2. 底部操作面板 (拍照 / 从相册选 / 保存图片 / 取消)
    DESIGN_BOTTOM_SHEET = (                                                             # 底部操作选项 Table 容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[$type == 'XCUIElementTypeStaticText' "
        "AND name IN {'拍照', '从相册选', '从相册选择', '保存图片'} AND visible == 1$]",
    )

    # 3. 相册选择与预览确认页面 (网格直接复用 _CommonAlbumLocatorIos；预览确认按钮已对照真机 DOM 校准)
    RECYCLER = _CommonAlbumLocatorIos.PHOTO_CONTAINER                                   # 相册网格列表
    IMAGE_PICTURE = _CommonAlbumLocatorIos.PHOTO_ITEM                                   # 相册图片项
    LATEST_IMAGE_PICTURE = (                                                            # 相册最新第 1 张图 (跳过拍照格取底部末尾 Cell，单节点直达免全量序列化)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]"
        "/XCUIElementTypeCell[$type == 'XCUIElementTypeImage' AND (name == nil OR name == '')$][-1]",
    )
    PREVIEW_CONFIRM_BTN = (                                                             # 选图预览/裁剪页右下角【完成】按钮 (node_29)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'完成', '确定', '使用照片'} AND visible == 1",
    )

    # 4. 拍照内部 (系统相机控件)
    BTN_CAPTURE = (                                                                     # 拍照快门按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'PhotoCapture', '拍照', '拍摄'} AND visible == 1",
    )
    IV_CAMERA_SWITCH = (                                                                # 切换前后镜头按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'FrontBackFacingCameraChooser', '切换摄像头', '翻转镜头'} AND visible == 1",
    )
    IV_ARROW_DOWN = (                                                                   # 相机取消/返回按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'Cancel', '取消', '返回'} AND visible == 1",
    )
    IV_CONFIRM = (                                                                      # 拍照确认使用按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'使用照片', 'Use Photo', '确定', '完成'} AND visible == 1",
    )
    IV_CANCEL = (                                                                       # 拍照重拍/取消按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'重拍', 'Retake', '取消'} AND visible == 1",
    )
