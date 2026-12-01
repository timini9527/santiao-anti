import os
import re
import time
import allure
from typing import Any, List, Optional, Tuple, Union
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
)
from selenium.webdriver import ActionChains, Keys
from selenium.webdriver.common.actions import interaction
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from core.locator_manager import (
    LazyLocator,
    LocatorPlatformManager,
    validate_locator_for_platform,
)
from core.logger_utils import logger, LogIcon
from utils.except_utils import catch_exception, catch_elements_exception
from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator


# 预编译文本清理正则，避免在频繁调用的 clean_ui_text 中重复编译，提升性能
_ASCII_CONTROL_RE = re.compile(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]')
_UNICODE_CONTROL_RE = re.compile(r'[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufffc\ufffd]')


class BasePage:
    def __init__(self, driver):
        self.driver = driver
        self._platform_name = self._resolve_driver_platform(driver)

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

    @staticmethod
    def _resolve_driver_platform(driver) -> str:
        """解析底层驱动真实所属平台 (android / harmonyos / ios)，固化在 Page 实例中"""
        if driver is None:
            return "android"
        plat = getattr(driver, "_platform_name", None)
        if plat:
            return str(plat).strip().lower()
        if hasattr(driver, "is_healthy") or "harmony" in type(driver).__name__.lower():
            return "harmonyos"
        caps = getattr(driver, "capabilities", None) or getattr(driver, "caps", None)
        if isinstance(caps, dict):
            p = (
                caps.get("platformName")
                or caps.get("appium:platformName")
                or caps.get("automationName")
                or caps.get("appium:automationName")
            )
            if p:
                p_str = str(p).strip().lower()
                if p_str in ("harmonyos", "openharmony", "hos"):
                    return "harmonyos"
                elif p_str in ("ios", "apple", "xcuitest"):
                    return "ios"
        return "android"

    @property
    def platform(self) -> str:
        """获取当前页面绑定的设备平台"""
        return self._platform_name

    def get_window_size_cached(self) -> dict[str, int | float]:
        """
        获取当前设备屏幕宽高并缓存至底层真实 Driver（同一会话内首次请求后 0ms 复用，
        会话重建时自动失效；鸿蒙建连预热写入的 _cached_window_size 也会直接命中）。
        """
        raw_driver = getattr(self.driver, "raw_driver", self.driver)
        cached = getattr(raw_driver, "_cached_window_size", None)
        if isinstance(cached, dict) and cached.get("width") and cached.get("height"):
            return cached
        try:
            size = self.driver.get_window_size()
            if isinstance(size, dict) and size.get("width") and size.get("height"):
                setattr(raw_driver, "_cached_window_size", size)
                return size
        except Exception:
            pass
        if self._platform_name == "ios":
            return {"width": 390, "height": 844}
        return {"width": 1080, "height": 2400}

    def _resolve_locator(self, locator: Any) -> Tuple[str, str]:
        """
        基于当前 Page 实例固化的 self._platform_name 实时解析目标平台定位器：
        1. 若传入 LazyLocator，按实例平台解析真实 (strategy, value) 元组；
        2. 若传入静态定位器元组，执行跨端合法性校验，在 iOS / 鸿蒙上提前拦截 Android 专属定位器。
        """
        if isinstance(locator, LazyLocator):
            return locator.resolve(self._platform_name)
        return validate_locator_for_platform(locator, self._platform_name)

    # 使用装饰器包裹，自动处理异常和日志
    @catch_exception
    def find_element(self, locator: Any, condition: str = "visibility",
                     timeout: int | float = 10, raise_exception: bool = True,
                     expect_missing: bool = False) -> WebElement | None:
        """
        查找并返回单个目标元素，用于后续点击、输入或属性读取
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

        if condition in ("visibility", "clickable"):
            require_enabled = condition == "clickable"
            if self._platform_name == "ios":
                ios_fast_locator = self._build_ios_single_pass_locator(locator, require_enabled=require_enabled)
                if ios_fast_locator is not None:
                    return wait.until(EC.presence_of_element_located(ios_fast_locator))

            def _first_usable_element(driver) -> WebElement | bool:
                # 1. 优先走单元素短路查找，确保常规唯一定位场景零额外树扫描开销
                first_el = driver.find_element(*locator)
                if first_el.is_displayed() and (not require_enabled or first_el.is_enabled()):
                    return first_el

                # 2. 若首个匹配节点处于隐藏层（如后台 Fragment 同名节点），穿透检索后续可见同名节点
                for candidate in driver.find_elements(*locator)[1:]:
                    try:
                        if candidate.is_displayed() and (not require_enabled or candidate.is_enabled()):
                            return candidate
                    except (StaleElementReferenceException, NoSuchElementException):
                        continue
                return False

            return wait.until(_first_usable_element)

        return wait.until(EC.presence_of_element_located(locator))

    @catch_elements_exception
    def find_elements(self, locator: Any, condition: str = 'visibility', timeout: int | float = 10,
                      raise_exception: bool = True, expect_missing: bool = False) -> list[WebElement]:
        """
        查找并返回匹配的元素列表（保留长列表中当前屏幕可见的子集，避免因滚出屏幕元素导致整体失败）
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

            def _usable_elements(driver) -> list[WebElement] | bool:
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

            return wait.until(_usable_elements)

        return wait.until(EC.presence_of_all_elements_located(locator))

    def is_element_exist(self, locator: tuple, timeout: int = 10, condition: str = "visibility",
                         raise_exception: bool = False, expect_missing: bool = True) -> bool:
        """
        判断元素是否存在/可见，直接返回布尔值，不中断代码流
        :param locator: 元素定位
        :param timeout: 超时时间
        :param condition: 验证条件 (visibility-可见, presence-存在DOM中)
        :param raise_exception: 保持签名兼容
        :param expect_missing: 保持签名兼容
        :return: True(存在) / False(不存在)
        """
        logger.info(f"{LogIcon.FIND} 探查元素状态: {locator} (模式: {condition}, 超时: {timeout}s)")

        elements = self.find_elements(locator=locator, timeout=timeout, condition=condition,
                                    raise_exception=raise_exception, expect_missing=expect_missing)
        is_exist = len(elements) > 0
        if is_exist:
            logger.info(f"{LogIcon.SUCCESS} 元素存在: {locator}")
        else:
            logger.warning(f"{LogIcon.WARN} 元素不存在: {locator}")
        return is_exist

    def wait_until_element_disappear(self, locator: Any, timeout: int = 10) -> bool:
        """
        等待某个元素从页面上彻底消失（用于处理加载图标、发送状态等）。
        :param locator: 定位器元组或 LazyLocator
        :param timeout: 最大等待时间
        :return: 元素成功消失返回 True，超时仍存在返回 False
        """
        resolved_locator = self._resolve_locator(locator)
        try:
            logger.info(f"{LogIcon.WAIT} 等待元素消失: {resolved_locator}")
            WebDriverWait(self.driver, timeout, poll_frequency=0.5).until(
                EC.invisibility_of_element_located(resolved_locator)
            )
            return True
        except Exception:
            logger.warning(f"{LogIcon.WARN} 元素在 {timeout}s 内未能从页面消失: {resolved_locator}")
            return False

    def wait_for_element(self, locator: Any, timeout: int = 15, interval: float = 1.0,
                         text: Optional[str] = None) -> bool:
        """轮询等待元素出现（用于撤回/警告/禁言等异步上屏的场景）
        与 find_element 的区别：本方法用"短超时多次轮询"而非"一次等满"，
        且恒返回 bool 不抛异常、不触发失败截图，适合赌异步时机的等待点，
        从根上替代"裸 find_element 等满 10s 静默失败 → 下一步对 None 操作崩溃"的反模式。

        :param locator: 定位器元组或 LazyLocator
        :param timeout: 总最大等待时间（秒）
        :param interval: 每轮探测间隔（秒）
        :param text: 可选，要求元素文本包含此子串才算命中（用于等"特定内容"的消息）
        :return: 命中返回 True，超时未命中返回 False
        """
        resolved_locator = self._resolve_locator(locator)
        logger.info(f"{LogIcon.WAIT} 轮询等待元素出现: {resolved_locator} (总超时 {timeout}s, 间隔 {interval}s"
                    f"{', 文本含 ' + repr(text) if text else ''})")
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                elements = self.driver.find_elements(*resolved_locator)
                for el in elements:
                    if text is None:
                        logger.info(f"{LogIcon.SUCCESS} 已检测到目标元素: {resolved_locator}")
                        return True
                    if text in self.read_element_attr(el, "text"):
                        logger.info(f"{LogIcon.SUCCESS} 已检测到包含文本【{text}】的元素")
                        return True
            except Exception:
                # 探测期间的 stale / 查找异常都忽略，继续下一轮轮询
                pass
            time.sleep(interval)
        logger.warning(f"{LogIcon.WARN} 等待 {timeout}s 仍未检测到目标元素: {resolved_locator}"
                       f"{'（文本含 ' + repr(text) + '）' if text else ''}")
        return False


    def read_element_attr(self, element: WebElement, attr: str = "text") -> str:
        """从已定位的 WebElement 读取属性，统一兼容三端 text / content-desc / id(resource-id) 属性差异"""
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
            # iOS 原生 Switch 及自定义按钮开关（如 ic switch c）通过 value("1"/"0"/"") 或 selected 表达选中态
            val = str(element.get_attribute("value") or "").strip().lower()
            if val in ("1", "true"):
                return "true"
            if val in ("0", "false"):
                return "false"
            selected = str(element.get_attribute("selected") or "").strip().lower()
            return "true" if selected in ("1", "true") else "false"
        return element.get_attribute(attr) or ""

    def find_child_elements(self, parent_el: WebElement, child_locator: Any = None) -> list[WebElement]:
        """在指定父容器 WebElement 作用域内查找所有匹配子元素（不传 child_locator 时返回直接子元素列表）"""
        LocatorPlatformManager.set_thread_platform(self._platform_name)
        resolved_locator = (AppiumBy.XPATH, "./*") if child_locator is None else self._resolve_locator(child_locator)
        try:
            return parent_el.find_elements(*resolved_locator) or []
        except Exception as e:
            logger.debug(f"{LogIcon.FIND} 容器内子元素查找异常 ({resolved_locator}): {e}")
            return []

    def click_element(self, element: WebElement, desc: str = "") -> None:
        """安全点击已定位的 WebElement"""
        logger.info(f"{LogIcon.ACTION} 点击已定位元素{f': {desc}' if desc else ''}")
        self._fast_click_element(element)
        

    @allure.step("获取元素属性值")
    def get_attribute(self, locator: tuple, attr: str, timeout: int = 2, raise_exception: bool = True, expect_missing: bool = False) -> str:
        """
        获取元素指定属性值
        :param locator: 元素定位 (AppiumBy.ID, "xxx")
        :param attr: 属性名，例如 "text"、"checked"、"enabled"
        :return: 属性值（字符串）
        """
        logger.info(f"{LogIcon.FIND} 获取元素属性: {locator} -> attr='{attr}'")
        element = self.find_element(locator, timeout=timeout, raise_exception=raise_exception, expect_missing=expect_missing)
        if element is not None:
            value = self.read_element_attr(element, attr)
            logger.info(f"{LogIcon.SUCCESS} base - 属性获取成功: {attr} = {value}")
            return value
        return ""

    def _fast_click_element(self, element: WebElement) -> None:
        """
        统一底层元素点击执行器：
        - iOS：若元素携带 1.5s 内 findElement 免费附带的缓存 rect，直接通过 mobile: tap 坐标点击，
          彻底绕过 WDA handleClick 内部的 checkStaleness 二次全树快照（3.0s -> ~0.15s）；
          无有效缓存坐标时无缝回退标准 element.click()。
        - Android / 鸿蒙：直接执行标准 element.click()。
        """
        if self._platform_name == "ios":
            rect = getattr(element, "_ios_cached_rect", None)
            rect_ts = getattr(element, "_ios_cached_rect_ts", 0.0)
            if isinstance(rect, dict) and (time.monotonic() - rect_ts) <= 1.5:
                try:
                    w = float(rect.get("width", 0))
                    h = float(rect.get("height", 0))
                    cx = float(rect.get("x", -1)) + w / 2.0
                    cy = float(rect.get("y", -1)) + h / 2.0
                    if w > 0 and h > 0 and cx >= 0 and cy >= 0:
                        self.driver.execute_script("mobile: tap", {"x": round(cx, 1), "y": round(cy, 1)})
                        return
                except Exception:
                    pass
        element.click()

    @allure.step("点击元素: {locator}")
    def click(self, locator: tuple, force_wait: bool = False, timeout: int = 2) -> None:
        """
        点击元素，支持通过 force_wait 切换等待条件以解决点击无效或遮挡问题
        :param locator: 元素定位元组
        :param force_wait: 为 True 时使用 'clickable'，否则使用 'visibility'
        :param timeout: 超时时间
        """
        condition = "clickable" if force_wait else "visibility"
        element = self.find_element(locator, condition=condition, timeout=timeout)
        if element:
            logger.info(f"{LogIcon.ACTION} 以 {condition} 模式点击元素: {locator}")
            self._fast_click_element(element)
        else:
            logger.error(f"{LogIcon.FAIL} 点击失败，未找到元素: {locator}")
            raise NoSuchElementException(f"无法点击，元素未找到: {locator}")

    def _resolve_native_harmony_input(self, ele: WebElement) -> WebElement:
        """
        将鸿蒙端通过 XPath 查到的伪控件 XpathWidget 自动升级为同一坐标的原生 UiComponent（Component_*）。
        背景：appium-harmonyos-driver 对 XPath 返回 XpathWidget，其 clearText() 按静态 XML 的 text.length
        循环退格——密文密码框在 XML 中 text 为空导致循环 0 次完全不清空，且 getText() 永不刷新；
        而原生 UiComponent 直接调用设备端 C++ Component.clearText / Component.inputText，可原子清空密文框。
        """
        if self._platform_name != "harmonyos":
            return ele

        ele_id = str(getattr(ele, "id", "") or "")
        if ele_id.startswith("Component_"):
            return ele

        try:
            target_rect = ele.rect or {}
            tw = float(target_rect.get("width", 0) or 0)
            th = float(target_rect.get("height", 0) or 0)
            if tw <= 0 or th <= 0:
                return ele
            tx = float(target_rect.get("x", 0) or 0) + tw / 2.0
            ty = float(target_rect.get("y", 0) or 0) + th / 2.0

            comp_type = self.read_element_attr(ele, "type").strip() or "TextInput"
            candidates = self.driver.find_elements("type", comp_type)
            best_match: Optional[WebElement] = None
            best_dist = float("inf")
            for cand in candidates:
                cand_id = str(getattr(cand, "id", "") or "")
                if not cand_id.startswith("Component_"):
                    continue
                rect = cand.rect or {}
                cw = float(rect.get("width", 0) or 0)
                ch = float(rect.get("height", 0) or 0)
                if cw <= 0 or ch <= 0:
                    continue
                cx = float(rect.get("x", 0) or 0) + cw / 2.0
                cy = float(rect.get("y", 0) or 0) + ch / 2.0
                dist = abs(cx - tx) + abs(cy - ty)
                if dist < best_dist:
                    best_dist = dist
                    best_match = cand

            if best_match is not None and best_dist <= 30.0:
                logger.debug(
                    f"{LogIcon.ACTION} 鸿蒙 XPath 输入框({ele_id})已升级为原生 UiComponent({getattr(best_match, 'id', '')})"
                )
                return best_match
        except Exception as err:
            logger.debug(f"{LogIcon.WARN} 鸿蒙输入框升级原生 UiComponent 失败，回退原对象: {err}")
        return ele

    @staticmethod
    def _is_ios_input_empty(ele: WebElement) -> bool:
        """判断 iOS 输入控件当前是否为空（优先复用 1.5s 内 WDA 附带文本缓存，兼容 placeholder 占用 value 的 UITextField）。"""
        cached_text = getattr(ele, "_ios_cached_text", None)
        cached_ts = getattr(ele, "_ios_cached_text_ts", 0.0)
        if isinstance(cached_text, str) and (time.monotonic() - cached_ts) <= 1.5:
            val = cached_text.strip()
        else:
            try:
                val = (ele.get_attribute("value") or "").strip()
            except Exception:
                return False
        if not val:
            return True
        try:
            placeholder = (ele.get_attribute("placeholderValue") or "").strip()
            if placeholder and val == placeholder:
                return True
        except Exception:
            pass
        return False

    def clear_input_element(self, ele: WebElement, force_select_all: bool = False) -> None:
        """
        跨平台高效清空输入框内容：
        - Android / iOS：执行标准 ele.clear()；
        - HarmonyOS：先将 XPath 伪控件自动升级为原生 UiComponent（获取实时 getText，避免 XpathWidget 缓存不刷新），
          再统一首选“聚焦 + Ctrl+A 全选 + DEL”一键秒清（~0.3s）；
          仅当明文框复核仍有残留、或密文密码框（force_select_all=True，ArkUI 密文态屏蔽 Ctrl+A）时，
          才调用原生 UiComponent.clearText() 兜底确保不残留旧密码。
        :param ele: 已定位的输入框 WebElement
        :param force_select_all: 是否为密文密码框等无法通过 text 判空的场景
        """
        if self._platform_name != "harmonyos":
            ele.clear()
            setattr(ele, "_ios_cached_text", None)
            return

        target_ele = self._resolve_native_harmony_input(ele)
        is_native_component = str(getattr(target_ele, "id", "") or "").startswith("Component_")

        # 1. 普通明文框先实时判空短路：本身无内容时零耗时直接放行
        if not force_select_all:
            try:
                if not self.read_element_attr(target_ele, "text").strip():
                    return
            except Exception:
                pass

        # 2. 统一首选极速方案：聚焦 + Ctrl(2072)+A(2017) 全选 + DEL(2055) 一键全删（~0.3s，不逐字删）
        logger.info(f"{LogIcon.ACTION} 鸿蒙输入框启用 Ctrl+A + DEL 极速清空 (force_select_all={force_select_all})")
        try:
            self.tap_point(click_elem=target_ele, duration=80)
            time.sleep(0.15)
            self.driver.execute_script("mobile: pressCombineKeys", {"keycode": [2072, 2017]})
            self.driver.execute_script("mobile: pressKey", {"keycode": 2055})

            # 普通明文框通过原生 UiComponent 实时校验：已清空立刻返回，绝不进入慢速 clearText
            if not force_select_all:
                try:
                    if not self.read_element_attr(target_ele, "text").strip():
                        return
                except Exception:
                    return
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 鸿蒙 Ctrl+A + DEL 清空异常，回退原生 clear() 兜底: {err}")

        # 3. 兜底清空：仅当明文框屏蔽 Ctrl+A 仍有残留，或密文密码框（ArkUI 密文态禁止 Ctrl+A）时触发
        # 注：若前面 Ctrl+A 已清干净（例如明文态或空框），原生 Component.clearText() 见空框会直接快速返回
        if is_native_component:
            logger.info(
                f"{LogIcon.ACTION} 鸿蒙原生输入框补执行 Component.clearText 兜底 "
                f"(id={getattr(target_ele, 'id', '')}, force_select_all={force_select_all})"
            )
            target_ele.clear()
            return

        # 极端兜底：元素未能升级为原生 UiComponent 且为密文框（XpathWidget.clearText 在密文框 text.length=0 不生效）
        if force_select_all:
            self.driver.execute_script("mobile: pressKey", {"keycode": 2082})
            for _ in range(24):
                self.driver.execute_script("mobile: pressKey", {"keycode": 2055})
            return
        target_ele.clear()

    @allure.step("input -> 输入文本: {text}")
    def send_keys(
        self,
        locator: tuple,
        text: str,
        clear: bool = True,
        append: bool = False,
        timeout: int | float = 2,
        force_select_all: bool = False,
    ) -> None:
        """
        向指定元素输入文本。
        :param locator: 元素定位器元组
        :param text: 输入文本内容
        :param clear: 是否在输入前清空已有内容（默认 True）
        :param append: 是否在末尾以无损模式追加（默认 False；Android 采用系统剪贴板注入以规避 UiAutomator2 自动清空，HarmonyOS 直接跳过清空追加注入）
        :param timeout: 元素查找超时时间（秒）
        :param force_select_all: 清空时是否强制跳过判空直接清空（密文密码框建议为 True）
        """
        if append and self._platform_name == "android" and hasattr(self.driver, "set_clipboard_text"):
            logger.info(f"{LogIcon.ACTION} 以无损追加模式输入文本: '{text}'")
            self.driver.set_clipboard_text(text)
            self.press_keycode(123)  # KEYCODE_MOVE_END (光标移到末尾)
            self.press_keycode(279)  # KEYCODE_PASTE (系统级粘贴)
            time.sleep(0.3)
            logger.info(f"{LogIcon.SUCCESS} 追加输入文本成功: {text}")
            return

        ele = self.find_element(locator, timeout=timeout)
        if not ele:
            logger.warning(f"{LogIcon.WARN} 未找到元素: {locator}")
            raise NoSuchElementException(f"未找到元素: {locator}")
        if self._platform_name == "harmonyos":
            ele = self._resolve_native_harmony_input(ele)
        did_clear_ios = False
        if clear and not append:
            if self._platform_name == "ios":
                if force_select_all or not self._is_ios_input_empty(ele):
                    self.clear_input_element(ele, force_select_all=force_select_all)
                    did_clear_ios = True
            else:
                self.clear_input_element(ele, force_select_all=force_select_all)
        if text:
            if did_clear_ios:
                # iOS WDA 在 waitForIdleTimeout=0 下 clear() 返回时，退格队列与键盘/输入栏重排动画可能尚未稳定，
                # 直接复用清空前旧句柄发 value 易被静默吞字；短暂稳定后重新定位再输入。
                time.sleep(0.25)
                refreshed = self.find_element(locator, timeout=timeout, raise_exception=False)
                if refreshed is not None:
                    ele = refreshed
            def _type_text(target_el: WebElement, content: str) -> None:
                if self._platform_name == "ios" and len(content) > 20:
                    # iOS XCTest 单次 typeText 超过 30 字符易被静默截断丢尾，按 20 字分片追加输入（WDA shouldClear=NO）
                    for start in range(0, len(content), 20):
                        target_el.send_keys(content[start : start + 20])
                else:
                    target_el.send_keys(content)
                setattr(target_el, "_ios_cached_text", None)

            _type_text(ele, text)
            if did_clear_ios and text.strip() and self._is_ios_input_empty(ele):
                logger.warning(f"{LogIcon.WARN} [ios] 清空后首次输入未生效，重新聚焦输入框并补发输入")
                self._fast_click_element(ele)
                time.sleep(0.15)
                _type_text(ele, text)
        logger.info(f"{LogIcon.ACTION} 输入消息: {text}")

    @catch_exception
    @allure.step("input -> W3C ActionChains 物理键盘事件流输入: {text}")
    def send_keys_by_actions(self, target: Union[tuple, WebElement], text: str, clear: bool = True, timeout: int = 10) -> bool:
        """
        使用 W3C ActionChains 事件链模拟真实物理键盘按键输入流。
        能 100% 触发 App 前端的 KeyListener、InputFilter 和 TextWatcher 拦截器。
        :param target: 元素定位元组 (AppiumBy.ID, "xx") 或已定位的 WebElement 对象
        :param text: 待输入的文本内容
        :param clear: 是否在输入前先清空已有内容
        :param timeout: 元素查找超时时间
        :return: 输入成功返回 True
        """
        ele = target if isinstance(target, WebElement) else self.find_element(target, timeout=timeout)
        if not ele:
            logger.error(f"{LogIcon.FAIL} 物理按键输入失败，未找到元素: {target}")
            raise NoSuchElementException(f"无法输入，元素未找到: {target}")
        if clear:
            self.clear_input_element(ele)
        ActionChains(self.driver).click(ele).send_keys(text).perform()
        setattr(ele, "_ios_cached_text", None)
        logger.info(f"{LogIcon.ACTION} ActionChains 物理键盘按键输入成功: {text}")
        return True

    @allure.step("input -> 极速内存注入文本: {text}")
    def fast_send_keys(self, locator, text):
        """
        利用驱动底层极速接口直接注入文本，绕过输入法逐字模拟按键：
        - HarmonyOS: 走 HMNextAuto 原生 Socket 整串文本直发注入，极速且不锁输入法。
        - Android: 走 UiAutomator2 底层 replaceElementValue 接口直接内存注入。
        """
        ele = self.find_element(locator)
        if not ele:
            logger.warning(f"{LogIcon.WARN} 未找到元素: {locator}")
            raise NoSuchElementException(f"未找到元素: {locator}")
        if self._platform_name == "harmonyos" or getattr(ele, "_is_harmony_element", False):
            ele.send_keys(text)
        elif self._platform_name == "ios":
            # iOS XCUITest 标准安全输入通道
            ele.send_keys(text)
            setattr(ele, "_ios_cached_text", None)
        else:
            element_id = getattr(ele, "id", None) or getattr(ele, "_id", "")
            self.driver.execute_script("mobile: replaceElementValue", {"elementId": element_id, "text": text})
        logger.info(f"{LogIcon.ACTION} 极速注入文本成功: {text}")


    @allure.step("智能UI安全返回")
    def back(self, prefer_ui: bool = True, timeout: float = 0.3) -> None:
        """
        三端统一智能安全返回（以应用 UI 导航栈为核心，兼容 Android / iOS / HarmonyOS）：
        1. 软键盘抑制：检测到软键盘打开时先行尝试收起，防止遮挡页面控件；
        2. UI 按钮精准回退（prefer_ui=True）：极速定位顶部左上角返回按钮点击回退，规避 iOS driver.back() 失效问题；
        3. 系统返回兜底：未命中 UI 返回按钮时执行 driver.back()；iOS 异常时回落左缘右滑手势。
        """
        # 1. 软键盘若开启则先轻量收起（仅 Android 支持标准 is_keyboard_shown/hide_keyboard；iOS/鸿蒙跳过避免超时或不支持报错）
        if self._platform_name == "android":
            try:
                if hasattr(self.driver, "is_keyboard_shown") and self.driver.is_keyboard_shown():
                    self.driver.hide_keyboard()
                    time.sleep(0.15)
            except Exception:
                pass

        # 2. UI 顶部返回按钮优先回退（iOS / 鸿蒙尤须优先走页面导航栈）
        if prefer_ui:
            try:
                back_btn = self.find_element(
                    CommonLocator.TOP_IV_BACK_BTN,
                    condition="visibility",
                    timeout=min(0.4, max(0.2, float(timeout))),
                    raise_exception=False,
                    expect_missing=True,
                )
                if back_btn is not None:
                    self._fast_click_element(back_btn)
                    logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 通过顶部 UI 返回按钮安全回退")
                    if timeout > 0:
                        time.sleep(timeout)
                    return
            except Exception as ui_err:
                logger.debug(f"{LogIcon.WARN} 顶部 UI 返回按钮探测异常，回落系统返回: {ui_err}")

        # 3. 系统返回兜底（iOS 无物理返回键，且 XCUITest driver.back() 找不到原生 NavigationBar 时会静默返回不抛异常，直接走 W3C 左缘右滑手势）
        if self._platform_name == "ios":
            try:
                size = self.get_window_size_cached()
                w, h = int(size.get("width", 390)), int(size.get("height", 844))
                # 使用 W3C 零长按滑动（mobile: dragFromToForDuration 的 duration 为起点长按秒数且要求 >=0.5s，不适合边缘侧滑返回）
                self.swipe(4, int(h * 0.5), int(w * 0.75), int(h * 0.5), duration=220, toptime=10)
                logger.info(f"{LogIcon.ACTION} [ios] 未命中顶部 UI 返回按钮，已通过左缘右滑手势返回")
                if timeout > 0:
                    time.sleep(timeout)
            except Exception as swipe_err:
                logger.warning(f"{LogIcon.WARN} [ios] 左缘右滑兜底返回失败: {swipe_err}")
            return

        try:
            self.driver.back()
            logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 执行系统返回 driver.back()")
            if timeout > 0:
                time.sleep(timeout)
            return
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 系统返回未响应或执行失败: {e}")

    @allure.step("匹配所有 Toast 弹窗")
    def toast_message(self, expected_toast: str = "", timeout: float = 3.0) -> str:
        """
        获取当前屏幕上显示的任意 Toast 文本的内容 (直接调用高稳定性 get_toast)
        """
        return self.get_toast(expected_toast=expected_toast, timeout=timeout)
    
    @allure.step("获取当前屏幕匹配所有 Toast 弹窗内容")
    def get_toast(self, expected_toast: str = "", timeout: float = 3.0) -> Union[str, bool]:
        """
        获取当前屏幕上显示的任意 Toast 文本的内容 (支持 XML + OCR 降级双通道检测)
        :param expected_toast: 期望的 Toast 内容。为空时返回捕获到的文本字符串；不为空时返回布尔值(True/False)。
        :param timeout: 超时时间（秒）
        """
        from utils.cv_recognition.ocr_utils import OcrUtils

        if hasattr(expected_toast, "for_platform"):
            expected_toast = expected_toast.for_platform(self._platform_name)

        locator = self._resolve_locator(CommonLocator.TOAST_MSG)
        logger.info(f"{LogIcon.WAIT} 开始监听提示框 (期望值: '{expected_toast}', 超时: {timeout}s)")
        
        # 1. 优先通道：XML 定位器快速轮询探测
        end_time = time.time() + timeout
        while time.time() < end_time:
            try:
                element = WebDriverWait(self.driver, 0.4, 0.05).until(
                    EC.presence_of_element_located(locator)
                )
                try:
                    toast_text = self.read_element_attr(element, "text") or (element.text or "")
                except Exception:
                    toast_text = ""
                
                if toast_text:
                    if expected_toast:
                        if expected_toast in toast_text:
                            logger.info(f"{LogIcon.SUCCESS} basePage-get_toast XML 成功捕获预期提示框: {toast_text}")
                            return True
                        else:
                            logger.debug(f"{LogIcon.FIND} XML 捕获到无关提示框: {toast_text}，继续监听期望值: '{expected_toast}'")
                    else:
                        logger.info(f"{LogIcon.SUCCESS} basePage-get_toast XML 成功捕获提示框: {toast_text}")
                        return toast_text
            except Exception:
                pass
            time.sleep(0.05)
            
        # 2. 兜底通道：当 XML 快速轮询结束后，如果指定了 expected_toast 且未能在 XML 中捕获，才执行一次 OCR 降级扫描
        if expected_toast:
            logger.info(f"{LogIcon.WAIT} XML 快速探测结束，未匹配到目标，开始执行 OCR 兜底扫描...")
            try:
                ocr = OcrUtils(self.driver)
                ocr_list = ocr.get_all_text()
                # 优化点：避免全局文本无间隔拼接引发误判，改为遍历每一行进行匹配
                if any(expected_toast in text for text in ocr_list):
                    logger.info(f"{LogIcon.SUCCESS} basePage-get_toast OCR 成功匹配到屏幕提示文字: '{expected_toast}'")
                    return True
            except Exception as e:
                logger.debug(f"{LogIcon.WARN} OCR 提示框扫描异常: {e}")
                
        logger.warning(f"{LogIcon.WARN} basePage-get_toast 未能捕获到预期【{expected_toast}】的提示框 (XML和OCR通道均未命中)")
        return False if expected_toast else ""

    @allure.step("获取 Toast 弹窗文本")
    def get_toast_text(self, timeout: float = 3.0) -> str:
        """
        监听并获取当前屏幕上显示的任意 Toast 提示框的文本内容（确保仅返回 str）。
        :param timeout: 超时时间（秒）
        :return: 捕获到的 Toast 文本；若超时未命中，则返回空字符串 ""
        """
        res = self.get_toast(expected_toast="", timeout=timeout)
        if isinstance(res, str):
            return res
        return ""

    @allure.step("校验 Toast 弹窗是否存在")
    def verify_toast_exist(self, expected_toast: str, timeout: float = 3.0) -> bool:
        """
        在指定时间内校验是否存在包含指定期望文本的 Toast 弹窗（确保仅返回 bool）。
        :param expected_toast: 期望的 Toast 文本内容
        :param timeout: 超时时间（秒）
        :return: 存在且匹配返回 True，超时未命中返回 False
        """
        if not expected_toast:
            return False
        res = self.get_toast(expected_toast=expected_toast, timeout=timeout)
        return bool(res)


    @allure.step("轮询等待指定元素的文本符合预期条件")
    def wait_for_element_text(self, locator: tuple, expected_text: Union[str, list, tuple],
                                 timeout: float = 10.0, raise_exception: bool = True,
                                 poll_frequency: float = 0.2) -> bool:
        """
        通用底层函数：在指定时间内轮询探测元素的 text 文本，直至匹配预期条件
        :param locator: 定位器元组 (By, value)
        :param expected_text: 期望的文本（支持单字符串、或包含多个可选值的列表/元组）
        :param timeout: 超时时间（秒）
        :param raise_exception: 是否在超时未匹配时抛出异常
        :param poll_frequency: 轮询探测频率（秒）
        :return: 匹配成功返回 True，超时未匹配返回 False
        """
        end_time = time.time() + timeout
        expected_list = [expected_text] if isinstance(expected_text, str) else expected_text

        while time.time() < end_time:
            try:
                text = self.get_attribute(locator, "text", timeout=poll_frequency, raise_exception=raise_exception)
                if text:
                    for exp in expected_list:
                        if exp in text:
                            logger.info(f"{LogIcon.SUCCESS} [BasePage-wait_element_text] 成功匹配文本: '{text}' (预期包含: '{exp}')")
                            return True
            except Exception:
                pass
            time.sleep(poll_frequency)

        if raise_exception:
            logger.error(f"{LogIcon.FAIL} [BasePage-wait_element_text] 超时 {timeout}s 未等到 {locator} 匹配文本: {expected_text}")
        else:
            logger.warning(f"{LogIcon.WARN} [BasePage-wait_element_text] 未在 {timeout}s 内匹配到文本: {expected_text} (探测判定不存在)")
        return False


    @allure.step("获取网格/列表布局指标")
    def get_grid_layout_metrics(self, container_locator: tuple, item_locator: tuple) -> dict:
        """
        计算容器与网格元素的布局指标。
        :param container_locator: 容器定位符
        :param item_locator: 列表/网格内单个元素的定位符
        :return: 包含布局元数据的字典
        """
        logger.info(f"{LogIcon.FIND} 正在计算布局指标: 容器={container_locator}, 元素={item_locator}")
        try:
            container = self.find_element(container_locator, 'visibility', timeout=2)
            item = self.find_element(item_locator, 'visibility', timeout=2)
            
            if not container or not item:
                logger.warning(f"{LogIcon.WARN} 未能获取到足够的元素进行布局计算")
                return {}

            c_rect = container.rect
            i_rect = item.rect
            
            # 核心几何计算
            pkg_per_row = c_rect['width'] // i_rect['width']
            pkg_per_col = c_rect['height'] // i_rect['height']
            stride_y = int(i_rect['height'] * 1.05)             # 默认 5% 的步进冗余
            
            metrics = {
                "container_rect": c_rect,                   # 容器整体的尺寸和屏幕坐标 (x, y, width, height)
                "item_rect": i_rect,                        # 单个子元素的尺寸和屏幕坐标 (x, y, width, height)
                "item_height": i_rect['height'],            # 单个子元素的高度（像素）
                "item_width": i_rect['width'],              # 单个子元素的宽度（像素）
                "pkg_per_row": pkg_per_row,                 # 网格中每一行能容纳的元素个数
                "pkg_per_col": pkg_per_col,                 # 网格中每一列能容纳的元素个数（即一屏显示多少行）
                "max_per_screen": pkg_per_row * pkg_per_col,# 满屏状态下最多能显示的元素总数
                "stride_y": stride_y,                       # 滑动一行的基准距离（已包含 5% 的行间距冗余）
                "container_top_y": c_rect['y']              # 容器的顶部 Y 坐标（用于判断第一排元素是否被顶部遮挡/裁切）
            }
            logger.info(f"{LogIcon.SUCCESS} 布局指标计算完成: {metrics}")
            return metrics
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 布局指标计算失败: {e}")
            return {}

    @allure.step("获取元素中心点坐标")
    def get_element_center(self, element: WebElement) -> tuple[int, int]:
        """
        获取元素的中心点坐标
        :param element: 目标元素
        :return: (x, y) 坐标元组
        """
        rect = element.rect
        return int(rect['x'] + rect['width'] / 2), int(rect['y'] + rect['height'] / 2)
    
    @allure.step("通过坐标进行点击: {x}, {y}")
    def click_by_coordinate(self, x: int | float, y: int | float) -> None:
        """跨平台点击固定坐标（统一复用 tap_point，避免废弃 driver.tap 在 iOS/鸿蒙下失效）。"""
        self.tap_point(x=x, y=y, duration=80)
        logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 通过坐标进行点击，点击坐标: ({x}, {y})")

    @allure.step("长按元素，获取弹窗")
    def long_press_action(self, found_ele: WebElement, hold_time: int = 1000) -> None:
        """
        三端统一长按元素（Android longClickGesture / iOS touchAndHold / HarmonyOS 坐标 longClickGesture），
        异常时自动回退至 W3C Action 中心点长按。
        """
        try:
            if self._platform_name == "ios":
                self.driver.execute_script(
                    "mobile: touchAndHold",
                    {"elementId": found_ele.id, "duration": max(0.5, hold_time / 1000.0)},
                )
                logger.info(f"{LogIcon.SUCCESS} [ios] 使用 XCUITest mobile: touchAndHold 长按元素成功")
            elif self._platform_name == "harmonyos":
                x, y = self.get_element_center(found_ele)
                self.driver.execute_script(
                    "mobile: longClickGesture",
                    {"x": int(x), "y": int(y), "duration": int(hold_time)},
                )
                logger.info(f"{LogIcon.SUCCESS} [harmonyos] 使用鸿蒙原生 mobile: longClickGesture 长按成功: ({x}, {y})")
            else:
                self.driver.execute_script(
                    "mobile: longClickGesture",
                    {"elementId": found_ele.id, "duration": int(hold_time)},
                )
                logger.info(f"{LogIcon.SUCCESS} [android] 使用 Appium 原生 longClickGesture 长按元素成功")
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} [{self._platform_name}] 原生长按失败: {e}，尝试 W3C Action 坐标长按")
            try:
                x, y = self.get_element_center(found_ele)
                actions = ActionBuilder(self.driver)
                finger = PointerInput(interaction.POINTER_TOUCH, "finger")
                actions.add_device(finger)

                actions.pointer_action.move_to_location(x, y)
                actions.pointer_action.pointer_down()
                actions.pointer_action.pause(hold_time / 1000.0)
                actions.pointer_action.pointer_up()
                actions.perform()
                logger.info(f"{LogIcon.SUCCESS} [{self._platform_name}] 使用 W3C Action 坐标长按成功")
            except Exception as w3c_err:
                logger.error(f"{LogIcon.FAIL} 长按操作彻底失败: {w3c_err}")
                raise w3c_err
        time.sleep(0.5)

        # logger.info(f"长按元素,获取弹窗完成: {el}")
        # print(f"长按元素,获取弹窗完成: {actions}")
        # print(f"长按元素,获取弹窗完成: {finger}")

    @allure.step("初始化 W3C 动作链及触控笔输入源")
    def init_w3c_actions(self) -> tuple[ActionChains, PointerInput]:
        """
        初始化 W3C 动作链及触控笔输入源
        1. 初始化基础动作链对象
        2. 创建一个触控类型的指针输入源，并命名为 "finger"
        3. 通过 ActionBuilder 将触控输入源绑定到动作链的 w3c_actions 属性中
        :return: ActionChains 和 PointerInput 对象
        """
        actions = ActionChains(self.driver)
        touch_input = PointerInput(interaction.POINTER_TOUCH, "finger")
        actions.w3c_actions = ActionBuilder(self.driver, mouse=touch_input)
        return actions, touch_input

    @allure.step("在指定坐标按下并悬停")
    def pointer_down_and_hold(self, actions: ActionChains, x: int, y: int, duration: float = 1.0):
        """
        在指定坐标按下并悬停
        :param actions: ActionChains 对象（需已初始化好 w3c_actions）
        :param x: X坐标
        :param y: Y坐标
        :param duration: 悬停时间（秒）
        """
        actions.w3c_actions.pointer_action.move_to_location(x, y)
        actions.w3c_actions.pointer_action.pointer_down()
        actions.w3c_actions.pointer_action.pause(duration)
        actions.perform()

    @allure.step("在指定坐标抬起手指")
    def pointer_up_at_location(self, touch_input: PointerInput, x: int, y: int):
        """
        在指定坐标抬起手指（释放触控）
        :param touch_input: 初始化时使用的 PointerInput 对象
        :param x: 当前手指所在的 X 坐标
        :param y: 当前手指所在的 Y 坐标
        """
        actions = ActionChains(self.driver)
        actions.w3c_actions = ActionBuilder(self.driver, mouse=touch_input)
        # 必须先移动到当前坐标，防止 InvalidArgumentException
        actions.w3c_actions.pointer_action.move_to_location(x, y)
        actions.w3c_actions.pointer_action.pointer_up()
        actions.perform()

    @allure.step("执行滑动操作，A->B 任意区域")
    def perform_gesture(
        self,
        start_elem: WebElement,
        end_elem: WebElement,
        hold_duration: float = 0.5,
        hover_duration: float = 1.0,
    ) -> None:
        """
        执行滑动操作，从 A->B 任意区域
        :param start_elem: 起始元素
        :param end_elem: 结束元素
        :param hold_duration: 起点按下停顿时长（秒，默认 0.5s）
        :param hover_duration: 终点悬停停顿时长（秒，默认 1.0s）
        """
        start_x, start_y = self.get_element_center(start_elem)
        end_x, end_y = self.get_element_center(end_elem)

        actions, _ = self.init_w3c_actions()

        # 步骤 A：手指移动到起点并按下停顿
        actions.w3c_actions.pointer_action.move_to_location(start_x, start_y)
        actions.w3c_actions.pointer_action.pointer_down()
        if hold_duration > 0:
            actions.w3c_actions.pointer_action.pause(hold_duration)

        # 步骤 B：手指滑动到终点区域
        actions.w3c_actions.pointer_action.move_to_location(end_x, end_y)

        # 步骤 C：在终点上方悬停停顿后松手
        if hover_duration > 0:
            actions.w3c_actions.pointer_action.pause(hover_duration)

        actions.w3c_actions.pointer_action.pointer_up()
        actions.perform()
    
    @allure.step("跨平台坐标强点 (模拟人类手指真实触摸)")
    def tap_point(self, click_elem: WebElement = None, x: float = None, y: float = None, duration: int = 300) -> None:
        """
        按驱动能力选择鸿蒙原生手势或 W3C Action 模拟坐标触摸。
        :param click_elem: 点击元素（如果传入，将自动计算元素的中心点坐标）
        :param x: 目标点的 X 坐标（在不传入 click_elem 时必须提供）
        :param y: 目标点的 Y 坐标（在不传入 click_elem 时必须提供）
        :param duration: 持续时间，毫秒
        """
        try:
            if click_elem:
                # 1. 获取元素的坐标矩形区域 (x, y, width, height)
                rect = click_elem.rect
                if not rect or rect.get("width", 0) <= 0 or rect.get("height", 0) <= 0:
                    raise ValueError(f"元素矩形区域无效，无法计算中心坐标: {rect}")
                # 2. 计算元素的中心点坐标
                center_x = rect['x'] + rect['width'] / 2
                center_y = rect['y'] + rect['height'] / 2
            elif x is not None and y is not None:
                center_x = x
                center_y = y
            else:
                logger.error(f"{LogIcon.FAIL} 坐标强点失败: 必须提供 click_elem 或者具体的 (x, y) 坐标参数")
                return

            logger.info(f"{LogIcon.ACTION} 模拟手指点击屏幕坐标: ({center_x}, {center_y})")

            if getattr(self.driver, "supports_native_gestures", False):
                # HarmonyDriver 不实现 W3C execute 协议，直接使用设备原生坐标手势。
                self.driver.tap(
                    [(int(center_x), int(center_y))],
                    duration=duration,
                )
                logger.info(f"{LogIcon.SUCCESS} 鸿蒙原生坐标点击执行完毕")
                return

            if self._platform_name == "harmonyos":
                # appium-harmonyos-driver 将 W3C ActionChains 当作局部 swipe 处理，点击需走原生 mobile 手势绕开 Component.click 5s Idle 等待
                tap_x, tap_y = int(round(center_x)), int(round(center_y))
                if duration >= 500:
                    self.driver.execute_script(
                        "mobile: longClickGesture",
                        {"x": tap_x, "y": tap_y, "duration": int(duration)},
                    )
                else:
                    self.driver.execute_script(
                        "mobile: clickGesture",
                        {"x": tap_x, "y": tap_y},
                    )
                logger.info(f"{LogIcon.SUCCESS} 鸿蒙原生手势坐标点击执行完毕: ({tap_x}, {tap_y})")
                return

            # 3. 使用 W3C ActionChains 执行物理点击 (兼容 Appium 2.x)
            actions, touch_input = self.init_w3c_actions()
            actions.w3c_actions.pointer_action.move_to_location(center_x, center_y)
            actions.w3c_actions.pointer_action.pointer_down()
            actions.w3c_actions.pointer_action.pause(duration / 1000.0)  # 稍微停顿，防止点太快系统没反应
            actions.w3c_actions.pointer_action.pointer_up()
            actions.perform()

            logger.info(f"{LogIcon.SUCCESS} 坐标强点执行完毕")

        except Exception as e:
            if getattr(self.driver, "supports_native_gestures", False):
                # 原生动作结果未知时禁止再调用 click()，避免一次操作被重复注入。
                raise
            logger.warning(f"{LogIcon.WARN} 坐标强点失败，尝试退回原生 click() 兜底: {e}")
            if click_elem:
                click_elem.click()
    
    @allure.step("检查页面 DOM 是否发生变化")
    def is_page_source_changed(self, last_source: str) -> tuple[bool, str]:
        """
        判断页面 DOM 是否有变化 (用于控制滑动翻页结束)
        :param last_source: 上一次的 page_source
        :return: (是否有变化, 最新的 source)
        """
        current_source = self.driver.page_source
        is_changed = True
        if last_source:
            is_changed = (current_source != last_source)
            logger.info(f"{LogIcon.FIND} 页面 DOM 是否发生变化: {is_changed}")
            if not is_changed:
                logger.info(f"{LogIcon.SUCCESS} 页面 DOM 已无变化，认定已至边界！")
        return is_changed, current_source

    @allure.step("检查指定区域的 DOM 是否发生变化")
    def is_element_source_changed(self, locator: Any, last_element_source: str) -> tuple[bool, str]:
        """
        判断指定容器区域的内容/布局是否有变化 (用于控制列表滑动触底判定)。
        三端全定位策略无关实现：
        1. 先按实例平台解析并定位容器元素本身（兼容 Android/iOS/鸿蒙全部定位策略，不在 BasePage 硬拆 ID/XPath）；
        2. 优先读取容器内直接子节点的文本与 Y 坐标生成轻量签名；
        3. 若容器不可达或当前驱动不支持相对子查找，自动降级至全页 DOM 源码比对。
        """
        try:
            container = self.find_element(
                locator,
                condition="presence",
                timeout=2,
                raise_exception=False,
                expect_missing=True,
            )
            if container is not None:
                children = container.find_elements(AppiumBy.XPATH, "./*") or []
                features: list[str] = []
                for el in children:
                    try:
                        text = self.read_element_attr(el, "text")
                        y = (el.rect or {}).get("y", 0)
                        features.append(f"{text}_{y}")
                    except Exception:
                        continue
                if features:
                    signature = "|".join(features)
                    is_changed = (signature != last_element_source) if last_element_source else True
                    logger.info(f"{LogIcon.FIND} 区域子元素状态是否变化: {is_changed} (签名长度: {len(signature)})")
                    return is_changed, signature
        except Exception as fast_err:
            logger.debug(f"{LogIcon.WARN} 区域子元素特征计算失败，降级至全页 DOM 源码比对: {fast_err}")

        return self.is_page_source_changed(last_element_source)


    @allure.step("执行滑动操作")
    def swipe(self, start_x: int, start_y: int, end_x: int, end_y: int, duration: int = 500, toptime: int = 50) -> None:
        """
        核心滑动执行器：鸿蒙使用原生手势，Android 使用 W3C Action。
        :param duration: 滑动持续时间，默认500毫秒
        :param toptime: 按下起点后的短暂贴合停顿时间(ms)，默认50毫秒（严防触发 Android 500ms 长按阈值）
        """
        if getattr(self.driver, "supports_native_gestures", False):
            # 鸿蒙走原生滑动，避免 Selenium ActionBuilder 调用不存在的 execute 接口。
            logger.info(
                f"{LogIcon.ACTION} 鸿蒙原生滑动: ({start_x}, {start_y}) -> "
                f"({end_x}, {end_y}) | 时长: {duration}ms"
            )
            self.driver.swipe(start_x, start_y, end_x, end_y, duration)
            time.sleep(0.1)
            return

        try:
            logger.info(f"{LogIcon.ACTION} 滑动轨迹: ({start_x}, {start_y}) -> ({end_x}, {end_y}) | 时长: {duration}ms | 贴合: {toptime}ms")
            actions, touch_input = self.init_w3c_actions()

            # 动作序列: 移动至起点 -> 按下 -> 短暂停顿贴合 -> 平滑移动至终点 -> 终点停顿120ms(初速度归零杀死Fling惯性) -> 抬起手指
            touch_input.create_pointer_move(x=start_x, y=start_y, duration=0, origin="viewport")
            touch_input.create_pointer_down(button=0)
            touch_input.create_pause(toptime / 1000) 
            touch_input.create_pointer_move(x=end_x, y=end_y, duration=duration, origin="viewport")
            touch_input.create_pause(0.2)  # 强制将抬手瞬间加速度归零，彻底杀死列表抛滑(Fling)惯性
            touch_input.create_pointer_up(button=0)
            actions.perform()
            time.sleep(0.1)
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 滑动操作失败: {e}")
            raise RuntimeError(f"执行手指手势操作失败: {str(e)}")

    @allure.step("在指定的坐标边界内容固定按预定距离滑动")
    def swipe_to_distance(self, slid_type: str = "up", rect: dict = None, duration: int = 300, times: int = 1, x_ratio: float = 0.5, y_ratio: float = 0.5, toptime: int = 50) -> None:
        """
        在指定字典区域的边界内计算滑动（预留 20% 安全区防误触）
        :param slid_type: 'up'(手指上滑) / 'down'(手指下滑) / 'left'(手指左滑) / 'right'(手指右滑)
        :param x_ratio: 纵向滑动时，X轴位置占区域宽度的比例，默认 0.5
        :param y_ratio: 横向滑动时，Y轴位置占区域高度的比例，默认 0.5
        :param toptime: 按下贴合停顿时间(ms)，默认50ms
        """
        if not rect:
            return

        x, y, w, h = rect['x'], rect['y'], rect['width'], rect['height']
        
        target_x = int(x + w * x_ratio)
        target_y = int(y + h * y_ratio)

        # 构建防越界安全隔离区(20% ~ 80%)
        top_y = int(y + h * 0.2)
        bottom_y = int(y + h * 0.8)
        left_x = int(x + w * 0.2)
        right_x = int(x + w * 0.8)

        for _ in range(times):
            if slid_type.lower() == "up":      # 手指从下往上滑，页面下降
                start_x, start_y, end_x, end_y = target_x, bottom_y, target_x, top_y
            elif slid_type.lower() == "down":  # 手指从上往下滑，页面上升
                start_x, start_y, end_x, end_y = target_x, top_y, target_x, bottom_y
            elif slid_type.lower() == "left":  # 手指从右向左滑，页面向左移
                start_x, start_y, end_x, end_y = right_x, target_y, left_x, target_y
            elif slid_type.lower() == "right": # 手指从左向右滑，页面向右移
                start_x, start_y, end_x, end_y = left_x, target_y, right_x, target_y
            else:
                raise ValueError(f"不支持的滑动方向: {slid_type}")

            self.swipe(start_x, start_y, end_x, end_y, duration, toptime=toptime)
    
    @allure.step("屏幕全局滑动")
    def swipe_page(self, slid_type: str = 'up', duration: int = 500, times: int = 1, x_ratio: float = 0.5, y_ratio: float = 0.5, toptime: int = 50):
        """ 全屏滑动：封装成全屏尺寸后转交 swipe_to_distance 处理 """
        size = self.get_window_size_cached()
        rect = {'x': 0, 'y': 0, 'width': size['width'], 'height': size['height']}
        self.swipe_to_distance(slid_type=slid_type, rect=rect, duration=duration, times=times, x_ratio=x_ratio, y_ratio=y_ratio, toptime=toptime)

    @allure.step("元素内局域滑动")
    def swipe_on_element(self, element, slid_type: str = "left", duration: int = 600, toptime: int = 50):
        """ 元素内滑动：提取元素物理 rect 后转交 swipe_to_distance 处理 """
        if element is None:
            raise ValueError("必须提供有效的元素对象")
        self.swipe_to_distance(slid_type=slid_type, rect=element.rect, duration=duration, times=1, toptime=toptime)

    @allure.step("以指定固定区域(rect)的偏移中心点为起滑基准，按给定的 X/Y 偏移量进行精确滑动")
    def swipe_by_offset(self, rect: dict, start_x_offset: int = 0, start_y_offset: int = 0, 
                        x_offset: int = 0, y_offset: int = 0, duration: int = 500, toptime: int = 50):
        """
        以指定固定区域(rect)的中心点（叠加起始偏移）为起滑基准，按给定的 X/Y 偏移量进行精确滑动。
        :param rect: 固定的安全容器边界字典 {'x':., 'y':., 'width':., 'height':.}
        :param start_x_offset: 起点相对于容器中心点的 X 轴偏移量（正数向右，负数向左）
        :param start_y_offset: 起点相对于容器中心点的 Y 轴偏移量（正数向下，负数向上）
        :param x_offset: X轴手指偏移量（负数=手指左移/页面右偏，正数=手指右移/页面左偏）
        :param y_offset: Y轴手指偏移量（负数=手指上移/页面下偏，正数=手指下移/页面上偏）
        :param duration: 滑动动作耗时(ms)
        :param toptime: 按下贴合停顿时间(ms)，默认50ms
        """
        if not rect:
            raise ValueError("必须提供有效的安全区域 rect (如容器元素的 rect)")
            
        if x_offset == 0 and y_offset == 0:
            logger.warning(f"{LogIcon.WARN} 滑动被忽略：x_offset 和 y_offset 均为 0")
            return

        # 1. 计算滑动起点：取传入容器中心点并累加起始偏移量，防止触发系统手势
        start_x = int(rect['x'] + rect['width'] * 0.5) + start_x_offset
        start_y = int(rect['y'] + rect['height'] * 0.5) + start_y_offset
        
        # 2. 根据精确偏移量计算终点坐标
        end_x = start_x + x_offset
        end_y = start_y + y_offset
        
        # 3. 边界防溢出保护
        size = self.get_window_size_cached()
        max_x, max_y = size['width'], size['height']
        
        # 限制起点和终点坐标均在屏幕内，留 5px 的安全边距
        start_x = max(5, min(start_x, max_x - 5))
        start_y = max(5, min(start_y, max_y - 5))
        end_x = max(5, min(end_x, max_x - 5))
        end_y = max(5, min(end_y, max_y - 5))

        self.swipe(start_x, start_y, end_x, end_y, duration, toptime=toptime)
        time.sleep(0.08)

    @allure.step("极速滑动与状态检测(刷底/刷顶)")
    def swipe_page_quickly(self, element=None, slid_type: str = "down", duration: int = 100, max_swipes: int = 10, item_locator: tuple | None = None, toptime: int = 50):
        """ 智能边界嗅探：不停滑动直到 DOM (page_source) 或列表条目停止变化 """
        if isinstance(element, str):
            slid_type = element
            element = None
        logger.info(f"{LogIcon.ACTION} 极速滑动自动探测边界启动 (Max:{max_swipes}次)")
        previous_source = ""
        previous_items_text = []
        
        for i in range(max_swipes):
            # 1. 优先采用列表条目指纹比对（100% 免疫阻尼回弹坐标抖动）
            if item_locator:
                elems = self.find_elements(item_locator, timeout=1, expect_missing=True)
                current_items_text = [t for e in elems if (t := self.read_element_attr(e, "text"))]
                if i > 0 and current_items_text and current_items_text == previous_items_text:
                    logger.info(f"{LogIcon.SUCCESS} 列表条目指纹无变化，确认已触达边界 (滑动次数: {i})")
                    break
                previous_items_text = current_items_text
            else:
                is_changed, previous_source = self.is_page_source_changed(previous_source)
                if not is_changed:
                    break
            if element:
                self.swipe_on_element(element=element, slid_type=slid_type, duration=duration, toptime=toptime)
            else:
                self.swipe_page(slid_type=slid_type, duration=duration, times=1, toptime=toptime)
            time.sleep(0.2)
        else:
            logger.warning(f"{LogIcon.WARN} 滑满上限({max_swipes}次)仍见变化，强制挂起停止")

    @allure.step("智能滚动查找指定元素")
    def scroll_to_element(
        self,
        locator: tuple,
        container: WebElement = None,
        max_swipes: int = 5,
        slid_type: str = "up",
        duration: int = 400,
        toptime: int = 50
    ) -> WebElement | None:
        """
        [通用动作] 智能滚动查找元素：先探测当前视口，未找到则沿指定方向平滑滑动查找
        :param locator: 元素定位符元组 (By, value)
        :param container: 可选的局域滑动容器 WebElement 对象（若为 None 则默认全屏滑动）
        :param max_swipes: 最大滑动查找次数，默认 5 次
        :param slid_type: 滑动方向 ('up': 手指上滑/页面下移, 'down': 手指下滑/页面上移)
        :param duration: 每次滑动动作耗时(ms)，默认 400ms
        :param toptime: 按下起点贴合停顿时间(ms)，默认 50ms
        :return: 找到的 WebElement 对象，若未找到返回 None
        """
        element = self.find_element(locator, timeout=1, raise_exception=False, expect_missing=True)
        if element:
            return element

        for i in range(max_swipes):
            if container:
                self.swipe_on_element(container, slid_type=slid_type, duration=duration, toptime=toptime)
            else:
                self.swipe_page(slid_type=slid_type, duration=duration, times=1, toptime=toptime)
            time.sleep(0.3)
            element = self.find_element(locator, timeout=1, raise_exception=False, expect_missing=True)
            if element:
                logger.info(f"{LogIcon.SUCCESS} 滑动第 {i + 1} 次成功找到元素: {locator}")
                return element

        logger.warning(f"{LogIcon.WARN} 滑动 {max_swipes} 次后仍未找到目标元素: {locator}")
        return None

    @allure.step("按键操作: 触发物理/软键盘按键")
    def press_keycode(self, keycode: int = 66, input_locator: Any = None) -> bool:
        """
        [通用动作] 模拟发送物理/软键盘 Keycode 按键 (默认 66 为 ENTER/SEARCH 键，4 为 BACK 返回键)
        :param keycode: Android 按键码 (66: ENTER/搜索, 4: BACK/返回, 67: DELETE/退格 等)
        :param input_locator: 输入框定位符 (iOS/鸿蒙/Web 兼容回落模式)
        """
        try:
            # 方式 A: Android 原生 press_keycode
            if self._platform_name == "android" and hasattr(self, "driver") and hasattr(self.driver, "press_keycode"):
                logger.info(f"{LogIcon.ACTION} 使用 Android Keycode {keycode} 触发按键")
                self.driver.press_keycode(keycode)
                return True

            # 方式 B: 跨平台语义映射（返回键 / 回车键）
            if keycode == 4:
                self.back()
                return True

            if self._platform_name == "harmonyos" and keycode == 66:
                try:
                    self.driver.execute_script("mobile: pressKey", {"keycode": 2054})
                    logger.info(f"{LogIcon.ACTION} [harmonyos] 通过 mobile: pressKey(2054) 触发回车键")
                    return True
                except Exception as hos_err:
                    logger.debug(f"{LogIcon.WARN} [harmonyos] 回车按键异常，回落输入法回车: {hos_err}")

            # 方式 C: 通用 send_keys(Keys.ENTER) 回落（修正参数解包缺陷）
            if input_locator is not None:
                logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 使用 send_keys(Keys.ENTER) 触发回车/搜索")
                self.send_keys(input_locator, Keys.ENTER, clear=False)
                return True

            logger.warning(f"{LogIcon.WARN} [{self._platform_name}] 无法触发 Keycode {keycode}: 缺少兼容输入定位器")
            return False
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 触发键盘按键 Keycode {keycode} 失败: {e}")
            raise e

    @allure.step("三端统一回车/搜索提交")
    def press_enter(self, input_locator: Any = None) -> bool:
        """跨平台统一触发软键盘回车/搜索动作（Android / iOS / HarmonyOS）。"""
        return self.press_keycode(keycode=66, input_locator=input_locator)

    @allure.step("三端统一输入 @ 提醒符号")
    def input_at_symbol(self, input_locator: Any = None) -> bool:
        """
        跨平台统一向当前焦点或指定输入框输入 '@' 符号以唤起群成员 @ 列表：
        - Android：支持未传定位器时走原生 Keycode 77，传入定位器时走无损追加；
        - iOS / HarmonyOS：优先向目标输入框追加 '@'，未传定位器时通过 W3C ActionChains 发送 '@'。
        """
        if input_locator is not None:
            self.send_keys(input_locator, "@", clear=False, append=True)
            return True
        if self._platform_name == "android" and hasattr(self.driver, "press_keycode"):
            self.driver.press_keycode(77)
            logger.info(f"{LogIcon.ACTION} [android] 通过 Keycode 77 输入 '@' 符号")
            return True
        ActionChains(self.driver).send_keys("@").perform()
        logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 通过 W3C 键盘事件输入 '@' 符号")
        return True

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

    @allure.step("按文本跨平台滚动查找元素: {text}")
    def scroll_to_text(
        self,
        text: str,
        exact: bool = True,
        container: Optional[WebElement] = None,
        max_swipes: int = 8,
        slid_type: str = "up",
    ) -> Optional[WebElement]:
        """三端统一滚动查找包含指定文本的控件（定位表达式统一由 CommonLocator.get_element_by_text 按平台路由）。"""
        locator = CommonLocator.get_element_by_text(text, exact=exact)
        return self.scroll_to_element(
            locator=locator,
            container=container,
            max_swipes=max_swipes,
            slid_type=slid_type,
        )
    
    def _is_harmony_keyboard_shown(self) -> bool:
        """通过鸿蒙 WindowManagerService 精准检测输入法软键盘窗口（Type=2105 / softKeyboard）是否处于可见态。"""
        from core.driver_recovery import parse_harmony_visible_windows

        wms_out = str(
            self.driver.execute_script(
                "mobile: shell",
                {"command": "hidumper -s WindowManagerService -a '-a'"},
            )
            or ""
        )
        for win_name, _, win_type, _ in parse_harmony_visible_windows(wms_out):
            if win_type == 2105 or win_name.lower().startswith("softkeyboard"):
                return True
        return False

    @allure.step("软键盘管理: 安全稳健收起软键盘")
    def hide_keyboard_robust(self, max_retries: int = 2) -> bool:
        """
        [工业级稳健] 安全收起移动端软键盘 (支持 Android / iOS / HarmonyOS)：
        1. HarmonyOS：appium-harmonyos-driver 未实现 is_keyboard_shown/hide_keyboard，先通过 WMS 窗口状态确认软键盘
           确凿处于可见态，再调用 driver.back() 安全收起并复查确认，严格避免无键盘时误触返回退出页面；
        2. Android / iOS：优先使用 Appium driver.hide_keyboard()，Android 失败时启用 KEYCODE_BACK (Keycode 4) 兜底；
        3. 循环轮询确认软键盘是否真正关闭，确保不会遗留键盘遮挡。
        :return: 软键盘是否已成功收起 (若一开始就没有软键盘也返回 True)
        """
        if not hasattr(self, "driver") or not self.driver:
            return True

        try:
            if self._platform_name == "harmonyos":
                if not self._is_harmony_keyboard_shown():
                    return True
                logger.info(f"{LogIcon.ACTION} [harmonyos] 检测到软键盘处于打开状态，正在安全收起...")
                for attempt in range(max(1, int(max_retries))):
                    self.driver.back()
                    time.sleep(0.25)
                    if not self._is_harmony_keyboard_shown():
                        logger.info(f"{LogIcon.SUCCESS} [harmonyos] 软键盘已成功收起 (第 {attempt + 1} 次)")
                        return True
                logger.warning(f"{LogIcon.WARN} [harmonyos] 尝试多次收起软键盘后，软键盘状态依然为打开")
                return False

            if not (hasattr(self.driver, "is_keyboard_shown") and self.driver.is_keyboard_shown()):
                return True

            logger.info(f"{LogIcon.ACTION} 检测到软键盘处于打开状态，正在收起软键盘...")
            # 方式 1: 优先尝试 Appium 标准 API
            try:
                self.driver.hide_keyboard()
                time.sleep(0.3)
            except Exception as e:
                logger.debug(f"{LogIcon.WARN} driver.hide_keyboard() 执行受限: {e}")

            # 方式 2: 仅 Android 启用系统 Keycode 4 (KEYCODE_BACK) 物理收起，防止 iOS 误触发页面返回
            retries = 0
            while (
                self._platform_name == "android"
                and hasattr(self.driver, "is_keyboard_shown")
                and self.driver.is_keyboard_shown()
                and retries < max_retries
            ):
                logger.info(f"{LogIcon.ACTION} 软键盘仍处于打开状态，启用 KEYCODE_BACK (Keycode 4) 执行第 {retries + 1} 次系统收起...")
                if hasattr(self.driver, "press_keycode"):
                    self.driver.press_keycode(4)
                time.sleep(0.3)
                retries += 1

            is_still_open = hasattr(self.driver, "is_keyboard_shown") and self.driver.is_keyboard_shown()
            if is_still_open:
                logger.warning(f"{LogIcon.WARN} 尝试多次收起软键盘后，软键盘状态依然为打开")
                return False
            else:
                logger.info(f"{LogIcon.SUCCESS} 软键盘已成功收起")
                return True
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 收起软键盘异常: {e}")
            return False
    
    @allure.step("读取手机剪贴板内容")
    def paste_clipboard_text(self):
        """读取手机剪贴板内容 (Appium 原生支持)"""
        clipboard_text = self.driver.get_clipboard_text()
        logger.info(f"{LogIcon.SUCCESS} 剪贴板读取成功: {clipboard_text}")
        return clipboard_text

    @allure.step("设置网络状态")
    def set_network_connection(self, network_status: str):
        """
        设置网络状态
        :param network_status: 网络状态 (offline/none/wifi/data/mobile/all/online)
        """
        logger.info(f"{LogIcon.ACTION} 设置网络状态为: {network_status}")
        # Appium 网络连接状态码:
        # 0 (None), 1 (Airplane Mode), 2 (Wifi only), 4 (Data only), 6 (All network on)
        status_map = {
            "offline": 0,
            "none": 0,
            "data": 4,
            "mobile": 4,
            "wifi": 2,
            "all": 6,
            "online": 6
        }
        val = status_map.get(network_status.lower(), 6)
        try:
            self.driver.set_network_connection(val)
            logger.info(f"{LogIcon.SUCCESS} 成功设置网络状态为: {network_status} ({val})")
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 设置网络状态失败: {e}")

    @allure.step("设置弱网状态 (网络不好)")
    def set_weak_network(self, enable: bool = True):
        """
        设置弱网状态模拟（网络不好状态）
        :param enable: True 启用弱网模式 (GPRS/限速)，False 恢复正常网络
        """
        if enable:
            logger.info(f"{LogIcon.ACTION} 启用弱网环境 (网络不好)")
            try:
                self.driver.set_network_speed("gprs")
            except Exception as e:
                logger.warning(f"{LogIcon.WARN} 底层环境不支持 set_network_speed，降级为切断网络流模拟: {e}")
                self.set_network_connection("none")
        else:
            logger.info(f"{LogIcon.ACTION} 恢复正常全网连接")
            try:
                self.driver.set_network_speed("full")
            except Exception:
                pass
            self.set_network_connection("all")

    @allure.step("清理从 UI 获取的文本")
    def clean_ui_text(self, data: Union[str, List[str]]) -> Union[str, List[str]]:
        """
        清理从 UI 获取的文本，去除 Appium 抓取时夹带的不可见控制字符/排版字符，保留正常文本和表情(Emoji)。
        支持处理单个字符串或字符串列表。
        :param data: 原始文本或文本列表 (例如: ['0131测试群1', '12\x12345'])
        :return: 清洗后的文本或列表 (例如: ['0131测试群1', '12345'])
        """
        # 如果传入的是列表，递归处理列表中的每一项
        if isinstance(data, list):
            return [self.clean_ui_text(item) for item in data]

        # 如果不是字符串（比如 None 或数字），直接原样返回
        if not isinstance(data, str):
            return data

        # 1. 清除 ASCII 控制字符 (如 \x00-\x1f, \x7f-\x9f)，但保留 \t, \n, \r
        # \x12 就是在这个范围内被干掉的
        cleaned_text = _ASCII_CONTROL_RE.sub('', data)

        # 2. 清除常见的 Unicode 零宽字符/排版控制字符 (这些经常在 Android UI 中引起乱码)
        cleaned_text = _UNICODE_CONTROL_RE.sub('', cleaned_text)

        # 3. 剥离可能存在的两端空白字符
        cleaned_text = cleaned_text.strip()
        return cleaned_text
    
    @allure.step("触发系统级截屏")
    def trigger_system_screenshot(self) -> bool:
        """
        触发系统级截屏
        """
        # 1. 优先尝试使用物理按键 Keycode 120 (Print Screen / SysRq) 触发系统截屏
        try:
            logger.info(f"{LogIcon.ACTION} 尝试发送系统级 Print Screen 按键触发截屏...")
            self.driver.press_keycode(120)
            time.sleep(1)
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 发送 Print Screen 键值被设备拒绝: {e}，将采用文件注入模拟方式")

        # 2. 模拟写入截图文件到标准目录，触发 App 监听的 FileObserver
        timestamp = int(time.time())
        phone_path = f"/sdcard/Pictures/Screenshots/screenshot_{timestamp}.png"
        
        logger.info(f"{LogIcon.CAMERA} 正在使用 Appium 原生 push_file 写入模拟截图文件...")
        try:
            # 获取当前屏幕的 base64 数据
            screenshot_b64 = self.driver.get_screenshot_as_base64()
            # 推送到设备标准截图目录
            self.driver.push_file(phone_path, screenshot_b64)
            logger.info(f"{LogIcon.SUCCESS} 成功模拟写入截图文件: {phone_path}")
            return True
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 模拟写入截图文件失败: {e}")
            return False
