# -*- coding: utf-8 -*-
"""
iOS 平台主页与会话列表元素定位器 (XCUITest / WebDriverAgent 原生架构)
全面规范化为 Apple 官方 XCUIElementType* 元素类型与高效定位策略 (Predicate / Class Chain / Accessibility ID)
覆盖顶部导航、搜索交互、底部页签、联系人列表、会话列表流及侧滑/长按动作。
核心原则：有 name 属性就不冗余使用 label，保持表达式最纯粹高效。
"""
from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_ios import _CommonLocatorIos


class _HomeLocatorIos(_CommonLocatorIos):
    """
    iOS 平台主页与会话列表元素定位器 (XCUITest / WebDriverAgent 原生架构)

    定位策略优先级 (按 XCUITest 原生性能与稳定性排序)：
    1. ACCESSIBILITY_ID：对应 accessibilityIdentifier，哈希索引直达，最稳定首选；
    2. IOS_PREDICATE：NSPredicate 原生谓词，组合 XCUIElementType 与 name 过滤，不依赖视图层级；
    3. IOS_CLASS_CHAIN：原生层级链，用于精准父子/后代遍历 (如导航栏首尾按钮、搜索输入框内部清除按钮)；
    4. XPATH：规范使用 XCUIElementType* 前缀，仅用于复杂祖先/跨分支反向锚定场景。
    """

    # iOS 应用 Bundle ID (与 config/devices.yaml 中 appium:bundleId 保持一致)
    PACKAGE_ID = _CommonLocatorIos.PACKAGE_ID

    # --------------------------------------------------------------------------
    # 1. 顶部全局导航栏与通用菜单 (Top Navigation Bar & Menus)
    # --------------------------------------------------------------------------
    # 顶部左上角抽屉菜单/个人中心头像入口
    LEFT_MENU = (
        AppiumBy.ACCESSIBILITY_ID,
        "ic home left drawer close",
    )

    # 顶部中间标题 (主页为 "三条(xxx)"，切到好友/群聊/通话页签时对应 "好友"/"群聊"/"所有通话")
    MIDDLE_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name BEGINSWITH '三条' OR name IN {'好友', '群聊', '通话', '所有通话'}) AND visible == 1",
    )

    # 顶部右上角添加 "+" 功能菜单按钮 (导航栏右侧按钮)
    RIGHT_MENU = (
        AppiumBy.ACCESSIBILITY_ID,
        "ic head more 48",
    )

    # 展开菜单 - 发起群聊
    EXPAND_START_GROUP_CHAT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '发起群聊' AND visible == 1",
    )

    # 展开菜单 - 添加朋友 / 加好友/群
    EXPAND_ADD_FRIEND = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '加好友/群' AND visible == 1",
    )

    # 展开菜单 - 扫一扫
    EXPAND_SCAN = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '扫一扫' AND visible == 1",
    )

    # --------------------------------------------------------------------------
    # 2. 全局搜索交互体系 (Search Bar & Overlay，TOP_TV_TITLE 直接继承 _CommonLocatorIos)
    # --------------------------------------------------------------------------
    # 底部主导航栏容器标识 (使用主页独有的右下角菜单图标 st_tabbar_main，避免与搜索页复用的 st_tabbar_search 撞名)
    BOTTOM_ID = "compose_bottom_bar"
    BOTTOM = (
        AppiumBy.ACCESSIBILITY_ID,
        "st_tabbar_main",
    )
    # 主页双特征合并锚点（单次原生谓词同时探测左上角抽屉与底栏菜单，避免搜索页复用 st_tabbar_search 误判主页）
    MAIN_PAGE_ANCHOR = (
        AppiumBy.IOS_PREDICATE,
        "name IN {'ic home left drawer close', 'st_tabbar_main'} AND visible == 1",
    )

    # 主页全局搜索栏入口 (底部或列表顶部的搜索栏)
    SEARCH_BAR = (
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeImage[@name='st_tabbar_search']]"
    )
    
    # 主页全局搜索栏入口 (底部搜索图标，原生 Accessibility ID 直达)
    SEARCH = (
        AppiumBy.ACCESSIBILITY_ID,
        "st_tabbar_search",
    )

    # 搜索输入框（兼容点击前的"搜索"入口文本与点击后展开的 TextField 编辑框）
    SEARCH_INPUT = (
        AppiumBy.IOS_PREDICATE,
        "(type == 'XCUIElementTypeTextField' OR (type == 'XCUIElementTypeStaticText' AND name == '搜索')) AND visible == 1",
    )

    # 搜索输入框内容一键清空按钮
    SEARCH_CLEAR = (
        AppiumBy.ACCESSIBILITY_ID,
        "清除文本",
    )

    # 搜索取消/退出按钮 (兼容主页搜索覆盖层关闭图标与添加朋友等搜索页右上角“取消”按钮)
    SEARCH_CANCEL = (
        AppiumBy.IOS_PREDICATE,
        "(name == 'st_tabbar_search_close' OR (type == 'XCUIElementTypeButton' AND name == '取消')) AND visible == 1",
    )

    # --------------------------------------------------------------------------
    # 3. 底部主导航栏与分类页签 (Bottom Navigation Tabs)
    # --------------------------------------------------------------------------
    # 底部展开/收起分类菜单按钮 (主页收起态为 st_tabbar_main，展开 TabBar 后右下角为 Button name='关闭')
    EXPAND_MENU = (
        AppiumBy.IOS_PREDICATE,
        "((type == 'XCUIElementTypeImage' AND name == 'st_tabbar_main') OR (type == 'XCUIElementTypeButton' AND name == '关闭')) AND visible == 1",
    )

    # 底部收起/折叠分类菜单按钮 (TabBar 右下角圆形关闭按钮)
    COLLAPSE_MENU = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '关闭' AND visible == 1",
    )

    # 分类页签 - 好友
    FRIEND = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '好友' AND visible == 1",
    )

    # 分类页签 - 群聊
    GROUP = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '群聊' AND visible == 1",
    )

    # 分类页签 - 通话
    TELL = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '通话' AND visible == 1",
    )



    # --------------------------------------------------------------------------
    # 4. 好友页面与分类标签体系 (Contacts & Category Manager)
    # --------------------------------------------------------------------------
    # 朋友圈 / 好友动态容器与入口
    LL_FRIEND_MOMENTS = (
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeImage[@name='ic_friend_news']]",
    )

    # 好友动态图标
    DYNAMIC_IV = (AppiumBy.ACCESSIBILITY_ID, "ic_friend_news")

    # 好友动态文本与点击入口
    DYNAMIC = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '好友动态' AND visible == 1",
    )
    FRIEND_MOMENTS = DYNAMIC

    # 好友动态未读消息红点/数量徽标
    DYNAMIC_UNREAD_MSG = (
        AppiumBy.XPATH,
        "//XCUIElementTypeStaticText[@name='好友动态']/following-sibling::XCUIElementTypeOther/XCUIElementTypeStaticText",
    )
    # 好友动态 - 新的内容
    DYNAMIC_NEW_CONTENT = (
        AppiumBy.XPATH,
        "//XCUIElementTypeImage[@name='ic_friend_news']/following-sibling::XCUIElementTypeImage"
    )

    # 新的朋友条目容器
    NEW_FRIEND = (
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeImage[@name='ic_friend_new_friends']]",
    )
    # 新的朋友图标
    NEW_FRIEND_IV = (
        AppiumBy.ACCESSIBILITY_ID,
        "ic_friend_new_friends"
    )
    # 新的朋友文本
    NEW_FRIEND_TV = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '新的朋友' AND visible == 1",
    )
    # 新的朋友未读消息数
    NEW_FRIEND_FB_BADGE_COUNT = (
        AppiumBy.XPATH,
        "//XCUIElementTypeStaticText[@name='新的朋友']/following-sibling::XCUIElementTypeOther/XCUIElementTypeStaticText"
    )
    NEW_FRIEND_FB_BADGE_COUNT_XPATH = NEW_FRIEND_FB_BADGE_COUNT

    # 分组管理容器
    CATEGORY_MANAGER = (
        AppiumBy.XPATH,
        "//XCUIElementTypeOther[XCUIElementTypeImage[@name='ic_friends_category_manage']]",
    )
    # 分组管理图标
    CATEGORY_MANAGER_IV = (
        AppiumBy.ACCESSIBILITY_ID,
        "ic_friends_category_manage",
    )
    # 分组管理文本
    CATEGORY_MANAGER_TV = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name CONTAINS '分组管理' AND visible == 1",
    )
    # 好友列表容器
    CONTACT_LIST = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]",
    )
    # 好友列表末尾可见条目文本（用于 iOS 滚动触底轻量指纹，避免遍历全表与 page_source）
    CONTACT_LAST_VISIBLE_ITEM = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`][-1]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )

    # --------------------------------------------------------------------------
    # 4.1 群聊页面元素 (Group Tab Page，对照真机 XML 校准)
    # --------------------------------------------------------------------------
    # 顶部右上角发起群聊图标按钮
    GROUP_CREATE_BTN = (
        AppiumBy.ACCESSIBILITY_ID,
        "ic_group_new",
    )
    # 群聊页搜索框 (占位文案: "搜索群名称/群ID")
    GROUP_SEARCH_INPUT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeTextField' AND visible == 1",
    )
    # 群聊分类页签 (分组 / 创建 / 管理 / 加入，名称后缀带动态数量)
    GROUP_TAB_CATEGORY = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name BEGINSWITH '分组' AND visible == 1",
    )
    GROUP_TAB_CREATED = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name BEGINSWITH '创建' AND visible == 1",
    )
    GROUP_TAB_MANAGED = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name BEGINSWITH '管理' AND visible == 1",
    )
    GROUP_TAB_JOINED = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name BEGINSWITH '加入' AND visible == 1",
    )
    # 群聊列表容器、可见条目与群名称 (每条 Cell 内第 2 个 StaticText 恒为群名称，其余两项为群 ID 与人数)
    GROUP_LIST = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]",
    )
    GROUP_ITEM = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    GROUP_ITEM_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][2]",
    )

    # --------------------------------------------------------------------------
    # 4.2 通话页面元素 (Call Tab Page，对照真机 XML 校准)
    # --------------------------------------------------------------------------
    # 顶部切换页签 (所有通话 / 未接来电)
    CALL_TAB_ALL = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '所有通话' AND visible == 1",
    )
    CALL_TAB_MISSED = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == '未接来电' AND visible == 1",
    )
    # 通话页顶部搜索入口
    CALL_SEARCH_ENTRY = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '搜索' AND visible == 1",
    )
    # 通话记录列表、条目、状态/时间/昵称及右侧详情按钮 (Cell 内 StaticText 顺序: [1]通话状态 [2]时间 [3]联系人名称)
    CALL_LIST = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]",
    )
    CALL_ITEM = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]",
    )
    CALL_ITEM_STATUS = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][1]",
    )
    CALL_ITEM_TIME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][2]",
    )
    CALL_ITEM_NAME = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`][3]",
    )
    CALL_ITEM_DETAIL_BTN = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name == 'ic call detail alert' AND visible == 1",
    )

    # --------------------------------------------------------------------------
    # 5. 会话列表与条目容器 (Conversation List & Item)
    # --------------------------------------------------------------------------
    # 会话列表外层可滚动大容器
    CONVERSATION_LIST = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]",
    )

    # 会话列表首条可见条目文本（原生 ClassChain 直达，去掉内层冗余 visible 校验提速）
    CONVERSATION_FIRST_VISIBLE_ITEM = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`][1]/XCUIElementTypeStaticText[1]",
    )

    # 会话列表末条可见条目文本（原生 ClassChain 直达，去掉内层冗余 visible 校验提速）
    CONVERSATION_LAST_VISIBLE_ITEM = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`][-1]/XCUIElementTypeStaticText[1]",
    )

    # 单个会话卡片条目根容器 (仅匹配当前可见会话，过滤屏外缓存 Cell)
    CONVERSATION_ITEM = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeCell' AND visible == 1",
    )

    # 会话头像图标 (可见 Cell 内无 name 的直属 Image 节点，原生 ClassChain 替代 XPath)
    CONVERSATION_AVATAR = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`]"
        "/XCUIElementTypeImage[`visible == 1 AND (name == nil OR name == '')`]",
    )

    # 群聊标识图标
    CONVERSATION_GROUP_ICON = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeImage' AND name == 'ic_group_chat' AND visible == 1",
    )

    # 会话列表所有可见文本节点（原生 ClassChain 一次拉取，无全局切片、无 XPath，由页面层按缓存坐标零往返分组提取标题）
    CONVERSATION_VISIBLE_TEXTS = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`]/XCUIElementTypeStaticText[`visible == 1`]",
    )

    # 会话标题/联系人或群聊名称 (XPath 兜底保留供其他单次引用；HomePage.get_conversation_names 在 iOS 走 CONVERSATION_VISIBLE_TEXTS 极速路径)
    CONVERSATION_NAME = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[@visible='true']/descendant::XCUIElementTypeStaticText[1]",
    )

    # 会话最后更新时间标签 (WDA ClassChain 不支持按 Cell 分组切片 [3]，保留 XPath 避免多元素查询被全局截断为 1 条)
    CONVERSATION_TIME = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[@visible='true']/descendant::XCUIElementTypeStaticText[3]",
    )

    # 会话最新消息预览内容 (WDA ClassChain 不支持按 Cell 分组切片 [2]，保留 XPath 避免多元素查询被全局截断为 1 条)
    CONVERSATION_CONTENT = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[@visible='true']/descendant::XCUIElementTypeStaticText[2]",
    )

    # 会话未读消息数量气泡/红点 (WDA ClassChain 不支持按 Cell 分组切片 [4]，保留 XPath 避免多元素查询被全局截断为 1 条)
    CONVERSATION_UNREAD_COUNT = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[@visible='true']/descendant::XCUIElementTypeStaticText[4]",
    )
    CONVERSATION_UNREAD_COUNT_INNER = CONVERSATION_UNREAD_COUNT

    # 会话静音快捷操作按钮与文本 (真机实证左滑 3 按钮位于 Table 末尾且无文案，从右到左 DOM 顺序：[1]删除 [2]置顶 [3]静音)
    CONVERSATION_MUTE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeButton[`visible == 1`][3]",
    )
    CONVERSATION_MUTE_ICON = CONVERSATION_MUTE
    CONVERSATION_MUTE_TEXT = CONVERSATION_MUTE

    # 会话置顶快捷操作按钮与文本
    CONVERSATION_TOP = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeButton[`visible == 1`][2]",
    )
    CONVERSATION_TOP_ICON = CONVERSATION_TOP
    CONVERSATION_TOP_TEXT = CONVERSATION_TOP

    # 会话删除快捷操作按钮与文本
    CONVERSATION_DELETE = (
        AppiumBy.IOS_CLASS_CHAIN,
        "**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeButton[`visible == 1`][1]",
    )
    CONVERSATION_DELETE_ICON = CONVERSATION_DELETE
    CONVERSATION_DELETE_TEXT = CONVERSATION_DELETE

    # 会话删除确认弹窗 - 仅不显示该聊天（对照真机 XML 校准：Table/Cell 内 StaticText，非 Button）
    CONVERSATION_HIDE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '仅不显示该聊天' AND visible == 1",
    )

    # 会话删除确认弹窗 - 清空记录同时不显示聊天（对照真机 XML 校准：Table/Cell 内 StaticText，非 Button）
    CONVERSATION_DELETE_DIALOG_CLEAR_CHAT_RECORD = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name == '清空记录同时不显示聊天' OR name BEGINSWITH '清空记录') AND visible == 1",
    )

    # 会话删除确认弹窗 - 确认删除 (复用通用弹窗确认按钮，自带最顶层 [-1] 防误点)
    CONVERSATION_DELETE_DIALOG_CONFIRM = _CommonLocatorIos.DIALOG_CONFIRM_BTN

    # 会话删除确认弹窗 - 取消 (复用通用弹窗取消按钮，自带 visible == 1 防误点)
    CONVERSATION_DELETE_DIALOG_CANCEL = _CommonLocatorIos.DIALOG_CANCEL_BTN

    # 置顶折叠入口与折叠数量（对照真机 XML 校准：Table 内直属 XCUIElementTypeOther[name="5个置顶聊天"] 含 StaticText，原生 Predicate 无 XPath）
    CONVERSATION_FOLD_COUNT_TEXT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name CONTAINS '个置顶聊天') AND visible == 1",
    )
    CONVERSATION_FOLD_ENTRY = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeOther' AND (name CONTAINS '个置顶聊天') AND visible == 1",
    )
    CONVERSATION_FOLD_VIEWGROUP = CONVERSATION_FOLD_ENTRY

    # 会话草稿状态
    CONVERSATION_DRAFT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name BEGINSWITH '[草稿]' AND visible == 1",
    )

    # 会话停用/免打扰状态 (未静音会话也常驻该节点但父容器折叠为 <=1px，需限定父容器尺寸 >1)
    CONVERSATION_DISABLE = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[@visible='true']/XCUIElementTypeOther[number(@width) > 1 and number(@height) > 1]/XCUIElementTypeImage[@name='ic_do_not_disturb']",
    )

    # 群会议通话中标识图标 (同样常驻于状态图标容器，需限定父容器尺寸 >1)
    CONVERSATION_MEETING_ICON = (
        AppiumBy.XPATH,
        "//XCUIElementTypeCell[@visible='true']/XCUIElementTypeOther[number(@width) > 1 and number(@height) > 1]/XCUIElementTypeImage[@name='ic_message_group_meeting_call_in_progress']",
    )

    # 会话未读/已读状态（真机实证 iOS 首页列表为 '[未读]...'/'[已读]...' 前缀拼接在消息预览中，同时兼容独立 '未读'/'已读' 节点）
    CONVERSATION_UNREAD = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name BEGINSWITH '[未读]' OR name BEGINSWITH '[已读]' OR name IN {'未读', '已读'}) AND visible == 1",
    )

    # 会话强提醒前缀标签 (@人的消息、进群验证消息，规避 [密信]/[动态表情] 等普通消息误命中)
    CONVERSATION_USER_NAME = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND (name BEGINSWITH '[有人@我]' OR name BEGINSWITH '[@所有人]' OR name BEGINSWITH '[进群申请]') AND visible == 1",
    )

    # --------------------------------------------------------------------------
    # 6. 首次登录主页引导弹窗（选择你偏好的首页布局）
    # --------------------------------------------------------------------------
    # 引导弹窗标题（原生 Predicate 极速探测，无弹窗时不触发 XPath）
    HOME_LAYOUT_GUIDE_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '选择你偏好的首页布局'",
    )
    # 引导弹窗右上角关闭按钮（优先锁定与标题同容器的按钮，兜底复用系统关闭图标）
    HOME_LAYOUT_GUIDE_CLOSE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND name =='关闭'",
    )

    # --------------------------------------------------------------------------
    # 6. 输入聊天密码弹窗 (Chat Password Dialog)
    # --------------------------------------------------------------------------
    # 输入聊天密码弹窗标题
    CHAT_PASSWORD_DIALOG_TITLE = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '请输入密码'",
    )
    # 聊天密码弹窗内容
    CHAT_PASSWORD_DIALOG_CONTENT = (
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeStaticText' AND name == '聊天密码'",
    )
    # 忘记密码入口
    CHAT_PASSWORD_TV_FORGOT_PASSWORD = (
        AppiumBy.IOS_PREDICATE,
        "type IN {'XCUIElementTypeButton', 'XCUIElementTypeStaticText'} AND name == '忘记密码'",
    )
    # 输入密码框容器（iOS 聊天密码弹窗仅存在唯一一个 XCUIElementTypeTextField）
    CHAT_PASSWORD_VIEW_INPUT_CODE = (
        AppiumBy.IOS_PREDICATE,
        'type == "XCUIElementTypeTextField"',
    )
    # 密码单个输入框列表（同源复用，避免 XPath 策略错配）
    CHAT_PASSWORD_VIEW_INPUT_CODE_LIST = CHAT_PASSWORD_VIEW_INPUT_CODE

    # --------------------------------------------------------------------------
    # 7. 动态参数化定位器工厂方法 (Dynamic Factories)
    # --------------------------------------------------------------------------
    @classmethod
    def get_conver_by_name(cls, name: str) -> Tuple[str, str]:
        """按会话或联系人名称定位首页会话标题 (iOS Cell 自身 name 为空，需匹配子级可见 StaticText)"""
        return cls.get_session_title_by_name(name, match_type="exact")

    @classmethod
    def get_visible_conversation_title_at(cls, index: int = 0) -> Tuple[str, str]:
        """按 0-based 可见行索引单元素直达首页会话标题（避免拉取整屏 30+ 文本节点导致 ~10s 序列化耗时）"""
        pos = max(0, int(index)) + 1
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeTable[`visible == 1`][1]/XCUIElementTypeCell[`visible == 1`][{pos}]/XCUIElementTypeStaticText[1]",
        )

    @classmethod
    def get_session_title_by_name(cls, name: str, match_type: str = "exact") -> Tuple[str, str]:
        """按会话名称直达首页会话 Cell 内的可见标题文本（单次 WDA ClassChain 查询，避免全表 XPath 遍历）"""
        safe_name = name.strip().replace("\\", "\\\\").replace("'", "\\'")
        op = "==" if match_type == "exact" else "CONTAINS"
        return (
            AppiumBy.IOS_CLASS_CHAIN,
            f"**/XCUIElementTypeCell/**/XCUIElementTypeStaticText[`(name {op} '{safe_name}' OR label {op} '{safe_name}') AND visible == 1`]",
        )

    @classmethod
    def get_contact_by_name(cls, name: str, visible_only: bool = True) -> Tuple[str, str]:
        """好友页面按昵称定位好友条目（visible_only=False 时可探测 UITableView 已实例化但在视口外的节点）"""
        safe_name = name.replace("'", "\\'")
        vis_clause = " AND visible == 1" if visible_only else ""
        return (
            AppiumBy.IOS_PREDICATE,
            f"type == 'XCUIElementTypeStaticText' AND (name == '{safe_name}' OR label == '{safe_name}'){vis_clause}",
        )

    @classmethod
    def get_group_by_name(cls, name: str) -> Tuple[str, str]:
        """群聊页面按群名称定位可见群聊条目"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.IOS_PREDICATE,
            f"type == 'XCUIElementTypeStaticText' AND (name == '{safe_name}' OR label == '{safe_name}') AND visible == 1",
        )

    @classmethod
    def get_message_by_name(cls, name: str) -> Tuple[str, str]:
        """通过联系人/会话名称精准获取其会话卡片内的最新消息预览内容"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[.//*[@name='{safe_name}']]//XCUIElementTypeStaticText[2]",
        )

    @classmethod
    def get_session_by_name(cls, name: str) -> Tuple[str, str]:
        """按会话名称定位首页会话条目（复用直达标题 ClassChain，避开 Cell[$...$] 子谓词在长 Table 下的 ~4.5s 性能退化）"""
        return cls.get_session_title_by_name(name, match_type="exact")

    @classmethod
    def get_time_by_name(cls, name: str) -> Tuple[str, str]:
        """通过会话名称获取右侧最新消息发送时间文本 (如 '18:59')"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/descendant::XCUIElementTypeStaticText[3]",
        )

    @classmethod
    def get_mute_icon_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话条目中的免打扰静音图标（未静音时父容器折叠为 1×1，开启后展开为 17×17，按父容器宽高 > 1 严格区分）"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]"
            "/XCUIElementTypeOther[number(@width) > 1 and number(@height) > 1]"
            "/XCUIElementTypeImage[@name='ic_do_not_disturb']",
        )

    @classmethod
    def get_disable_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话条目中的停用/免打扰静音图标"""
        return cls.get_mute_icon_by_name(name)

    @classmethod
    def get_group_icon_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话条目中的群聊标识图标"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/XCUIElementTypeImage[@name='ic_group_chat']",
        )

    @classmethod
    def get_meeting_icon_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话条目中的群会议通话中标识图标"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/XCUIElementTypeOther[number(@width) > 1 and number(@height) > 1]/XCUIElementTypeImage[@name='ic_message_group_meeting_call_in_progress']",
        )

    @classmethod
    def get_unread_count_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话条目中的未读消息数红点/数字文本"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/descendant::XCUIElementTypeStaticText[4]",
        )

    @classmethod
    def get_read_status_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话的消息阅读状态（真机实证 iOS 首页列表为 '[未读]...'/'[已读]...' 前缀拼接在预览文本中，兼容独立节点）"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[@visible='true' and descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]"
            "//XCUIElementTypeStaticText[starts-with(@name, '[未读]') or starts-with(@name, '[已读]') or @name='未读' or @name='已读']",
        )

    @classmethod
    def get_password_input_by_index(cls, index: int) -> Tuple[str, str]:
        """获取聊天密码弹窗输入框（iOS 仅存在唯一 XCUIElementTypeTextField）"""
        return cls.CHAT_PASSWORD_VIEW_INPUT_CODE

    @classmethod
    def get_remind_status_by_name(cls, name: str) -> Tuple[str, str]:
        """精确获取某一个会话的状态提醒标签 (@人的消息、进群验证消息，如 [有人@我], [@所有人], [进群申请])"""
        safe_name = name.replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/descendant::XCUIElementTypeStaticText[2][starts-with(@name, '[有人@我]') or starts-with(@name, '[@所有人]') or starts-with(@name, '[进群申请]')]",
        )

    @classmethod
    def get_status_tag_by_name(cls, name: str, tag: str = "") -> Tuple[str, str]:
        """
        获取指定会话的前缀状态标签 (如: 草稿、未读、已读、进群申请、@所有人、@我)
        :param name: 会话或联系人名称
        :param tag: 可选指定特定标签过滤文本
        """
        safe_name = name.replace("'", "\\'")
        if tag:
            safe_tag = tag.replace("'", "\\'")
            return (
                AppiumBy.XPATH,
                f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/descendant::XCUIElementTypeStaticText[2][contains(@name, '{safe_tag}')]",
            )
        return (
            AppiumBy.XPATH,
            f"//XCUIElementTypeCell[descendant::XCUIElementTypeStaticText[1][@name='{safe_name}']]/descendant::XCUIElementTypeStaticText[2][starts-with(@name, '[有人@我]') or starts-with(@name, '[@所有人]') or starts-with(@name, '[进群申请]') or starts-with(@name, '[草稿]')]",
        )

    @classmethod
    def get_draft_by_name(cls, name: str) -> Tuple[str, str]:
        """获取指定会话条目中的 '[草稿]' 标识"""
        return cls.get_status_tag_by_name(name, tag="草稿")

    @classmethod
    def get_mute_action_by_name(cls, name: str) -> Tuple[str, str]:
        """获取指定会话侧滑菜单中的静音操作按钮"""
        return cls.CONVERSATION_MUTE

    @classmethod
    def get_top_action_by_name(cls, name: str) -> Tuple[str, str]:
        """获取指定会话侧滑菜单中的置顶操作按钮"""
        return cls.CONVERSATION_TOP

    @classmethod
    def get_delete_action_by_name(cls, name: str) -> Tuple[str, str]:
        """获取指定会话侧滑菜单中的删除操作按钮"""
        return cls.CONVERSATION_DELETE
