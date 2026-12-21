# -*- coding: utf-8 -*-
"""
iOS 平台通用相册、拍照与媒体选择定位器 (XCUITest / WebDriverAgent 原生架构，已对照 TZImagePickerController 真机 DOM 校准)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _CommonAlbumLocatorIos(_CommonLocatorIos):
    """iOS 平台系统相册与媒体选择通用定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 顶部导航栏 (网格页为 BackButton/取消，预览页为自定义顶栏 navi back@2x)
    TOP_IV_BACK_BTN = (                                                                  # 左上角返回按钮 (兼顾网格页 BackButton 与预览页 navi back)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name == 'BackButton' OR name BEGINSWITH 'navi back') AND visible == 1",
    )
    TOP_TV_TITLE = (                                                                     # 中间相册标题 (如“最近项目”，TOP_IV_ACTION_BTN 直接继承 _CommonLocatorIos)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar[`visible == 1`]/XCUIElementTypeStaticText[1]",
    )
    TOP_BACK_BUTTON = (                                                                  # 右上角取消按钮 (直接退出相册回到上一业务页)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '取消' AND visible == 1",
    )
    TOP_CATEGORY_FIRST_IMAGE = (                                                         # 分类列表首张缩略图
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell[1]/XCUIElementTypeImage[1]",
    )
    TOP_CATEGORY_TEXT = (                                                                # 分类列表目录名称
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell/XCUIElementTypeStaticText[1]",
    )

    # 相册内容网格 (Cell -> Other -> Image/Button；首个拍照格 Image 带 takePicture 路径且无勾选 Button，天然隔离)
    PHOTO_CONTAINER = (                                                                  # 相册网格容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCollectionView' AND visible == 1",
    )
    PHOTO_ITEM_ID = "photo_item"
    PHOTO_ITEM = (                                                                       # 照片/视频缩略图 (跳过拍照入口与勾选角标图标；仅容器层校验 visible 避免对 30+ 节点触发 60+ 次 WDA hit-test)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell"
        "/XCUIElementTypeOther/XCUIElementTypeImage[`name == nil OR name == ''`]",
    )
    PHOTO_VIDEO_DURATTON_VIEW_ID = "video_duration"
    PHOTO_VIDEO_DURATION_VIEW = (                                                        # 视频时长标签 (如 3:07 / 0:03)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name MATCHES '\\\\d{1,2}:\\\\d{2}' AND visible == 1",
    )
    PHOTO_LONG_IMAGE_VIEW_ID = "media_tag"
    PHOTO_LONG_IMAGE_VIEW = (                                                            # 媒体类型标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'长图', 'GIF', '动图'} AND visible == 1",
    )
    PHOTO_CHECK_BUTTON_CONTAINER = (                                                     # 勾选按钮热区 (每个媒体 Cell 唯一 Button，天然跳过拍照格)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeOther/XCUIElementTypeButton[`visible == 1`]",
    )
    PHOTO_CHECK_BUTTON_ID = "photo_check"
    PHOTO_CHECK_BUTTON = PHOTO_CHECK_BUTTON_CONTAINER                                    # 勾选按钮

    # 底部操作栏 (预览 / 原图 / 发送 / 已选数字角标均为可见 XCUIElementTypeButton)
    PHOTO_PREVIEW_TEXT = (                                                               # 预览文本按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '预览' AND visible == 1",
    )
    PHOTO_ORIGINAL_TEXT = (                                                              # 原图勾选按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '原图' AND visible == 1",
    )
    PHOTO_SEND_CONTAINER = (                                                             # 发送/完成按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name BEGINSWITH '发送' OR name BEGINSWITH '完成') AND visible == 1",
    )
    PHOTO_SELECTED_COUNT_TEXT = (                                                        # 底部已选数量角标 (真实 DOM 为 name="1" 的 Button)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name MATCHES '\\\\d+' AND visible == 1",
    )
    PHOTO_SEND_TEXT = PHOTO_SEND_CONTAINER                                               # 发送/完成文本按钮

    # 预览详情页与超限提示弹窗 (预览页使用自定义顶栏，无系统 NavigationBar)
    PHOTO_PREVIEW_CHECK_BOX = (                                                          # 预览页右上角勾选框 (photo def/sel photoPickerVc@2x/@3x)
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name CONTAINS 'photoPickerVc' AND visible == 1",
    )
    PHOTO_PREVIEW_IMAGE = (                                                              # 预览页大图渲染节点 (ScrollView -> Other -> Image)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1`][1]",
    )
    TV_CONTENT = _CommonLocatorIos.DIALOG_CONFIRM_TITLE                                  # 超限弹窗内容

    # 定向过滤媒体定位器 (排除条件须用 XPath 并显式排除无 Button 的拍照格；正向匹配升级原生 Class Chain)
    _MEDIA_CELL_PREFIX = (
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[XCUIElementTypeOther/XCUIElementTypeButton"
    )
    PHOTO_ONLY_IMAGE_ITEM = (                                                            # 仅纯图片缩略图 (排除拍照格、视频与长图/GIF)
        AppiumBy.XPATH,
        f"{_MEDIA_CELL_PREFIX}"
        " and not(.//XCUIElementTypeStaticText[contains(@name, ':')])"
        " and not(.//XCUIElementTypeStaticText[@name='长图' or @name='GIF' or @name='动图'])]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[(not(@name) or @name='') and @visible='true']",
    )
    PHOTO_CHECK_BUTTON_NOT_MEDIA = (                                                     # 仅纯图片勾选框 (排除拍照格、视频与长图/GIF)
        AppiumBy.XPATH,
        f"{_MEDIA_CELL_PREFIX}"
        " and not(.//XCUIElementTypeStaticText[contains(@name, ':')])"
        " and not(.//XCUIElementTypeStaticText[@name='长图' or @name='GIF' or @name='动图'])]"
        "/XCUIElementTypeOther/XCUIElementTypeButton[@visible='true']",
    )
    PHOTO_NOT_VIDEO_ITEM = (                                                             # 不含视频缩略图 (排除拍照格与视频)
        AppiumBy.XPATH,
        f"{_MEDIA_CELL_PREFIX}"
        " and not(.//XCUIElementTypeStaticText[contains(@name, ':')])]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[(not(@name) or @name='') and @visible='true']",
    )
    PHOTO_CHECK_BUTTON_NOT_VIDEO = (                                                     # 不含视频勾选框 (排除拍照格与视频)
        AppiumBy.XPATH,
        f"{_MEDIA_CELL_PREFIX}"
        " and not(.//XCUIElementTypeStaticText[contains(@name, ':')])]"
        "/XCUIElementTypeOther/XCUIElementTypeButton[@visible='true']",
    )
    PHOTO_VIDEO_ITEM = (                                                                 # 仅视频缩略图 (VideoSendIcon 图标或时长 ":" 双特征，原生 Class Chain)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]"
        "/XCUIElementTypeCell[$((type == 'XCUIElementTypeImage' AND name CONTAINS 'VideoSendIcon')"
        " OR (type == 'XCUIElementTypeStaticText' AND name CONTAINS ':')) AND visible == 1$]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1 AND (name == nil OR name == '')`]",
    )
    _VIDEO_CELL_COND = (
        ".//XCUIElementTypeImage[contains(@name, 'VideoSendIcon')]"
        " or .//XCUIElementTypeStaticText[contains(@name, ':')]"
    )
    PHOTO_CHECK_BUTTON_VIDEO = (                                                         # 仅视频勾选/点击目标 (兼容聊天相册带勾选圈与动态相册无勾选圈点缩略图)
        AppiumBy.XPATH,
        f"//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell[{_VIDEO_CELL_COND}]"
        "/XCUIElementTypeOther/XCUIElementTypeButton[@visible='true']"
        f" | //XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell[({_VIDEO_CELL_COND})"
        " and not(XCUIElementTypeOther/XCUIElementTypeButton)]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[(not(@name) or @name='') and @visible='true']",
    )
    PHOTO_IMAGE_LONG_WEBP_GIF_ITEM = (                                                   # 长图/GIF 缩略图 (原生 Class Chain)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]"
        "/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND visible == 1 AND name IN {'长图', 'GIF', '动图'}$]"
        "/XCUIElementTypeOther/XCUIElementTypeImage[`visible == 1 AND (name == nil OR name == '')`]",
    )
    PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF = (                                           # 长图/GIF 勾选框 (原生 Class Chain)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]"
        "/XCUIElementTypeCell[$type == 'XCUIElementTypeStaticText' AND visible == 1 AND name IN {'长图', 'GIF', '动图'}$]"
        "/XCUIElementTypeOther/XCUIElementTypeButton[`visible == 1`]",
    )
    PHOTO_CHECK_BUTTON_LONG_WEBP_GIF = PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF
    PHOTO_ONLY_VIDEO_ITEM = PHOTO_VIDEO_ITEM

    # 裁剪兜底确认/取消按钮
    SYSTEM_CROP_CONFIRM_BTN = (                                                          # 裁剪确认按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'确定', '完成', '保存', '选取', '使用照片'}",
    )
    SYSTEM_CROP_CANCEL_BTN = (AppiumBy.ACCESSIBILITY_ID, "取消")                         # 裁剪取消按钮
