# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台通用相册、拍照与媒体选择定位器 (HarmonyOS ArkUI 专享架构)
已对照鸿蒙真机系统 Photo Picker 完整 DOM（ThirdSelectAlbum_Gird / imageGridItem / Selector_* /
currentSelectCount / 原图 Checkbox / Complete）完成校准。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _CommonAlbumLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台系统相册与媒体选择通用定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 鸿蒙系统 Photo Picker 网格与单个媒体单元锚点（隔离底层聊天“+”号面板 Grid 与首位拍照格 PickerCamera）
    _PICKER_GRID_XPATH = "//Grid[@id='ThirdSelectAlbum_Gird']"
    _PICKER_CELL_XPATH = f"{_PICKER_GRID_XPATH}//Column[@id='imageGridItem']"

    # 顶部导航栏
    TOP_IV_BACK_BTN = HosBy.id_only("Third_Select_PickerClose")                          # 系统相册右上角关闭按钮（原生 id 直查，避免命中底层聊天页返回键）
    TOP_IV_ACTION_BTN = _CommonLocatorHos.TOP_IV_ACTION_BTN                              # 右上角完成按钮
    TOP_TV_TITLE = HosBy.text_regex("^(所有相册|图片和视频)$", comp_type="Text")           # 顶部相册分段标题
    TOP_BACK_BUTTON = TOP_IV_BACK_BTN                                                    # 返回/关闭按钮
    TOP_TITLE_TEXT = TOP_TV_TITLE                                                        # 标题文本（切换文件夹）
    TOP_CATEGORY_FIRST_IMAGE = (AppiumBy.XPATH, "//List/ListItem[1]//Image[1] | //List/ListItem[1]//CachedImage[1]")  # 分类列表首张缩略图
    TOP_CATEGORY_TEXT = (AppiumBy.XPATH, "//List/ListItem//Text[1]")                     # 分类列表目录名称

    # 相册内容网格
    PHOTO_CONTAINER = HosBy.id_only("ThirdSelectAlbum_Gird")                             # 系统相册网格容器（真机原生 id，注意官方拼写 Gird）
    PHOTO_ITEM_ID = "imageGridItem"
    PHOTO_ITEM = (AppiumBy.XPATH, _PICKER_CELL_XPATH)                                    # 照片/视频单元（Column[@id='imageGridItem'] 为可点击主体）
    PHOTO_VIDEO_DURATTON_VIEW_ID = "__VideoDuration__"
    PHOTO_VIDEO_DURATION_VIEW = (                                                        # 视频时长标签（如 00:30）
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}//Text[contains(@text, ':')]",
    )
    PHOTO_LONG_IMAGE_VIEW_ID = "__MediaTag__"
    PHOTO_LONG_IMAGE_VIEW = (                                                            # 媒体类型标签（长图/GIF）
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}//Text[@text='长图' or @text='GIF' or @text='动图']",
    )
    PHOTO_CHECK_BUTTON_CONTAINER = (                                                     # 勾选按钮可点击容器（Checkbox 为 HitTestMode.None）
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}//Column[starts-with(@id, 'Selector_')]",
    )
    PHOTO_CHECK_BUTTON_ID = "Selector_"
    PHOTO_CHECK_BUTTON = PHOTO_CHECK_BUTTON_CONTAINER                                    # 勾选按钮

    # 底部操作栏与预览入口（鸿蒙系统相册无独立“预览”按钮，直接点击已勾选图片单元进入大图预览）
    PHOTO_PREVIEW_TEXT = (                                                               # 点击当前已勾选的图片单元直接进入大图预览
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[.//Column[starts-with(@id, 'Selector_') and @checked='true']]",
    )
    PHOTO_ORIGINAL_TEXT = (                                                              # 原图勾选框（支持点击切换并准确读取 checked 状态）
        AppiumBy.XPATH,
        "//Row[@text='原图']//Checkbox | //ModalPage//Row[.//Text[@text='原图']]//Checkbox",
    )
    PHOTO_SEND_CONTAINER = HosBy.id_only("Complete")                                     # 完成/发送按钮（网格页与预览页均为原生 id=Complete）
    PHOTO_SELECTED_COUNT_TEXT = HosBy.id_only("currentSelectCount")                      # 已选数量文案（如 “已选 1/9”）
    PHOTO_SEND_TEXT = PHOTO_SEND_CONTAINER                                               # 完成/发送按钮

    # 预览详情页与超限提示弹窗（已对照鸿蒙真机 PhotoDisplayArea 预览页 DOM 校准）
    PHOTO_PREVIEW_CHECK_BOX = (                                                          # 预览页勾选框（限定在 PhotoDisplayArea 内，避免误命中网格页）
        AppiumBy.XPATH,
        "//Stack[@id='PhotoDisplayArea']//Checkbox[starts-with(@id, 'Checkbox_')]",
    )
    PHOTO_PREVIEW_IMAGE = HosBy.id_only("image_pixmap")                                  # 预览页大图真实渲染区域（用于对齐 dHash 中心裁切框）
    TV_CONTENT = _CommonLocatorHos.DIALOG_CONFIRM_TITLE                                  # 超限弹窗内容
    BTN_OK = _CommonLocatorHos.DIALOG_CONFIRM_BTN                                        # 超限弹窗确认按钮

    # 定向过滤媒体定位器（纯图片、不含视频、仅视频、长图/GIF）
    PHOTO_ONLY_IMAGE_ITEM = (                                                            # 仅纯图片单元
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[not(.//Text[contains(@text, ':')]) and not(.//Text[@text='长图' or @text='GIF' or @text='动图'])]",
    )
    PHOTO_CHECK_BUTTON_NOT_MEDIA = (                                                     # 仅纯图片勾选框
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[not(.//Text[contains(@text, ':')]) and not(.//Text[@text='长图' or @text='GIF' or @text='动图'])]//Column[starts-with(@id, 'Selector_')]",
    )
    PHOTO_NOT_VIDEO_ITEM = (                                                             # 不含视频单元
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[not(.//Text[contains(@text, ':')])]",
    )
    PHOTO_CHECK_BUTTON_NOT_VIDEO = (                                                     # 不含视频勾选框
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[not(.//Text[contains(@text, ':')])]//Column[starts-with(@id, 'Selector_')]",
    )
    PHOTO_VIDEO_ITEM = (                                                                 # 仅视频单元
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[.//Text[contains(@text, ':')]]",
    )
    PHOTO_CHECK_BUTTON_VIDEO = (                                                         # 仅视频勾选框
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[.//Text[contains(@text, ':')]]//Column[starts-with(@id, 'Selector_')]",
    )
    PHOTO_IMAGE_LONG_WEBP_GIF_ITEM = (                                                   # 长图/GIF 单元
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[.//Text[@text='长图' or @text='GIF' or @text='动图']]",
    )
    PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF = (                                           # 长图/GIF 勾选框
        AppiumBy.XPATH,
        f"{_PICKER_CELL_XPATH}[.//Text[@text='长图' or @text='GIF' or @text='动图']]//Column[starts-with(@id, 'Selector_')]",
    )
    PHOTO_CHECK_BUTTON_LONG_WEBP_GIF = PHOTO_CHECK_BUTTON_IMAGE_LONG_WEBP_GIF
    PHOTO_ONLY_VIDEO_ITEM = PHOTO_VIDEO_ITEM

    # 裁剪兜底确认/取消按钮
    SYSTEM_CROP_CONFIRM_BTN = HosBy.text_regex("^(确定|完成|保存)$")                     # 裁剪确认按钮
    SYSTEM_CROP_CANCEL_BTN = HosBy.text("取消")                                          # 裁剪取消按钮
