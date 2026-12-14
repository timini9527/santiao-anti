# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台好友资料详情页与备注标签页元素定位器 (HarmonyOS ArkUI 专享架构)
好友资料详情主页已对照鸿蒙真机 DOM 完成校准（更多/设置备注等二级子页待真机 DOM 复核）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ContactDetailLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台好友资料详情页定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # 头部个人资料区域（已对照鸿蒙真机个人详情页 DOM 校准）
    AVATAR = (AppiumBy.XPATH, "(//NavDestinationContent/Stack/Scroll/Column/__Common__//Image)[1]")   # 顶部居中头像
    TV_NAME = (AppiumBy.XPATH, "(//NavDestinationContent/Stack/Scroll/Column/Row/Text)[1]")          # 主标题显示名称（昵称/备注名）
    TV_NAME_XPATH = TV_NAME

    # 详情信息行
    INFO_NICKNAME = HosBy.text_contains("昵称", comp_type="Text")                                    # 备注态下显示的“昵称: xxx”
    ST_ID = (                                                                                        # 账号 ID 值（真机拆分为 “ID: ” + 值两段 Text，兼顾合并文案）
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[Text[@text='ID: ' or starts-with(@text, 'ID:')]]/Text[2]"
        " | //NavDestinationContent//Text[starts-with(@text, 'ID:') and string-length(@text) > 4]",
    )
    LOCATION = HosBy.text_regex(r"^(所在地|地区)", comp_type="Text")                                 # 所在地行（真机为 “所在地: 上海 长宁区”）

    # 业务功能列表项
    SET_REMARK_ITEM = HosBy.text_regex(r"^(好友资料|设置备注|备注和标签|设置备注和标签)$", comp_type="Text")  # 好友资料/设置备注入口
    RECOMMEND_ITEM = HosBy.type_text("Text", "推荐给朋友")
    MOMENTS_ITEM = HosBy.text_regex(r"^(好友动态|动态|朋友圈)$", comp_type="Text")                   # 好友动态入口
    MORE_ITEM = HosBy.text_regex(r"^(更多|更多信息)$", comp_type="Text")
    MAIN = MORE_ITEM

    # 快捷操作按钮区域（真机为三列横向卡片：拨打语音 / 拨打视频 / 发送消息）
    BOTTOM_BAR = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Row[.//Text[@text='发送消息' or @text='发消息']]"
        " | //NavDestinationContent//Column[.//Text[@text='发送消息' or @text='发消息']]",
    )
    SEND_MSG_BTN = HosBy.text_regex(r"^(发送消息|发消息)$", comp_type="Text")
    CALL_BTN = HosBy.text_regex(r"^(拨打视频|音视频通话|视频通话|拨打语音|语音通话)$", comp_type="Text")

    # === 非好友详情页面 ===
    WHITE_UNFRIEND = HosBy.text_regex(r"^(添加到通讯录|申请添加好友|添加好友)$", comp_type="Text")

    # === 添加好友页面 ===
    ADD_FRIEND_IV_AVATAR = AVATAR
    ADD_FRIEND_TV_NAME = TV_NAME
    ADD_FRIEND_TV_NAME_XPATH = TV_NAME_XPATH
    ADD_FRIEND_TV_LOCATION = LOCATION
    ADD_FRIEND_LL = (AppiumBy.XPATH, "//NavDestinationContent/Stack/Scroll/Column")
    ADD_FRIEND_TITLE_REMARK = SET_REMARK_ITEM
    ADD_FRIEND_TV_PROFILE_CARD_TITLE = HosBy.text_regex(r"^(好友资料|资料|个性签名)$", comp_type="Text")
    ADD_FRIEND_TV_PROFILE_CARD_DESC = (
        AppiumBy.XPATH,
        "//NavDestinationContent//Column[Row/Text[@text='好友资料']]/Text[1]"
        " | //NavDestinationContent//Column//Text[contains(@text, '资料')]/following-sibling::Text",
    )
    ADD_FRIEND_TITLE_MOMENTS = MOMENTS_ITEM
    ADD_FRIEND_TITLE_TV = MOMENTS_ITEM

    ADD_FRIEND_TV_NOT_FRIENDS = WHITE_UNFRIEND
    ADD_FRIEND_TV_ADD_FRIEND = WHITE_UNFRIEND
    ADD_FRIEND_TV_ADD_FRIEND_XPATH = WHITE_UNFRIEND

    # 好友详情页顶部（真机顶部导航 Row 直接位于 NavDestinationContent/Stack 下）
    IV_RIGHT = (AppiumBy.XPATH, "(//NavDestinationContent/Stack/Row/Image)[last()]")                 # 右上角更多 “...” 图标
    TOP_IV_BACK_BTN = _CommonLocatorHos.TOP_IV_BACK_BTN
    CONFIRM_TWO_BTN = _CommonLocatorHos.DIALOG_CONFIRM_BTN
    CANCEL_TWO_BTN = _CommonLocatorHos.DIALOG_CANCEL_BTN
    TOP_TV_TITLE = _CommonLocatorHos.TOP_TV_TITLE

    # 好友详情页面 - 资料卡电话号码（TODO: 需对照真机 DOM 复核）
    ROW_PROFILE_PHONE = (AppiumBy.XPATH, "//Row[.//Text[@text='电话']]")
    TV_PROFILE_PHONE_LABEL = HosBy.type_text("Text", "电话")
    TV_PROFILE_PHONE_VALUE = (AppiumBy.XPATH, "//Row[.//Text[@text='电话']]//Text[not(@text='电话')]")

    # 电话资料卡详情页面（TODO: 需对照真机 DOM 复核）
    DESIGN_BOTTOM_SHEET = _CommonLocatorHos.DIALOG_CONTAINER
    IV_CLOSE = HosBy.type_text("Text", "关闭")
    RV_LIST = HosBy.type_only("List")
    TV_PHONE = (AppiumBy.XPATH, "//Dialog//List//Text | //SheetPage//List//Text")
    IV_COPY = HosBy.type_text("Text", "复制")
    IV_CALL = HosBy.type_text("Text", "呼叫")

    # 呼叫页面
    TV_NUMBER = TV_PHONE
    TV_CALL = IV_CALL
    TV_COPY = IV_COPY
    TV_CANCEL = _CommonLocatorHos.TV_CANCEL_BTN
    CONTENT_LAYOUT = DESIGN_BOTTOM_SHEET
    CALL_TEXT = HosBy.type_text("Text", "呼叫")
    CANCEL_TEXT = HosBy.type_text("Text", "取消")

    # 更多页面（TODO: 需对照真机 DOM 复核）
    ROW_RECOMMEND = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '推荐给朋友')]]")
    TV_RECOMMEND = HosBy.text_contains("推荐给朋友", comp_type="Text")
    ROW_BLACKLIST = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '黑名单')]]")
    TV_BLACKLIST = HosBy.text_contains("黑名单", comp_type="Text")
    SWITCH_BLACKLIST = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '黑名单')]]//Toggle")
    BLACK_CANCEL_LAYOUT_ID = "__BlackCancelLayout__"
    BLACK_CANCEL_LAYOUT = HosBy.text_contains("移出黑名单", comp_type="Text")
    BLACK_CANCEL_LAYOUT_XPATH = BLACK_CANCEL_LAYOUT

    CARD_REPORT = HosBy.text_regex(r"^(投诉|举报)$", comp_type="Text")
    UNFRIEND_ITEM = HosBy.text_regex(r"^(删除|删除好友|解除好友关系)$", comp_type="Text")
    UNFRIEND_TV_UNFRIEND = UNFRIEND_ITEM

    # === 设置备注与标签页面 (RemarkSetting) ===（TODO: 需对照真机 DOM 复核）
    TV_CARD_REMARK = SET_REMARK_ITEM
    REMARK_NAME_ITEM = (AppiumBy.XPATH, "//Column[.//Text[@text='备注' or @text='备注名']]")
    ET_REMARK = HosBy.type_only("TextInput")
    REMARK_INPUT_FALLBACK = HosBy.type_only("TextInput")
    REMARK_SAVE_BTN = HosBy.text_regex(r"^(完成|保存|确定)$", comp_type="Text")
    IV_REMARK_CLEAR = (AppiumBy.XPATH, "//Row[.//TextInput]//Image[last()]")
    TV_NICKNAME_HINT = HosBy.text_contains("昵称", comp_type="Text")

    ITEM_PHONE = (AppiumBy.XPATH, "//Column[.//Text[@text='电话']]")
    ROW_ADD_PHONE = HosBy.text_contains("添加电话", comp_type="Text")
    CARD_PHONE = ITEM_PHONE
    IV_ADD_PHONE = ROW_ADD_PHONE
    RV_PHONE_LIST = HosBy.type_only("List")
    SWIPE_PHONE = (AppiumBy.XPATH, "//ListItem[.//TextInput or .//Text]")
    IV_PHONE_LEFT = (AppiumBy.XPATH, "//ListItem//Image[1]")
    TV_PHONE_VALUE = TV_PROFILE_PHONE_VALUE
    ET_PHONE_VALUE = HosBy.type_only("TextInput")
    BTN_DELETE_PHONE = HosBy.type_text("Text", "删除")

    ROOT = (AppiumBy.XPATH, "//NavDestinationContent")
    ITEM_TAG = (AppiumBy.XPATH, "//Column[.//Text[@text='标签']]")
    TV_TAG_TITLE = HosBy.type_text("Text", "标签")
    TV_PROFILE_TAG_VALUE = (AppiumBy.XPATH, "//Row[.//Text[@text='标签']]//Text[not(@text='标签')]")
    CARD_TAG = ITEM_TAG
    TV_TAG_VALUE = TV_PROFILE_TAG_VALUE
    ROW_ADD_TAG = HosBy.text_contains("添加标签", comp_type="Text")
    TV_ADD_TAG = ROW_ADD_TAG
    FB_DONE = HosBy.text_regex(r"^(完成|保存|确定)$", comp_type="Text")
    ET_SEARCH = HosBy.type_only("TextInput")
    LL_CREATE_TAG = HosBy.text_contains("新建标签", comp_type="Text")
    TV_CREATE_TAG = LL_CREATE_TAG
    ET_TAG_NAME = HosBy.type_only("TextInput")
    FB_CREATE_DONE = HosBy.text_regex(r"^(完成|确定|保存)$", comp_type="Text")
    CHIP_GROUP_ID = "__ChipGroup__"
    CHIP_GROUP = (AppiumBy.XPATH, "//Flex | //Grid")
    CHIP_GROUP_TAG_TEXTVIEWS = (AppiumBy.XPATH, "//Flex//Text | //Grid//Text")

    ITEM_MEMO = (AppiumBy.XPATH, "//Column[.//Text[@text='描述' or @text='备忘']]")
    TV_MEMO_TITLE = HosBy.text_regex(r"^(描述|备忘)$", comp_type="Text")
    TV_MEMO_VALUE = (AppiumBy.XPATH, "//Row[.//Text[@text='描述' or @text='备忘']]//Text[not(@text='描述') and not(@text='备忘')]")
    CARD_MEMO = ITEM_MEMO
    ET_MEMO = HosBy.type_only("TextArea")
    IV_MEMO_CLEAR = (AppiumBy.XPATH, "//Row[.//TextArea]//Image[last()]")
    TV_PROFILE_MEMO_VALUE = TV_MEMO_VALUE

    # 更多信息与共同群聊
    ITEM_COMMON_GROUPS = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '共同群聊')]]")
    TV_COMMON_GROUPS_TITLE = HosBy.text_contains("共同群聊", comp_type="Text")
    TV_COMMON_GROUPS_VALUE = (AppiumBy.XPATH, "//Row[.//Text[contains(@text, '共同群聊')]]//Text[not(contains(@text, '共同群聊'))]")

    # 共同群聊详情页面
    TV_SEARCH_HINT = HosBy.type_only("Search")
    COMMON_GROUP_ITEM_NAME = (AppiumBy.XPATH, "//ListItem//Text")

    @classmethod
    def get_common_group_by_name(cls, group_name: str) -> Tuple[str, str]:
        """通过共同群聊名称获取鸿蒙对应的群聊项定位器。"""
        return HosBy.type_text("Text", str(group_name))

    @classmethod
    def get_tag_element(cls, tag_name: str) -> Tuple[str, str]:
        """通过标签名称获取鸿蒙对应的标签定位器。"""
        return HosBy.type_text("Text", str(tag_name))
