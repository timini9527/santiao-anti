# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台朋友圈/好友动态页面元素定位器 (HarmonyOS ArkUI 专享架构)
字段命名、定位口径与结构设计统一向 iOS 新版「好友动态」对齐（待对照鸿蒙真机 DOM 逐页复核）。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _MomentsLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台朋友圈/好友动态页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏（向 iOS 新版「好友动态」口径对齐，兼顾旧版「朋友圈」标题）
    # =========================================================================
    TOP_TV_TITLE = HosBy.text_regex(r"^(好友动态|朋友圈|动态)$", comp_type="Text")
    TV_MOMENTS_XPATH = TOP_TV_TITLE
    TOP_IV_ACTION_BTN = HosBy.text_regex(r"^(发表|发布|完成|确定|保存)$", comp_type="Text")
    IV_CAMERA = (                                                                       # 右上角发布相机图标 (TODO: 待鸿蒙真机 DOM 复核)
        AppiumBy.XPATH,
        "(//NavDestinationContent//Row[.//Text[@text='好友动态' or @text='朋友圈' or @text='动态']]//Image)[last()]"
        " | (//NavDestinationContent/Stack/Row//Image)[last()]",
    )

    IV_BG = (AppiumBy.XPATH, "(//NavDestinationContent//List//Image)[1]")               # 顶部封面背景图
    TV_NOT_BG = HosBy.text_contains("封面", comp_type="Text")                           # 轻触更换封面提示
    IV_AVATAR = (AppiumBy.XPATH, "//NavDestinationContent//ListItem//Image[1]")         # 列表条目头像

    # =========================================================================
    # 2. 朋友圈信息流列表及动态卡片 (TODO: 待对照鸿蒙真机 DOM 复核)
    # =========================================================================
    RV_LIST = (AppiumBy.XPATH, "(//NavDestinationContent//List)[1]")
    RV_LIST_MOMENT_CONTENT = (AppiumBy.XPATH, "(//NavDestinationContent//List)[1]/ListItem")

    TV_NAME_ID = "__MomentAuthorName__"
    TV_NAME = (AppiumBy.XPATH, "(//NavDestinationContent//List)[1]/ListItem//Text[1]")
    TV_NAME_XPATH = TV_NAME

    TV_CONTENT = (AppiumBy.XPATH, "(//NavDestinationContent//List)[1]/ListItem//Text[2]")
    CL_PIC = (AppiumBy.XPATH, ".//Grid")
    RV_PIC = CL_PIC
    IV_MEDIA = (AppiumBy.XPATH, ".//Grid//Image | .//Image[position() > 1]")
    IV_SINGLE_PIC = IV_MEDIA
    TV_TIME = (
        AppiumBy.XPATH,
        "(//NavDestinationContent//List)[1]/ListItem//Text[contains(@text, ':') or contains(@text, '前') or contains(@text, '刚刚')]",
    )
    TV_DELETE = HosBy.type_text("Text", "删除")
    BOTTOM_TEXT = HosBy.text_regex(r".*(没有更多|到底了|已加载全部).*", comp_type="Text")

    # 发布页已选图片和视频九宫格区域
    RV_MEDIA_ID = "__MomentMediaGrid__"
    RV_MEDIA = HosBy.type_only("Grid")
    RV_PIC_LAST_VIDEO_GROUP = (AppiumBy.XPATH, "(//NavDestinationContent//Grid/GridItem)[last()]")
    IV_VIDEO = (AppiumBy.XPATH, ".//Video | .//Image[contains(@id, 'video') or contains(@id, 'play')]")
    IV_PLAY = IV_VIDEO

    # 全文展开 / 收起按钮
    TV_EXPEND_ID = "__MomentExpand__"
    TV_EXPAND = HosBy.text_regex(r"^(全文|收起)$", comp_type="Text")
    TV_EXPAND_TEXT_XPATH = HosBy.type_text("Text", "全文")
    TV_SHRINK_TEXT_XPATH = HosBy.type_text("Text", "收起")

    # 点赞与评论操作按钮
    TV_LIKE = HosBy.type_text("Text", "赞")
    TV_COMMENT_ID = "__MomentComment__"
    TV_COMMENT = HosBy.type_text("Text", "评论")

    # 点赞与评论区展示元素 (使用相对路径兼容 find_child_elements)
    FB_LIKE_USER = (AppiumBy.XPATH, ".//Row[.//Image]//Text[not(@text='赞') and not(@text='评论') and not(contains(@text, ':')) and not(contains(@text, '：'))]")
    CL_LIKE_USER = FB_LIKE_USER
    IV_LIKE_USER = FB_LIKE_USER
    TV_LIKE_USERNAME = FB_LIKE_USER

    FB_COMMENT_USER = (
        AppiumBy.XPATH,
        "(//NavDestinationContent//List)[1]/ListItem//Text[contains(@text, ':') or contains(@text, '：')]",
    )
    CL_COMMENT_USER = FB_COMMENT_USER
    IV_COMMENT_USER = FB_COMMENT_USER
    RV_COMMENT_USER_ID = "__MomentCommentList__"
    RV_COMMENT_USER = FB_COMMENT_USER
    RV_COMMENT_DETAIL = FB_COMMENT_USER

    # 发送评论输入区
    ET_COMMENT = (AppiumBy.XPATH, "//TextInput | //TextArea")
    TV_SEND = HosBy.text_regex(r"^(发送|发表)$", comp_type="Text")

    # 新消息提醒 Tip
    FB_NEW_MESSAGE = HosBy.text_contains("条新消息", comp_type="Text")
    IV_NEW_MESSAGE_AVATAR = FB_NEW_MESSAGE
    TV_NEW_MESSAGE_TEXT = FB_NEW_MESSAGE

    # =========================================================================
    # 3. 发布弹窗与发布编辑页 (TODO: 待对照鸿蒙真机 DOM 复核)
    # =========================================================================
    CL_SHOOTING = HosBy.text_regex(r"^(拍摄|拍照)$", comp_type="Text")
    TV_GALLERY = HosBy.text_regex(r"^(从相册选择|从手机相册选择|相册)$", comp_type="Text")
    ET_TEXT = HosBy.type_only("TextArea")

    # =========================================================================
    # 4. 可见范围与标签选择页 (TODO: 待对照鸿蒙真机 DOM 复核)
    # =========================================================================
    CL_VISIBLE_USER = (AppiumBy.XPATH, "(//NavDestinationContent//Row[.//Text[contains(@text, '谁可以看') or contains(@text, '可见范围')]])[last()]")
    CL_PUBLIC = (AppiumBy.XPATH, "(//NavDestinationContent//Row[.//Text[@text='公开']])[last()]")
    IV_PUBLIC_CHECK = CL_PUBLIC
    TV_PUBLIC_TITLE = HosBy.type_text("Text", "公开")
    TV_PUBLIC_SUBTITLE = (AppiumBy.XPATH, "((//NavDestinationContent//Row[.//Text[@text='公开']])[last()]//Text)[2]")

    CL_PRIVATE = (AppiumBy.XPATH, "(//NavDestinationContent//Row[.//Text[@text='私密']])[last()]")
    IV_PRIVATE_CHECK = CL_PRIVATE
    TV_PRIVATE_TITLE = HosBy.type_text("Text", "私密")
    TV_PRIVATE_SUBTITLE = (AppiumBy.XPATH, "((//NavDestinationContent//Row[.//Text[@text='私密']])[last()]//Text)[2]")

    LL_PARTIAL_CONTAINER = (AppiumBy.XPATH, "(//NavDestinationContent//Column[.//Text[@text='部分可见']] | //NavDestinationContent//Row[.//Text[@text='部分可见']])[last()]")
    IV_PARTIAL_CHECK = LL_PARTIAL_CONTAINER
    TV_PARTIAL_TITLE = HosBy.type_text("Text", "部分可见")
    CL_PARTIAL_SELECT_TAG = HosBy.text_contains("从标签选择", comp_type="Text")
    TV_PARTIAL_TAG_TITLE = CL_PARTIAL_SELECT_TAG
    TV_PARTIAL_TAG_SUBTITLE = (AppiumBy.XPATH, "((//NavDestinationContent//Row[.//Text[contains(@text, '从标签选择')]])[last()]//Text)[2]")
    CL_PARTIAL_SELECT_FRIEND = HosBy.text_contains("从通讯录选择", comp_type="Text")
    TV_PARTIAL_FRIEND_TITLE = CL_PARTIAL_SELECT_FRIEND
    TV_PARTIAL_FRIEND_SUBTITLE = (AppiumBy.XPATH, "((//NavDestinationContent//Row[.//Text[contains(@text, '从通讯录选择')]])[last()]//Text)[2]")

    LL_EXCLUDE_CONTAINER = (AppiumBy.XPATH, "(//NavDestinationContent//Column[.//Text[@text='不给谁看' or @text='排除可见']] | //NavDestinationContent//Row[.//Text[@text='不给谁看' or @text='排除可见']])[last()]")
    IV_EXCLUDE_CHECK = LL_EXCLUDE_CONTAINER
    TV_EXCLUDE_TITLE = HosBy.text_regex(r"^(不给谁看|排除可见)$", comp_type="Text")
    CL_EXCLUDE_SELECT_TAG = CL_PARTIAL_SELECT_TAG
    TV_EXCLUDE_TAG_TITLE = TV_PARTIAL_TAG_TITLE
    TV_EXCLUDE_TAG_SUBTITLE = TV_PARTIAL_TAG_SUBTITLE
    CL_EXCLUDE_SELECT_FRIEND = CL_PARTIAL_SELECT_FRIEND
    TV_EXCLUDE_FRIEND_TITLE = TV_PARTIAL_FRIEND_TITLE
    TV_EXCLUDE_FRIEND_SUBTITLE = TV_PARTIAL_FRIEND_SUBTITLE

    # 标签选择页面
    ET_SEARCH = HosBy.type_only("TextInput")
    RV_TAGS = HosBy.type_only("List")
    CB_SELECT = HosBy.type_only("Checkbox")
    TV_TAG_NAME = (AppiumBy.XPATH, "//NavDestinationContent//ListItem//Text[1]")
    TV_TAG_FRIENDS = (AppiumBy.XPATH, "//NavDestinationContent//ListItem//Text[2]")
    IV_MORE = (AppiumBy.XPATH, "//NavDestinationContent//ListItem//Image[last()]")

    TV_ADD = HosBy.text_contains("添加", comp_type="Text")
    TV_REMOVE = HosBy.text_contains("删除", comp_type="Text")

    TV_VISIBLE_TITLE = (AppiumBy.XPATH, "((//NavDestinationContent//Row[.//Text[contains(@text, '谁可以看') or contains(@text, '可见范围')]])[last()]//Text)[1]")
    TV_VISIBLE_FRIENDS = (AppiumBy.XPATH, "((//NavDestinationContent//Row[.//Text[contains(@text, '谁可以看') or contains(@text, '可见范围')]])[last()]//Text)[2]")

    # 删除底部展开页面
    CL_REMOVE = TV_REMOVE
    IV_ARROW_UP = (AppiumBy.XPATH, "//NavDestinationContent//Image[last()]")
    IV_SELECT_AVATAR = (AppiumBy.XPATH, "//NavDestinationContent//Grid//Image")
    FB_REMOVE = HosBy.text_contains("删除", comp_type="Text")
    CB_ALL_SELECT = HosBy.type_text("Text", "全选")

    @classmethod
    def get_tag_item_by_text(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位鸿蒙标签行容器"""
        return (AppiumBy.XPATH, f"//ListItem[.//Text[contains(@text, '{tag_name}')]]")

    @classmethod
    def get_tag_friends_by_name(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位鸿蒙该标签下的好友名称文本"""
        return (AppiumBy.XPATH, f"(//ListItem[.//Text[contains(@text, '{tag_name}')]]//Text)[2]")

    @classmethod
    def get_tag_name_text_by_name(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位鸿蒙标签名称文本"""
        return HosBy.text_contains(str(tag_name), comp_type="Text")

    @classmethod
    def get_tag_more_btn_by_name(cls, tag_name: str) -> tuple[str, str]:
        """根据标签名称动态定位鸿蒙标签右侧更多/编辑按钮"""
        return (AppiumBy.XPATH, f"(//ListItem[.//Text[contains(@text, '{tag_name}')]]//Image)[last()]")

