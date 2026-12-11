# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台通用相册、拍照与媒体选择定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查（TODO: 系统相册/Picker 节点结构需对照鸿蒙真机 DOM 复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _CommonAlbumLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台系统相册与媒体选择通用定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 顶部导航栏
    TOP_IV_BACK_BTN = _CommonLocatorHos.TOP_IV_BACK_BTN                                  # 左上角返回按钮
    TOP_IV_ACTION_BTN = _CommonLocatorHos.TOP_IV_ACTION_BTN                              # 右上角完成按钮
    TOP_TV_TITLE = _CommonLocatorHos.TOP_TV_TITLE                                        # 中间标题
    TOP_BACK_BUTTON = TOP_IV_BACK_BTN                                                    # 返回按钮
    TOP_TITLE_TEXT = TOP_TV_TITLE                                                        # 标题文本（切换文件夹）
    TOP_CATEGORY_FIRST_IMAGE = (AppiumBy.XPATH, "//List/ListItem[1]//Image[1]")          # 分类列表首张缩略图
    TOP_CATEGORY_TEXT = (AppiumBy.XPATH, "//List/ListItem//Text[1]")                     # 分类列表目录名称

    # 相册内容网格
    PHOTO_CONTAINER = HosBy.type_only("Grid")                                            # 相册网格容器
    PHOTO_ITEM_ID = "__PhotoItem__"
    PHOTO_ITEM = (AppiumBy.XPATH, "//GridItem//Image[1]")                                # 照片/视频缩略图
    PHOTO_VIDEO_DURATTON_VIEW_ID = "__VideoDuration__"
    PHOTO_VIDEO_DURATION_VIEW = (                                                        # 视频时长标签（如 00:05）
        AppiumBy.XPATH,
        "//GridItem//Text[contains(@text, ':')]",
    )
    PHOTO_LONG_IMAGE_VIEW_ID = "__MediaTag__"
    PHOTO_LONG_IMAGE_VIEW = (                                                            # 媒体类型标签（长图/GIF）
        AppiumBy.XPATH,
        "//GridItem//Text[@text='长图' or @text='GIF' or @text='动图']",
    )
    PHOTO_CHECK_BUTTON_CONTAINER = (AppiumBy.XPATH, "//GridItem//Checkbox")              # 勾选按钮容器
    PHOTO_CHECK_BUTTON_ID = "__PhotoCheck__"
    PHOTO_CHECK_BUTTON = (AppiumBy.XPATH, "//GridItem//Checkbox | //GridItem//Stack[Text]")  # 勾选按钮

    # 底部操作栏
    PHOTO_PREVIEW_TEXT = HosBy.type_text("Text", "预览")                                 # 预览文本按钮
    PHOTO_ORIGINAL_TEXT = HosBy.type_text("Text", "原图")                                # 原图勾选文本
    PHOTO_SEND_CONTAINER = HosBy.text_starts_with("发送", comp_type="Button")            # 发送按钮容器
    PHOTO_SELECTED_COUNT_TEXT = HosBy.text_regex("^\\d+$", comp_type="Text")             # 已选数量角标
    PHOTO_SEND_TEXT = HosBy.text_regex("^(发送|完成)(\\(\\d+\\))?$", comp_type="Text")   # 发送/完成文本按钮

    # 预览详情页与超限提示弹窗
    PHOTO_PREVIEW_CHECK_BOX = HosBy.type_only("Checkbox")                                # 预览页右上角勾选框
    TV_CONTENT = _CommonLocatorHos.DIALOG_CONFIRM_TITLE                                  # 超限弹窗内容
    BTN_OK = _CommonLocatorHos.DIALOG_CONFIRM_BTN                                        # 超限弹窗确认按钮

    # 定向过滤媒体定位器（纯图片、不含视频、仅视频、长图/GIF）
    PHOTO_ONLY_IMAGE_ITEM = (                                                            # 仅纯图片缩略图
        AppiumBy.XPATH,
        "//GridItem[not(.//Text[contains(@text, ':')]) and not(.//Text[@text='长图' or @text='GIF' or @text='动图'])]//Image[1]",
    )
    PHOTO_CHECK_BUTTON_NOT_MEDIA = (                                                     # 仅纯图片勾选框
        AppiumBy.XPATH,
        "//GridItem[not(.//Text[contains(@text, ':')]) and not(.//Text[@text='长图' or @text='GIF' or @text='动图'])]//Checkbox",
    )
    PHOTO_NOT_VIDEO_ITEM = (                                                             # 不含视频缩略图
        AppiumBy.XPATH,
        "//GridItem[not(.//Text[contains(@text, ':')])]//Image[1]",
    )
    PHOTO_CHECK_BUTTON_NOT_VIDEO = (                                                     # 不含视频勾选框
        AppiumBy.XPATH,
        "//GridItem[not(.//Text[contains(@text, ':')])]//Checkbox",
    )
    PHOTO_VIDEO_ITEM = (                                                                 # 仅视频缩略图
        AppiumBy.XPATH,
        "//GridItem[.//Text[contains(@text, ':')]]//Image[1]",
    )
    PHOTO_CHECK_BUTTON_VIDEO = (                                                         # 仅视频勾选框
        AppiumBy.XPATH,
        "//GridItem[.//Text[contains(@text, ':')]]//Checkbox",
    )
    PHOTO_IMAGE_LONG_WEBP_GIF_ITEM = (                                                   # 长图/GIF 缩略图
        AppiumBy.XPATH,
        "//GridItem[.//Text[@text='长图' or @text='GIF' or @text='动图']]//Image[1]",
    )
    PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF = (                                           # 长图/GIF 勾选框
        AppiumBy.XPATH,
        "//GridItem[.//Text[@text='长图' or @text='GIF' or @text='动图']]//Checkbox",
    )
    PHOTO_CHECK_BUTTON_LONG_WEBP_GIF = PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF
    PHOTO_ONLY_VIDEO_ITEM = PHOTO_VIDEO_ITEM

    # 裁剪兜底确认/取消按钮
    SYSTEM_CROP_CONFIRM_BTN = HosBy.text_regex("^(确定|完成|保存)$", comp_type="Text")    # 裁剪确认按钮
    SYSTEM_CROP_CANCEL_BTN = HosBy.type_text("Text", "取消")                             # 裁剪取消按钮
