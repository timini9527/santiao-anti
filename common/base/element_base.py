import re
import time
from typing import Any, Optional, Union

import allure
from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    InvalidSessionIdException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from common.base.page_core import BasePageCore, FATAL_DRIVER_EXCEPTIONS
from core.locator_manager import LocatorPlatformManager
from core.logger_utils import LogIcon, logger
from locators.common.common_locator import CommonLocator
from utils.except_utils import catch_elements_exception, catch_exception


class ElementBase(BasePageCore):
    """元素查找、显式等待、子元素作用域过滤与跨端属性读取基类。"""

    _HARMONY_TRANSIENT_RPC_RETRIES = 2

    def _is_harmony_transient_rpc_error(self, error: WebDriverException) -> bool:
        """判断是否为鸿蒙页面转场/控件瞬态销毁引起的 uitest 偶发 RPC 抖动。"""
        if self._platform_name != "harmonyos" or isinstance(error, (FATAL_DRIVER_EXCEPTIONS, InvalidSessionIdException)):
            return False
        return "rpc call failed" in str(error).lower()

    def _guard_harmony_rpc_poll(self, check_fn: Any, timeout: int | float, poll_interval: float) -> Any:
        """
        包装 WebDriverWait 轮询函数：仅在鸿蒙平台下，且剩余等待窗口足够再轮询一次时，
        最多容忍连续 2 次转场瞬态 `Rpc call failed`；超限或无剩余时间立即原样上抛，
        严禁将持久通信中断伪装为元素不存在。
        """
        if self._platform_name != "harmonyos":
            return check_fn
        deadline = time.monotonic() + max(0.0, float(timeout or 0))
        consecutive_rpc_errors = 0

        def _guarded(driver: Any) -> Any:
            nonlocal consecutive_rpc_errors
            try:
                result = check_fn(driver)
                consecutive_rpc_errors = 0
                return result
            except WebDriverException as err:
                has_time_for_retry = (time.monotonic() + poll_interval) < deadline
                if (
                    has_time_for_retry
                    and self._is_harmony_transient_rpc_error(err)
                    and consecutive_rpc_errors < self._HARMONY_TRANSIENT_RPC_RETRIES
                ):
                    consecutive_rpc_errors += 1
                    logger.warning(
                        f"{LogIcon.WARN} [harmonyos] 检测到转场瞬态 Rpc call failed "
                        f"(第 {consecutive_rpc_errors}/{self._HARMONY_TRANSIENT_RPC_RETRIES} 次)，继续轮询等待..."
                    )
                    return False
                raise

        return _guarded

    @staticmethod
    def _build_ios_single_pass_locator(locator: tuple, require_enabled: bool = False) -> tuple | None:
        """
        将 iOS 原生定位器下推合并 visible/enabled 条件，在单次 WDA 快照内完成可见性过滤，
        彻底省去 find_element 之后二次调用 is_displayed() 的全树快照开销。
        """
        if not isinstance(locator, (tuple, list)) or len(locator) != 2:
            return None
        by, raw_val = locator[0], str(locator[1] or "").strip()
        if not raw_val:
            return None
        extra = "visible == 1 AND enabled == 1" if require_enabled else "visible == 1"

        if by == AppiumBy.ACCESSIBILITY_ID:
            if "'" not in raw_val:
                return (AppiumBy.IOS_PREDICATE, f"name == '{raw_val}' AND {extra}")
            if '"' not in raw_val:
                return (AppiumBy.IOS_PREDICATE, f'name == "{raw_val}" AND {extra}')
            return None

        if by == AppiumBy.IOS_PREDICATE:
            if raw_val.startswith("/"):
                return None
            has_vis = "visible" in raw_val
            has_en = "enabled" in raw_val
            if has_vis and (not require_enabled or has_en):
                return (by, raw_val)
            if has_vis and require_enabled:
                return (by, f"({raw_val}) AND enabled == 1")
            return (by, f"({raw_val}) AND {extra}")

        if by == AppiumBy.IOS_CLASS_CHAIN:
            # 切出末端节点片段（忽略方括号内部的斜杠）
            segs = re.split(r"/(?![^\[]*\])", raw_val)
            last_seg = segs[-1] if segs else raw_val
            if "$" in last_seg:
                return None
            # 末端带自身谓词 [`...`]（可选尾随 [index]）
            m_bt = re.search(r"\[`([^`]+)`\](\[-?\d+\])?$", last_seg)
            if m_bt:
                inner = m_bt.group(1)
                idx_part = m_bt.group(2) or ""
                if "visible" in inner and (not require_enabled or "enabled" in inner):
                    return (by, raw_val)
                add_cond = "enabled == 1" if ("visible" in inner and require_enabled) else extra
                prefix = raw_val[: len(raw_val) - len(m_bt.group(0))]
                return (by, f"{prefix}[`({inner}) AND {add_cond}`]{idx_part}")
            # 末端为纯类名或类名+[index]
            m_cls = re.match(r"^(XCUIElementType\w+)(\[-?\d+\])?$", last_seg)
            if m_cls:
                cls_name, idx_part = m_cls.group(1), m_cls.group(2) or ""
                prefix = raw_val[: len(raw_val) - len(last_seg)]
                return (by, f"{prefix}{cls_name}[`{extra}`]{idx_part}")

        return None

    # 使用装饰器包裹，自动处理异常和日志
    @catch_exception
    def find_element(
        self,
        locator: Any,
        condition: str = "visibility",
        timeout: int | float = 10,
        raise_exception: bool = True,
        expect_missing: bool = False,
    ) -> WebElement | None:
        """
        查找并返回单个目标元素，用于后续点击、输入或属性读取。
        :param locator: 元素定位 tuple 或 LazyLocator 对象
        :param condition: 等待条件，默认 'visibility' (可见)，可选 'clickable' (可见且可交互)、'presence' (存在于 DOM)
        :param timeout: 超时时间（秒，支持浮点短超时）
        :param raise_exception: 超时未找到时是否按错误级别记录日志（False 为静默探测模式；超时均由装饰器兜底返回 None）
        :param expect_missing: 预期元素不存在（设为 True 时超时记录验证通过日志并返回 None）
        :return: 命中的 WebElement 对象，未找到时返回 None
        """
        if condition not in ("visibility", "clickable", "presence"):
            raise ValueError(f"不支持的元素等待条件: {condition!r}，可选值为 'visibility' / 'clickable' / 'presence'")

        LocatorPlatformManager.set_thread_platform(self._platform_name)
        locator = self._resolve_locator(locator)
        logger.info(f"{LogIcon.FIND} 正在查找元素: {locator} (模式: {condition})")

        poll_interval = min(0.2, max(0.05, float(timeout))) if timeout and timeout > 0 else 0.05
        wait = WebDriverWait(
            self.driver,
            timeout,
            poll_frequency=poll_interval,
            ignored_exceptions=(NoSuchElementException, StaleElementReferenceException),
        )

        # 鸿蒙 hypium-driver 的单元素 XPath 查找 (findComponentByXpath) 底层硬编码 5s 内部轮询，
        # 会导致短超时 / expect_missing 负向检查白等 5s+；改走 find_elements 单次 dump 取首项即可精确遵守 timeout
        use_hos_xpath_list = self._platform_name == "harmonyos" and locator[0] == AppiumBy.XPATH

        if condition in ("visibility", "clickable"):
            require_enabled = condition == "clickable"
            if self._platform_name == "ios":
                ios_fast_locator = self._build_ios_single_pass_locator(locator, require_enabled=require_enabled)
                if ios_fast_locator is not None:
                    return wait.until(EC.presence_of_element_located(ios_fast_locator))

            def _first_usable_element(driver: Any) -> WebElement | bool:
                if use_hos_xpath_list:
                    for candidate in driver.find_elements(*locator) or []:
                        try:
                            if candidate.is_displayed() and (not require_enabled or candidate.is_enabled()):
                                return candidate
                        except (StaleElementReferenceException, NoSuchElementException):
                            continue
                    return False

                # 1. 优先走单元素短路查找，确保常规唯一定位场景零额外树扫描开销
                first_el = driver.find_element(*locator)
                if first_el is not None and first_el.is_displayed() and (not require_enabled or first_el.is_enabled()):
                    return first_el

                # 2. 若首个匹配节点处于隐藏层（如后台 Fragment 同名节点），穿透检索后续可见同名节点
                for candidate in driver.find_elements(*locator)[1:]:
                    try:
                        if candidate.is_displayed() and (not require_enabled or candidate.is_enabled()):
                            return candidate
                    except (StaleElementReferenceException, NoSuchElementException):
                        continue
                return False

            return wait.until(self._guard_harmony_rpc_poll(_first_usable_element, timeout, poll_interval))

        if use_hos_xpath_list:
            def _first_present_element(driver: Any) -> WebElement | bool:
                candidates = driver.find_elements(*locator) or []
                return candidates[0] if candidates else False

            return wait.until(self._guard_harmony_rpc_poll(_first_present_element, timeout, poll_interval))

        return wait.until(
            self._guard_harmony_rpc_poll(EC.presence_of_element_located(locator), timeout, poll_interval)
        )

    @catch_elements_exception
    def find_elements(
        self,
        locator: Any,
        condition: str = "visibility",
        timeout: int | float = 10,
        raise_exception: bool = True,
        expect_missing: bool = False,
    ) -> list[WebElement]:
        """
        查找并返回匹配的元素列表（保留长列表中当前屏幕可见的子集，避免因滚出屏幕元素导致整体失败）。
        :param locator: 元素定位 tuple 或 LazyLocator 对象
        :param condition: 等待条件，默认 'visibility' (至少一个可见并返回全部可见项)，可选 'clickable' (可见且可交互)、'presence' (存在于 DOM)
        :param timeout: 超时时间（秒，支持浮点短超时）
        :param raise_exception: 超时未找到时是否按错误级别记录日志（False 为静默探测模式；超时均由装饰器兜底返回 []）
        :param expect_missing: 预期元素不存在（设为 True 时超时记录验证通过日志并返回 []）
        :return: 匹配的 WebElement 列表，未找到时返回 []
        """
        if condition not in ("visibility", "clickable", "presence"):
            raise ValueError(f"不支持的元素列表等待条件: {condition!r}，可选值为 'visibility' / 'clickable' / 'presence'")

        LocatorPlatformManager.set_thread_platform(self._platform_name)
        locator = self._resolve_locator(locator)
        logger.info(f"{LogIcon.FIND} 正在查找元素: {locator} (模式: {condition})")

        poll_interval = min(0.2, max(0.05, float(timeout))) if timeout and timeout > 0 else 0.05
        wait = WebDriverWait(
            self.driver,
            timeout,
            poll_frequency=poll_interval,
            ignored_exceptions=(NoSuchElementException, StaleElementReferenceException),
        )

        if condition in ("visibility", "clickable"):
            require_enabled = condition == "clickable"
            if self._platform_name == "ios":
                ios_fast_locator = self._build_ios_single_pass_locator(locator, require_enabled=require_enabled)
                if ios_fast_locator is not None:
                    return wait.until(EC.presence_of_all_elements_located(ios_fast_locator))

            def _usable_elements(driver: Any) -> list[WebElement] | bool:
                found = driver.find_elements(*locator)
                if not found:
                    return False
                matched = []
                for el in found:
                    try:
                        if el.is_displayed() and (not require_enabled or el.is_enabled()):
                            matched.append(el)
                    except (StaleElementReferenceException, NoSuchElementException):
                        # 仅容忍列表重绘导致的节点句柄失效，严禁吞掉 WebDriverException / HTTPError
                        continue
                return matched if matched else False

            return wait.until(self._guard_harmony_rpc_poll(_usable_elements, timeout, poll_interval))

        return wait.until(
            self._guard_harmony_rpc_poll(EC.presence_of_all_elements_located(locator), timeout, poll_interval)
        )

    def is_element_exist(
        self,
        locator: Any,
        timeout: int | float = 10,
        condition: str = "visibility",
        raise_exception: bool = False,
        expect_missing: bool = True,
    ) -> bool:
        """
        判断元素是否存在/可见，直接返回布尔值，不中断代码流。
        :param locator: 元素定位元组或 LazyLocator
        :param timeout: 超时时间
        :param condition: 验证条件 (visibility-可见, presence-存在DOM中)
        :param raise_exception: 保持签名兼容
        :param expect_missing: 保持签名兼容
        :return: True(存在) / False(不存在)
        """
        logger.info(f"{LogIcon.FIND} 探查元素状态: {locator} (模式: {condition}, 超时: {timeout}s)")

        element = self.find_element(
            locator=locator,
            timeout=timeout,
            condition=condition,
            raise_exception=raise_exception,
            expect_missing=expect_missing,
        )
        is_exist = element is not None
        if is_exist:
            logger.info(f"{LogIcon.SUCCESS} 元素存在: {locator}")
        else:
            logger.warning(f"{LogIcon.WARN} 元素不存在: {locator}")
        return is_exist

    def wait_until_element_disappear(self, locator: Any, timeout: int | float = 10) -> bool:
        """
        等待某个元素从页面上彻底消失（用于处理加载图标、发送状态等）。
        :param locator: 定位器元组或 LazyLocator
        :param timeout: 最大等待时间
        :return: 元素成功消失返回 True，超时仍存在返回 False
        """
        LocatorPlatformManager.set_thread_platform(self._platform_name)
        resolved_locator = self._resolve_locator(locator)
        try:
            logger.info(f"{LogIcon.WAIT} 等待元素消失: {resolved_locator}")
            WebDriverWait(self.driver, timeout, poll_frequency=0.5).until(
                EC.invisibility_of_element_located(resolved_locator)
            )
            return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            logger.warning(f"{LogIcon.WARN} 元素在 {timeout}s 内未能从页面消失: {resolved_locator}")
            return False

    def wait_for_element(
        self,
        locator: Any,
        timeout: int | float = 15,
        interval: float = 1.0,
        text: Optional[str] = None,
    ) -> bool:
        """
        轮询等待元素出现（用于撤回/警告/禁言等异步上屏的场景）。
        与 find_element 的区别：本方法用"短超时多次轮询"而非"一次等满"，
        且恒返回 bool 不抛异常、不触发失败截图，适合赌异步时机的等待点，
        从根上替代"裸 find_element 等满 10s 静默失败 → 下一步对 None 操作崩溃"的反模式。

        :param locator: 定位器元组或 LazyLocator
        :param timeout: 总最大等待时间（秒）
        :param interval: 每轮探测间隔（秒）
        :param text: 可选，要求元素文本包含此子串才算命中（用于等"特定内容"的消息）
        :return: 命中返回 True，超时未命中返回 False
        """
        LocatorPlatformManager.set_thread_platform(self._platform_name)
        resolved_locator = self._resolve_locator(locator)
        query_locator = resolved_locator
        ios_pushed_visible = False
        if self._platform_name == "ios":
            fast_loc = self._build_ios_single_pass_locator(resolved_locator, require_enabled=False)
            if fast_loc is not None:
                query_locator = fast_loc
                ios_pushed_visible = True

        logger.info(
            f"{LogIcon.WAIT} 轮询等待元素出现: {resolved_locator} (总超时 {timeout}s, 间隔 {interval}s"
            f"{', 文本含 ' + repr(text) if text else ''})"
        )
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                elements = self.driver.find_elements(*query_locator)
                for el in elements:
                    if not ios_pushed_visible and not el.is_displayed():
                        continue
                    if text is None:
                        logger.info(f"{LogIcon.SUCCESS} 已检测到目标元素: {resolved_locator}")
                        return True
                    if text in self.read_element_attr(el, "text"):
                        logger.info(f"{LogIcon.SUCCESS} 已检测到包含文本【{text}】的元素")
                        return True
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                # 探测期间的 stale / 查找异常都忽略，继续下一轮轮询
                pass
            time.sleep(interval)
        logger.warning(
            f"{LogIcon.WARN} 等待 {timeout}s 仍未检测到目标元素: {resolved_locator}"
            f"{'（文本含 ' + repr(text) + '）' if text else ''}"
        )
        return False

    def get_element_rect(self, element: WebElement) -> dict[str, Any]:
        """获取元素矩形区域；iOS 1.5s 内优先命中 WDA 附带的热缓存 _ios_cached_rect，免去额外 rect RPC。"""
        if self._platform_name == "ios":
            cached_rect = getattr(element, "_ios_cached_rect", None)
            cached_ts = getattr(element, "_ios_cached_rect_ts", 0.0)
            if (
                isinstance(cached_rect, dict)
                and (time.monotonic() - cached_ts) <= 1.5
                and float(cached_rect.get("width", 0) or 0) > 0
                and float(cached_rect.get("height", 0) or 0) > 0
            ):
                return cached_rect
        return element.rect or {}

    def read_element_attr(self, element: WebElement, attr: str = "text") -> str:
        """从已定位的 WebElement 读取属性，统一兼容三端 text / content-desc / id(resource-id) / checked 属性差异。"""
        if self._platform_name == "ios" and attr == "text":
            # 优先命中 findElement 随元素免费附带的热缓存文本（3s 内有效），彻底省去多次 get_attribute 快照
            cached_text = getattr(element, "_ios_cached_text", None)
            cached_ts = getattr(element, "_ios_cached_text_ts", 0.0)
            if isinstance(cached_text, str) and cached_text and (time.monotonic() - cached_ts) <= 3.0:
                return cached_text
            # 兜底按 value -> label -> name 顺序读取，优先一次命中 TextView / TextField / StaticText
            for ios_attr in ("value", "label", "name"):
                candidate = element.get_attribute(ios_attr)
                if candidate:
                    return str(candidate)
            return ""
        if attr == "content-desc":
            if self._platform_name == "ios":
                for ios_desc_attr in ("label", "name"):
                    candidate = element.get_attribute(ios_desc_attr)
                    if candidate:
                        return str(candidate)
                return ""
            if self._platform_name == "harmonyos":
                for hos_desc_attr in ("description", "text"):
                    candidate = element.get_attribute(hos_desc_attr)
                    if candidate:
                        return str(candidate)
                return ""
            return str(element.get_attribute("content-desc") or "")
        if attr in ("resource-id", "id"):
            if self._platform_name == "ios":
                for ios_id_attr in ("name", "label"):
                    candidate = element.get_attribute(ios_id_attr)
                    if candidate:
                        return str(candidate)
                return ""
            if self._platform_name == "harmonyos":
                for hos_id_attr in ("id", "key"):
                    candidate = element.get_attribute(hos_id_attr)
                    if candidate:
                        return str(candidate)
                return ""
            return str(element.get_attribute("resource-id") or "")
        if self._platform_name == "ios" and attr == "checked":
            # iOS 原生 Switch 及自定义按钮开关（如 ic switch c / ic switch o）通过 value、selected 或图标名表达选中态
            val = str(element.get_attribute("value") or "").strip().lower()
            if val in ("1", "true"):
                return "true"
            if val in ("0", "false"):
                return "false"
            selected = str(element.get_attribute("selected") or "").strip().lower()
            if selected in ("1", "true"):
                return "true"
            name_attr = str(element.get_attribute("name") or "").strip().lower()
            if name_attr in ("ic switch o", "ic switch open", "ic switch on", "ic_switch_o", "ic_switch_open", "ic_switch_on"):
                return "true"
            return "false"
        val = element.get_attribute(attr)
        return "" if val is None else str(val)

    def _filter_elements_within_parent(
        self,
        parent_el: WebElement,
        elements: list[WebElement],
        tolerance: float = 2.0,
    ) -> list[WebElement]:
        """
        按父容器矩形边界过滤子元素（专治 appium-harmonyos-driver 的 findElOrEls 忽略 context 参数导致全屏串行匹配的问题）。
        仅保留中心点落在父容器 rect 内的元素，并复用缓存的父容器 rect 避免同容器多次探测重复请求。
        """
        if not elements:
            return []
        parent_rect = getattr(parent_el, "_hos_cached_rect", None)
        if not isinstance(parent_rect, dict):
            try:
                parent_rect = self.get_element_rect(parent_el)
                if isinstance(parent_rect, dict) and parent_rect:
                    setattr(parent_el, "_hos_cached_rect", parent_rect)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as exc:
                logger.debug(f"{LogIcon.FIND} [harmonyos] 读取父容器 rect 失败，无法按边界过滤: {exc}")
                return []
        if not isinstance(parent_rect, dict):
            return []
        pw = float(parent_rect.get("width", 0))
        ph = float(parent_rect.get("height", 0))
        if pw <= 0 or ph <= 0:
            return []
        px = float(parent_rect.get("x", 0))
        py = float(parent_rect.get("y", 0))
        left_bound = px - tolerance
        right_bound = px + pw + tolerance
        top_bound = py - tolerance
        bottom_bound = py + ph + tolerance

        scoped: list[WebElement] = []
        for el in elements:
            try:
                rect = self.get_element_rect(el)
                if not isinstance(rect, dict):
                    continue
                ew = float(rect.get("width", 0))
                eh = float(rect.get("height", 0))
                if ew <= 0 or eh <= 0:
                    continue
                cx = float(rect.get("x", 0)) + ew / 2.0
                cy = float(rect.get("y", 0)) + eh / 2.0
                if left_bound <= cx <= right_bound and top_bound <= cy <= bottom_bound:
                    scoped.append(el)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                continue
        return scoped

    def find_child_elements(self, parent_el: WebElement, child_locator: Any = None) -> list[WebElement]:
        """在指定父容器 WebElement 作用域内查找所有匹配子元素（不传 child_locator 时返回直接子元素列表）。"""
        LocatorPlatformManager.set_thread_platform(self._platform_name)
        resolved_locator = (AppiumBy.XPATH, "./*") if child_locator is None else self._resolve_locator(child_locator)
        try:
            elements = parent_el.find_elements(*resolved_locator) or []
            if self._platform_name == "harmonyos" and elements:
                return self._filter_elements_within_parent(parent_el, elements)
            return elements
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except NoSuchElementException:
            # 鸿蒙 appium-harmonyos-driver 在容器内无匹配子元素时会返回 404 NoSuchElementError，属正常空结果
            return []
        except Exception as e:
            logger.debug(f"{LogIcon.FIND} 容器内子元素查找异常 ({resolved_locator}): {e}")
            return []

    @allure.step("获取元素属性值")
    def get_attribute(
        self,
        locator: Any,
        attr: str,
        timeout: int | float = 2,
        raise_exception: bool = True,
        expect_missing: bool = False,
        condition: str = "visibility",
    ) -> str:
        """
        获取元素指定属性值。
        :param locator: 元素定位元组或 LazyLocator
        :param attr: 属性名，例如 "text"、"checked"、"enabled"
        :param condition: 元素查找条件，默认 'visibility'，iOS 叠层遮挡场景可传 'presence'
        :return: 属性值（字符串）
        """
        logger.info(f"{LogIcon.FIND} 获取元素属性: {locator} -> attr='{attr}'")
        element = self.find_element(
            locator,
            condition=condition,
            timeout=timeout,
            raise_exception=raise_exception,
            expect_missing=expect_missing,
        )
        if element is not None:
            value = self.read_element_attr(element, attr)
            logger.info(f"{LogIcon.SUCCESS} base - 属性获取成功: {attr} = {value}")
            return value
        return ""

    @allure.step("轮询等待指定元素的文本符合预期条件")
    def wait_for_element_text(
        self,
        locator: Any,
        expected_text: Union[str, list, tuple],
        timeout: float = 10.0,
        raise_exception: bool = True,
        poll_frequency: float = 0.2,
    ) -> bool:
        """
        通用底层函数：在指定时间内轻量轮询探测可见元素的 text 文本，直至匹配预期条件
        （避免在高频轮询循环内反复触发 get_attribute 的嵌套 Allure 步骤与冗余日志）。
        :param locator: 定位器元组或 LazyLocator
        :param expected_text: 期望的文本（支持单字符串、或包含多个可选值的列表/元组）
        :param timeout: 超时时间（秒）
        :param raise_exception: 是否在超时未匹配时按错误级别记录日志
        :param poll_frequency: 轮询探测频率（秒）
        :return: 匹配成功返回 True，超时未匹配返回 False
        """
        LocatorPlatformManager.set_thread_platform(self._platform_name)
        resolved_locator = self._resolve_locator(locator)
        query_locator = resolved_locator
        ios_pushed_visible = False
        if self._platform_name == "ios":
            fast_loc = self._build_ios_single_pass_locator(resolved_locator, require_enabled=False)
            if fast_loc is not None:
                query_locator = fast_loc
                ios_pushed_visible = True

        expected_list = [expected_text] if isinstance(expected_text, str) else list(expected_text)
        expected_list = [exp for exp in expected_list if exp]
        if not expected_list:
            return False

        def _has_expected_text(driver: Any) -> bool:
            for el in driver.find_elements(*query_locator):
                try:
                    text = self.read_element_attr(el, "text")
                    if not text:
                        continue
                    matched_exp = next((exp for exp in expected_list if exp in text), None)
                    if matched_exp is None:
                        continue
                    if not ios_pushed_visible and not el.is_displayed():
                        continue
                    logger.info(
                        f"{LogIcon.SUCCESS} [BasePage-wait_element_text] 成功匹配文本: '{text}' (预期包含: '{matched_exp}')"
                    )
                    return True
                except (StaleElementReferenceException, NoSuchElementException):
                    continue
            return False

        wait = WebDriverWait(
            self.driver,
            timeout,
            poll_frequency=poll_frequency,
            ignored_exceptions=(NoSuchElementException, StaleElementReferenceException),
        )
        try:
            return bool(
                wait.until(self._guard_harmony_rpc_poll(_has_expected_text, timeout, poll_frequency))
            )
        except TimeoutException:
            if raise_exception:
                logger.error(f"{LogIcon.FAIL} [BasePage-wait_element_text] 超时 {timeout}s 未等到 {resolved_locator} 匹配文本: {expected_text}")
            else:
                logger.warning(f"{LogIcon.WARN} [BasePage-wait_element_text] 未在 {timeout}s 内匹配到文本: {expected_text} (探测判定不存在)")
            return False

    @allure.step("按文本跨平台查找元素: {text}")
    def find_by_text(
        self,
        text: str,
        exact: bool = True,
        timeout: int | float = 5,
        raise_exception: bool = False,
        expect_missing: bool = False,
    ) -> Optional[WebElement]:
        """三端统一按可见文本查找元素（定位表达式统一由 CommonLocator.get_element_by_text 按平台路由）。"""
        locator = CommonLocator.get_element_by_text(text, exact=exact)
        return self.find_element(
            locator,
            condition="visibility",
            timeout=timeout,
            raise_exception=raise_exception,
            expect_missing=expect_missing,
        )

