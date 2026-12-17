from typing import Tuple
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator_hos import _CommonLocatorHos
from locators.common.hos_by import HosBy


class _ContactSelectLocatorHos(_CommonLocatorHos):
    """
    鸿蒙 NEXT 平台通用好友/群聊选择组件定位器 (HarmonyOS ArkUI 专享架构)
    底层深度原生对齐 ArkUI 控件树标签 (NavDestination, List, ListItem, Search, TextInput, Checkbox, Toggle, Image, Text, Dialog 等)
    全面覆盖顶部导航、搜索过滤、联系人与群组列表流、勾选复选框、右侧字母索引及二次转发确认弹窗。
    """

    # 创建新的会话按钮 (顶栏与二次弹窗容器/标题/确认/取消直接继承 _CommonLocatorHos)
    CREATE_NEW_CONVERSATION = HosBy.type_text("Text", "创建新的会话")

    # 创建会话-搜索框 (原生 TextInput 类型直查)
    SEARCH_EDIT = HosBy.type_only("TextInput")                                                                   # 搜索输入框
    SEARCH_CLEAR = (AppiumBy.XPATH, "//NavDestinationContent/Stack/Column/Column/Row/__Common__/Stack/Image")   # 搜索清除按钮
    SEARCH_ICON = (AppiumBy.XPATH, "//NavDestinationContent/Stack/Column/Column/Row/Image")                     # 搜索图标

    # 列表容器 List 列表 (原生 List 类型直查)
    CONTACT_LIST_RV = HosBy.type_only("List")

    # 创建会话-好友条目元素（兼容通讯录好友页 ListItem/Column/Row/Row/Text 与选择页 ListItem/Column/Row/Column/Row/Text，限定 NavDestinationContent 隔离软键盘）
    RECYCLER_VIEW = CONTACT_LIST_RV                                                                                         # List 列表
    CONTACT_FIRST_CHAR = (AppiumBy.XPATH, "//NavDestinationContent//ListItemGroup/Text")                                    # 首字母排序字符
    CONTACT_CHECK = (AppiumBy.XPATH, "//NavDestinationContent//ListItem/Column/Row/Image")                                  # 勾选框
    CONTACT_AVATAR = (AppiumBy.XPATH, "//NavDestinationContent//ListItem/Column/Row//__Common__/Image")                     # 头像
    CONTACT_ITEM_ROW = (AppiumBy.XPATH, "//NavDestinationContent//ListItem/Column/Row")                                     # 单个好友行容器
    CONTACT_NAME_ID = "__ContactName__"
    CONTACT_NAME = (                                                                                                        # 好友姓名/群名称
        AppiumBy.XPATH,
        "//NavDestinationContent//ListItem/Column/Row/Column/Row/Text"
        " | //NavDestinationContent//ListItem/Column/Row/Row/Text",
    )

    # 右侧字母索引栏 (锚定与 List 同级的 Stack/Column，兼容通讯录好友页与选择页)
    INDEX_BAR = (AppiumBy.XPATH, "//NavDestinationContent//Stack[List]/Column/Text[@clickable='true']")                     # 字母索引栏 (A-Z / #)

    # 会话页面
    CONVERSATION_NAME = (AppiumBy.XPATH, "//NavDestinationContent//ListItem/Column/Row/Row/Text")                           # 会话名称
    # 转发页面
    CREATE_GROUP = CONTACT_LIST_RV                                                                                          # 创建群聊
    FRIEND_RV_ID = "__FriendRv__"
    FRIEND_RV = CONTACT_LIST_RV                                                                                             # 好友列表
    FRIEND_NAME_ID = "__FriendName__"
    FRIEND_NAME = CONTACT_NAME                                                                                              # 好友名字
    RV_FRIENDS_ID = "__RvFriends__"
    RV_FRIENDS = CONTACT_LIST_RV                                                                    # 好友列表

    # 好友选择页面（创建群聊/转发）
    CB_SELECT_ID = "__CheckboxSelect__"
    CB_SELECT = (AppiumBy.XPATH, "//ListItem/Column/Row/Image")                                     # 好友勾选按钮
    # 好友未勾选
    CB_SELECT_NO_CHECK = (
        AppiumBy.XPATH,
        "//ListItem/Column/Row/Column/Row/Text[not(contains(@text, 'Abel 江湖') or @text='black')]",
    )
    # 好友已勾选
    CB_SELECT_CHECKED = (
        AppiumBy.XPATH,
        "//ListItem//Checkbox[@checked='true'] | "
        "//ListItem//Toggle[@checked='true'] | "
        "//ListItem/Column/Row/Image[@checked='true']",
    )

    # 好友页面通过好友名字定位
    @classmethod
    def get_contact_by_name(cls, name: str) -> Tuple[str, str]:
        """
        通过好友名称精准定位好友条目或文本节点（原生 HypiumBy 直查，避免长列表全树 XPath 扫描）
        :param name: 好友姓名/昵称
        :return: (strategy, selector)
        """
        return HosBy.type_text("Text", name)

    # 转发页面通过好友名字定位
    @classmethod
    def get_forward_contact_by_name(cls, name: str) -> Tuple[str, str]:
        """
        通过名称精准定位转发列表中的好友条目或文本节点（原生 HypiumBy 直查）
        :param name: 转发目标好友姓名/群名称
        :return: (strategy, selector)
        """
        return HosBy.type_text("Text", name)

    # 通过群名称定位
    @classmethod
    def get_group_by_name(cls, name: str) -> Tuple[str, str]:
        """
        通过群名称精准定位群聊条目或文本节点（原生 HypiumBy 直查）
        :param name: 群聊名称
        :return: (strategy, selector)
        """
        return HosBy.type_text("Text", name)

    # 动态参数化：根据好友姓名获取其专属勾选框
    @classmethod
    def get_checkbox_by_contact_name(cls, name: str) -> Tuple[str, str]:
        """
        通过好友名称精准定位该好友行内的勾选框控件
        :param name: 好友姓名
        :return: (AppiumBy.XPATH, xpath_expression)
        """
        return (
            AppiumBy.XPATH,
            f"//NavDestinationContent//ListItem/Column/Row/Column/Row/Text[@text='{name}']/ancestor::Row/Image",
        )
