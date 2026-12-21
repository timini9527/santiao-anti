from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import _CommonLoactroAndroid


class _ContactSelectLocatorAndroid(_CommonLoactroAndroid):
    """Android 平台通用好友/群聊选择组件定位器"""
    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # 搜索框 (顶部导航栏 TOP_IV_BACK_BTN / TOP_TV_TITLE / TOP_IV_ACTION_BTN 直接继承 _CommonLoactroAndroid)
    SEARCH_EDIT = (AppiumBy.ID, f"{PACKAGE_ID}/et_search")          # 搜索输入框
    SEARCH_CLEAR = (AppiumBy.ID, f"{PACKAGE_ID}/iv_clear_search")   # 搜索清除按钮
    SEARCH_ICON = (AppiumBy.ID, f"{PACKAGE_ID}/iv_search_icon")     # 搜索图标

    # 列表容器
    RV_FRIENDS_ID = f"{PACKAGE_ID}/rv_friends"
    RV_FRIENDS = (AppiumBy.ID, RV_FRIENDS_ID)                       # 好友列表
    CONTACT_LIST_RV = RV_FRIENDS                                    # RecyclerView 列表

    # 好友条目元素（转发图片页面与选择好友页面）
    RECYCLER_VIEW = (AppiumBy.ID, f"{PACKAGE_ID}/recycler_view")    # RecyclerView 列表
    CONTACT_FIRST_CHAR = (AppiumBy.ID, f"{PACKAGE_ID}/tv_char")     # 首字母排序字符
    CONTACT_AVATAR = (AppiumBy.ID, f"{PACKAGE_ID}/iv_avatar")       # 头像
    CONTACT_NAME_ID = f"{PACKAGE_ID}/tv_name"
    CONTACT_NAME = (AppiumBy.ID, CONTACT_NAME_ID)                   # 好友姓名/群名称
    CONTACT_ITEM_ROW = (                                            # 单个好友行容器（兼容旧版 cl_top 与新版 rv_friends 含 tv_name 行，排除字母分组头）
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/cl_top"]'
        f' | //*[@resource-id="{RV_FRIENDS_ID}"]/android.view.ViewGroup[.//*[@resource-id="{CONTACT_NAME_ID}"]]',
    )

    # 右侧索引栏 (二次弹窗容器/标题/确认/取消直接继承 _CommonLoactroAndroid.DIALOG_*)
    INDEX_BAR = (AppiumBy.ID, f"{PACKAGE_ID}/slider_index_bar")     # 字母索引栏 (A-Z)

    
    # 转发页面
    CREATE_GROUP = (AppiumBy.ID, f"{PACKAGE_ID}/create_group")                  # 创建群聊
    FRIEND_RV_ID = f"{PACKAGE_ID}/friend_rv"
    FRIEND_RV = (AppiumBy.ID, FRIEND_RV_ID)                                     # 好友列表
    FRIEND_NAME_ID = f"{PACKAGE_ID}/friend_name"
    FRIEND_NAME = (AppiumBy.ID, FRIEND_NAME_ID)                                 # 好友名字


    # 好友选择页面（创建群聊/转发）
    CB_SELECT_ID = f"{PACKAGE_ID}/cb_select"
    CB_SELECT = (AppiumBy.ID, CB_SELECT_ID)                                     # 好友勾选按钮      
    # 好友未勾选
    # CB_SELECT_NO_CHECK = (AppiumBy.XPATH, f'//*[@resource-id="{RV_FRIENDS_ID}"]/android.view.ViewGroup/*[@resource-id="{CB_SELECT_ID}" and @checked="false"]') 
    CB_SELECT_NO_CHECK = (
        AppiumBy.XPATH,
        f'//*[@resource-id="{RV_FRIENDS_ID}"]/android.view.ViewGroup'
        f'[not(.//*[@resource-id="{CONTACT_NAME_ID}" and (@text="Abel 江湖" or @text="black")])]'
        f'//*[@resource-id="{CB_SELECT_ID}" and @checked="false" and @enabled="true"]'
    )
    # 好友已勾选    
    CB_SELECT_CHECKED = (AppiumBy.XPATH, f'//*[@resource-id="{RV_FRIENDS_ID}"]/android.view.ViewGroup/*[@resource-id="{CB_SELECT_ID}" and @checked="true"]')        

    

    # 好友页面通过好友名字定位
    @classmethod
    def get_contact_by_name(cls, name: str):
        """通过名称精确获取好友条目"""
        return (AppiumBy.XPATH, f'//android.widget.TextView[@resource-id="{cls.CONTACT_NAME_ID}" and @text="{name}"]')
    
    # 转发页面通过好友名字定位
    @classmethod
    def get_forward_contact_by_name(cls, name: str):
        """通过名称精确获取好友条目"""
        return (AppiumBy.XPATH, f'//android.widget.TextView[@resource-id="{cls.FRIEND_NAME_ID}" and @text="{name}"]')

    # 通过群名称定位
    @classmethod
    def get_group_by_name(cls, name: str):
        """通过群名称精确获取群聊条目"""
        return (AppiumBy.XPATH, f'//android.widget.TextView[@resource-id="{cls.CONTACT_NAME_ID}" and @text="{name}"]')


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / HarmonyOS NEXT / iOS)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.common.contact_select_locator_hos import _ContactSelectLocatorHos
from locators.common.contact_select_locator_ios import _ContactSelectLocatorIos


class ContactSelectLocator(
    _ContactSelectLocatorIos,
    _ContactSelectLocatorAndroid,
    _ContactSelectLocatorHos,
    metaclass=DynamicLocatorMeta,
):
    """跨端好友/群聊选择组件定位器 (自动代理至 Android / 鸿蒙 / iOS 实现类)"""

    _android_cls = _ContactSelectLocatorAndroid
    _harmony_cls = _ContactSelectLocatorHos
    _ios_cls = _ContactSelectLocatorIos



