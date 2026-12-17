# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台添加朋友页面元素定位器 (HarmonyOS ArkUI 专享架构，已对照真机 DOM 校准)
优先使用 HosBy 原生直查，局部无文本图标通过导航栏结构精准收窄。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _AddFriendLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台添加朋友页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏元素 (TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN 直接继承 _CommonLocatorHos)
    # =========================================================================
    TOP_TV_TITLE = HosBy.type_id("Text", "title")                                       # 页面标题 ("添加好友" / "朋友验证")
    IV_TITLE_QRCODE = (                                                                 # 顶部我的二维码图标 (导航栏右侧第 1 个图标)
        AppiumBy.XPATH,
        "(//NavDestinationContent/Column/Stack[1]/Row/Column[last()]/Row/Image[@clickable='true'])[1]",
    )
    IV_TITLE_SCAN = (                                                                   # 顶部扫一扫图标 (导航栏右侧第 2 个图标)
        AppiumBy.XPATH,
        "(//NavDestinationContent/Column/Stack[1]/Row/Column[last()]/Row/Image[@clickable='true'])[2]",
    )

    # =========================================================================
    # 2. 搜索入口、输入框与搜索结果
    # =========================================================================
    SEARCH_ENTRY_ID = "三条ID/手机号/群ID"
    SEARCH_ENTRY_XPATH = HosBy.hint("三条ID/手机号/群ID", comp_type="TextInput")         # 搜索入口占位输入框
    SEARCH_ENTRY = SEARCH_ENTRY_XPATH                                                   # 搜索入口点击区域

    ET_SEARCH = HosBy.before_text("取消", target_type="TextInput")                      # 展开后的搜索输入框 (锚定右侧「取消」避免切页竞态误命中旧页)
    TV_CANCEL = HosBy.type_text("Text", "取消")                                         # 搜索取消按钮
    RV_SEARCH_RESULTS = (                                                               # 搜索结果容器 (限定 NavDestinationContent 内，隔离输入法软键盘 List)
        AppiumBy.XPATH,
        "//NavDestinationContent//List"
        " | //NavDestinationContent//Column[Text[@text='好友' or @text='群聊' or @text='用户' or @text='联系人']]",
    )
    TV_SEARCH_KEY_MARK = HosBy.text_regex(r"^搜索[:：]", comp_type="Text")              # 确认搜索项 ("搜索: xxx" / "搜索：xxx")
    CL_ITEM = (                                                                         # 搜索结果行 (限定 NavDestinationContent 内，防止命中软键盘 ListItem)
        AppiumBy.XPATH,
        "//NavDestinationContent//ListItem/Column/Row | //NavDestinationContent//ListItem/Row"
        " | //NavDestinationContent//Column[Text[@text='好友' or @text='群聊' or @text='用户' or @text='联系人']]/Row[@clickable='true' and .//Image]",
    )
    RESULT_ITEM_TV_NAME = (                                                             # 搜索结果昵称 (隔离软键盘 ListItem 符号文本)
        AppiumBy.XPATH,
        "(//NavDestinationContent//ListItem//Text[@text!=''])[1]"
        " | (//NavDestinationContent//Column[Text[@text='好友' or @text='群聊' or @text='用户' or @text='联系人']]/Row[.//Image]//Text[@text!=''])[1]",
    )
    RESULT_ITEM_TV_MESSAGE = (                                                          # 搜索结果副文本 / 无结果提示 (隔离软键盘 ListItem 符号文本)
        AppiumBy.XPATH,
        "(//NavDestinationContent//ListItem//Text[@text!=''])[2]"
        " | //NavDestinationContent//Text[contains(@text, '不存在') or contains(@text, '无结果') or contains(@text, '未找到')]",
    )

    # =========================================================================
    # 3. 好友申请验证页
    # =========================================================================
    INPUT_REMARK = (AppiumBy.XPATH, "//TextArea | //TextInput")                         # 验证备注输入框
