from appium.webdriver.common.appiumby import AppiumBy


class _CommonLoactroAndroid:
    """
    安卓 (Android) 平台通用公共元素定位器
    底层原生支持 Appium 自动化定位体系，兼顾沉浸式 TopBar、ActionBar 与通用子页面；
    采用高韧性 (Resilient) 多 ID 联合自愈定位机制，杜绝因页面重构或组件 ID 差异导致的查找失败。
    """

    PACKAGE_ID = 'com.santiaotalk.im:id'

    # --------------------------------------------------------------------------
    # 1. 顶部全局导航栏与通用返回键 (全量自愈定位)
    # --------------------------------------------------------------------------
    # 顶部左上角全局返回按钮 (兼顾新版 iv_title_back / scan_back 及旧版 ActionBar、iv_back、back 等多页面返回组件)
    LEFT_TOP_BUTTON_ID = (
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/iv_title_back'"
            f" or @resource-id='{PACKAGE_ID}/scan_back'"
            f" or @resource-id='{PACKAGE_ID}/action_back'"
            f" or @resource-id='{PACKAGE_ID}/iv_back'"
            f" or @resource-id='{PACKAGE_ID}/back'"
            f" or @resource-id='{PACKAGE_ID}/back_bnt'"
            f" or @resource-id='{PACKAGE_ID}/action_detail_back'"
            f" or @resource-id='{PACKAGE_ID}/ps_iv_left_back'"
            f" or @resource-id='{PACKAGE_ID}/bt_back'"
            f" or @resource-id='{PACKAGE_ID}/back_button'"
            f" or @content-desc='转到上一层级']"
        ),
    )

    # 通用左上角返回按钮
    TOP_IV_BACK_BTN = LEFT_TOP_BUTTON_ID

    # --------------------------------------------------------------------------
    # 2. 顶部中间标题体系 (Top Header Titles - 全量自愈定位)
    # --------------------------------------------------------------------------
    TOP_TV_TITLE_ID = f'{PACKAGE_ID}/tv_title'
    TOP_TV_TITLE = (
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/tv_title'"
            f" or @resource-id='{PACKAGE_ID}/scan_title'"
            f" or @resource-id='{PACKAGE_ID}/title_tv'"
            f" or @resource-id='{PACKAGE_ID}/title'"
            f" or @resource-id='{PACKAGE_ID}/set_name'"
            f" or @resource-id='{PACKAGE_ID}/toolbar_title'"
            f" or @resource-id='{PACKAGE_ID}/ps_tv_title']"
            f" | //*[@resource-id='{PACKAGE_ID}/view_title']//android.widget.TextView[1]"
            f" | //*[@resource-id='{PACKAGE_ID}/back_button']/preceding-sibling::android.widget.TextView[1]"
        ),
    )

    # --------------------------------------------------------------------------
    # 3. 顶部右上角功能/操作按钮 (Top Right Action Buttons - 确定/完成/发送/保存通用定位)
    # --------------------------------------------------------------------------
    # 顶部右上角通用操作按钮 (发送、完成、保存、确定等)
    RIGHT_TOP_BUTTON_ID = (
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/action_send'"
            f" or @resource-id='{PACKAGE_ID}/action_btn'"
            f" or @resource-id='{PACKAGE_ID}/fb_action'"
            f" or @resource-id='{PACKAGE_ID}/edit_to'"
            f" or @resource-id='{PACKAGE_ID}/tv_save_qrcode']"
        ),
    )

    # 操作/确认按钮
    TOP_IV_ACTION_BTN = RIGHT_TOP_BUTTON_ID

    # --------------------------------------------------------------------------
    # 4. 弹窗/对话框确认与取消按钮 (Dialogs Confirm / Cancel)
    # --------------------------------------------------------------------------
    # 通用弹窗根容器与标题 (兼容自定义确认框 tv_dialog_title / tv_main 与系统 AlertDialog alertTitle)
    DIALOG_CONTAINER = (AppiumBy.ID, f"{PACKAGE_ID}/content")
    DESIGN_BOTTOM_SHEET = (AppiumBy.ID, f"{PACKAGE_ID}/design_bottom_sheet")
    IV_CLOSE = (AppiumBy.ID, f"{PACKAGE_ID}/iv_close")
    DIALOG_CONFIRM_TITLE = (
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/tv_dialog_title'"
            f" or @resource-id='{PACKAGE_ID}/tv_main'"
            f" or @resource-id='android:id/alertTitle']"
        ),
    )

    # 弹窗确认/积极按钮 (兼容自定义弹窗及系统 AlertDialog button1)
    DIALOG_OVERLAY = (AppiumBy.XPATH, "//*[@resource-id='android:id/alertTitle' or @resource-id='android:id/custom']")
    MODAL_OVERLAY = (AppiumBy.XPATH, "//*[@resource-id='com.android.systemui:id/modal_container']")
    DIALOG_CONFIRM_BTN = (
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/btn_positive'"
            f" or @resource-id='{PACKAGE_ID}/tv_confirm'"
            f" or @resource-id='{PACKAGE_ID}/btn_confirm'"
            f" or @resource-id='{PACKAGE_ID}/positiveButton'"
            f" or @resource-id='{PACKAGE_ID}/btnOk'"
            f" or @resource-id='{PACKAGE_ID}/tv_sure'"
            f" or @resource-id='android:id/button1']"
        ),
    )
    BTN_CONFIRM = DIALOG_CONFIRM_BTN
    TV_CONFIRM_BTN = DIALOG_CONFIRM_BTN

    # 弹窗取消/消极按钮 (兼容自定义弹窗、相册选择器 ps_tv_cancel 及系统 AlertDialog button2)
    DIALOG_CANCEL_BTN = (
        AppiumBy.XPATH,
        (
            f"//*[@resource-id='{PACKAGE_ID}/cancel'"
            f" or @resource-id='{PACKAGE_ID}/btn_negative'"
            f" or @resource-id='{PACKAGE_ID}/tv_cancel'"
            f" or @resource-id='{PACKAGE_ID}/btn_cancel'"
            f" or @resource-id='{PACKAGE_ID}/negativeButton'"
            f" or @resource-id='{PACKAGE_ID}/action_cancel'"
            f" or @resource-id='{PACKAGE_ID}/fb_cancel'"
            f" or @resource-id='{PACKAGE_ID}/ps_tv_cancel'"
            f" or @resource-id='android:id/button2']"
        ),
    )
    CANCEL_BUTTON_ID = DIALOG_CANCEL_BTN
    BTN_CANCEL = DIALOG_CANCEL_BTN
    TV_CANCEL_BTN = DIALOG_CANCEL_BTN

    # --------------------------------------------------------------------------
    # 5. 全局轻量浮层与 Toast 提示
    # --------------------------------------------------------------------------
    # Toast 提示 (兼容应用内自定义 Toast 与系统级 Toast)
    TOAST_MSG = (
        AppiumBy.XPATH,
        f"//*[@resource-id='{PACKAGE_ID}/toast_message' or @class='android.widget.Toast']",
    )

    # --------------------------------------------------------------------------
    # 6. 动态参数化通用定位器工厂
    # --------------------------------------------------------------------------
    @classmethod
    def get_element_by_text(cls, text: str, exact: bool = True) -> tuple[str, str]:
        """按可见文本动态构造 Android 原生 UiAutomator 定位器（exact=True 精确匹配，False 模糊包含）。"""
        escaped = text.replace("\\", "\\\\").replace('"', '\\"')
        method = "text" if exact else "textContains"
        return (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().{method}("{escaped}")')

    @classmethod
    def get_title_by_text(cls, title_text: str) -> tuple[str, str]:
        """根据指定标题文本精准定位 Android 顶部导航栏标题元素（与 iOS / 鸿蒙同名工厂方法保持三端对称）。"""
        safe_title = str(title_text).replace("'", "\\'")
        return (
            AppiumBy.XPATH,
            (
                f"//*[(@resource-id='{cls.PACKAGE_ID}/tv_title'"
                f" or @resource-id='{cls.PACKAGE_ID}/scan_title'"
                f" or @resource-id='{cls.PACKAGE_ID}/title_tv'"
                f" or @resource-id='{cls.PACKAGE_ID}/title'"
                f" or @resource-id='{cls.PACKAGE_ID}/set_name'"
                f" or @resource-id='{cls.PACKAGE_ID}/toolbar_title'"
                f" or @resource-id='{cls.PACKAGE_ID}/ps_tv_title')"
                f" and @text='{safe_title}']"
            ),
        )

    @classmethod
    def get_dynamic_toast_msg(cls, expected_toast: str) -> tuple[str, str]:
        """根据预期文本动态模糊匹配 Android Toast 提示内容（与 iOS / 鸿蒙同名工厂方法保持三端对称）。"""
        text = str(expected_toast)
        if "'" not in text:
            literal = f"'{text}'"
        elif '"' not in text:
            literal = f'"{text}"'
        else:
            parts = text.split("'")
            literal = "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"
        return (
            AppiumBy.XPATH,
            f"//*[contains(@text, {literal}) or contains(@content-desc, {literal})]",
        )


from core.locator_manager import DynamicLocatorMeta
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.common_locator_ios import _CommonLocatorIos


class CommonLocator(_CommonLocatorIos, _CommonLoactroAndroid, _CommonLocatorHos, metaclass=DynamicLocatorMeta):
    """跨端公共定位器（支持 IDE Ctrl + 鼠标左键直接跳转定义，运行时按设备平台动态分发）"""

    _android_cls = _CommonLoactroAndroid
    _harmony_cls = _CommonLocatorHos
    _ios_cls = _CommonLocatorIos




