import time
from common.base_page import BasePage, FATAL_DRIVER_EXCEPTIONS
from core.driver_factory import activate_driver_app, is_driver_app_in_foreground
from core.logger_utils import logger, LogIcon
from locators.common.album_locator import CommonAlbumLocator
from locators.common.common_locator import CommonLocator
from locators.home.home_locator import HomeLocator
from locators.home.side_slip_locator import SideSlipLocator


class MainPage(BasePage):
    """应用主页面及全局热启动状态自愈引擎（底层应用进程与前后台控制由 core/driver_factory.py 统一提供）"""

    def is_in_search_page(self, timeout: float = 0.1) -> bool:
        """检测当前是否正处于搜索覆盖层页面（静默零异常）"""
        if self._platform_name == "android":
            return bool(self.find_elements(HomeLocator.SEARCH_CONTAINER, timeout=timeout, raise_exception=False, expect_missing=True))
        return bool(self.find_elements(HomeLocator.SEARCH_CANCEL, timeout=timeout, raise_exception=False, expect_missing=True))

    def is_in_side_slip_drawer(self, timeout: float = 0.15) -> bool:
        """检测当前是否处于左侧侧滑抽屉展开态（静默零异常）"""
        if self._platform_name == "harmonyos":
            # 鸿蒙走 find_elements 单次 HypiumBy 快查，同时校验【设置中心】与【我的收藏】
            # 防止将【设置中心】子页顶部标题误判为侧滑抽屉
            has_settings = bool(
                self.find_elements(
                    SideSlipLocator.NAV_ITEM_SETTINGS,
                    timeout=timeout,
                    raise_exception=False,
                    expect_missing=True,
                )
            )
            if not has_settings:
                return False
            return bool(
                self.find_elements(
                    SideSlipLocator.NAV_ITEM_COLLECT,
                    timeout=timeout,
                    raise_exception=False,
                    expect_missing=True,
                )
            )
        return (
            self.find_element(
                SideSlipLocator.NAV_ITEM_SETTINGS,
                timeout=timeout,
                raise_exception=False,
                expect_missing=True,
            )
            is not None
        )

    def _close_side_slip_drawer(self) -> bool:
        """iOS / 鸿蒙平滑收起左侧侧滑抽屉：优先轻点右侧遮罩区，未收起时补一次向左滑动手势"""
        win = self.get_window_size_cached()
        mid_y = int(win["height"] * 0.5)
        self.tap_point(x=int(win["width"] * 0.92), y=mid_y, duration=60)
        time.sleep(0.25)
        if self.is_in_main_page(timeout=0.3):
            return True
        self.swipe(int(win["width"] * 0.85), mid_y, int(win["width"] * 0.15), mid_y, duration=220, toptime=10)
        time.sleep(0.25)
        return self.is_in_main_page(timeout=0.3)

    def is_in_main_page(self, timeout: float = 0.5, raise_exception: bool = False) -> bool:
        """
        判断当前是否已处于主页面：
        双特征精准识别（左上角抽屉按钮 或 底部主导航栏），确保 100% 不漏判、不误判；
        iOS / HarmonyOS 优先走合并锚点 MAIN_PAGE_ANCHOR 单次查询，避免非主页时串行两次超时
        （HarmonyOS 使用 find_elements 走单次 dumpLayout 快路径，避开 find_element 5s 内部轮询）。
        """
        if self._platform_name == "ios":
            return (
                self.find_element(
                    HomeLocator.MAIN_PAGE_ANCHOR,
                    timeout=timeout,
                    raise_exception=raise_exception,
                    expect_missing=True,
                )
                is not None
            )
        if self._platform_name == "harmonyos":
            has_anchor = bool(
                self.find_elements(
                    HomeLocator.MAIN_PAGE_ANCHOR,
                    timeout=timeout,
                    raise_exception=raise_exception,
                    expect_missing=True,
                )
            )
            if not has_anchor:
                return False
            # 鸿蒙左侧侧滑抽屉展开时底层主页节点仍留在组件树中，需排除抽屉展开态
            return not self.is_in_side_slip_drawer(timeout=0.1)
        # 使用消息主页独有锚点（左上角抽屉菜单或底栏搜索框），避免将同样含 compose_bottom_bar 的好友/群聊/通话页误判为消息主页
        has_main_anchor = bool(
            self.find_elements(HomeLocator.LEFT_MENU, timeout=timeout, raise_exception=raise_exception, expect_missing=True)
        ) or bool(
            self.find_elements(HomeLocator.SEARCH, timeout=timeout, raise_exception=False, expect_missing=True)
        )
        if not has_main_anchor:
            return False
        # Android 展开搜索浮层(search_container)时底层主页节点仍保持 VISIBLE，需排除搜索覆盖态
        return not self.is_in_search_page(timeout=0.1)

    def is_app_in_foreground(self) -> bool:
        """检查当前被测应用是否处于前台运行状态（委托 core 层三端统一实现）"""
        return is_driver_app_in_foreground(self.driver)

    def wait_for_main_page_load(self, timeout: float = 3.0) -> bool:
        """等待主页面加载就绪"""
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.is_in_main_page(timeout=0.2):
                return True
            time.sleep(0.1)
        return False

    def reset_activity_stack_to_main(self) -> bool:
        """三端统一应用归位恢复机制：委托 core 层执行栈顶清空 / 重启唤醒，并校验主页就绪。"""
        if activate_driver_app(self.driver, clear_top=True):
            if self._platform_name == "ios":
                if self.wait_for_main_page_load(timeout=8.0):
                    logger.info(f"{LogIcon.SUCCESS} [StateHealer] [{self._platform_name}] 应用已重启并归位至主页面！")
                    return True
                return False
            time.sleep(0.25)
            if self.is_in_main_page(timeout=0.3):
                logger.info(f"{LogIcon.SUCCESS} [StateHealer] [{self._platform_name}] 应用栈顶归位成功！")
                return True
        return False

    def ensure_app_alive_and_ready(self) -> bool:
        """兜底保障：检查应用是否在前台运行，若不在前台则自动热唤醒并等待主页就绪。"""
        if not self.is_app_in_foreground():
            logger.warning(f"{LogIcon.WARN} 🚨 [StateHealer] [{self._platform_name}] App 未在前台运行，执行自动热唤醒拉起...")
            if activate_driver_app(self.driver, clear_top=False):
                time.sleep(0.5)
                return self.wait_for_main_page_load(timeout=3.0)
            return False
        return True

    def _step_back_harmonyos(self, timeout: float = 0.2, force_system_back: bool = False) -> None:
        """
        鸿蒙单步归位回退（按 ArkUI 真实窗口层级从顶层浮层到常规页面栈逐级处理）：
        1. 末轮破局开启时直接走系统返回，防止未知自定义遮罩导致原地空点死循环；
        2. 优先拦截顶层 Dialog 弹窗（有取消/关闭钮则点击，无则直接系统返回，不碰底层页面）；
        3. 其次拦截顶层 ModalPage 浮层（系统相册优先点关闭钮，其他模态页直接走系统返回）；
        4. 再用 find_elements 单次快查常规子页顶部返回按钮；
        5. 未命中时检测主页搜索覆盖层关闭按钮，仍未命中则回落系统返回。
        """
        if force_system_back:
            logger.info(f"{LogIcon.ACTION} [harmonyos] 末轮启用系统返回破局，避免未知顶层遮罩阻断 UI 返回")
            self.back(prefer_ui=False, timeout=timeout)
            return

        # 1. 顶层 Dialog 弹窗拦截（先原生 type 快查容器，无弹窗直接跳过，避免无谓查询按钮）
        if self.find_elements(
            CommonLocator.DIALOG_OVERLAY,
            condition="presence",
            timeout=0.1,
            raise_exception=False,
            expect_missing=True,
        ):
            dialog_cancel_els = self.find_elements(
                CommonLocator.DIALOG_CANCEL_BTN,
                condition="visibility",
                timeout=0.1,
                raise_exception=False,
                expect_missing=True,
            )
            if dialog_cancel_els:
                self.click_element(dialog_cancel_els[0], desc="弹窗取消/关闭按钮")
                logger.info(f"{LogIcon.ACTION} [harmonyos] 检测到顶层 Dialog 弹窗，已点击取消/关闭按钮退出")
                if timeout > 0:
                    time.sleep(timeout)
                return
            logger.info(f"{LogIcon.ACTION} [harmonyos] 检测到无取消键的顶层 Dialog，改走系统返回关闭")
            self.back(prefer_ui=False, timeout=timeout)
            return

        # 2. 顶层 ModalPage 浮层拦截（覆盖系统相册、文件选择器、半屏 ActionSheet 等所有模态浮层）
        if self.find_elements(
            CommonLocator.MODAL_OVERLAY,
            condition="presence",
            timeout=0.1,
            raise_exception=False,
            expect_missing=True,
        ):
            picker_close_els = self.find_elements(
                CommonAlbumLocator.TOP_IV_BACK_BTN,
                condition="visibility",
                timeout=0.1,
                raise_exception=False,
                expect_missing=True,
            )
            if picker_close_els:
                self.click_element(picker_close_els[0], desc="系统相册关闭按钮")
                logger.info(f"{LogIcon.ACTION} [harmonyos] 检测到系统相册浮层，已点击关闭按钮退出")
                if timeout > 0:
                    time.sleep(timeout)
                return
            logger.info(f"{LogIcon.ACTION} [harmonyos] 检测到顶层 ModalPage 浮层，跳过底层返回键改走系统返回")
            self.back(prefer_ui=False, timeout=timeout)
            return

        # 3. 常规子页顶部 UI 返回按钮
        back_els = self.find_elements(
            CommonLocator.TOP_IV_BACK_BTN,
            condition="visibility",
            timeout=timeout,
            raise_exception=False,
            expect_missing=True,
        )
        if back_els:
            self.click_element(back_els[0], desc="顶部 UI 返回按钮")
            logger.info(f"{LogIcon.ACTION} [harmonyos] 通过顶部 UI 返回按钮安全回退")
            if timeout > 0:
                time.sleep(timeout)
            return

        # 4. 主页搜索覆盖层关闭按钮（保持在常规返回键之后，避免普通子页额外执行 XPath）
        cancel_els = self.find_elements(
            HomeLocator.SEARCH_CANCEL,
            condition="visibility",
            timeout=0.1,
            raise_exception=False,
            expect_missing=True,
        )
        if cancel_els:
            self.click_element(cancel_els[0], desc="搜索覆盖层关闭按钮")
            logger.info(f"{LogIcon.ACTION} [harmonyos] 检测到搜索覆盖层，已点击关闭按钮退出搜索")
            if timeout > 0:
                time.sleep(timeout)
            return

        # 5. 系统返回兜底
        self.back(prefer_ui=False, timeout=timeout)

    def go_to_main_page(self, timeout: float = 0.8, raise_exception: bool = False, max_retries: int = 5) -> bool:
        """
        [工业级完美] 全局主页无损直达引擎 (平滑微回退优先 + 栈恢复兜底)：
        1. 瞬时前置守卫：严守“先查后动”铁律，若当前已处于主页面，0ms 直接放行，绝不执行任何返回动作；
        2. 受控平滑微退栈：仅在确信不在主页时，逐次轻柔退栈并即时校验归位；
        3. 栈顶直达兜底：若平滑返回后仍未归位，启用三端应用唤醒/栈顶恢复兜底。
        """
        # 1. 瞬时前置守卫：已在主页 100% 绝对拦截放行，严禁触碰任何返回动作！
        if self.is_in_main_page(timeout=timeout, raise_exception=raise_exception):
            logger.debug(f"{LogIcon.FIND} 🍏 [StateHealer] 当前已处于纯净主页面，0 操作安全放行")
            return True

        logger.info(f"{LogIcon.ACTION} [StateHealer] 检测到不在主页面，开始归位主页面...")

        for step in range(max_retries):
            if not self.is_app_in_foreground():
                logger.warning(f"{LogIcon.ACTION} [StateHealer] 检测到已不在应用前台，终止按 Back，切入应用唤醒恢复...")
                break
            try:
                if (
                    self._platform_name in ("ios", "harmonyos")
                    and (self._platform_name == "harmonyos" or step > 0)
                    and self.is_in_side_slip_drawer(timeout=0.15)
                ):
                    logger.info(
                        f"{LogIcon.SETUP} [StateHealer] 检测到 {self._platform_name} 左侧侧滑抽屉展开，执行平滑收起..."
                    )
                    if self._close_side_slip_drawer():
                        logger.info(f"{LogIcon.SUCCESS} 🍏 [StateHealer] 平滑收起侧滑抽屉后已归位主页面 (零闪烁)")
                        return True
                    continue
                if self._platform_name == "harmonyos":
                    self._step_back_harmonyos(
                        timeout=0.2,
                        force_system_back=(step == max_retries - 1 and max_retries > 1),
                    )
                elif self._platform_name == "ios":
                    # 1. 常规子页优先点击顶栏返回键（零额外查询，不污染普通页面）
                    back_btn = self.find_element(
                        CommonLocator.TOP_IV_BACK_BTN, timeout=0.25, raise_exception=False, expect_missing=True
                    )
                    if back_btn is not None:
                        self.click_element(back_btn, desc="iOS 顶部返回按钮")
                        time.sleep(0.2)
                    else:
                        # 2. 无顶栏返回键时，点击搜索/模态页“取消”或底栏页签“关闭”；仍无则左缘侧滑兜底
                        exit_btn = self.find_element(
                            HomeLocator.SEARCH_CANCEL, timeout=0.15, raise_exception=False, expect_missing=True
                        ) or self.find_element(
                            HomeLocator.COLLAPSE_MENU, timeout=0.15, raise_exception=False, expect_missing=True
                        )
                        if exit_btn is not None:
                            self.click_element(exit_btn, desc="iOS 取消/关闭按钮")
                            time.sleep(0.2)
                        else:
                            self.back(prefer_ui=False, timeout=0.2)
                else:
                    # 若当前停留在好友/群聊/通话等底栏展开页，优先点击右下角“聊天”按钮一步切回消息主页，避免系统 Back 误退后台
                    collapse_btn = self.find_element(
                        HomeLocator.COLLAPSE_MENU, timeout=0.15, raise_exception=False, expect_missing=True
                    )
                    if collapse_btn is not None:
                        self.click_element(collapse_btn, desc="Android 底部返回聊天按钮")
                        time.sleep(0.2)
                    else:
                        self.back(timeout=0.2)
                if self.is_in_main_page(timeout=0.3):
                    logger.info(f"{LogIcon.SUCCESS} 🍏 [StateHealer] 平滑第 {step + 1} 次退回已成功归位主页面 (零闪烁)")
                    return True
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass

        # 3. 轻量覆盖层自愈（优先退出残留搜索覆盖层，避免无谓触发栈顶重拉）
        if self.is_in_search_page(timeout=0.1):
            logger.info(f"{LogIcon.SETUP} [StateHealer] 检测到残留搜索覆盖层，正在退出搜索...")
            try:
                self.click(HomeLocator.SEARCH_CANCEL, timeout=1.0)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                self.back(timeout=0.15)
            if self.is_in_main_page(timeout=0.3):
                logger.info(f"{LogIcon.SUCCESS} 🍏 [StateHealer] 退出搜索覆盖层后已归位主页面")
                return True

        # 4. 核心栈顶直达 (仅在前几轮平滑返回与覆盖层清理均未归位的深层/模态卡死下，才启用的终极兜底)
        if self.reset_activity_stack_to_main():
            return True

        if not self.is_in_main_page(timeout=0.1):
            try:
                # 针对可能展开的侧滑抽屉或弹窗轻触一次安全返回收起
                self.back(timeout=0.15)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass

        # 5. 状态校验
        if self.is_in_main_page(timeout=0.3):
            logger.info(f"{LogIcon.SUCCESS} 🍏 [StateHealer] 状态自愈完成，已确保停留在主页面")
            return True

        # 6. 进程存活终极兜底
        self.ensure_app_alive_and_ready()
        success = self.is_in_main_page(timeout=0.5)
        if success:
            logger.info(f"{LogIcon.SUCCESS} 🍏 [StateHealer] 状态自愈完成，已确保停留在主页面")
            return True

        if raise_exception:
            raise RuntimeError("❌ [StateHealer] 经过终极自愈后仍未能恢复至主页面！")
        logger.error(f"{LogIcon.FAIL} [StateHealer] 经过终极自愈后仍未能恢复至主页面")
        return False

    # =========================================================================
    # 核心首页业务能力 (多端自适应 Android 与 HarmonyOS NEXT)
    # =========================================================================
    def click_conversation_by_name(self, name: str, timeout: float = 3.0) -> bool:
        """
        [主页核心业务] 按联系人或会话名称检索并点击进入会话 (自适应 Android 与 HarmonyOS)
        :param name: 目标会话或联系人名称
        :param timeout: 单次查找超时时间 (秒)
        :return: 是否成功点击进入会话
        """
        logger.info(f"{LogIcon.ACTION} [MainPage] 准备点击进入会话: '{name}'")
        if not self.is_in_main_page(timeout=0.5):
            self.go_to_main_page(timeout=1.0)

        loc = HomeLocator.get_conver_by_name(name)
        elem = self.find_element(loc, timeout=timeout, raise_exception=False)
        if elem:
            self.click_element(elem, desc=f"会话 {name}")
            logger.info(f"{LogIcon.SUCCESS} [MainPage] 成功点击进入会话: '{name}'")
            return True

        # 若首屏未找到，尝试短程轻微滑动一次再次查找
        try:
            self.swipe_page_quickly(slid_type='up', duration=200)
            elem = self.find_element(loc, timeout=1.5, raise_exception=False)
            if elem:
                self.click_element(elem, desc=f"滑动后会话 {name}")
                logger.info(f"{LogIcon.SUCCESS} [MainPage] 滑动后成功点击进入会话: '{name}'")
                return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass

        logger.warning(f"{LogIcon.WARN} [MainPage] 未能在会话列表中找到目标: '{name}'")
        return False

    def enter_chat(self, name: str, timeout: float = 3.0) -> bool:
        """进入会话 (对齐 ChatListPage.enter_chat 与通用测试用例习惯)"""
        return self.click_conversation_by_name(name=name, timeout=timeout)

    def is_conversation_exist(self, name: str, timeout: float = 2.0) -> bool:
        """检查指定名称的会话是否存在于当前首页会话列表"""
        loc = HomeLocator.get_conver_by_name(name)
        return self.is_element_exist(loc, timeout=timeout)
