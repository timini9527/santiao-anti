from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator, _CommonLoactroAndroid



class _GroupBotLocator(CommonLocator):
    """群助手功能定位器 (顶部导航栏、确认/取消按钮与底部弹窗容器直接继承 CommonLocator)"""
    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID


    # 群详情/群管理中的入口
    GROUP_BOT_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("群助手")')

    # 群助手页面 / 群组基础功能列表容器
    GROUP_BOT_RECYCLER_VIEW_ID = f'{PACKAGE_ID}/recycler'
    GROUP_BOT_RECYCLER_VIEW = (AppiumBy.ID, GROUP_BOT_RECYCLER_VIEW_ID)

    # 是否具有群助手权限标识
    HAS_GROUP_BOT_PERMISSION = (AppiumBy.XPATH, f'//*[@resource-id="{PACKAGE_ID}/layout_tips"]//following-sibling::android.widget.TextView')
    
    # 群助手功能列表入口
    KEYWORD_BLOCK_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("禁止发送关键词")')
    SPEECH_MANAGE_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("群组基础功能")')
    JOIN_VERIFY_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("进群验证")')
    AUTO_CLEAN_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("自动清理成员")')
    WELCOME_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("进群欢迎语")')
    TIMED_MSG_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("定时消息")')

    TV_SETTING = (AppiumBy.ID, f'{PACKAGE_ID}/tv_setting')      # 每个功能的右侧的开关状态
    
    # 共同/主页面元素 (TOP_TV_TITLE / TOP_IV_BACK_BTN / TOP_IV_ACTION_BTN / DIALOG_* 直接继承 CommonLocator)
    SWITCH_BTN = (AppiumBy.ID, f'{PACKAGE_ID}/switch_enable')   # 功能的开启和关闭状态的开关

    
    # 1. 进群欢迎语页面元素
    WELCOME_ADD_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("添加欢迎语")')
    WELCOME_EDIT_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("修改欢迎语")')
    WELCOME_INPUT = (AppiumBy.CLASS_NAME, 'android.widget.EditText')
    WELCOME_FINISH_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("完成")')

    # 2. 定时消息页面元素
    ADD_TIMED_MSG_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("添加定时消息")')
    TIMED_MSG_INPUT = (AppiumBy.CLASS_NAME, 'android.widget.EditText')
    TIMED_MSG_TIME_ROW = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("设置时间")')
    TIMED_MSG_IMAGE_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("添加图片")')
    TIMED_MSG_CONFIRM_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("确认添加")')
    TIMED_MSG_SAVE_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("保存")')
    TIMED_MSG_EDIT_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("修改")')
    TIMED_MSG_DELETE_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("删除")')

    # 3. 入群验证页面元素
    VERIFY_MODE_CLICK = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("点验")')
    VERIFY_TIME_ROW = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("验证时间")')
    VERIFY_ACTION_KICK = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("仅移出群组")')
    VERIFY_ACTION_BLOCK = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("移除并拉黑")')
    VERIFY_SCOPE_ALL = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("所有新成员")')

    # 4. 禁发关键词检测页面元素
    KEYWORD_ENTRY = (AppiumBy.ID, f'{PACKAGE_ID}/layout_keyword')                           # 关键词检测的入口
    KEYWORD_TITLE = (AppiumBy.ID, f'{PACKAGE_ID}/tv_keyword_title')                         # 关键词检测的标题
    KEYWORD_SUMMARY = (AppiumBy.ID, f'{PACKAGE_ID}/tv_keyword_summary')                     # 关键词检测的状态
    
    # 添加关键词设置
    LAYOUT_ADD_KEYWORD = (AppiumBy.ID, f'{PACKAGE_ID}/layout_add_keyword')                  # 添加关键词的整体布局
    ADD_KEYWORD_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("新增关键词")')  # 添加关键词按钮
    ET_KEYWORDS = (AppiumBy.ID, f'{PACKAGE_ID}/et_keywords')                                # 关键词输入框
    KEYWORD_DIALOG_INPUT = (AppiumBy.CLASS_NAME, 'android.widget.EditText')                 # 关键词弹窗通用输入框
    TV_KEYWORD_NUMBER = (AppiumBy.ID, f'{PACKAGE_ID}/tv_keyword')                           # 关键词
    DELETE_KEYWORD_ICON = (AppiumBy.ID, f'{PACKAGE_ID}/iv_delete')                          # 删除关键词图标
    TV_SAVE = (AppiumBy.ID, f'{PACKAGE_ID}/tv_save')                                        # 保存按钮
    
    # 删除关键词二次确认框 (弹窗标题、确认/取消及底部弹窗 DESIGN_BOTTOM_SHEET 直接继承 CommonLocator)
    MESSAGE_BOX = (AppiumBy.ID, f'{PACKAGE_ID}/message')                                # 二次确认框

    # 关键词处理方式
    RULE_REVOKE = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("仅撤回")')          # 仅撤回
    RULE_WARN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("撤回+公开警告")')     # 撤回+公开警告
    
    RULE_MUTE = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("撤回+禁言")')         # 撤回+禁言
    TV_SUMMARY = (AppiumBy.ID, f'{PACKAGE_ID}/tv_summary')                                  # 设置禁言时长
    PICKER_DURATION = (AppiumBy.ID, f'{PACKAGE_ID}/picker_duration')                        # 设置禁言时长控件
    
    RULE_KICK = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("撤回+移出群聊")')     # 撤回+移除群聊
    
    # 警告语设置
    TV_CONTENT = (AppiumBy.ID, f'{PACKAGE_ID}/tv_content')                                  # 警告语默认内容
    TV_CUSTOM = (AppiumBy.ID, f'{PACKAGE_ID}/tv_custom')                                    # 自定义
    TV_EDIT = (AppiumBy.ID, f'{PACKAGE_ID}/tv_edit')                                        # 编辑按钮
    ET_WARNING_MSG = (AppiumBy.ID, f'{PACKAGE_ID}/et_warning')                              # 警告语输入框 (确认/取消按钮直接继承 CommonLocator)
    
    # 禁言时长配置
    MUTE_DURATION_ROW = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("禁言时长")')
    
    # 警告语设置
    WARNING_MSG_ROW = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("警告语")')
    ADD_WARNING_MSG_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("添加警告语")')
    

    # 5. 群组基础功能
    # 整个页面容器
    ACTION_BAR_ROOT = (AppiumBy.ID, f'{PACKAGE_ID}/action_bar_root')
    GROUP_ASSISTANT_NAV_HOST = (AppiumBy.ID, f'{PACKAGE_ID}/group_assistant_nav_host')

    TV_STATUS = (AppiumBy.ID, f'{PACKAGE_ID}/tv_status')        # 群组基础功能总开关标题
    SB_STATUS = (AppiumBy.ID, f'{PACKAGE_ID}/sb_status')        # 群组基础功能总开关
    
    SB_OPTION_ID = f'{PACKAGE_ID}/sb_option'                    # 群组基础功能各限制项 Switch 开关
    SB_OPTION = (AppiumBy.ID, SB_OPTION_ID)

    # 动态匹配列表内 switch 的 xpath（限定 recycler 作用域）
    @classmethod
    def sb_option_unchecked_by_status(cls, checked: bool) -> tuple[str, str]:
        """通过开关的状态进行查询的 xpath（获取对应状态的 switch 元素）"""
        status_str = "true" if checked else "false"
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.GROUP_BOT_RECYCLER_VIEW_ID}"]'
            f'//*[@resource-id="{cls.SB_OPTION_ID}" and @checked="{status_str}"]',
        )

    # 动态匹配列表内文本标题的 xpath（限定 recycler 作用域，隔离顶栏同名 tv_title）
    @classmethod
    def tv_title_by_switch_status(cls, checked: bool) -> tuple[str, str]:
        """通过开关的状态进行查询的 xpath（获取对应状态的限制项文本标题元素）"""
        status_str = "true" if checked else "false"
        title_id = _CommonLoactroAndroid.TOP_TV_TITLE_ID
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.GROUP_BOT_RECYCLER_VIEW_ID}"]'
            f'//*[@resource-id="{cls.SB_OPTION_ID}" and @checked="{status_str}"]'
            f'/preceding-sibling::*[@resource-id="{title_id}"]',
        )

    # 动态匹配指定名称限制项的 switch 开关（限定 recycler 作用域，隔离顶栏同名 tv_title）
    @classmethod
    def SPEECH_MANAGE_SWITCH(cls, item_name: str) -> tuple[str, str]:
        """根据限制项文本名称动态定位对应行右侧紧邻的 Switch 开关（利用同级 following-sibling 轴精确定位）"""
        title_id = _CommonLoactroAndroid.TOP_TV_TITLE_ID
        return (
            AppiumBy.XPATH,
            f'//*[@resource-id="{cls.GROUP_BOT_RECYCLER_VIEW_ID}"]'
            f'//*[@resource-id="{title_id}" and contains(@text, "{item_name}")]'
            f'/following-sibling::*[@resource-id="{cls.SB_OPTION_ID}"]',
        )


    # 6. 自动清理成员页面元素
    CLEAN_RULES_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("清理规则设置")')
    CLEAN_RECORD_ENTRY = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("任务记录")')
    
    # 清理条件勾选
    COND_NEVER_SPEAK = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("从未发言")')
    COND_NO_SPEAK_90 = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("超90天未发言")')
    COND_NO_VIEW_60 = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("超60天未查看群消息")')
    COND_BANNED = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("账号已注销或因违规被封禁")')
    
    # 保护规则勾选
    PROT_NEW_MEMBER = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("入群不足90天的成员")')
    PROT_CUSTOM = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("自定义成员")')
    
    # 清理模式
    MODE_MANUAL = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("手动确认")')
    MODE_AUTO = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("自动清理")')
    
    # 执行按钮
    FINISH_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("完成")')
    CONFIRM_CLEAN_LIST = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("确认名单")')
    CANCEL_CLEAN_TASK = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("放弃本次清理")')


    
    
    # 待验证端元素
    GO_VERIFY_BTN = (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("去验证")')

    @classmethod
    def get_timed_msg_modify_btn(cls, content_pattern: str) -> tuple[str, str]:
        """按定时消息内容片段定位对应条目的【修改】按钮"""
        return (
            AppiumBy.ANDROID_UIAUTOMATOR,
            f'new UiSelector().textContains("{content_pattern}").fromParent(new UiSelector().text("修改"))',
        )










