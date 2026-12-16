# -*- coding: utf-8 -*-
"""
鸿蒙 NEXT 平台添加朋友页面元素定位器 (HarmonyOS ArkUI 专享架构)
优先使用 HosBy 原生直查，待真机 DOM 复核后可按需微调个别层级节点。
"""
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _AddFriendLocatorHos(_CommonLocatorHos):
    """鸿蒙 NEXT 平台添加朋友页面定位器"""

    PACKAGE_ID = _CommonLocatorHos.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏元素
    # =========================================================================
    TOP_IV_BACK_BTN = _CommonLocatorHos.TOP_IV_BACK_BTN                                 # 返回按钮
    TOP_TV_TITLE = (                                                                    # 页面标题 ("添加朋友" / "朋友验证")
        AppiumBy.XPATH,
        "(//NavDestinationContent//Stack/Row/Column/Row/Text)[1]"
        " | (//NavDestinationContent//Row[1]//Text)[1]"
        " | //*[@id='title']",
    )
    TOP_IV_ACTION_BTN = _CommonLocatorHos.TOP_IV_ACTION_BTN                             # 右上角动作按钮
    IV_TITLE_QRCODE = (                                                                 # 顶部我的二维码图标
        AppiumBy.XPATH,
        "(//NavDestinationContent//Row[1]//Image)[last()-1]",
    )
    IV_TITLE_SCAN = (                                                                   # 顶部扫一扫图标
        AppiumBy.XPATH,
        "(//NavDestinationContent//Row[1]//Image)[last()]",
    )

    # =========================================================================
    # 2. 搜索入口、输入框与搜索结果
    # =========================================================================
    SEARCH_ENTRY_ID = "三条ID/手机号/群ID"
    SEARCH_ENTRY_XPATH = HosBy.text_regex(r"三条ID|手机号|群ID", comp_type="Text")      # 搜索入口提示文本
    SEARCH_ENTRY = SEARCH_ENTRY_XPATH                                                   # 搜索入口点击区域

    ET_SEARCH = HosBy.type_only("TextInput")                                            # 展开后的搜索输入框
    TV_CANCEL = HosBy.type_text("Text", "取消")                                         # 搜索取消按钮
    RV_SEARCH_RESULTS = (                                                               # 搜索结果容器 (兼容 List 与分组 Column 实时搜索布局)
        AppiumBy.XPATH,
        "//List | //NavDestinationContent//Column[Text[@text='好友' or @text='群聊' or @text='用户' or @text='联系人']]",
    )
    TV_SEARCH_KEY_MARK = HosBy.text_contains("搜索", comp_type="Text")                  # 确认搜索项 ("搜索: xxx")
    CL_ITEM = (                                                                         # 搜索结果行 (兼容 ListItem 与分组 Row)
        AppiumBy.XPATH,
        "//ListItem/Column/Row | //ListItem/Row"
        " | //NavDestinationContent//Column[Text[@text='好友' or @text='群聊' or @text='用户' or @text='联系人']]/Row[.//Image]",
    )
    RESULT_ITEM_TV_NAME = (                                                             # 搜索结果昵称
        AppiumBy.XPATH,
        "(//ListItem//Text[@text!=''])[1]"
        " | (//NavDestinationContent//Column[Text[@text='好友' or @text='群聊' or @text='用户' or @text='联系人']]/Row[.//Image]//Text[@text!=''])[1]",
    )
    RESULT_ITEM_TV_MESSAGE = (                                                          # 搜索结果副文本 / 无结果提示
        AppiumBy.XPATH,
        "(//ListItem//Text[@text!=''])[2]"
        " | //NavDestinationContent//Text[contains(@text, '不存在') or contains(@text, '无结果') or contains(@text, '未找到')]",
    )

    # =========================================================================
    # 3. 扫一扫 / 我的二维码入口
    # =========================================================================
    SCAN_CL = HosBy.text_contains("扫一扫", comp_type="Text")
    IV_SCAN = IV_TITLE_SCAN
    TV_SCAN = SCAN_CL
    TV_SCAN_FRIEND = HosBy.text_contains("扫一扫", comp_type="Text")

    QRCODE_CL = HosBy.text_contains("二维码", comp_type="Text")
    IV_QRCODE_ICON = IV_TITLE_QRCODE
    TV_QRCODE = QRCODE_CL
    TV_QRCODE_FRIEND = QRCODE_CL

    MY_QRCODE_LAYOUT = QRCODE_CL
    IV_QRCODE = IV_TITLE_QRCODE
    MY_NAME = (AppiumBy.XPATH, "(//NavDestinationContent//Text)[1]")
    MY_ID = HosBy.text_contains("ID", comp_type="Text")

    # =========================================================================
    # 4. 好友申请验证页
    # =========================================================================
    INPUT_REMARK = (AppiumBy.XPATH, "//TextArea | //TextInput")                         # 验证备注输入框
