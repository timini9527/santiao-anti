import re
import time
from typing import Optional, Union
from selenium.webdriver.remote.webelement import WebElement
from common.base_page import BasePage, FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import logger, LogIcon
from locators.home.home_locator import HomeLocator
from locators.home.side_slip_locator import SideSlipLocator


class HomePage(BasePage):

    # 主页 - 关闭首次登录弹出的“选择你偏好的首页布局”引导弹窗
    def dismiss_layout_guide_if_present(self, timeout: float = 0.5) -> bool:
        """
        检测并关闭首次进入主页时可能弹出的“选择你偏好的首页布局”引导弹窗（全平台 Android / iOS / 鸿蒙通用）。
        先按弹窗标题确认存在，再点击同容器内的关闭按钮，避免误关其他复用关闭图标的弹窗。
        :param timeout: 探测弹窗标题的短超时时间（默认 0.5s）
        :return: True(检测到并成功关闭) / False(当前未弹出)
        """
        is_harmony = self._platform_name == "harmonyos"
        lookup_condition = "presence" if is_harmony else "visibility"

        title_elem = self.find_element(
            HomeLocator.HOME_LAYOUT_GUIDE_TITLE,
            condition=lookup_condition,
            timeout=timeout,
            expect_missing=True,
        )
        if not title_elem:
            return False

        logger.info(f"{LogIcon.ACTION} 检测到主页引导弹窗【选择你偏好的首页布局】，点击右上角关闭按钮")
        close_btn = self.find_element(
            HomeLocator.HOME_LAYOUT_GUIDE_CLOSE,
            condition=lookup_condition,
            timeout=1,
            expect_missing=True,
        )
        if close_btn:
            if is_harmony:
                self.tap_point(click_elem=close_btn, duration=80)
            else:
                self.click_element(close_btn)
            time.sleep(0.3)
            logger.info(f"{LogIcon.SUCCESS} 已关闭【选择你偏好的首页布局】引导弹窗")
            return True

        logger.warning(f"{LogIcon.WARN} 检测到【选择你偏好的首页布局】弹窗但未找到关闭按钮")
        return False

    # 主页 - 等待 home page 完全加载
    def wait_home_page(self, timeout: int = 10) -> bool:
        """等待主页左侧菜单出现，自动关闭首次进入主页的布局引导弹窗，并返回主页是否加载完成。"""
        logger.info(f"{LogIcon.WAIT} 正在等待主页加载完成 (超时: {timeout}s)...")
        first_wait = min(3, timeout)
        loaded = bool(self.find_elements(HomeLocator.LEFT_MENU, timeout=first_wait))
        if loaded:
            self.dismiss_layout_guide_if_present(timeout=0.3)
        else:
            self.dismiss_layout_guide_if_present(timeout=0.5)
            remaining_timeout = max(1, timeout - first_wait)
            loaded = bool(self.find_elements(HomeLocator.LEFT_MENU, timeout=remaining_timeout))
            if loaded:
                self.dismiss_layout_guide_if_present(timeout=0.3)

        if loaded:
            logger.info(f"{LogIcon.SUCCESS} 主页加载完成 (耗时上限: {timeout}s)")
        else:
            logger.error(f"{LogIcon.FAIL} 未找到主页左侧菜单 (超时: {timeout}s)")
        return loaded

    # 主页 - 判断左上角菜单按钮是否可见
    def is_left_menu_visible(self, timeout: int | float = 2) -> bool:
        """ 判断主页左上角侧边栏入口按钮是否可见（单次定位快速探测） """
        logger.info(f"{LogIcon.FIND} 正在检测主页左上角菜单按钮是否可见(超时: {timeout}s)...")
        visible = self.find_element(HomeLocator.LEFT_MENU, timeout=timeout, expect_missing=True) is not None
        logger.info(f"{LogIcon.SUCCESS if visible else LogIcon.FAIL} 主页左上角菜单按钮检测结果: {visible}")
        return visible

    # 主页 - 打开侧边栏
    def open_left_menu(self, timeout: int = 2) -> None:
        """主页 - 点击打开侧边栏（若被首次登录布局引导弹窗遮挡则自动关闭后重试；未展开时自动补点一次）。"""
        logger.info(f"{LogIcon.ACTION} 主页 - 点击打开侧边栏")
        for attempt in range(2):
            try:
                self.click(HomeLocator.LEFT_MENU, timeout=timeout)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                if attempt == 0 and self.dismiss_layout_guide_if_present(timeout=0.5):
                    continue
                raise

            if self._platform_name == "ios":
                return

            # 确认侧边栏确实已展开（替代盲等 sleep，并兜底页面过渡期吞点击）
            if self.find_element(
                SideSlipLocator.NAV_ITEM_SETTINGS,
                timeout=1.2,
                raise_exception=False,
                expect_missing=True,
            ) is not None:
                if self._platform_name == "android":
                    # Android DrawerLayout 展开动画 (~300ms) 期间抽屉项已提前可见，
                    # 需等待抽屉完全静止再执行后续点击，避免动画抢点落空
                    time.sleep(0.4)
                return

            if attempt == 0:
                logger.warning(f"{LogIcon.WARN} 首次点击左上角菜单后侧边栏未展开，重新点击一次...")
                self.dismiss_layout_guide_if_present(timeout=0.3)
            else:
                logger.warning(f"{LogIcon.WARN} 两次点击左上角菜单后仍未检测到侧边栏设置入口")

    # 主页 - 点击主页标题
    def click_home_title(self, timeout: int = 2) -> None:
        """ 主页 - 点击主页标题 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击主页标题")
        self.click(HomeLocator.MIDDLE_TITLE, force_wait=True, timeout=timeout)

    # 主页 - 获取顶部中间标题 三条标题
    def get_top_middle_title(self, timeout: int = 2, expect_missing: bool = False) -> str:
        """
        主页 - 获取顶部中间标题 三条标题
        :param timeout: 查找超时时间（默认 2s）
        :param expect_missing: 是否处于状态探测场景（True 时未找到不打印 ERROR 日志）
        """
        logger.info(f"{LogIcon.FIND} 正在获取主页顶部中间标题(超时: {timeout}s)...")
        title = self.get_attribute(
            HomeLocator.MIDDLE_TITLE,
            'text',
            timeout=timeout,
            expect_missing=expect_missing,
        )
        logger.info(f"{LogIcon.ACTION} 主页 - 获取顶部中间标题（{timeout} 秒内）: {title}")
        return title

    # 主页 - 点击 + 号按钮
    def click_add_button(self, timeout: int = 2) -> None:
        """主页 - 点击 + 号按钮（Android 端校验下拉菜单是否展开，未弹出时通过坐标强点补点一次）"""
        logger.info(f"{LogIcon.ACTION} 主页 - 点击 + 号（右上角菜单）按钮")
        self.click(HomeLocator.RIGHT_MENU, force_wait=True, timeout=timeout)
        if self._platform_name != "android":
            return

        if self.find_element(
            HomeLocator.EXPAND_START_GROUP_CHAT,
            timeout=0.8,
            raise_exception=False,
            expect_missing=True,
        ) is not None:
            return

        logger.warning(f"{LogIcon.WARN} 首次点击右上角 + 菜单未展开，改用坐标强点补点一次...")
        plus_btn = self.find_element(HomeLocator.RIGHT_MENU, timeout=1, raise_exception=False, expect_missing=True)
        if plus_btn is not None:
            self.tap_point(click_elem=plus_btn, duration=80)

    # 主页 - 点击 发起群聊
    def click_start_group_chat(self, timeout: int = 2) -> None:
        """ 主页 - 点击 发起群聊 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击 发起群聊")
        self.click(HomeLocator.EXPAND_START_GROUP_CHAT, force_wait=True, timeout=timeout)

    # 主页 - 点击 添加朋友
    def click_add_friend(self, timeout: int = 2) -> None:
        """ 主页 - 点击 添加朋友 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击 添加朋友")
        self.click(HomeLocator.EXPAND_ADD_FRIEND, force_wait=True, timeout=timeout)

    # 主页 - 点击 扫一扫
    def click_scan(self, timeout: int = 2) -> None:
        """ 主页 - 点击 扫一扫 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击 扫一扫")
        self.click(HomeLocator.EXPAND_SCAN, force_wait=True, timeout=timeout)

    # 主页 - 点击搜索
    def click_search(self, timeout: int = 2) -> None:
        """ 主页 - 点击搜索 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击搜索")
        self.click(HomeLocator.SEARCH, force_wait=True, timeout=timeout)

    # 主页 - 点击搜索清除
    def click_search_clear(self, timeout: int = 2) -> None:
        """ 主页 - 点击搜索清除（清除按钮仅在输入框有内容时显示，未出现时安全跳过） """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击清理搜索")
        clear_btn = self.find_element(
            HomeLocator.SEARCH_CLEAR,
            condition="clickable",
            timeout=timeout,
            raise_exception=False,
            expect_missing=True,
        )
        if clear_btn is not None:
            self.click_element(clear_btn, desc="搜索清除按钮")
        else:
            logger.info(f"{LogIcon.STEP} 搜索输入框当前无内容，未显示清除按钮，跳过清理")

    # 主页 - 点击搜索取消/关闭
    def click_search_cancel(self, timeout: int = 2) -> None:
        """ 主页 - 点击搜索栏右侧取消/关闭按钮 (大圆形 X) 退出搜索 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击取消按钮退出搜索")
        self.click(HomeLocator.SEARCH_CANCEL, force_wait=True, timeout=timeout)

    # 主页 - 检查并在存在时安全退出搜索覆盖层
    def exit_search_if_present(self, timeout: int = 1) -> bool:
        """ 主页 - 若当前停留在搜索结果覆盖层，主动点击右侧取消按钮退出搜索回到主会话列表 """
        cancel_btn = self.find_element(
            HomeLocator.SEARCH_CANCEL,
            condition="clickable",
            timeout=timeout,
            raise_exception=False,
            expect_missing=True,
        )
        if cancel_btn is not None:
            logger.info(f"{LogIcon.ACTION} 检测到搜索结果覆盖层，点击右侧取消按钮退出搜索回到主页...")
            self.click_element(cancel_btn, desc="搜索结果覆盖层取消按钮")
            return True
        return False

    # 主页 - 点击底部展开按钮
    def click_bottom_expand_button(self, timeout: int = 2) -> None:
        """ 主页 - 点击底部展开按钮 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击底部展开按钮")
        self.click(HomeLocator.EXPAND_MENU, force_wait=True, timeout=timeout)

    # 主页 - 关闭底部扩展菜单
    def click_bottom_close_expand_button(self, timeout: int = 2) -> None:
        """ 主页 - 关闭底部扩展菜单 """
        logger.info(f"{LogIcon.ACTION} 主页 - 准备关闭底部扩展菜单按钮")
        if "三条" not in self.get_top_middle_title():
            self.click_bottom_expand_button(timeout=timeout)
        logger.info(f"{LogIcon.ACTION} 主页 - 点击底部关闭扩展菜单按钮完成")

    # 主页 - 点击好友
    def click_friend(self, timeout: int = 2) -> None:
        """ 主页 - 点击好友 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击好友")
        self.click(HomeLocator.FRIEND, force_wait=True, timeout=timeout)

    # 主页 - 点击群聊
    def click_group(self, timeout: int = 2) -> None:
        """ 主页 - 点击群聊 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击群聊")
        self.click(HomeLocator.GROUP, force_wait=True, timeout=timeout)

    # 主页 - 点击动态
    def click_dynamic(self, timeout: int = 2) -> None:
        """ 主页 - 点击动态 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击动态")
        self.click(HomeLocator.DYNAMIC, force_wait=True, timeout=timeout)
    
    # 主页 - 获取动态未读消息红点数量
    def get_dynamic_unread_msg_count(self) -> str:
        """ 主页 - 获取动态未读消息红点数量 """
        logger.info(f"{LogIcon.FIND} 正在获取动态未读消息红点数量...")
        text = self.get_attribute(HomeLocator.DYNAMIC_UNREAD_MSG, 'text')
        logger.info(f"{LogIcon.ACTION} 主页 - 动态未读消息红点数量: {text}")
        return text

    # 主页 - 点击第一个会话
    def click_conversation(self, index: int = 0, timeout: int = 2) -> None:
        """ 主页 - 点击第一个会话 """
        logger.info(f"{LogIcon.ACTION} 主页 - 准备点击会话(索引: {index})")
        self.click(HomeLocator.CONVERSATION_ITEM, force_wait=True, timeout=timeout)

    # 主页 - 获取页面所有会话列表
    def get_conversation_list(self) -> list[WebElement]:
        """ 主页 - 获取页面所有会话列表 """
        logger.info(f"{LogIcon.FIND} 正在获取页面所有会话列表...")
        result = self.find_elements(HomeLocator.CONVERSATION_ITEM)
        logger.info(f"{LogIcon.ACTION} 获取页面所有会话列表数量: {len(result)}")
        return result

    # 主页 - 获取会话数量
    def get_conversation_count(self) -> int:
        """ 主页 - 获取会话数量 """
        logger.info(f"{LogIcon.FIND} 正在统计会话总数量...")
        count = len(self.get_conversation_list())
        logger.info(f"{LogIcon.ACTION} 主页 - 获取会话数量: {count}")
        return count

    def _extract_ios_conversation_names(self) -> list[str]:
        """
        iOS 首页会话名称无 XPath 极速提取：
        通过单次原生 IOS_CLASS_CHAIN 拉取可见 Cell 内全部 StaticText，复用 WDA 免费附带的缓存坐标与文本
        （零额外 HTTP 往返），按左侧坐标过滤右侧时间/未读数，并按 Cell 行高(82pt)分组取每行顶行主标题。
        """
        elements = self.find_elements(
            HomeLocator.CONVERSATION_VISIBLE_TEXTS,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if not elements:
            return []

        window_size = self.get_window_size_cached()
        screen_w = float(window_size.get("width", 390))
        screen_h = float(window_size.get("height", 844))
        max_title_x = screen_w * 0.55

        candidates: list[tuple[float, float, str]] = []
        for el in elements:
            text = self.read_element_attr(el, "text").strip()
            if not text:
                continue
            rect = self.get_element_rect(el)
            x = float(rect.get("x", 0))
            y = float(rect.get("y", 0))
            # 排除右侧时间戳/未读角标（x 位于右半屏）以及滚出底屏的预加载 Cell（y 超出屏高）
            if x >= max_title_x or y < 0 or y >= screen_h - 10:
                continue
            candidates.append((y, x, text))

        if not candidates:
            return []

        # 按纵坐标优先、同纵坐标按横坐标从左到右排序（兼容左滑展开行中时间左移但仍在标题右侧）
        candidates.sort(key=lambda item: (item[0], item[1]))
        names: list[str] = []
        row_anchor_y: Optional[float] = None
        for y, _x, text in candidates:
            # 单个会话 Cell 高度约 82pt（紧凑折叠条约 44pt），同行标题与预览纵距约 24pt，阈值 35pt 可精准隔离同行副文本
            if row_anchor_y is None or (y - row_anchor_y) >= 35.0:
                names.append(text)
                row_anchor_y = y
        return names

    # 主页 - 按索引获取单个可见会话名称（单元素直查，避免整屏遍历耗时）
    def get_conversation_name(self, index: int = 0) -> str:
        """ 主页 - 按可见行索引获取单个会话名称（0-based） """
        logger.info(f"{LogIcon.FIND} 正在获取会话名称(索引: {index})...")
        if self._platform_name == "ios":
            elem = self.find_element(
                HomeLocator.get_visible_conversation_title_at(index),
                timeout=1.5,
                raise_exception=False,
                expect_missing=True,
            )
            name = self.read_element_attr(elem, "text").strip() if elem is not None else ""
        else:
            elements = self.find_elements(
                HomeLocator.CONVERSATION_NAME,
                timeout=2,
                raise_exception=False,
                expect_missing=True,
            )
            name = self.read_element_attr(elements[index], "text").strip() if 0 <= index < len(elements) else ""
        logger.info(f"{LogIcon.ACTION} 主页 - 获取会话名称(索引: {index}): {name}")
        return name

    # 主页 - 获取页面所有会话名称
    def get_conversation_names(self) -> list[str]:
        """ 主页 - 获取页面所有会话名称 """
        logger.info(f"{LogIcon.FIND} 正在获取页面所有会话名称列表...")
        if self._platform_name == "ios":
            names = self._extract_ios_conversation_names()
        else:
            elements = self.find_elements(HomeLocator.CONVERSATION_NAME)
            names = [self.read_element_attr(element, 'text') for element in elements]
        logger.info(f"{LogIcon.ACTION} 主页 - 获取页面所有会话名称: {names}")
        return names

    # 主页 - 获取首屏可稳定精确定位的干净会话名称列表
    def get_selectable_conversation_names(self, limit: Optional[int] = None) -> list[str]:
        """主页 - 过滤含不可见控制字符的脏会话名及 '[' 强提醒前缀并去重，返回可稳定精确匹配的会话名列表。"""
        clean_names: list[str] = []
        for raw in self.get_conversation_names():
            if not raw:
                continue
            raw_stripped = raw.strip()
            cleaned = self.clean_ui_text(raw_stripped)
            # 含不可见控制字符（如 '12\x12345' 或 '\ufffc'）清洗后与原 DOM 文本不一致，精确匹配必然失效，直接跳过
            if not cleaned or cleaned != raw_stripped or cleaned.startswith("["):
                continue
            if cleaned not in clean_names:
                clean_names.append(cleaned)
            if limit is not None and len(clean_names) >= limit:
                break
        return clean_names
    
    # 主页 - 获取特定名称会话
    def get_conversation_by_name(self, name: str) -> Optional[WebElement]:
        """ 主页 - 获取特定名称会话 """
        logger.info(f"{LogIcon.FIND} 正在检索特定名称会话: 【{name}】...")
        result = self.find_element(HomeLocator.get_conver_by_name(name), timeout=2)
        logger.info(f"{LogIcon.ACTION} 主页 - 获取特定名称会话: {name}")
        return result

    # 主页 - 按名称安全点击指定会话
    def click_conversation_by_name(self, name: str, timeout: int = 2) -> bool:
        """主页 - 按会话名称查找并安全点击（封装判空与三端点击加速）。"""
        conversation = self.find_element(HomeLocator.get_conver_by_name(name), timeout=timeout, raise_exception=False)
        if conversation is None:
            logger.warning(f"{LogIcon.WARN} 主页未找到目标会话: 【{name}】")
            return False
        self.click_element(conversation, desc=f"主页会话 {name}")
        return True

    # 主页 - 获取第一个会话时间
    def get_conversation_time(self, index: int = 0) -> str:
        """ 主页 - 获取第一个会话时间 """
        logger.info(f"{LogIcon.FIND} 正在获取会话时间(索引: {index})...")
        time_text = self.get_attribute(HomeLocator.CONVERSATION_TIME, 'text')
        logger.info(f"{LogIcon.ACTION} 主页 - 获取第一个会话时间: {time_text}")
        return time_text

    # 主页 - 获取页面所有会话时间
    def get_conversation_times(self) -> list[str]:
        """ 主页 - 获取页面所有会话时间 """
        logger.info(f"{LogIcon.FIND} 正在获取页面所有会话时间列表...")
        elements = self.find_elements(HomeLocator.CONVERSATION_TIME)
        times = [self.read_element_attr(element, 'text') for element in elements]
        logger.info(f"{LogIcon.ACTION} 主页 - 获取页面所有会话时间数量: {len(times)}")
        return times

    # 主页 - 获取第一个会话内容
    def get_conversation_content(self, index: int = 0) -> str:
        """ 主页 - 获取第一个会话内容 """
        logger.info(f"{LogIcon.FIND} 正在获取会话内容(索引: {index})...")
        content = self.get_attribute(HomeLocator.CONVERSATION_CONTENT, 'text')
        logger.info(f"{LogIcon.ACTION} 主页 - 获取第一个会话内容: {content}")
        return content

    # 主页 - 获取页面所有会话内容
    def get_conversation_contents(self) -> list[str]:
        """ 主页 - 获取页面所有会话内容 """
        logger.info(f"{LogIcon.FIND} 正在获取页面所有会话内容列表...")
        elements = self.find_elements(HomeLocator.CONVERSATION_CONTENT)
        contents = [self.read_element_attr(element, 'text') for element in elements]
        logger.info(f"{LogIcon.ACTION} 主页 - 获取页面所有会话内容数量: {len(contents)}")
        return contents

    # 主页 - 获取第一个会话未读消息数
    def get_conversation_unread_count(self, index: int = 0) -> str:
        """ 主页 - 获取第一个会话未读消息数 """
        logger.info(f"{LogIcon.FIND} 正在获取会话未读消息数(索引: {index})...")
        count = self.get_attribute(HomeLocator.CONVERSATION_UNREAD_COUNT, 'text')
        logger.info(f"{LogIcon.ACTION} 主页 - 获取第一个会话未读消息数: {count}")
        return count

    # 主页 - 获取第一个会话未读消息数内部
    def get_conversation_unread_count_inner(self, index: int = 0) -> str:
        """ 主页 - 获取第一个会话未读消息数内部 """
        logger.info(f"{LogIcon.FIND} 正在获取会话内部未读消息数(索引: {index})...")
        count = self.get_attribute(HomeLocator.CONVERSATION_UNREAD_COUNT_INNER, 'text')
        logger.info(f"{LogIcon.ACTION} 主页 - 获取第一个会话内部未读消息数: {count}")
        return count

    # 主页 - 通过好友昵称获取他的会话下面有没有消息内容
    def get_message_by_name(self, name: str, expected_text: Optional[Union[str, list, tuple]] = None, timeout: int = 10) -> str:
        """
        主页 - 通过好友昵称获取他的会话下面有没有消息内容
        :param name: 好友或群聊名称
        :param expected_text: 可选预期包含文本（支持单文本、'/'分隔多选或列表/元组候选集），若传入则在 timeout 时间内轮询等待刷新
        :param timeout: 总超时时间（秒），默认 10 秒保障异步刷新命中
        :return: 会话消息内容文本
        """
        candidates = []
        if expected_text:
            if isinstance(expected_text, (list, tuple)):
                candidates = [str(x).strip() for x in expected_text if str(x).strip()]
            elif isinstance(expected_text, str) and "/" in expected_text:
                candidates = [x.strip() for x in expected_text.split("/") if x.strip()]
            else:
                candidates = [str(expected_text).strip()]

        logger.info(f"{LogIcon.FIND} 正在通过会话名称[{name}]获取消息内容(期待匹配候选: {candidates if candidates else expected_text}, 超时: {timeout}s)...")
        end_time = time.time() + timeout
        content = ""
        while time.time() <= end_time:
            current_text = self.get_attribute(HomeLocator.get_message_by_name(name), 'text', raise_exception=False)
            if current_text:
                content = current_text
                if not candidates or any(candidate in content for candidate in candidates):
                    logger.info(f"{LogIcon.SUCCESS} 主页 - 通过会话名称[{name}]获取到匹配消息内容: {content}")
                    return content
                logger.info(f"{LogIcon.WAIT} 当前获取到会话内容: '{content}'，与预期 {candidates} 暂不匹配，等待刷新...")

        logger.info(f"{LogIcon.ACTION} 主页 - 通过会话名称[{name}]获取到消息内容(最终): {content}")
        return content or ""

    # 主页 - 会话静音
    def click_conversation_mute(self) -> None:
        """ 主页 - 会话静音 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击会话静音")
        self.click(HomeLocator.CONVERSATION_MUTE, force_wait=True)

    # 主页 - 会话置顶
    def click_conversation_top(self) -> None:
        """ 主页 - 会话置顶 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击会话置顶")
        self.click(HomeLocator.CONVERSATION_TOP, force_wait=True)

    # 主页 - 会话删除
    def click_conversation_delete(self) -> None:
        """ 主页 - 会话删除 """
        logger.info(f"{LogIcon.ACTION} 主页 - 点击会话删除")
        self.click(HomeLocator.CONVERSATION_DELETE, force_wait=True)

    # 主页 - 会话删除弹窗 清空记录同时不显示聊天（含二次确认弹窗点击）
    def click_conversation_delete_dialog_clear_chat_record(self, confirm: bool = True) -> None:
        """主页 - 在删除会话弹窗点击「清空记录同时不显示聊天」，并处理随后的二次确认弹窗。"""
        logger.info(f"{LogIcon.ACTION} 主页 - 在删除会话弹窗点击 清空记录同时不显示聊天 (confirm={confirm})")
        self.click(HomeLocator.CONVERSATION_DELETE_DIALOG_CLEAR_CHAT_RECORD, force_wait=True)
        if confirm:
            self.click_conversation_delete_dialog_confirm()
        else:
            self.click_conversation_delete_dialog_cancel()
    
    # 主页 - 会话删除弹窗 隐藏
    def click_conversation_delete_dialog_hide(self) -> None:
        """ 主页 - 会话删除弹窗 隐藏 """
        logger.info(f"{LogIcon.ACTION} 主页 - 在删除会话弹窗勾选 隐藏")
        self.click(HomeLocator.CONVERSATION_HIDE, force_wait=True)

    # 主页 - 会话删除弹窗 确认删除
    def click_conversation_delete_dialog_confirm(self) -> None:
        """ 主页 - 会话删除弹窗 确认删除 """
        logger.info(f"{LogIcon.ACTION} 主页 - 在删除会话弹窗点击 确认")
        self.click(HomeLocator.CONVERSATION_DELETE_DIALOG_CONFIRM, force_wait=True)

    # 主页 - 会话删除弹窗 取消
    def click_conversation_delete_dialog_cancel(self) -> None:
        """ 主页 - 会话删除弹窗 取消 """
        logger.info(f"{LogIcon.ACTION} 主页 - 在删除会话弹窗点击 取消")
        self.click(HomeLocator.CONVERSATION_DELETE_DIALOG_CANCEL, force_wait=True)

    # 主页 - 会话获取草稿状态
    def get_remind_status(self, timeout: int = 1, raise_exception: bool = True) -> str:
        """ 主页 - 会话获取草稿状态 """
        logger.info(f"{LogIcon.FIND} 正在获取会话草稿状态...")
        status = self.get_attribute(HomeLocator.CONVERSATION_DRAFT, 'text', timeout=timeout, raise_exception=raise_exception)
        logger.info(f"{LogIcon.ACTION} 主页 - 获取会话草稿状态: {status}")
        return status

    # 主页 - 精确获取某一个会话的状态提醒标签 (@人的消息、进群验证消息: tv_user_name)
    def get_remind_status_by_name(self, name: str, timeout: int = 2) -> str:
        """
        主页 - 获取指定会话的前缀提醒状态（如 [有人@我]、[@所有人]、[进群申请]）
        基于实际界面元素 tv_user_name 定位，当标签消失时安全返回空字符串
        :param name: 会话名称
        :param timeout: 超时时间（秒）
        :return: 提醒状态文本
        """
        logger.info(f"{LogIcon.FIND} 正在获取会话 [{name}] 强提醒状态...")
        elem = self.find_element(
            HomeLocator.get_remind_status_by_name(name), 
            timeout=timeout, 
            raise_exception=False, 
            expect_missing=True
        )
        status = self.read_element_attr(elem, "text").strip() if elem else ""
        logger.info(f"{LogIcon.ACTION} 获取指定会话 [{name}] 强提醒状态 (tv_user_name): '{status}'")
        return status

    # 主页 - 会话获取未读/已读状态
    def get_unread_status(self, name: str) -> str:
        """
        获取指定会话列表的消息阅读状态（跨端归一化返回干净业务值 "未读" / "已读"，防止消息正文干扰断言）
        :param name: 会话名称
        :return: 状态文本，如 "未读" 或 "已读"，未找到返回空字符串
        """
        logger.info(f"{LogIcon.FIND} 正在获取会话 [{name}] 的阅读状态...")
        elem = self.find_element(
            HomeLocator.get_read_status_by_name(name),
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        raw_status = self.read_element_attr(elem, "text").strip() if elem else ""
        if raw_status.startswith("[未读]") or raw_status == "未读":
            status = "未读"
        elif raw_status.startswith("[已读]") or raw_status == "已读":
            status = "已读"
        else:
            status = raw_status
        logger.info(f"{LogIcon.ACTION} 获取指定会话 [{name}] 阅读状态: {status} (原始: {raw_status})")
        return status

    # 主页 - 显式等待指定会话的阅读状态流转
    def wait_for_read_status(self, name: str, expected_status: str, timeout: int = 10) -> bool:
        """
        显式轮询等待指定会话的阅读状态达到预期 (支持未读->已读的长连接推送自愈)
        :param name: 会话名称
        :param expected_status: 预期包含的状态文本，如 "未读" 或 "已读"
        :param timeout: 超时时间（秒）
        :return: 达到预期返回 True，超时返回 False
        """
        logger.info(f"{LogIcon.WAIT} 等待会话 [{name}] 状态达到 【{expected_status}】(超时: {timeout}s)...")
        start_time = time.time()
        while time.time() - start_time < timeout:
            current_status = self.get_unread_status(name)
            if expected_status in current_status:
                logger.info(f"{LogIcon.ACTION} 会话 [{name}] 成功匹配目标阅读状态: 【{expected_status}】")
                return True
            time.sleep(0.5)
        logger.warning(f"{LogIcon.ACTION} 等待会话 [{name}] 状态为 【{expected_status}】 超时({timeout}s)")
        return False
    
    # 主页 - 会话获取免打扰静音标识状态
    def get_session_mute_icon_status(
        self,
        name: str,
        expected: Optional[bool] = None,
        timeout: float = 3.0,
    ) -> Optional[bool]:
        """
        获取首页指定会话名称右侧免打扰静音标识（铃铛图标）是否显示。
        当前 iOS / Android 已按真机 XML 校准；鸿蒙暂返回 None（调用方可安全跳过）。
        :param name: 会话名称
        :param expected: 预期显示状态（True 侧重等待出现，False 侧重等待消失，None 为单次探测）
        :param timeout: 最大等待超时（秒）
        :return: True(显示) / False(不显示) / None(当前平台暂未适配)
        """
        if self._platform_name not in ("ios", "android"):
            return None
        logger.info(f"{LogIcon.FIND} 正在校验首页会话 [{name}] 免打扰静音标识 (expected={expected})...")
        locator = HomeLocator.get_mute_icon_by_name(name)
        if expected is False:
            disappeared = self.wait_until_element_disappear(locator, timeout=timeout)
            is_visible = not disappeared
        else:
            is_visible = self.is_element_exist(
                locator,
                timeout=timeout,
                raise_exception=False,
                expect_missing=(expected is None),
            )
        logger.info(f"{LogIcon.ACTION} 首页会话 [{name}] 免打扰静音标识显示状态: {is_visible}")
        return is_visible

    # 主页 - 会话获取停用状态
    def get_disable_status(self, name: str) -> bool:
        """
        获取指定会话的停用状态
        :param name: 会话名称
        :return: True 如果会话被停用=True,正常=False
        """
        logger.info(f"{LogIcon.FIND} 正在获取会话 [{name}] 停用状态...")
        is_disabled = self.find_element(HomeLocator.get_disable_by_name(name), timeout=2) is not None
        logger.info(f"{LogIcon.ACTION} 获取指定会话 [{name}] 停用状态: {is_disabled}")
        return is_disabled

    # 主页 - 会话安全点击列表项，防止被底部悬浮栏或顶部遮挡
    def ensure_item_safe_visible(self, session_name: str, allow_swipe: bool = True) -> bool:
        """
        检测列表项是否完全在可视区域内（未被顶部栏或底部悬浮菜单遮挡）。
        如果被遮挡或不在当前页：
            - allow_swipe = True: 自动平滑滑动直至元素完全暴露在安全区域内。
            - allow_swipe = False: 瞬时探测，若不在当前屏或被遮挡直接返回 False。

        :param session_name: 会话名称
        :param allow_swipe: 是否允许滑动查找/微调
        :return: bool (True: 元素安全可用 / False: 元素被遮挡或不存在)
        """
        logger.info(f"{LogIcon.FIND} 正在确保会话【{session_name}】安全露出(允许滑动: {allow_swipe})...")
        locator = HomeLocator.get_session_by_name(session_name)
        max_attempts = 5 if allow_swipe else 1

        # 1. 预先计算上下安全边界与屏幕中轴（复用会话级窗口尺寸缓存，零额外 RPC 开销）
        window_size = self.get_window_size_cached()
        screen_width = window_size.get('width', 1080)
        screen_height = window_size.get('height', 2000)

        center_x = int(screen_width * 0.5)

        # 顶部/底部安全边界按设备会话缓存（导航栏与悬浮底栏高度固定，避免每次调用重复查 2 次 DOM）
        raw_driver = getattr(self.driver, "raw_driver", self.driver)
        cached_bounds = getattr(raw_driver, "_home_safe_y_bounds", None)
        if isinstance(cached_bounds, tuple) and len(cached_bounds) == 2:
            safe_top_boundary, safe_bottom_boundary = cached_bounds
        else:
            bottom_item = self.find_element(HomeLocator.BOTTOM, timeout=1, raise_exception=False, expect_missing=True)
            if bottom_item is None:
                bottom_item = self.find_element(HomeLocator.EXPAND_MENU, timeout=1, raise_exception=False, expect_missing=True)
            safe_bottom_boundary = self.get_element_rect(bottom_item)['y'] if bottom_item else screen_height

            top_item = self.find_element(HomeLocator.MIDDLE_TITLE, timeout=1, raise_exception=False, expect_missing=True)
            if top_item:
                top_rect = self.get_element_rect(top_item)
                safe_top_boundary = top_rect['y'] + top_rect['height']
            else:
                safe_top_boundary = 0

            if top_item is not None and bottom_item is not None:
                setattr(raw_driver, "_home_safe_y_bounds", (safe_top_boundary, safe_bottom_boundary))

        # 2. 动态探查与智能自适应微调
        for attempt in range(max_attempts):
            session_item = self.find_element(locator, timeout=1.5, raise_exception=False, expect_missing=True)

            if not session_item:
                if allow_swipe:
                    logger.info(f"{LogIcon.FAIL} 未找到会话【{session_name}】，向上滑动查找... (尝试 {attempt + 1}/{max_attempts})")
                    self.swipe_page('up', duration=500, times=1)
                    continue

                logger.info(f"{LogIcon.FAIL} 当前页未找到会话【{session_name}】，且已限制滑动，跳过。")
                return False

            element_rect = self.get_element_rect(session_item)
            element_top_y = element_rect['y']
            element_bottom_y = element_top_y + element_rect['height']

            # 3. 校验顶部遮挡（被顶部导航栏截断）：执行向下滑动半屏微调 (0.25 -> 0.75 跨度 50%)
            if element_top_y < safe_top_boundary:
                logger.info(f"{LogIcon.ACTION} 会话【{session_name}】被顶部导航栏遮挡 (Top: {element_top_y} < Safe: {safe_top_boundary})。")
                if allow_swipe:
                    logger.info(f"{LogIcon.ACTION} 执行向下滑动半屏微调以露出元素顶部...")
                    self.swipe(center_x, int(screen_height * 0.25), center_x, int(screen_height * 0.75), duration=500)
                    continue
                return False

            # 4. 校验底部遮挡（被底部悬浮菜单遮挡）：执行向上滑动半屏微调 (0.75 -> 0.25 跨度 50%)
            if element_bottom_y > safe_bottom_boundary:
                logger.info(f"{LogIcon.ACTION} 会话【{session_name}】被底部悬浮栏遮挡 (Bottom: {element_bottom_y} > Safe: {safe_bottom_boundary})。")
                if allow_swipe:
                    logger.info(f"{LogIcon.ACTION} 执行向上滑动半屏微调以露出元素底部...")
                    self.swipe(center_x, int(screen_height * 0.75), center_x, int(screen_height * 0.25), duration=500)
                    continue

                logger.info(f"{LogIcon.ACTION} 已限制滑动，放弃操作被遮挡的会话。")
                return False

            logger.info(f"{LogIcon.SUCCESS} 会话【{session_name}】在安全可视区域内。")
            return True

        logger.warning(f"{LogIcon.FAIL} 超过最大尝试次数 ({max_attempts})，仍未能使会话【{session_name}】安全暴露。")
        return False 

    # 主页 - 检查置顶折叠入口是否可见
    def is_fold_entry_visible(self, timeout: int = 1, raise_exception: bool = False) -> bool:
        """ 主页 - 检查置顶折叠入口是否可见 """
        logger.info(f"{LogIcon.FIND} 正在检查置顶折叠入口是否可见(超时: {timeout}s)...")
        result = self.is_element_exist(HomeLocator.CONVERSATION_FOLD_COUNT_TEXT, timeout=timeout, raise_exception=raise_exception)
        logger.info(f"{LogIcon.STEP} 主页 - 折叠入口可见: {result}")
        return result

    # 主页 - 当折叠入口被隐藏时寻找折叠数量元素
    def is_fold_count_visible(self, max_attempts: int = 5) -> Optional[WebElement]:
        """
        主页 - 当折叠入口被隐藏时，需要下滑寻找如何获取折叠数量 
        Args:
            max_attempts: 最大尝试次数
        Returns:
            Optional[WebElement]: 折叠入口元素
        """
        logger.info(f"{LogIcon.FIND} 正在滑动寻找折叠数量入口元素(最多尝试: {max_attempts}次)...")
        while max_attempts > 0:
            fold_elem = self.find_element(HomeLocator.CONVERSATION_FOLD_COUNT_TEXT, timeout=1, raise_exception=False)
            if fold_elem:
                return fold_elem
            max_attempts -= 1
            self.swipe_page('up', duration=500)
        return None

    # 主页 - 获取折叠入口显示的置顶数量
    def get_fold_count(self) -> int:
        """ 主页 - 获取折叠入口显示的置顶数量（仅在发生翻页查找时回滑顶部，首屏命中零额外滑动） """
        logger.info(f"{LogIcon.FIND} 正在获取折叠入口显示的置顶数量...")
        fold_elem = self.find_element(
            HomeLocator.CONVERSATION_FOLD_COUNT_TEXT,
            timeout=1,
            raise_exception=False,
            expect_missing=True,
        )
        scrolled = False
        if fold_elem is None:
            fold_elem = self.is_fold_count_visible()
            scrolled = True
        text = self.read_element_attr(fold_elem, 'text') if fold_elem else ""
        if scrolled:
            self.swipe_page_quickly(slid_type='down', duration=200, item_locator=HomeLocator.CONVERSATION_NAME)
        if not text:
            return 0
        # 提取数字
        nums = re.findall(r'\d+', text)
        count = int(nums[0]) if nums else 0
        logger.info(f"{LogIcon.STEP} 主页 - 折叠数量文案: [{text}], 解析数量: {count}")
        return count

    # 主页 - 点击折叠入口
    def click_fold_entry(self, *args, timeout: int = 2, **kwargs) -> bool:
        """
        主页 - 点击置顶会话折叠入口条
        :param timeout: 查找折叠入口元素的超时时间（秒）
        :return: bool 是否成功点击
        """
        logger.info(f"{LogIcon.ACTION} 准备查找并点击置顶折叠入口条...")
        fold_elem = self.find_element(HomeLocator.CONVERSATION_FOLD_VIEWGROUP, timeout=timeout, raise_exception=False)
        if not fold_elem:
            fold_elem = self.find_element(HomeLocator.CONVERSATION_FOLD_COUNT_TEXT, timeout=timeout, raise_exception=False)
        if not fold_elem:
            fold_elem = self.find_element(HomeLocator.CONVERSATION_FOLD_ENTRY, timeout=timeout, raise_exception=False)

        if not fold_elem:
            logger.warning(f"{LogIcon.WARN} 未找到置顶折叠入口元素，无法执行点击")
            return False

        logger.info(f"{LogIcon.ACTION} 点击置顶折叠入口条...")
        self.click_element(fold_elem)
        time.sleep(0.5)
        return True

    # 主页 - 智能判定置顶会话折叠条当前状态
    def get_top_fold_state(self, sample_pinned_name: Optional[str] = None) -> str:
        """
        【工业级多维探测】智能判定置顶会话折叠条当前状态（展开展示 vs 折叠收起）
        采用多维策略矩阵判定：
        1. 属性嗅探层（0ms）：检查右侧箭头 (CONVERSATION_FOLD_ENTRY) 的 selected、checked、content-desc 属性；
        2. 业务样本拓扑层：若传入了样本置顶好友名 sample_pinned_name，直接判断其在可视列表中是否呈现；
        3. 零配置拓扑差分层：比对当前可视列表中第一个会话项与折叠入口的相对位置与可见性。
        :param sample_pinned_name: (可选) 已知的某个置顶好友/群聊名称
        :return: 'expanded' (展开展示) | 'collapsed' (折叠收起) | 'none' (未出现折叠条)
        """
        logger.info(f"{LogIcon.FIND} [Fold State] 正在智能探测置顶折叠条状态 (样本: {sample_pinned_name})...")
        fold_elem = self.find_element(HomeLocator.CONVERSATION_FOLD_COUNT_TEXT, timeout=2, raise_exception=False, expect_missing=True)
        if not fold_elem:
            logger.info(f"{LogIcon.ACTION} ℹ️ [Fold State] 当前消息列表不存在置顶折叠入口条")
            return "none"

        # iOS 零额外往返几何判定：收起态折叠条紧贴顶栏 (y ≈ 103 < 180)，展开态位于 5+ 置顶行下方 (y >= 513)
        if self._platform_name == "ios":
            fold_y = float(self.get_element_rect(fold_elem).get("y", 0))
            state = "collapsed" if fold_y < 180.0 else "expanded"
            logger.info(f"{LogIcon.ACTION} 🍏 [Fold State] [iOS] 折叠条纵坐标 y={fold_y} -> 状态: 【{state}】")
            return state

        # 维度 1：原生属性极速嗅探 (0ms)
        try:
            arrow_elem = self.find_element(HomeLocator.CONVERSATION_FOLD_ENTRY, timeout=1, raise_exception=False)
            if arrow_elem:
                selected = self.read_element_attr(arrow_elem, 'selected')
                if selected in ['true', 'false']:
                    state = 'expanded' if selected == 'true' else 'collapsed'
                    logger.info(f"{LogIcon.ACTION} 🍏 [Fold State] 原生属性命中 (selected={selected}) -> 状态: 【{state}】")
                    return state

                desc = self.read_element_attr(arrow_elem, 'content-desc')
                if any(k in desc for k in ['收起', '展开']):
                    state = 'collapsed' if '展开' in desc else 'expanded'
                    logger.info(f"{LogIcon.ACTION} 🍏 [Fold State] 描述属性命中 (content-desc={desc}) -> 状态: 【{state}】")
                    return state
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} 属性嗅探异常 (忽略): {e}")

        # 维度 2：业务列表拓扑感知判定 (100% 稳定可靠)
        if sample_pinned_name:
            visible_names = self.clean_ui_text(self.get_conversation_names())
            is_expanded = sample_pinned_name in visible_names
            state = "expanded" if is_expanded else "collapsed"
            logger.info(f"{LogIcon.STEP} [Fold State] 业务样本拓扑命中 (好友={sample_pinned_name}, 可见={is_expanded}) -> 状态: 【{state}】")
            return state

        # 维度 3：相对纵坐标判定（折叠条位于首条会话上方即为收起态，位于下方即为展开态）
        try:
            fold_rect = self.get_element_rect(fold_elem)
            fold_bottom = float(fold_rect.get('y', 0)) + float(fold_rect.get('height', 0))
            first_conver = self.find_element(HomeLocator.CONVERSATION_ITEM, timeout=1, raise_exception=False, expect_missing=True)
            if first_conver is not None:
                first_y = float(self.get_element_rect(first_conver).get('y', 0))
                state = "collapsed" if fold_bottom <= first_y + 5.0 else "expanded"
                logger.info(f"{LogIcon.STEP} [Fold State] 相对纵坐标判定 (fold_bottom={fold_bottom}, first_y={first_y}) -> 状态: 【{state}】")
                return state
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass

        return "expanded"

    # 主页 - 检查置顶折叠条是否处于展开状态
    def is_top_fold_expanded(self, sample_pinned_name: Optional[str] = None) -> bool:
        """ 快捷方法：当前置顶折叠条是否处于展开展示状态 """
        return self.get_top_fold_state(sample_pinned_name=sample_pinned_name) == "expanded"

    # 主页 - 确保置顶折叠条达到指定状态
    def ensure_top_fold_state(self, target_state: str = "expanded", sample_name: Optional[str] = None) -> bool:
        """
        【工业级幂等控制器】确保置顶折叠条达到期望的指定状态
        :param target_state: 目标状态 'expanded' (展开展示) 或 'collapsed' (折叠收起)
        :param sample_name: (可选) 校验用样本好友名
        :return: 操作后是否成功处于目标状态
        """
        current_state = self.get_top_fold_state(sample_pinned_name=sample_name)
        if current_state == target_state:
            logger.info(f"{LogIcon.FIND} 🍏 当前折叠条已稳定处于【{target_state}】状态，无需点击，直接放行！")
            return True

        if current_state == "none":
            logger.warning(f"{LogIcon.WARN} 当前页面未出现置顶折叠条，无法执行状态切换")
            return False

        logger.info(f"{LogIcon.ACTION} 当前状态【{current_state}】与期望【{target_state}】不一致，执行点击切换...")
        self.click_fold_entry()

        # 切换后二次断言校验
        new_state = self.get_top_fold_state(sample_pinned_name=sample_name)
        if new_state != target_state:
            logger.warning(f"{LogIcon.WARN} 一次点击后状态未变为【{target_state}】(当前: {new_state})，执行二次幂等补偿尝试...")
            self.click_fold_entry()
            new_state = self.get_top_fold_state(sample_pinned_name=sample_name)

        logger.info(f"{LogIcon.SUCCESS} 成功切换并确认置顶条处于【{new_state}】状态！")
        return new_state == target_state

    # 主页 - 输入聊天密码
    def input_chat_password(self, password: str = "111111", index: int = 0) -> None:
        """
        主页 - 输入聊天密码 
        Args:
            password: 聊天密码
            index: 密码输入框的索引
        Returns:
            None
        """
        logger.info(f"{LogIcon.SETUP} 准备输入聊天密码 (长度: {len(password)})...")
        len_password = len(password)
        if len_password != 6:
            raise ValueError(f"❌ 密码长度必须为 6 位，当前长度为 {len_password}")

        if self._platform_name in ("ios", "harmonyos"):
            # iOS 与鸿蒙聊天密码弹窗底层均仅暴露唯一一个真实输入框（XCUIElementTypeTextField / TextInput），整串一次性输入即可
            self.send_keys(HomeLocator.CHAT_PASSWORD_VIEW_INPUT_CODE, password, clear=False)
            return

        for pwd in password:
            self.send_keys(HomeLocator.get_password_input_by_index(index), pwd)
            index += 1


    # ================================================================================
    # 好友页面相关
    # ================================================================================
    # 好友页面 - 判断/等待好友页面加载完成
    def is_on_friend_page(self, timeout: int = 1, quiet: bool = True, raise_exception: bool = True) -> bool:
        """ 判断当前是否已处于好友/通讯录页面（quiet=True 时静默判断不打印 Log） """
        is_exist = self.get_attribute(HomeLocator.MIDDLE_TITLE, 'text', timeout=timeout, raise_exception=raise_exception) == '好友'

        if not quiet:
            if is_exist:
                logger.info(f"{LogIcon.SUCCESS} 好友页面加载完成")
            else:
                logger.warning(f"{LogIcon.WARN} 当前页面不是好友页面")
        return is_exist

    # 好友页面 - 等待好友页面加载完成（带 Log 输出）
    def wait_for_friend_page_load(self, timeout: int = 10, raise_exception: bool = True) -> bool:
        """ 好友页面 - 等待好友页面加载完成 """
        logger.info(f"{LogIcon.WAIT} 等待好友页面加载完成(超时: {timeout}s)...")
        return self.is_on_friend_page(timeout=timeout, quiet=False, raise_exception=raise_exception)

    # 好友页面 - 导航进入好友/通讯录页面
    def go_to_friend_page(self, timeout: int = 10, raise_exception: bool = True) -> bool:
        """ 导航进入好友/通讯录页面（若当前已处于好友页则自动直接返回） """
        logger.info(f"{LogIcon.ACTION} 🧭 [Action-Home] 准备导航进入好友/通讯录页面...")
        if self.is_on_friend_page(timeout=1, raise_exception=raise_exception):
            logger.info(f"{LogIcon.SUCCESS} 🍏 当前已处于好友/通讯录页面，无需重复跳转")
            return True
        self.click_bottom_expand_button()
        self.click_friend()
        return self.wait_for_friend_page_load(timeout=timeout, raise_exception=raise_exception)

    # 好友页面 - 点击朋友圈
    def click_friend_moments(self) -> None:
        """ 好友页面 - 点击朋友圈 """
        logger.info(f"{LogIcon.ACTION} 🆕 [Action - Home] 好友页面 - 点击朋友圈")
        self.click(HomeLocator.FRIEND_MOMENTS)

    # 好友页面 - 新的朋友文本
    def get_new_friend_text(self) -> str:
        """ 好友页面 - 获取新的朋友文本 """
        logger.info(f"{LogIcon.FIND} 正在获取新的朋友入口文本...")
        text = self.get_attribute(HomeLocator.NEW_FRIEND_TV, 'text')
        logger.info(f"{LogIcon.ACTION} 🆕 [Action - Home] 好友页面 - 新的朋友: {text}")
        return text

    # 好友页面 - 点击新的朋友
    def click_new_friend(self) -> None:
        """ 好友页面 - 点击新的朋友 """
        logger.info(f"{LogIcon.ACTION} 🆕 [Action - Home] 好友页面 - 点击新的朋友")
        self.click(HomeLocator.NEW_FRIEND_TV)
    
    # 获取新朋友未读消息数
    def get_new_friend_unread_count(self, raise_exception: bool = True, timeout: int = 2) -> int:
        """ 好友页面 - 获取新朋友未读消息数 """
        logger.info(f"{LogIcon.FIND} 正在获取新朋友未读消息红点数...")
        elem = self.find_element(HomeLocator.NEW_FRIEND_FB_BADGE_COUNT_XPATH, timeout=timeout, raise_exception=raise_exception)
        if not elem:
            return 0
        text = self.read_element_attr(elem, 'text')
        logger.info(f"{LogIcon.ACTION} 🆕 [Action - Home] 好友页面 - 新的朋友未读消息数: {text}")
        return int(text)

    # 分组管理 - 获取分组管理文本
    def get_category_manager_text(self) -> str:
        """ 分组管理 - 获取分组管理文本 """
        logger.info(f"{LogIcon.FIND} 正在获取分组管理入口文本...")
        text = self.get_attribute(HomeLocator.CATEGORY_MANAGER_TV, 'text')
        logger.info(f"{LogIcon.ACTION} 🆕 [Action - Home] 分组管理 - 分组管理: {text}")
        return text

    # 分组管理 - 点击分组管理
    def click_category_manager(self) -> None:
        """ 分组管理 - 点击分组管理 """
        logger.info(f"{LogIcon.ACTION} 🆕 [Action - Home] 分组管理 - 点击分组管理")
        self.click(HomeLocator.CATEGORY_MANAGER_TV)

    # 好友页面 - 确保目标好友条目处于安全可视区域（避开底部悬浮底栏与顶部标题栏遮挡）
    def _ensure_contact_in_safe_viewport(
        self,
        elem: WebElement,
        name: str,
        locator: tuple[str, str],
    ) -> WebElement:
        """若目标好友被底部悬浮底栏或顶部导航栏遮挡，在列表安全中轴微调滑动并重新获取元素。"""
        window_size = self.get_window_size_cached()
        screen_w = int(window_size.get("width", 1080))
        screen_h = int(window_size.get("height", 2000))
        # 滑动 X 轴取屏幕 45% 处，远离右侧字母索引条 slider_index_bar 防误触
        center_x = int(screen_w * 0.45)

        bottom_bar = self.find_element(
            HomeLocator.COLLAPSE_MENU, timeout=0.3, raise_exception=False, expect_missing=True
        ) or self.find_element(
            HomeLocator.BOTTOM, timeout=0.3, raise_exception=False, expect_missing=True
        )
        bottom_bar_y = self.get_element_rect(bottom_bar).get("y", 0) if bottom_bar else 0
        safe_bottom_y = (bottom_bar_y - 24) if bottom_bar_y > 0 else int(screen_h * 0.80)

        top_bar = self.find_element(
            HomeLocator.MIDDLE_TITLE, timeout=0.3, raise_exception=False, expect_missing=True
        )
        if top_bar:
            top_rect = self.get_element_rect(top_bar)
            safe_top_y = int(top_rect.get("y", 0) + top_rect.get("height", 0) + 12)
        else:
            safe_top_y = int(screen_h * 0.12)

        current_elem = elem
        for _ in range(2):
            rect = self.get_element_rect(current_elem)
            elem_top = int(rect.get("y", 0))
            elem_bottom = elem_top + int(rect.get("height", 0))
            if elem_bottom <= safe_bottom_y and elem_top >= safe_top_y:
                return current_elem

            if elem_bottom > safe_bottom_y:
                logger.info(
                    f"{LogIcon.ACTION} 好友【{name}】靠近/被底部悬浮栏遮挡 "
                    f"(Bottom: {elem_bottom} > Safe: {safe_bottom_y})，向上微调露出..."
                )
                self.swipe(center_x, int(screen_h * 0.68), center_x, int(screen_h * 0.38), duration=350)
            else:
                logger.info(
                    f"{LogIcon.ACTION} 好友【{name}】靠近/被顶部导航栏遮挡 "
                    f"(Top: {elem_top} < Safe: {safe_top_y})，向下微调露出..."
                )
                self.swipe(center_x, int(screen_h * 0.38), center_x, int(screen_h * 0.68), duration=350)

            refreshed = self.find_element(locator, timeout=1.0, raise_exception=False, expect_missing=True)
            if refreshed is None:
                return current_elem
            new_top = int(self.get_element_rect(refreshed).get("y", 0))
            current_elem = refreshed
            if new_top == elem_top:
                # 列表已触底/触顶无法继续移动，直接停止微调
                break

        return current_elem

    # 好友页面 - iOS 两段式 WDA 极速滚动查找（屏外已实例化节点一步直达 + 懒加载拖拽与末尾 Cell 轻量触底）
    def _scroll_to_contact_ios(
        self,
        name: str,
        visible_locator: tuple[str, str],
        max_swipes: int = 20,
    ) -> Optional[WebElement]:
        """
        iOS 好友列表两段式极速滚动查找：
        1. 第 1 段：探测已被 UITableView 实例化但在视口外的节点，命中则调用 WDA mobile: scrollToElement 一步直达；
        2. 第 2 段：真懒加载未创建时，在 CONTACT_LIST 区域内用 mobile: dragFromToForDuration（无惯性）滚动，
           每轮仅做 1 次零轮询快查与末尾可见 Cell 轻量触底指纹比对，避免遍历全表与 page_source。
        """
        # 第 1 段：屏外已实例化节点直达
        any_vis_locator = HomeLocator.get_contact_by_name(name, visible_only=False)
        present_elems = self.find_elements(
            any_vis_locator,
            condition="presence",
            timeout=0.1,
            raise_exception=False,
            expect_missing=True,
        )
        if present_elems:
            try:
                logger.info(f"{LogIcon.ACTION} [iOS] 命中屏外已实例化好友节点【{name}】，调用 mobile: scrollToElement 一步直达...")
                self.driver.execute_script("mobile: scrollToElement", {"elementId": present_elems[0].id})
                time.sleep(0.15)
                visible_elems = self.find_elements(
                    visible_locator, timeout=0.3, raise_exception=False, expect_missing=True
                )
                if visible_elems:
                    return visible_elems[0]
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as err:
                logger.debug(f"{LogIcon.WARN} [iOS] mobile: scrollToElement 未直接生效，降级容器拖拽查找: {err}")

        # 第 2 段：懒加载长列表原生拖拽查找
        logger.info(f"{LogIcon.ACTION} [iOS] 启动两段式容器拖拽查找好友【{name}】(最多 {max_swipes} 次)...")
        window_size = self.get_window_size_cached()
        screen_w = float(window_size.get("width", 390))
        screen_h = float(window_size.get("height", 844))

        container = self.find_element(
            HomeLocator.CONTACT_LIST, timeout=0.5, raise_exception=False, expect_missing=True
        )
        if container is not None:
            rect = self.get_element_rect(container)
            x = float(rect.get("x", 0))
            y = float(rect.get("y", 0))
            w = float(rect.get("width", screen_w))
            h = float(rect.get("height", screen_h))
            drag_x = round(x + w * 0.45, 1)
            # 起点上限收口在 75% 屏高以内，避开底部悬浮 TabBar；终点保留顶栏安全边距
            from_y = round(min(y + h * 0.72, screen_h * 0.75), 1)
            to_y = round(max(y + h * 0.25, screen_h * 0.18), 1)
        else:
            drag_x = round(screen_w * 0.45, 1)
            from_y = round(screen_h * 0.72, 1)
            to_y = round(screen_h * 0.25, 1)

        last_tail_sig: tuple[str, int] | None = None
        for step in range(max_swipes):
            tail_elems = self.find_elements(
                HomeLocator.CONTACT_LAST_VISIBLE_ITEM,
                timeout=0.1,
                raise_exception=False,
                expect_missing=True,
            )
            current_tail_sig: tuple[str, int] | None = None
            if tail_elems:
                tail_text = self.read_element_attr(tail_elems[0], "text").strip()
                tail_y_bucket = int(self.get_element_rect(tail_elems[0]).get("y", 0)) // 20
                if tail_text:
                    current_tail_sig = (tail_text, tail_y_bucket)
            if step > 0 and current_tail_sig is not None and current_tail_sig == last_tail_sig:
                logger.info(f"{LogIcon.WARN} [iOS] 好友列表末尾项无变化 ({current_tail_sig[0]})，已触底提前终止查找: {name}")
                break
            last_tail_sig = current_tail_sig

            self.driver.execute_script(
                "mobile: dragFromToForDuration",
                {
                    "fromX": drag_x,
                    "fromY": from_y,
                    "toX": drag_x,
                    "toY": to_y,
                    "duration": 0.35,
                },
            )
            time.sleep(0.15)

            matched = self.find_elements(
                visible_locator, timeout=0.1, raise_exception=False, expect_missing=True
            )
            if matched:
                logger.info(f"{LogIcon.SUCCESS} [iOS] 拖拽第 {step + 1} 次找到好友: {name}")
                return matched[0]

        return None

    # 好友页面 - 根据好友姓名滚动查找好友条目元素（不执行点击，供存在性校验与点击方法复用）
    def find_contact_by_name(self, name: str, max_swipes: int = 20, timeout: float = 1.0) -> Optional[WebElement]:
        """
        好友页面 - 按昵称滚动查找好友条目元素：
        1. 优先瞬时快查当前首屏；
        2. 未命中时：Android 走 UiScrollable 原生滚动直达，iOS 走两段式 WDA 极速滚法，鸿蒙走容器内滚动 + 触底即停。
        """
        locator = HomeLocator.get_contact_by_name(name)
        elem = self.find_element(locator, timeout=timeout, raise_exception=False, expect_missing=True)
        if elem is not None:
            return elem

        if self._platform_name == "android":
            logger.info(f"{LogIcon.ACTION} 好友【{name}】不在当前首屏，触发 Android UiScrollable 原生滚动查找...")
            scroll_locator = HomeLocator.get_contact_scroll_locator(name, max_swipes=max_swipes)
            return self.find_element(
                scroll_locator, timeout=1.0, raise_exception=False, expect_missing=True
            )

        if self._platform_name == "ios":
            return self._scroll_to_contact_ios(name, locator, max_swipes=max_swipes)

        logger.info(f"{LogIcon.ACTION} 好友【{name}】不在当前首屏，启动容器内滚动查找 (最多 {max_swipes} 次)...")
        container = self.find_element(
            HomeLocator.CONTACT_LIST, timeout=1.0, raise_exception=False, expect_missing=True
        )
        last_sig = ""
        for step in range(max_swipes):
            is_changed, last_sig = self.is_element_source_changed(HomeLocator.CONTACT_LIST, last_sig)
            if step > 0 and not is_changed:
                logger.info(f"{LogIcon.WARN} 好友列表已触底，提前终止查找: {name}")
                break
            if container is not None:
                self.swipe_on_element(container, slid_type="up", duration=350)
            else:
                self.swipe_page(slid_type="up", duration=350, times=1)
            time.sleep(0.2)
            elem = self.find_element(locator, timeout=0.5, raise_exception=False, expect_missing=True)
            if elem is not None:
                logger.info(f"{LogIcon.SUCCESS} 滑动第 {step + 1} 次找到好友: {name}")
                return elem
        return None

    # 好友页面 - 根据好友姓名滚动查找并点击进入资料详情
    def click_contact_by_name(self, name: str, max_swipes: int = 20, timeout: float = 1.0) -> bool:
        """
        好友页面 - 根据好友姓名查找并点击进入资料详情（支持超首屏好友自动滚动与底栏防遮挡）：
        1. 复用 find_contact_by_name() 完成三端自适应首屏快查与滚动查找；
        2. 点击前校验底部悬浮栏/顶栏遮挡并自动微调至安全可视区。
        """
        logger.info(f"{LogIcon.FIND} 👤 [Action - Home] 好友页面 - 准备查找并点击好友: {name}")
        locator = HomeLocator.get_contact_by_name(name)
        try:
            elem = self.find_contact_by_name(name, max_swipes=max_swipes, timeout=timeout)
            if elem is None:
                logger.error(f"{LogIcon.FAIL} 好友页面 - 滚动查找后仍未找到好友项: {name}")
                return False

            safe_elem = self._ensure_contact_in_safe_viewport(elem, name, locator)
            self.click_element(safe_elem, desc=f"好友 {name}")
            logger.info(f"{LogIcon.SUCCESS} 👤 [Action - Home] 好友页面 - 找到并点击好友成功: {name}")
            return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 好友页面 - 查找或点击好友项失败: {name}, 错误: {e}")
            return False

    
