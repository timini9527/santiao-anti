# -*- coding: utf-8 -*-
"""
iOS 平台好友资料详情页与备注标签页元素定位器 (XCUITest / WebDriverAgent 原生架构)
按 ACCESSIBILITY_ID > IOS_PREDICATE > IOS_CLASS_CHAIN > XPATH 优先级组织（好友详情主页已对照真机 DOM 校准）。
"""
from typing import Tuple

from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _ContactDetailLocatorIos(_CommonLocatorIos):
    """iOS 平台好友资料详情页定位器"""

    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # 头部个人资料区域 (ScrollView 内：头像 Image + 主名称 Button + 三条ID Button + 所在地 StaticText)
    AVATAR = (                                                                          # 好友头像 (ScrollView 顶部首个可见 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeImage[`visible == 1`][1]",
    )
    TV_NAME = (                                                                         # 顶部主名称 / 备注名 (真实 DOM 为 ScrollView 首个可见 Button，隔离顶栏按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeButton[`visible == 1 AND name != ''`][1]",
    )
    TV_NAME_XPATH = TV_NAME

    # 详情信息行
    INFO_NICKNAME = (                                                                   # 备注名下方展示的原始昵称行
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} AND label BEGINSWITH '昵称' AND visible == 1",
    )
    ST_ID = (                                                                           # 三条 ID (真实 DOM 为 Button "三条ID：xxx")
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'}"
        " AND (name BEGINSWITH '三条ID' OR label BEGINSWITH '三条ID' OR label BEGINSWITH 'ID:') AND visible == 1",
    )
    LOCATION = (                                                                        # 所在地 (如 "所在地：贵州 黔西南")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label BEGINSWITH '所在地' OR label BEGINSWITH '地区') AND visible == 1",
    )

    # 业务功能列表项 (好友资料 / 好友动态 / 好友圈子)
    SET_REMARK_ITEM = (                                                                 # 好友资料 / 设置备注入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'}"
        " AND label IN {'好友资料', '设置备注', '备注和标签', '设置备注和标签'} AND visible == 1",
    )
    RECOMMEND_ITEM = (AppiumBy.ACCESSIBILITY_ID, "推荐给朋友")                           # 推荐给朋友
    MOMENTS_ITEM = (                                                                    # 好友动态入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'}"
        " AND label IN {'好友动态', '动态', '朋友圈'} AND visible == 1",
    )
    MORE_ITEM = (                                                                       # 更多入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} AND label IN {'更多', '更多信息'} AND visible == 1",
    )
    MAIN = MORE_ITEM

    # 快捷操作按钮区域 (拨打语音 / 拨打视频 / 发送消息)
    BOTTOM_BAR = (                                                                      # 快捷操作按钮行容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText' AND name == '发送消息' AND visible == 1$][-1]",
    )
    SEND_MSG_BTN = (                                                                    # 发送消息按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'发送消息', '发消息'} AND visible == 1",
    )
    CALL_BTN = (                                                                        # 视频通话按钮 (与 Android video_call 对齐，避免误点排在前面的拨打语音)
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'拨打视频', '音视频通话', '视频通话'} AND visible == 1",
    )

    # === 非好友详情页面 ===
    WHITE_UNFRIEND = (                                                                  # 添加好友按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'}"
        " AND label IN {'添加到通讯录', '申请添加好友', '添加好友'} AND visible == 1",
    )

    # === 添加好友页面 ===
    ADD_FRIEND_IV_AVATAR = AVATAR
    ADD_FRIEND_TV_NAME = TV_NAME
    ADD_FRIEND_TV_NAME_XPATH = TV_NAME_XPATH
    ADD_FRIEND_TV_LOCATION = LOCATION
    ADD_FRIEND_LL = (                                                                   # 好友资料区域滚动容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]",
    )
    ADD_FRIEND_TITLE_REMARK = SET_REMARK_ITEM
    ADD_FRIEND_TV_PROFILE_CARD_TITLE = (                                                # 好友资料卡片标题 ("好友资料")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label IN {'好友资料', '资料', '个性签名'} AND visible == 1",
    )
    ADD_FRIEND_TV_PROFILE_CARD_DESC = (                                                 # 好友资料卡片描述 ("添加好友的备注名、电话、备忘等")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText'"
        " AND name IN {'好友资料', '资料', '个性签名'} AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )
    ADD_FRIEND_TITLE_MOMENTS = MOMENTS_ITEM
    ADD_FRIEND_TITLE_TV = MOMENTS_ITEM

    ADD_FRIEND_TV_NOT_FRIENDS = WHITE_UNFRIEND
    ADD_FRIEND_TV_ADD_FRIEND = WHITE_UNFRIEND
    ADD_FRIEND_TV_ADD_FRIEND_XPATH = WHITE_UNFRIEND

    # 好友详情页自定义顶部导航栏 (非原生 NavigationBar：左 Button "返回"，右 Button "...展开...")
    IV_RIGHT = (                                                                        # 右上角更多按钮 ("...展开...")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND (name CONTAINS '展开' OR name IN {'更多', 'ic_more'}) AND visible == 1",
    )
    TOP_IV_BACK_BTN = (                                                                 # 左上角返回按钮 ("返回")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'返回', 'BackButton'} AND visible == 1",
    )
    CONFIRM_TWO_BTN = _CommonLocatorIos.DIALOG_CONFIRM_BTN
    CANCEL_TWO_BTN = _CommonLocatorIos.DIALOG_CANCEL_BTN
    TOP_TV_TITLE = _CommonLocatorIos.TOP_TV_TITLE

    # 好友详情页面 - 资料卡电话号码（TODO: 需对照真机 DOM 复核）
    ROW_PROFILE_PHONE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='电话']]",
    )
    TV_PROFILE_PHONE_LABEL = (AppiumBy.ACCESSIBILITY_ID, "电话")
    TV_PROFILE_PHONE_VALUE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='电话']]//XCUIElementTypeStaticText[@label!='电话']",
    )

    # 电话资料卡详情页面
    DESIGN_BOTTOM_SHEET = _CommonLocatorIos.SYSTEM_DIALOG_CONTAINER
    IV_CLOSE = (AppiumBy.ACCESSIBILITY_ID, "关闭")
    RV_LIST = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable[`visible == 1`]")
    TV_PHONE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeSheet//XCUIElementTypeStaticText",
    )
    IV_COPY = (AppiumBy.ACCESSIBILITY_ID, "复制")
    IV_CALL = (AppiumBy.ACCESSIBILITY_ID, "呼叫")

    # 呼叫页面
    TV_NUMBER = TV_PHONE
    TV_CALL = IV_CALL
    TV_COPY = IV_COPY
    TV_CANCEL = _CommonLocatorIos.TV_CANCEL_BTN
    CONTENT_LAYOUT = DESIGN_BOTTOM_SHEET
    CALL_TEXT = (AppiumBy.ACCESSIBILITY_ID, "呼叫")
    CANCEL_TEXT = (AppiumBy.ACCESSIBILITY_ID, "取消")

    # 更多页面
    ROW_RECOMMEND = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@label, '推荐给朋友')]]",
    )
    TV_RECOMMEND = (AppiumBy.ACCESSIBILITY_ID, "推荐给朋友")
    ROW_BLACKLIST = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@label, '黑名单')]]",
    )
    TV_BLACKLIST = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label CONTAINS '黑名单'",
    )
    SWITCH_BLACKLIST = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@label, '黑名单')]]//XCUIElementTypeSwitch",
    )
    BLACK_CANCEL_LAYOUT_ID = "black_cancel_layout"
    BLACK_CANCEL_LAYOUT = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '移出黑名单'",
    )
    BLACK_CANCEL_LAYOUT_XPATH = BLACK_CANCEL_LAYOUT

    CARD_REPORT = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'投诉', '举报'}",
    )
    UNFRIEND_ITEM = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'删除', '删除好友', '解除好友关系'}",
    )
    UNFRIEND_TV_UNFRIEND = UNFRIEND_ITEM

    # === 设置备注与标签页面 (RemarkSetting) ===
    TV_CARD_REMARK = SET_REMARK_ITEM
    REMARK_NAME_ITEM = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='备注' or @label='备注名']]",
    )
    ET_REMARK = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )
    REMARK_INPUT_FALLBACK = ET_REMARK
    REMARK_SAVE_BTN = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'完成', '保存', '确定'}",
    )
    IV_REMARK_CLEAR = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'清除文本', 'Clear text'}",
    )
    TV_NICKNAME_HINT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label CONTAINS '昵称'",
    )

    ITEM_PHONE = ROW_PROFILE_PHONE
    ROW_ADD_PHONE = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '添加电话'",
    )
    CARD_PHONE = ITEM_PHONE
    IV_ADD_PHONE = ROW_ADD_PHONE
    RV_PHONE_LIST = RV_LIST
    SWIPE_PHONE = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeTable/XCUIElementTypeCell")
    IV_PHONE_LEFT = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeCell/XCUIElementTypeImage[1]")
    TV_PHONE_VALUE = TV_PROFILE_PHONE_VALUE
    ET_PHONE_VALUE = ET_REMARK
    BTN_DELETE_PHONE = (AppiumBy.ACCESSIBILITY_ID, "删除")

    ROOT = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeWindow[1]")
    ITEM_TAG = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='标签']]",
    )
    TV_TAG_TITLE = (AppiumBy.ACCESSIBILITY_ID, "标签")
    TV_PROFILE_TAG_VALUE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='标签']]//XCUIElementTypeStaticText[@label!='标签']",
    )
    CARD_TAG = ITEM_TAG
    TV_TAG_VALUE = TV_PROFILE_TAG_VALUE
    ROW_ADD_TAG = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '添加标签'",
    )
    TV_ADD_TAG = ROW_ADD_TAG
    FB_DONE = REMARK_SAVE_BTN
    ET_SEARCH = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    LL_CREATE_TAG = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '新建标签'",
    )
    TV_CREATE_TAG = LL_CREATE_TAG
    ET_TAG_NAME = ET_REMARK
    FB_CREATE_DONE = REMARK_SAVE_BTN
    CHIP_GROUP_ID = "chip_group"
    CHIP_GROUP = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeCollectionView[`visible == 1`]")
    CHIP_GROUP_TAG_TEXTVIEWS = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeCollectionView[`visible == 1`]//XCUIElementTypeStaticText",
    )

    ITEM_MEMO = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='描述' or @label='备忘']]",
    )
    TV_MEMO_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label IN {'描述', '备忘'}",
    )
    TV_MEMO_VALUE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[@label='描述' or @label='备忘']]//XCUIElementTypeStaticText[@label!='描述' and @label!='备忘']",
    )
    CARD_MEMO = ITEM_MEMO
    ET_MEMO = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeTextView', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    IV_MEMO_CLEAR = IV_REMARK_CLEAR
    TV_PROFILE_MEMO_VALUE = TV_MEMO_VALUE

    # 更多信息与共同群聊
    ITEM_COMMON_GROUPS = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@label, '共同群聊')]]",
    )
    TV_COMMON_GROUPS_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label CONTAINS '共同群聊'",
    )
    TV_COMMON_GROUPS_VALUE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[.//XCUIElementTypeStaticText[contains(@label, '共同群聊')]]//XCUIElementTypeStaticText[not(contains(@label, '共同群聊'))]",
    )

    # 共同群聊详情页面
    TV_SEARCH_HINT = ET_SEARCH
    COMMON_GROUP_ITEM_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable/XCUIElementTypeCell/XCUIElementTypeStaticText",
    )

    @classmethod
    def get_common_group_by_name(cls, group_name: str) -> Tuple[str, str]:
        """通过共同群聊名称获取 iOS 对应的群聊项定位器。"""
        safe_name = str(group_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type == 'XCUIElementTypeStaticText' AND (label == '{safe_name}' OR name == '{safe_name}')",
        )

    @classmethod
    def get_tag_element(cls, tag_name: str) -> Tuple[str, str]:
        """通过标签名称获取 iOS 对应的标签定位器。"""
        safe_name = str(tag_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type IN {{'XCUIElementTypeStaticText', 'XCUIElementTypeButton'}} AND (label == '{safe_name}' OR name == '{safe_name}')",
        )
