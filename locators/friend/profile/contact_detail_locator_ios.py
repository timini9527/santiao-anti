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

    # 头部个人资料区域 (iOS 资料详情页 ScrollView 存在同级全屏透明叠层，WDA 会将内容子节点标为 visible=false，
    # 因此统一锚定前景 ScrollView[`visible == 1`] 作用域，内层节点不强绑 visible == 1，配合 Page 层 presence 查找)
    AVATAR = (                                                                          # 好友头像 (ScrollView 顶部首个 Image)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeImage[1]",
    )
    TV_NAME = (                                                                         # 顶部主名称 / 备注名 (真实 DOM 为 ScrollView 首个 Button，隔离顶栏按钮)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeButton[`name != ''`][1]",
    )
    TV_NAME_XPATH = TV_NAME

    # 详情信息行
    INFO_NICKNAME = (                                                                   # 备注名下方展示的原始昵称行 ("昵称：xxx")
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} AND label BEGINSWITH '昵称'",
    )
    ST_ID = (                                                                           # 三条 ID (真实 DOM 为 Button "三条ID：xxx")
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'}"
        " AND (name BEGINSWITH '三条ID' OR label BEGINSWITH '三条ID' OR label BEGINSWITH 'ID:')",
    )
    LOCATION = (                                                                        # 所在地 (如 "所在地：澳门 风顺堂区")
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (label BEGINSWITH '所在地' OR label BEGINSWITH '地区')",
    )

    # 业务功能列表项 (限定在前景 ScrollView 内，避免与好友资料设置页顶栏标题「好友资料」冲突)
    SET_REMARK_ITEM = (                                                                 # 好友资料 / 设置备注入口
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeStaticText"
        "[`label IN {'好友资料', '设置备注', '备注和标签', '设置备注和标签'}`][1]",
    )
    RECOMMEND_ITEM = (AppiumBy.ACCESSIBILITY_ID, "推荐给朋友")                           # 推荐给朋友
    MOMENTS_ITEM = (                                                                    # 好友动态入口
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeStaticText"
        "[`label IN {'好友动态', '动态', '朋友圈'}`][1]",
    )
    MORE_ITEM = (                                                                       # 更多入口
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeStaticText', 'XCUIElementTypeButton'} AND label IN {'更多', '更多信息'}",
    )
    MAIN = MORE_ITEM

    # 快捷操作按钮区域 (拨打语音 / 拨打视频 / 发送消息)
    BOTTOM_BAR = (                                                                      # 快捷操作按钮行容器
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND name == '发送消息'$][-1]",
    )
    SEND_MSG_BTN = (                                                                    # 发送消息按钮
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeStaticText"
        "[`label IN {'发送消息', '发消息'}`][1]",
    )
    CALL_BTN = (                                                                        # 视频通话按钮 (与 Android video_call 对齐，避免误点排在前面的拨打语音)
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeStaticText"
        "[`label IN {'拨打视频', '音视频通话', '视频通话'}`][1]",
    )

    # === 非好友详情页面 ===
    WHITE_UNFRIEND = (                                                                  # 添加好友按钮
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'}"
        " AND label IN {'添加到通讯录', '申请添加好友', '添加好友'}",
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
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeStaticText"
        "[`label IN {'好友资料', '资料', '个性签名'}`][1]",
    )
    ADD_FRIEND_TV_PROFILE_CARD_DESC = (                                                 # 好友资料卡片描述 ("添加好友的备注名、电话、备忘等")
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND name IN {'好友资料', '资料', '个性签名'}$][-1]"
        "/XCUIElementTypeStaticText[2]",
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

    # 好友详情页面 - 资料卡电话号码（已对照图一实机 DOM 校准：详情卡号码为嵌套在行内 Other 下的多个 Button，排除「全部」按钮）
    ROW_PROFILE_PHONE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '电话'$][-1]",
    )
    TV_PROFILE_PHONE_LABEL = (AppiumBy.ACCESSIBILITY_ID, "电话")
    TV_PROFILE_PHONE_VALUE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '电话'$][-1]"
        "/**/XCUIElementTypeButton[`label != '全部' AND name != ''`]",
    )

    # 电话资料卡详情页面（已对照图二「全部」底部弹窗实机 DOM 校准）
    _PHONE_SHEET_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeButton'"
        " AND name == 'c glass close' AND visible == 1$][-1]"
    )
    DESIGN_BOTTOM_SHEET = (AppiumBy.IOS_CLASS_CHAIN, _PHONE_SHEET_CHAIN)
    IV_CLOSE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name IN {'c glass close', '关闭'} AND visible == 1",
    )
    RV_LIST = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_PHONE_SHEET_CHAIN}/XCUIElementTypeTable[`visible == 1`]",
    )
    TV_PHONE = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_PHONE_SHEET_CHAIN}/XCUIElementTypeTable[`visible == 1`]"
        "/XCUIElementTypeCell/XCUIElementTypeStaticText[`visible == 1`]",
    )
    IV_COPY = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_PHONE_SHEET_CHAIN}/XCUIElementTypeTable[`visible == 1`]"
        "/XCUIElementTypeCell/XCUIElementTypeButton[`name IN {'Group 799', '复制'} AND visible == 1`]",
    )
    IV_CALL = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_PHONE_SHEET_CHAIN}/XCUIElementTypeTable[`visible == 1`]"
        "/XCUIElementTypeCell/XCUIElementTypeButton[`name IN {'Group 800', '呼叫'} AND visible == 1`]",
    )

    # 呼叫页面
    TV_NUMBER = TV_PHONE
    TV_CALL = (AppiumBy.ACCESSIBILITY_ID, "呼叫")
    TV_COPY = (AppiumBy.ACCESSIBILITY_ID, "复制")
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

    # === 设置备注与标签页面 (RemarkSetting：好友资料页与编辑备注页已对照真机 DOM 校准) ===
    TV_CARD_REMARK = SET_REMARK_ITEM
    REMARK_NAME_ITEM = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'备注', '备注名'} AND visible == 1$][-1]",
    )
    ET_REMARK = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'备注', '备注名'} AND visible == 1$][-1]"
        "/**/XCUIElementTypeTextView[`visible == 1`][1]",
    )
    REMARK_INPUT_FALLBACK = ET_REMARK
    REMARK_SAVE_BTN = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label IN {'完成', '保存', '确定'} AND visible == 1",
    )
    IV_REMARK_CLEAR = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'备注', '备注名'} AND visible == 1$][-1]"
        "/**/XCUIElementTypeButton[`name IN {'关闭', '清除文本', 'Clear text'} AND visible == 1`][1]",
    )
    TV_NICKNAME_HINT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label CONTAINS '昵称'",
    )

    ITEM_PHONE = ROW_PROFILE_PHONE
    ROW_ADD_PHONE = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND label CONTAINS '添加电话' AND visible == 1",
    )
    CARD_PHONE = ITEM_PHONE
    IV_ADD_PHONE = ROW_ADD_PHONE
    RV_PHONE_LIST = RV_LIST
    SWIPE_PHONE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeTextField' AND visible == 1$][-1]",
    )
    IV_PHONE_LEFT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == 'ic info note clear' AND visible == 1",
    )
    # 好友资料设置页电话值（行内第 2 个直属 StaticText，与详情卡多按钮结构独立区分）
    TV_PHONE_VALUE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '电话'$][-1]"
        "/XCUIElementTypeStaticText[2]",
    )
    ET_PHONE_VALUE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )
    # 电话行左滑/点减号后露出的红色垃圾桶删除按钮（WDA 中未设 name/label 实为 nil，故按电话行结构定位并排除左侧减号）
    BTN_DELETE_PHONE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeTextField' AND visible == 1$]"
        "/XCUIElementTypeButton[`NOT (name == 'ic info note clear') AND visible == 1`][1]",
    )

    ROOT = (AppiumBy.IOS_CLASS_CHAIN, "**/XCUIElementTypeWindow[1]")
    ITEM_TAG = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '标签' AND visible == 1$][-1]",
    )
    TV_TAG_TITLE = (AppiumBy.ACCESSIBILITY_ID, "标签")
    TV_PROFILE_TAG_VALUE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '标签'$][-1]"
        "/XCUIElementTypeStaticText[2]",
    )
    CARD_TAG = ITEM_TAG
    TV_TAG_VALUE = TV_PROFILE_TAG_VALUE
    ROW_ADD_TAG = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '标签' AND visible == 1$][-1]"
        "/XCUIElementTypeOther[`visible == 1`][1]",
    )
    TV_ADD_TAG = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label == '标签' AND visible == 1$][-1]"
        "/XCUIElementTypeOther[`visible == 1`][1]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    FB_DONE = REMARK_SAVE_BTN
    ET_SEARCH = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeSearchField', 'XCUIElementTypeTextField'} AND visible == 1",
    )
    # 编辑标签 / 新建标签弹层根容器（已对照真机 DOM 校准：编辑标签内为 ScrollView，新建标签内为 TextView + 完成按钮）
    _TAG_SHEET_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText'"
        " AND name == '编辑标签' AND visible == 1$][-1]"
    )
    _CREATE_TAG_SHEET_CHAIN = (
        "**/XCUIElementTypeOther[$type == 'XCUIElementTypeStaticText'"
        " AND name == '新建标签' AND visible == 1$][-1]"
    )
    LL_CREATE_TAG = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TAG_SHEET_CHAIN}/**/XCUIElementTypeStaticText[`label == '新建标签' AND visible == 1`][1]",
    )
    TV_CREATE_TAG = LL_CREATE_TAG
    ET_TAG_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CREATE_TAG_SHEET_CHAIN}/**/XCUIElementTypeTextView[`visible == 1`][1]",
    )
    FB_CREATE_DONE = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_CREATE_TAG_SHEET_CHAIN}/XCUIElementTypeButton[`label IN {{'完成', '确定', '保存'}} AND visible == 1`][1]",
    )
    CHIP_GROUP_ID = "chip_group"
    CHIP_GROUP = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TAG_SHEET_CHAIN}/XCUIElementTypeScrollView[`visible == 1`]",
    )
    CHIP_GROUP_TAG_TEXTVIEWS = (
        AppiumBy.IOS_CLASS_CHAIN,
        f"{_TAG_SHEET_CHAIN}/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeStaticText[`visible == 1`]",
    )

    ITEM_MEMO = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'描述', '备忘'} AND visible == 1$][-1]",
    )
    TV_MEMO_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label IN {'描述', '备忘'} AND visible == 1",
    )
    TV_MEMO_VALUE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'描述', '备忘'}$][-1]"
        "/XCUIElementTypeStaticText[2]",
    )
    CARD_MEMO = ITEM_MEMO
    ET_MEMO = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'描述', '备忘'} AND visible == 1$][-1]"
        "/**/XCUIElementTypeTextView[`visible == 1`][1]",
    )
    IV_MEMO_CLEAR = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label IN {'描述', '备忘'} AND visible == 1$][-1]"
        "/**/XCUIElementTypeButton[`name IN {'关闭', '清除文本', 'Clear text'} AND visible == 1`][1]",
    )
    TV_PROFILE_MEMO_VALUE = TV_MEMO_VALUE

    # 更多信息与共同群聊
    ITEM_COMMON_GROUPS = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '共同群聊' AND visible == 1$][-1]",
    )
    TV_COMMON_GROUPS_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND label CONTAINS '共同群聊' AND visible == 1",
    )
    TV_COMMON_GROUPS_VALUE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeScrollView[`visible == 1`]/**/XCUIElementTypeOther"
        "[$type == 'XCUIElementTypeStaticText' AND label CONTAINS '共同群聊' AND visible == 1$][-1]"
        "/XCUIElementTypeStaticText[`visible == 1`][2]",
    )

    # 共同群聊详情页面（已对照真机 DOM 校准：仅在 Table 与末端 StaticText 过滤可见性，避免 60+ Cell 双重可见性计算耗时）
    TV_SEARCH_HINT = ET_SEARCH
    COMMON_GROUP_ITEM_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell/XCUIElementTypeStaticText[`visible == 1`]",
    )

    @classmethod
    def get_common_group_by_name(cls, group_name: str) -> Tuple[str, str]:
        """通过共同群聊名称获取 iOS 对应的群聊项定位器（限定在可见 Table 列表 Cell 内）。"""
        safe_name = str(group_name).replace("\\", "\\\\").replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell"
            f"/XCUIElementTypeStaticText[`(label == '{safe_name}' OR name == '{safe_name}') AND visible == 1`]",
        )

    @classmethod
    def get_tag_element(cls, tag_name: str) -> Tuple[str, str]:
        """通过标签名称获取 iOS 编辑标签列表中的对应标签定位器（限定在编辑标签弹层 ScrollView 内）。"""
        safe_name = str(tag_name).replace("'", "\\'")
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"{cls._TAG_SHEET_CHAIN}/XCUIElementTypeScrollView[`visible == 1`]"
            f"/**/XCUIElementTypeStaticText[`(label == '{safe_name}' OR name == '{safe_name}') AND visible == 1`]",
        )
