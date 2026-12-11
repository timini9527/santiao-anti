# -*- coding: utf-8 -*-
"""
iOS 平台通用相册、拍照与媒体选择定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（TODO: 需对照真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _CommonAlbumLocatorIos(_CommonLocatorIos):
    """iOS 平台系统相册与媒体选择通用定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 顶部导航栏
    TOP_IV_BACK_BTN = _CommonLocatorIos.TOP_IV_BACK_BTN                                  # 左上角返回按钮
    TOP_IV_ACTION_BTN = _CommonLocatorIos.TOP_IV_ACTION_BTN                              # 右上角完成按钮
    TOP_TV_TITLE = _CommonLocatorIos.TOP_TV_TITLE                                        # 中间标题
    TOP_BACK_BUTTON = TOP_IV_BACK_BTN                                                    # 返回按钮
    TOP_TITLE_TEXT = TOP_TV_TITLE                                                        # 标题文本
    TOP_CATEGORY_FIRST_IMAGE = (                                                         # 分类列表首张缩略图
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell[1]/XCUIElementTypeImage[1]",
    )
    TOP_CATEGORY_TEXT = (                                                                # 分类列表目录名称
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell/XCUIElementTypeStaticText[1]",
    )

    # 相册内容网格
    PHOTO_CONTAINER = (                                                                  # 相册网格容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCollectionView' AND visible == 1",
    )
    PHOTO_ITEM_ID = "photo_item"
    PHOTO_ITEM = (                                                                       # 照片/视频缩略图
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeImage[1]",
    )
    PHOTO_VIDEO_DURATTON_VIEW_ID = "video_duration"
    PHOTO_VIDEO_DURATION_VIEW = (                                                        # 视频时长标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name MATCHES '\\\\d{1,2}:\\\\d{2}'",
    )
    PHOTO_LONG_IMAGE_VIEW_ID = "media_tag"
    PHOTO_LONG_IMAGE_VIEW = (                                                            # 媒体类型标签
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name IN {'长图', 'GIF', '动图'}",
    )
    PHOTO_CHECK_BUTTON_CONTAINER = (                                                     # 勾选按钮容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeButton",
    )
    PHOTO_CHECK_BUTTON_ID = "photo_check"
    PHOTO_CHECK_BUTTON = PHOTO_CHECK_BUTTON_CONTAINER                                    # 勾选按钮

    # 底部操作栏
    PHOTO_PREVIEW_TEXT = (AppiumBy.ACCESSIBILITY_ID, "预览")                             # 预览文本按钮
    PHOTO_ORIGINAL_TEXT = (AppiumBy.ACCESSIBILITY_ID, "原图")                            # 原图勾选文本
    PHOTO_SEND_CONTAINER = (                                                             # 发送按钮容器
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name BEGINSWITH '发送' OR name BEGINSWITH '完成')",
    )
    PHOTO_SELECTED_COUNT_TEXT = (                                                        # 已选数量角标
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name MATCHES '\\\\d+'",
    )
    PHOTO_SEND_TEXT = PHOTO_SEND_CONTAINER                                               # 发送/完成文本按钮

    # 预览详情页与超限提示弹窗
    PHOTO_PREVIEW_CHECK_BOX = (                                                          # 预览页右上角勾选框
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeNavigationBar/XCUIElementTypeButton[-1]",
    )
    PHOTO_PREVIEW_IMAGE = (                                                              # 预览页大图渲染节点
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView/XCUIElementTypeImage[1]",
    )
    TV_CONTENT = _CommonLocatorIos.DIALOG_CONFIRM_TITLE                                  # 超限弹窗内容
    BTN_OK = _CommonLocatorIos.DIALOG_CONFIRM_BTN                                        # 超限弹窗确认按钮

    # 定向过滤媒体定位器
    PHOTO_ONLY_IMAGE_ITEM = (                                                            # 仅纯图片缩略图
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[not(.//XCUIElementTypeStaticText[contains(@name, ':')]) and not(.//XCUIElementTypeStaticText[@name='长图' or @name='GIF'])]"
        "//XCUIElementTypeImage[1]",
    )
    PHOTO_CHECK_BUTTON_NOT_MEDIA = (                                                     # 仅纯图片勾选框
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[not(.//XCUIElementTypeStaticText[contains(@name, ':')]) and not(.//XCUIElementTypeStaticText[@name='长图' or @name='GIF'])]"
        "//XCUIElementTypeButton[1]",
    )
    PHOTO_NOT_VIDEO_ITEM = (                                                             # 不含视频缩略图
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[not(.//XCUIElementTypeStaticText[contains(@name, ':')])]//XCUIElementTypeImage[1]",
    )
    PHOTO_CHECK_BUTTON_NOT_VIDEO = (                                                     # 不含视频勾选框
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[not(.//XCUIElementTypeStaticText[contains(@name, ':')])]//XCUIElementTypeButton[1]",
    )
    PHOTO_VIDEO_ITEM = (                                                                 # 仅视频缩略图
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[.//XCUIElementTypeStaticText[contains(@name, ':')]]//XCUIElementTypeImage[1]",
    )
    PHOTO_CHECK_BUTTON_VIDEO = (                                                         # 仅视频勾选框
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[.//XCUIElementTypeStaticText[contains(@name, ':')]]//XCUIElementTypeButton[1]",
    )
    PHOTO_IMAGE_LONG_WEBP_GIF_ITEM = (                                                   # 长图/GIF 缩略图
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[.//XCUIElementTypeStaticText[@name='长图' or @name='GIF']]//XCUIElementTypeImage[1]",
    )
    PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF = (                                           # 长图/GIF 勾选框
        AppiumBy.XPATH,
        "//XCUIElementTypeCollectionView[@visible='true']/XCUIElementTypeCell"
        "[.//XCUIElementTypeStaticText[@name='长图' or @name='GIF']]//XCUIElementTypeButton[1]",
    )
    PHOTO_CHECK_BUTTON_LONG_WEBP_GIF = PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF
    PHOTO_ONLY_VIDEO_ITEM = PHOTO_VIDEO_ITEM

    # 裁剪兜底确认/取消按钮
    SYSTEM_CROP_CONFIRM_BTN = (                                                          # 裁剪确认按钮
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'确定', '完成', '保存', '选取', '使用照片'}",
    )
    SYSTEM_CROP_CANCEL_BTN = (AppiumBy.ACCESSIBILITY_ID, "取消")                         # 裁剪取消按钮
