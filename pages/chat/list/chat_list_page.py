import time
from typing import Any, Optional
from appium.webdriver.webelement import WebElement
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from locators.home.home_locator import HomeLocator as HL
from pages.chat.core.chat_page import ChatPage
import allure
from core.logger_utils import logger, LogIcon




@allure.story("会话列表页")
@allure.feature("会话列表页")
class ChatListPage(ChatPage):

    # iOS 长会话列表左滑菜单按钮挂载在全部 Cell 之后，仅在左滑操作期间临时放宽 snapshotMaxChildren 并在 finally 中立即还原
    _IOS_DEFAULT_SNAPSHOT_MAX_CHILDREN = 60
    _IOS_SWIPE_MENU_SNAPSHOT_MAX_CHILDREN = 500

    def _set_ios_snapshot_max_children(self, limit: int) -> None:
        """动态调整 iOS WDA snapshotMaxChildren，并与 MomentsPage 共享缓存属性。"""
        if self._platform_name != "ios":
            return
        raw_driver = getattr(self.driver, "raw_driver", self.driver)
        if getattr(raw_driver, "_ios_snapshot_max_children", None) == limit:
            return
        try:
            self.driver.update_settings({"snapshotMaxChildren": limit})
            setattr(raw_driver, "_ios_snapshot_max_children", limit)
            logger.info(f"{LogIcon.SETUP} 已调整 iOS WDA snapshotMaxChildren={limit}")
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 调整 iOS WDA snapshotMaxChildren={limit} 失败: {e}")

    # 等待聊天会话列表页加载
    def wait_chat_list_page_load(self, timeout: int = 10) -> bool:
        """等待聊天会话列表页加载"""
        logger.info(f"{LogIcon.WAIT} 正在等待聊天会话列表页加载...")
        end_time = time.time() + timeout
        while time.time() <= end_time:
            home_title = self.get_attribute(HL.MIDDLE_TITLE, 'text')
            if home_title and "三条" in home_title:
                logger.info(f"{LogIcon.SUCCESS} 进入会话列表")
                return True
            time.sleep(0.2)
        logger.warning(f"{LogIcon.FAIL} 未找到会话列表项")
        return False

    # iOS 原生轻量边界滚动（按首/末可见条目文本比对提前停止，避免全局放宽 snapshotMaxChildren 探测滚动条）
    def _ios_quick_slide_to_boundary(self, slid_type: str, max_swipes: int = 10) -> None:
        """iOS 会话列表快速刷顶/刷底，避免整页 page_source 序列化耗时及弹性回弹误判。"""
        is_to_top = slid_type == "down"
        boundary_name = "顶部" if is_to_top else "底部"
        boundary_locator = HL.CONVERSATION_FIRST_VISIBLE_ITEM if is_to_top else HL.CONVERSATION_LAST_VISIBLE_ITEM

        last_text = ""
        for i in range(max_swipes):
            item = self.find_element(
                boundary_locator,
                timeout=0.5,
                raise_exception=False,
                expect_missing=True,
            )
            current_text = self.read_element_attr(item, "text").strip() if item is not None else ""
            if i > 0 and current_text and current_text == last_text:
                logger.info(f"{LogIcon.SUCCESS} [iOS] 边界条目【{current_text}】无变化，确认已到达{boundary_name} (滑动次数: {i})")
                return
            last_text = current_text
            self.swipe_page(slid_type=slid_type, duration=120, times=1)
            time.sleep(0.35)

        logger.warning(f"{LogIcon.WARN} [iOS] 滑满上限({max_swipes}次)仍未确认到达会话列表{boundary_name}")

    # 快速下滑避免页面不是原始页面
    def _quick_slide_to_top(self) -> None:
        """快速向下滑动回顶部"""
        logger.info(f"{LogIcon.ACTION} 执行快速下滑回顶部...")
        if self._platform_name == "ios":
            self._ios_quick_slide_to_boundary(slid_type="down")
            return
        self.swipe_page_quickly(slid_type="down", duration=100, item_locator=HL.CONVERSATION_NAME)

    # 快速下滑一直到底部
    def _quick_slide_to_bottom(self) -> None:
        """快速向上滑动到底部"""
        logger.info(f"{LogIcon.ACTION} 执行快速滑动到底部...")
        if self._platform_name == "ios":
            self._ios_quick_slide_to_boundary(slid_type="up")
            return
        self.swipe_page_quickly(slid_type="up", duration=100, item_locator=HL.CONVERSATION_NAME)

    # 在当前列表视图中查找特定名称的会话元素
    def _find_session_element_in_list(self, target_name: str, match_type: str = "exact", timeout: int = 3) -> Optional[WebElement]:
        """
        [内部辅助方法] 在当前列表视图中查找特定名称的会话元素
        :param target_name: 目标会话名称
        :param match_type: 匹配模式，"exact" (完全匹配) 或 "partial" (部分匹配/包含)
        :param timeout: 超时时间
        :return: 找到的 WebElement 对象 或 None
        """
        logger.info(f"{LogIcon.FIND} 正在当前列表中检索会话元素: 【{target_name}】(模式: {match_type})...")
        if self._platform_name == "ios":
            # iOS 走单次原生 ClassChain + Predicate 直达，规避 XPath 全表返回 + N 次 is_displayed/text HTTP 往返
            ios_locator = HL.get_session_title_by_name(target_name, match_type=match_type)
            return self.find_element(
                ios_locator,
                timeout=timeout,
                raise_exception=False,
                expect_missing=True,
            )

        end_time = time.time() + timeout
        while time.time() <= end_time:
            session_elems = self.find_elements(HL.CONVERSATION_NAME, timeout=1, raise_exception=False)
            if session_elems:
                for elem in session_elems:
                    try:
                        elem_text = self.clean_ui_text(self.read_element_attr(elem, "text").strip())
                        target_name_clean = self.clean_ui_text(target_name.strip())
                        if match_type == "exact" and target_name_clean == elem_text:
                            return elem
                        elif match_type == "partial" and target_name_clean in elem_text:
                            return elem
                    except FATAL_DRIVER_EXCEPTIONS:
                        raise
                    except Exception:
                        pass
            time.sleep(0.5)
        logger.debug(f"{LogIcon.WAIT} 超时 {timeout}s 后，仍未在当前列表找到会话: {target_name}")
        return None

    # 判断指定会话是否存在于当前列表中
    def is_session_exist_in_list(self, target_name: str, match_type: str = "exact", timeout: int = 2) -> bool:
        """
        判断指定会话是否存在于当前列表中
        :param target_name: 目标会话名称
        :param match_type: 匹配模式，"exact" (完全匹配) 或 "partial" (部分匹配/包含)
        :param timeout: 超时时间
        :return: bool (True: 存在, False: 不存在)
        """
        return self._find_session_element_in_list(target_name, match_type=match_type, timeout=timeout) is not None

    # 显式等待指定会话从当前列表消失（规避删除/隐藏退场动画造成的偶发误判）
    def wait_until_session_disappear(
        self,
        target_name: str,
        match_type: str = "exact",
        timeout: float = 3.0,
    ) -> bool:
        """等待指定会话从当前首页列表中彻底消失，消失返回 True，超时仍存在返回 False。"""
        logger.info(f"{LogIcon.WAIT} 等待会话【{target_name}】从列表中消失(超时: {timeout}s)...")
        if self._platform_name == "ios":
            return self.wait_until_element_disappear(
                HL.get_session_title_by_name(target_name, match_type=match_type),
                timeout=timeout,
            )
        deadline = time.time() + max(float(timeout), 0.5)
        while time.time() <= deadline:
            if self._find_session_element_in_list(target_name, match_type=match_type, timeout=0.3) is None:
                return True
            time.sleep(0.25)
        return False

    # 会话左滑设置
    def _get_row_element_by_name(self, target_name: str, match_type: str = "exact") -> Optional[WebElement]:
        """
        [内部辅助方法] 获取包含该名字的整行容器元素（用于侧滑）
        :param target_name: 目标会话名称
        :param match_type: 匹配模式，"exact" (完全匹配) 或 "partial" (部分匹配/包含)
        """
        logger.info(f"{LogIcon.FIND} 正在获取会话整行容器元素: 【{target_name}】...")
        if self._platform_name == "ios":
            # iOS 直接复用原生 ClassChain 查找标题节点，避免绝对 XPath 跨行错配与全表遍历耗时
            return self._find_session_element_in_list(target_name, match_type=match_type, timeout=3)
        if self._platform_name == "android" and match_type == "exact":
            # Android 精确匹配优先单次定位直达目标行，避免逐行 find_child_elements + get_text 产生 2*N 次 HTTP 往返
            direct_row = self.find_element(
                HL.get_session_by_name(target_name),
                timeout=1.5,
                raise_exception=False,
                expect_missing=True,
            )
            if direct_row is not None:
                return direct_row
        chat_rows = self.find_elements(HL.CONVERSATION_ITEM, timeout=3, raise_exception=False)
        target_clean = self.clean_ui_text(target_name.strip())
        for row in chat_rows:
            try:
                name_elems = self.find_child_elements(row, HL.CONVERSATION_NAME)
                if not name_elems:
                    continue
                elem_text = self.clean_ui_text(self.read_element_attr(name_elems[0], "text").strip())
                if match_type == "exact" and elem_text == target_clean:
                    return row
                elif match_type == "partial" and target_clean in elem_text:
                    return row
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                continue
        return None

    # 进入指定会话
    def enter_session(self, session_name: str, match_type: str = "exact", timeout: int = 2) -> bool:
        """进入指定的会话
        :param match_type: "exact" (精确匹配) 或 "partial" (部分匹配)
        :param timeout: 超时时间
        """
        logger.info(f"{LogIcon.ACTION} 准备检索并进入会话: 【{session_name}】(匹配模式: {match_type})...")
        content_elem = self._find_session_element_in_list(session_name, match_type, timeout)
        if content_elem:
            logger.info(f"{LogIcon.ACTION} 点击会话元素: 【{session_name}】...")
            self.click_element(content_elem)
            self.wait_for_chat_page_load()
            logger.info(f"{LogIcon.SUCCESS} 进入会话完成: {session_name} (匹配模式: {match_type})")
            return True
        logger.warning(f"{LogIcon.FAIL} 未找到会话: {session_name}")
        return False

    # 进入私聊或群聊通用 方法
    def common_enter_chat(
        self,
        chat_name: str,
        result_locator: Optional[tuple] = None,
        match_type: str = "exact",
        timeout: int = 2,
        prefer_search: bool = False,
    ) -> None:
        """
        [通用逻辑] 进入会话：默认优先列表查找 -> 失败则走搜索栏搜索；已知会话已隐藏/不在列表时可传 prefer_search=True 直走搜索提速。
        :param chat_name: 目标名称 (私聊名 或 群聊名)
        :param result_locator: 搜索结果的点击定位符 (如果不传，默认尝试点击包含名字的元素)
        :param match_type: "exact" (精确匹配) 或 "partial" (部分匹配)
        :param timeout: 超时时间
        :param prefer_search: True 时跳过首页列表遍历，直接通过顶部/底部搜索入口检索进入
        """
        logger.info(f"{LogIcon.ACTION} 准备进入会话: 【{chat_name}】(prefer_search={prefer_search})")
        # 1. 尝试在列表直接点击（已知会话已隐藏时直接跳过，避免无意义等待 timeout）
        if not prefer_search:
            if self.enter_session(chat_name, match_type=match_type, timeout=timeout):
                logger.info(f"{LogIcon.SUCCESS} 在首页列表中找到并成功进入: {chat_name}")
                return
            logger.info(f"{LogIcon.FAIL} 列表未找到 {chat_name}，检查并执行搜索...")
        else:
            logger.info(f"{LogIcon.ACTION} 跳过列表遍历，直走搜索入口检索会话: 【{chat_name}】...")

        search_el = self.find_element(HL.SEARCH_INPUT, timeout=1, raise_exception=False, expect_missing=True)
        if search_el is None:
            logger.info(f"{LogIcon.WARN} 当前未在搜索可用页面，尝试先归位回主页...")
            from pages.main.main_page import MainPage
            MainPage(self.driver).go_to_main_page(timeout=0.8, max_retries=2)
            if not prefer_search and self.enter_session(chat_name, match_type=match_type, timeout=timeout):
                logger.info(f"{LogIcon.SUCCESS} 归位后在首页列表中找到并成功进入: {chat_name}")
                return
        logger.info(f"{LogIcon.ACTION} 点击搜索框并输入关键词...")
        if search_el is not None:
            # 复用已定位到的搜索入口句柄，避免重复执行一次全树查找
            self.click_element(search_el, desc="搜索入口")
        else:
            self.click(HL.SEARCH_INPUT)
        logger.info(f"{LogIcon.ACTION} 向搜索框输入会话名: 【{chat_name}】...")
        self.send_keys(HL.SEARCH_INPUT, chat_name)
        time.sleep(0.2)

        # 场景 A：如果你传了特定的搜索结果定位器
        if result_locator:
            try:
                logger.info(f"{LogIcon.ACTION} 准备点击指定的搜索结果定位符: {result_locator}...")
                self.click(result_locator, force_wait=True)
                logger.info(f"{LogIcon.SUCCESS} 通过指定的 {result_locator} 成功进入: {chat_name}")
                time.sleep(1)
                return
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.error(f"{LogIcon.FAIL} 使用 {result_locator} 点击搜索结果失败: {e}")
        # 场景 B：默认复用名称匹配逻辑去点击
        else:
            if self._platform_name == "android":
                # Android 搜索结果浮层覆盖在首页之上，且 VIP 联系人文本在 tv_name 子 TextView 中并带 \ufffc 徽标占位符；
                # 限定在 rv_search_results 内查候选节点，再用 clean_ui_text 过滤 \ufffc 后按 exact/partial 精准命中
                search_result_loc = HL.get_search_result_by_name(chat_name)
                candidates = self.find_elements(
                    search_result_loc,
                    condition="visibility",
                    timeout=max(timeout, 3),
                    raise_exception=False,
                    expect_missing=True,
                )
                target_clean = self.clean_ui_text(chat_name.strip())
                matched_elem = None
                for cand in candidates:
                    try:
                        cand_text = self.clean_ui_text(self.read_element_attr(cand, "text").strip())
                        if (match_type == "exact" and cand_text == target_clean) or (
                            match_type == "partial" and target_clean in cand_text
                        ):
                            matched_elem = cand
                            break
                    except FATAL_DRIVER_EXCEPTIONS:
                        raise
                    except Exception:
                        continue
                if matched_elem is not None:
                    logger.info(f"{LogIcon.ACTION} [Android 搜索] 命中搜索结果条目，点击进入: 【{chat_name}】...")
                    self.click_element(matched_elem, desc=f"搜索结果会话 {chat_name}")
                    self.wait_for_chat_page_load()
                    logger.info(f"{LogIcon.SUCCESS} 在 Android 搜索结果中成功进入: {chat_name}")
                    return

            if self.enter_session(chat_name, match_type=match_type, timeout=timeout):
                logger.info(f"{LogIcon.SUCCESS} 在搜索列表中找到并成功进入: {chat_name}")
                return
            
            # 备用兜底逻辑：如果复用 enter_session 没匹配到，直接使用 UiSelector 按文本查找并点击
            logger.info(f"{LogIcon.WARN} [场景B] enter_session 查找失败，开始尝试使用文本直接定位点击会话: {chat_name}")
            try:
                text_locator = HL.get_conver_by_name(chat_name)
                session_elem = self.find_element(
                    text_locator,
                    condition="clickable",
                    timeout=timeout,
                    raise_exception=False,
                    expect_missing=True,
                )
                if session_elem is not None:
                    logger.info(f"{LogIcon.FIND} 点击文本定位匹配的会话: 【{chat_name}】...")
                    self.click_element(session_elem, desc=f"文本匹配会话 {chat_name}")
                    self.wait_for_chat_page_load()
                    logger.info(f"{LogIcon.SUCCESS} [备用兜底] 通过文本直接定位并成功进入: {chat_name}")
                    return
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.warning(f"{LogIcon.WARN} [备用兜底] 通过文本直接定位点击失败: {e}")

        # 如果首页没有，搜也搜不到，必须抛出异常阻断测试，防止后续步骤乱点！
        error_msg = f"会话检索失败：无法在首页会话列表及全局搜索结果中找到目标会话【{chat_name}】"
        logger.error(f"{LogIcon.FAIL} 会话检索失败：无法在首页会话列表及全局搜索结果中找到目标会话【{chat_name}】")
        raise RuntimeError(error_msg)

    # 获取聊天页面好友名称
    def get_friend_name(self, friend_name: str) -> bool:
        """校验顶部标题是否包含好友名称"""
        logger.info(f"{LogIcon.FIND} 校验顶部标题是否包含好友名称: 【{friend_name}】...")
        return True if friend_name in self.get_top_name() else False

    # 进入会话
    def enter_chat(self, session_name: Optional[str] = None, match_type: str = "exact", timeout: int = 3) -> None:
        """
        统一的进入会话方法
        :param session_name: 目标会话名称
        :param match_type: 匹配模式，"exact" (精确匹配) 或 "partial" (部分匹配)
        :param timeout: 超时时间
        """
        self.common_enter_chat(chat_name=session_name, match_type=match_type, timeout=timeout)

    # 进入私聊会话
    def enter_private_chat(self, session_name: Optional[str] = None, match_type: str = "exact", timeout: int = 3) -> None:
        """进入私聊 (使用类属性中的默认名称) 从列表进入特定好友的聊天窗 """
        self.common_enter_chat(chat_name=session_name, match_type=match_type, timeout=timeout)

    # 进入群聊会话
    def enter_group_chat(self, session_name: Optional[str] = None, match_type: str = "exact", timeout: int = 3) -> None:
        """进入群聊 (使用类属性中的默认名称)"""
        self.common_enter_chat(chat_name=session_name, match_type=match_type, timeout=timeout)

    # iOS 原生无停顿横滑会话行（规避 toptime=500ms 触发长按拦截左滑菜单）
    def _ios_swipe_session_row(self, row_elem: WebElement, direction: str = "left") -> None:
        """在目标会话行中心纵坐标执行原生 mobile: dragFromToForDuration 横滑，拉出或收起左滑菜单。"""
        rect = self.get_element_rect(row_elem)
        row_y = round(float(rect["y"]) + float(rect["height"]) / 2.0, 1)
        screen_w = float(self.get_window_size_cached().get("width", 390))
        if direction == "left":
            from_x = round(screen_w * 0.85, 1)
            to_x = round(screen_w * 0.15, 1)
        else:
            from_x = round(screen_w * 0.15, 1)
            to_x = round(screen_w * 0.85, 1)
        logger.info(f"{LogIcon.ACTION} [iOS] 原生横滑会话行({direction}): ({from_x}, {row_y}) -> ({to_x}, {row_y})")
        self.driver.execute_script(
            "mobile: dragFromToForDuration",
            {
                "fromX": from_x,
                "fromY": row_y,
                "toX": to_x,
                "toY": row_y,
                "duration": 0.25,
            },
        )
        time.sleep(0.25)

    # iOS 纯图标侧滑按钮语义映射（无文本属性时按定位器映射标准业务返回值）
    def _resolve_ios_swipe_action_label(self, menu_locator: Any, slide_action: Optional[str]) -> str:
        """将命中的 iOS 无文案侧滑图标按钮定位器映射为标准中文动作标签。"""
        if slide_action:
            return slide_action
        resolved_target = self._resolve_locator(menu_locator)
        mapping = (
            (self._resolve_locator(HL.CONVERSATION_MUTE), "静音"),
            (self._resolve_locator(HL.CONVERSATION_TOP), "置顶"),
            (self._resolve_locator(HL.CONVERSATION_DELETE), "删除"),
        )
        for loc, label in mapping:
            if resolved_target == loc:
                return label
        return ""

    # 通用逻辑，侧滑会话并点击指定菜单
    def common_set_left_menu(self, session_name: str, menu_locator: tuple, slide_action: Optional[str] = None) -> str:
        """
        侧滑会话并点击指定菜单 (支持智能校验与盲点)
        :param session_name: 目标会话名称
        :param menu_locator: 侧滑后要点击的元素定位符 (如: 置顶、删除、静音)
        :param slide_action: (可选) 如果传入此值，则只有 menu_text == slide_action 时才点击；否则安全收起菜单。
        :return: 返回侧滑菜单上实际显示的按钮文案
        """
        logger.info(f"{LogIcon.ACTION} 准备对会话【{session_name}】执行左滑操作...")
        session_row = self._get_row_element_by_name(session_name)
        if not session_row:
            raise ValueError(f"❌ 在列表中未找到会话: {session_name}，无法执行侧滑操作")

        if self._platform_name == "ios":
            # 先在默认低快照上限(60)下完成横滑手势，避免 snapshotMaxChildren=500 拖慢 rect 读取与拖拽
            self._ios_swipe_session_row(session_row, direction="left")
            self._set_ios_snapshot_max_children(self._IOS_SWIPE_MENU_SNAPSHOT_MAX_CHILDREN)
            try:
                menu_btn = self.find_element(menu_locator, timeout=2, raise_exception=False, expect_missing=True)
                if menu_btn is None:
                    logger.warning(f"{LogIcon.WARN} [iOS] 首次左滑未找到目标侧滑按钮，尝试补偿左滑...")
                    self._set_ios_snapshot_max_children(self._IOS_DEFAULT_SNAPSHOT_MAX_CHILDREN)
                    session_row = self._get_row_element_by_name(session_name) or session_row
                    self._ios_swipe_session_row(session_row, direction="left")
                    self._set_ios_snapshot_max_children(self._IOS_SWIPE_MENU_SNAPSHOT_MAX_CHILDREN)
                    menu_btn = self.find_element(menu_locator, timeout=2, raise_exception=False, expect_missing=True)
                if menu_btn is None:
                    raise RuntimeError(f"侧滑会话【{session_name}】后，未找到目标侧滑按钮: {menu_locator}")

                pure_icon_label = self._resolve_ios_swipe_action_label(menu_locator, None)
                cached_text = getattr(menu_btn, "_ios_cached_text", None)
                if isinstance(cached_text, str) and cached_text.strip():
                    raw_text = cached_text.strip()
                elif isinstance(cached_text, str) and cached_text == "" and pure_icon_label:
                    # WDA 已实时确认已知纯图标按钮无文本，跳过 3 次 value/label/name 冗余快照，同时保住 _ios_cached_rect 极速点击热缓存
                    raw_text = ""
                else:
                    raw_text = self.read_element_attr(menu_btn, "text").strip()

                if raw_text:
                    logger.info(f"{LogIcon.ACTION} [iOS] 侧滑【{session_name}】获取到按钮文案: [{raw_text}]")
                    if slide_action and raw_text != slide_action:
                        logger.info(f"{LogIcon.FAIL} 当前按钮为[{raw_text}]，无需执行[{slide_action}]，安全右滑收起侧滑菜单。")
                        try:
                            self._ios_swipe_session_row(session_row, direction="right")
                        except FATAL_DRIVER_EXCEPTIONS:
                            raise
                        except Exception as e:
                            logger.debug(f"{LogIcon.WARN} [iOS] 右滑收起侧滑异常 (忽略): {e}")
                        return raw_text
                    self.click_element(menu_btn, desc=f"iOS 侧滑菜单 {raw_text}")
                    logger.info(f"{LogIcon.SUCCESS} [iOS] 已点击侧滑菜单: [{raw_text}]")
                    return raw_text

                mapped_text = slide_action or pure_icon_label
                logger.info(f"{LogIcon.ACTION} [iOS] 侧滑按钮无文本属性，按纯图标语义映射为: [{mapped_text}]")
                self.click_element(menu_btn, desc=f"iOS 侧滑按钮 {mapped_text or '操作'}")
                logger.info(f"{LogIcon.SUCCESS} [iOS] 已点击纯图标侧滑按钮: [{mapped_text or '操作'}]")
                return mapped_text
            finally:
                self._set_ios_snapshot_max_children(self._IOS_DEFAULT_SNAPSHOT_MAX_CHILDREN)

        # 1. 执行左滑手势并自适应容错（单次查找复用按钮句柄，避免先 get_attribute 再 click 重复查 DOM）
        self.swipe_on_element(session_row, slid_type='left', duration=300, toptime=500)
        menu_btn = self.find_element(menu_locator, timeout=2, raise_exception=False, expect_missing=True)
        menu_text = self.read_element_attr(menu_btn, 'text').strip() if menu_btn is not None else ""

        # 滑动未成功暴露菜单时的轻量补偿重试
        if not menu_text:
            logger.warning(f"{LogIcon.WARN} 首次左滑未获取到菜单文案，尝试补偿左滑...")
            refreshed_row = self._get_row_element_by_name(session_name) or session_row
            self.swipe_on_element(refreshed_row, slid_type='left', duration=300, toptime=500)
            menu_btn = self.find_element(menu_locator, timeout=2, raise_exception=False, expect_missing=True)
            menu_text = self.read_element_attr(menu_btn, 'text').strip() if menu_btn is not None else ""

        if menu_btn is None or not menu_text:
            raise RuntimeError(f"侧滑会话【{session_name}】后，未能获取到菜单按钮的文案！")
        logger.info(f"{LogIcon.ACTION} 侧滑【{session_name}】获取到按钮文案: [{menu_text}]")

        # 2. 根据目标动作执行点击或安全收起
        if slide_action:
            if menu_text == slide_action:
                logger.info(f"{LogIcon.ACTION} 准备执行点击动作: 【{slide_action}】...")
                self.click_element(menu_btn, desc=f"侧滑菜单 {slide_action}")
                logger.info(f"{LogIcon.SUCCESS} 执行点击动作完成: 【{slide_action}】")
            else:
                logger.info(f"{LogIcon.FAIL} 当前按钮为[{menu_text}]，无需执行[{slide_action}]，安全右滑收起侧滑菜单。")
                try:
                    row_to_close = self._get_row_element_by_name(session_name) or session_row
                    self.swipe_on_element(row_to_close, slid_type='right', duration=200, toptime=50)
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as e:
                    logger.debug(f"{LogIcon.WARN} 右滑收起侧滑异常 (忽略): {e}")
        else:
            # 盲点模式（不传 slide_action 时直接点击）
            logger.info(f"{LogIcon.ACTION} 准备执行侧滑菜单点击: [{menu_text}] (盲点模式)...")
            self.click_element(menu_btn, desc=f"侧滑菜单 {menu_text}")
            logger.info(f"{LogIcon.SUCCESS} (盲点模式) 对 {session_name} 点击了侧滑菜单完成: [{menu_text}]")
        return menu_text

    # 设置通知
    def set_notice(self, session_name: Optional[str] = None, slider_locator: Optional[tuple] = None, slider_action: Optional[str] = None) -> str:
        """设置会话免打扰通知状态"""
        logger.info(f"{LogIcon.SETUP} 设置会话通知状态: 【{session_name}】...")
        return self.common_set_left_menu(session_name, slider_locator, slider_action)

    # 设置置顶
    def set_top(self, session_name: Optional[str] = None, slider_locator: Optional[tuple] = None) -> str:
        """设置会话置顶状态"""
        logger.info(f"{LogIcon.SETUP} 设置会话置顶状态: 【{session_name}】...")
        return self.common_set_left_menu(session_name, slider_locator)

    # 侧滑置顶会话 (业务级封装，屏蔽 Locator)
    def slide_top_session(self, session_name: str, action: str = "置顶") -> str:
        """
        侧滑指定会话并执行置顶或取消置顶，对用例层完全屏蔽底层 Locator
        :param session_name: 目标会话名称
        :param action: 操作文案 ('置顶' 或 '取消置顶')
        :return: 侧滑按钮实际显示的文案
        """
        logger.info(f"{LogIcon.SETUP} 对会话【{session_name}】执行侧滑【{action}】操作...")
        return self.common_set_left_menu(session_name, HL.CONVERSATION_TOP_TEXT, slide_action=action)

    # 侧滑删除会话 (业务级封装，屏蔽 Locator)
    def slide_delete_session(self, session_name: str) -> str:
        """
        侧滑指定会话并点击删除按钮，唤起二次确认弹窗，对用例层完全屏蔽底层 Locator
        :param session_name: 目标会话名称
        :return: 侧滑按钮实际显示的文案 (如: '删除')
        """
        logger.info(f"{LogIcon.ACTION} 对会话【{session_name}】执行侧滑删除操作...")
        return self.common_set_left_menu(session_name, HL.CONVERSATION_DELETE_TEXT)

    # 轮询等待顶部首项会话
    def wait_for_first_session_name(self, expect_name: str, timeout: float = 5.0) -> bool:
        """
        轮询等待列表顶部首个会话成为目标会话，解决滑动惯性与置顶重排动画延迟
        :param expect_name: 预期置顶后的会话名称
        :param timeout: 超时时间 (秒)
        :return: bool 是否匹配成功
        """
        target_clean = self.clean_ui_text(expect_name.strip())
        end_time = time.time() + timeout
        while time.time() < end_time:
            if self._platform_name == "ios":
                first_el = self.find_element(
                    HL.CONVERSATION_FIRST_VISIBLE_ITEM,
                    timeout=1,
                    raise_exception=False,
                    expect_missing=True,
                )
            else:
                elements = self.find_elements(HL.CONVERSATION_NAME, timeout=1, raise_exception=False, expect_missing=True)
                first_el = elements[0] if elements else None
            if first_el is not None:
                first_name = self.clean_ui_text(self.read_element_attr(first_el, "text").strip())
                if first_name == target_clean:
                    return True
            time.sleep(0.3)
        return False
