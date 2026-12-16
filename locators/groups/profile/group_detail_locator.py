from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator, _CommonLoactroAndroid


class _GroupDetailLocatorAndroid(CommonLocator):
    """Android 平台群资料页面定位器 (严格基于真实 Android XML 节点树)"""

    PACKAGE_ID = _CommonLoactroAndroid.PACKAGE_ID

    # =========================================================================
    # 1. 顶部导航栏
    # =========================================================================
    TOP_IV_BACK_BTN = CommonLocator.TOP_IV_BACK_BTN                                     # 返回按钮
    TOP_TV_TITLE = CommonLocator.TOP_TV_TITLE                                           # 页面标题 ("群资料")

    # =========================================================================
    # 2. 页面内容区域 (ScrollView)
    # =========================================================================
    CONTENT_SCROLL = (AppiumBy.ID, f"{PACKAGE_ID}/content_scroll")                      # 内容滚动容器
    GROUP_NAME = (AppiumBy.ID, f"{PACKAGE_ID}/group_name")                              # 群名称 (如 "测试群aaaaa")

    # 群 ID 区域
    GROUP_ID_ROW = (AppiumBy.ID, f"{PACKAGE_ID}/group_id_row")                          # 群 ID 容器行
    GROUP_ID_TEXT = (AppiumBy.ID, f"{PACKAGE_ID}/group_id_text")                        # 群 ID 文本 (如 "群ID:284631016")
    GROUP_ID_COPY = (AppiumBy.ID, f"{PACKAGE_ID}/group_id_copy")                        # 复制群 ID 图标

    # 群标签区域 (ViewGroup)
    GROUP_TAGS = (AppiumBy.ID, f"{PACKAGE_ID}/group_tags")                              # 群标签容器
    GROUP_TAG_ITEMS = (                                                                 # 标签集合
        AppiumBy.XPATH,
        f'//*[@resource-id="{PACKAGE_ID}/group_tags"]//android.widget.TextView',
    )

    # =========================================================================
    # 3. 底部主操作按钮
    # =========================================================================
    GROUP_ADD = (AppiumBy.ID, f"{PACKAGE_ID}/group_add")                                # 底部大按钮 ("发送消息" / "加入群聊")

    GROUP_ID = GROUP_ID_TEXT
    IV_COPY_ID = GROUP_ID_COPY
    BTN_ACTION = GROUP_ADD


# =========================================================================
# 跨端通用定位器透明代理 (自动识别 Android / iOS，鸿蒙暂未适配时按元类回退)
# =========================================================================
from core.locator_manager import DynamicLocatorMeta
from locators.groups.profile.group_detail_locator_ios import _GroupDetailLocatorIos


class _GroupDetailLocator(
    _GroupDetailLocatorIos,
    _GroupDetailLocatorAndroid,
    metaclass=DynamicLocatorMeta,
):
    """跨端群资料页面定位器代理"""

    _android_cls = _GroupDetailLocatorAndroid
    _harmony_cls = None
    _ios_cls = _GroupDetailLocatorIos
