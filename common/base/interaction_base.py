import time
from typing import Any, Optional, Union

import allure
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver import ActionChains, Keys
from selenium.webdriver.remote.webelement import WebElement

from common.base.gesture_base import GestureBase
from common.base.page_core import FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import LogIcon, logger
from locators.common.common_locator import CommonLocator
from locators.common.common_locator_ios import _CommonLocatorIos


class InteractionBase(GestureBase):
    """元素点击、输入框清空、文本输入、按键导航与软键盘管理基类。"""

    def click_element(self, element: WebElement, desc: str = "") -> None:
        """安全点击已定位的 WebElement。"""
        logger.info(f"{LogIcon.ACTION} 点击已定位元素{f': {desc}' if desc else ''}")
        self._fast_click_element(element)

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
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception:
                    pass
        element.click()

    @allure.step("点击元素: {locator}")
    def click(self, locator: Any, force_wait: bool = False, timeout: int | float = 2) -> None:
        """
        点击元素，支持通过 force_wait 切换等待条件以解决点击无效或遮挡问题。
        :param locator: 元素定位元组或 LazyLocator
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

    def resolve_native_harmony_input(self, ele: WebElement) -> WebElement:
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
            target_rect = self.get_element_rect(ele)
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
                rect = self.get_element_rect(cand)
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
        except FATAL_DRIVER_EXCEPTIONS:
            raise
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
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                return False
        if not val:
            return True
        try:
            placeholder = (ele.get_attribute("placeholderValue") or "").strip()
            if placeholder and val == placeholder:
                return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass
        return False

    def clear_input_element(
        self,
        ele: WebElement,
        force_select_all: bool = False,
        _harmony_resolved: bool = False,
    ) -> WebElement:
        """
        跨平台高效清空输入框内容：
        - Android / iOS：执行标准 ele.clear()；
        - HarmonyOS：先将 XPath 伪控件自动升级为原生 UiComponent（获取实时 getText，避免 XpathWidget 缓存不刷新），
          再统一首选“聚焦 + Ctrl+A 全选 + DEL”一键秒清（~0.3s）；
          仅当明文框复核仍有残留、或密文密码框（force_select_all=True，ArkUI 密文态屏蔽 Ctrl+A）时，
          才调用原生 UiComponent.clearText() 兜底确保不残留旧密码。
        :param ele: 已定位的输入框 WebElement
        :param force_select_all: 是否为密文密码框等无法通过 text 判空的场景
        :return: 清空所用的目标 WebElement（鸿蒙下为升级后的原生 UiComponent）
        """
        if self._platform_name != "harmonyos":
            ele.clear()
            setattr(ele, "_ios_cached_text", None)
            return ele

        target_ele = ele if _harmony_resolved else self.resolve_native_harmony_input(ele)
        is_native_component = str(getattr(target_ele, "id", "") or "").startswith("Component_")

        # 1. 普通明文框先实时判空短路：本身无内容时零耗时直接放行
        if not force_select_all:
            try:
                if not self.read_element_attr(target_ele, "text").strip():
                    return target_ele
            except FATAL_DRIVER_EXCEPTIONS:
                raise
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
                        return target_ele
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception:
                    pass
        except FATAL_DRIVER_EXCEPTIONS:
            raise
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
            return target_ele

        # 极端兜底：元素未能升级为原生 UiComponent 且为密文框（XpathWidget.clearText 在密文框 text.length=0 不生效）
        if force_select_all:
            self.driver.execute_script("mobile: pressKey", {"keycode": 2082})
            for _ in range(24):
                self.driver.execute_script("mobile: pressKey", {"keycode": 2055})
            return target_ele
        target_ele.clear()
        return target_ele

    def _type_text_to_element(self, target_el: WebElement, content: str) -> None:
        """向目标元素写入文本，统一兼容 iOS 长文本 20 字分片防截断并自动失效文本缓存。"""
        if self._platform_name == "ios" and len(content) > 20:
            # iOS XCTest 单次 typeText 超过 30 字符易被静默截断丢尾，按 20 字分片追加输入（WDA shouldClear=NO）
            for start in range(0, len(content), 20):
                target_el.send_keys(content[start : start + 20])
        else:
            target_el.send_keys(content)
        setattr(target_el, "_ios_cached_text", None)

    def send_keys_to_element(
        self,
        ele: WebElement,
        text: str,
        clear: bool = False,
        force_select_all: bool = False,
        refresh_locator: Any = None,
        refresh_timeout: int | float = 2,
    ) -> None:
        """
        向已定位的输入框 WebElement 安全输入文本（三端统一入口）：
        - 自动处理鸿蒙原生 UiComponent 升级；
        - 按需执行跨平台安全清空（iOS 自动判空短路、可选重定位防失效句柄及吞字重焦补发）；
        - iOS 超长文本自动分片防截断，并自动失效 _ios_cached_text 缓存。
        """
        if self._platform_name == "harmonyos":
            ele = self.resolve_native_harmony_input(ele)
        did_clear_ios = False
        if clear:
            if self._platform_name == "ios":
                if force_select_all or not self._is_ios_input_empty(ele):
                    self.clear_input_element(ele, force_select_all=force_select_all)
                    did_clear_ios = True
            else:
                ele = self.clear_input_element(
                    ele,
                    force_select_all=force_select_all,
                    _harmony_resolved=(self._platform_name == "harmonyos"),
                )
        if text:
            if did_clear_ios:
                if refresh_locator is not None:
                    # iOS WDA 在 waitForIdleTimeout=0 下 clear() 返回时，退格队列与键盘/输入栏重排动画可能尚未稳定，
                    # 直接复用清空前旧句柄发 value 易被静默吞字；短暂稳定后重新定位再输入。
                    time.sleep(0.25)
                    refreshed = self.find_element(refresh_locator, timeout=refresh_timeout, raise_exception=False)
                    if refreshed is not None:
                        ele = refreshed
                else:
                    time.sleep(0.2)
            self._type_text_to_element(ele, text)
            if did_clear_ios and text.strip() and self._is_ios_input_empty(ele):
                logger.warning(f"{LogIcon.WARN} [ios] 清空后首次输入未生效，重新聚焦输入框并补发输入")
                self._fast_click_element(ele)
                time.sleep(0.15)
                self._type_text_to_element(ele, text)
        logger.info(f"{LogIcon.ACTION} 输入消息: {text}")

    @allure.step("input -> 输入文本: {text}")
    def send_keys(
        self,
        locator: Any,
        text: str,
        clear: bool = True,
        append: bool = False,
        timeout: int | float = 2,
        force_select_all: bool = False,
    ) -> None:
        """
        向指定元素输入文本。
        :param locator: 元素定位器元组或 LazyLocator
        :param text: 输入文本内容
        :param clear: 是否在输入前清空已有内容（默认 True）
        :param append: 是否在末尾以无损模式追加（默认 False；Android 采用系统剪贴板注入以规避 UiAutomator2 自动清空，HarmonyOS 直接跳过清空追加注入）
        :param timeout: 元素查找超时时间（秒）
        :param force_select_all: 清空时是否强制跳过判空直接清空（密文密码框建议为 True）
        """
        if append and self._platform_name == "android" and hasattr(self.driver, "set_clipboard_text"):
            ele = self.find_element(locator, timeout=timeout)
            if not ele:
                logger.warning(f"{LogIcon.WARN} 未找到元素: {locator}")
                raise NoSuchElementException(f"未找到元素: {locator}")
            if self.read_element_attr(ele, "focused").lower() != "true":
                self._fast_click_element(ele)
                time.sleep(0.1)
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
        self.send_keys_to_element(
            ele,
            text,
            clear=(clear and not append),
            force_select_all=force_select_all,
            refresh_locator=locator,
            refresh_timeout=timeout,
        )

    @allure.step("input -> W3C ActionChains 物理键盘事件流输入: {text}")
    def send_keys_by_actions(
        self,
        target: Union[tuple, WebElement, Any],
        text: str,
        clear: bool = True,
        timeout: int | float = 10,
    ) -> bool:
        """
        使用 W3C ActionChains 事件链模拟真实物理键盘按键输入流。
        能 100% 触发 App 前端的 KeyListener、InputFilter 和 TextWatcher 拦截器。
        :param target: 元素定位元组 / LazyLocator 或已定位的 WebElement 对象
        :param text: 待输入的文本内容
        :param clear: 是否在输入前先清空已有内容
        :param timeout: 元素查找超时时间
        :return: 输入成功返回 True，未找到元素抛出 NoSuchElementException
        """
        ele = target if isinstance(target, WebElement) else self.find_element(target, timeout=timeout)
        if not ele:
            logger.error(f"{LogIcon.FAIL} 物理按键输入失败，未找到元素: {target}")
            raise NoSuchElementException(f"无法输入，元素未找到: {target}")
        if clear:
            ele = self.clear_input_element(ele)
        ActionChains(self.driver).click(ele).send_keys(text).perform()
        setattr(ele, "_ios_cached_text", None)
        logger.info(f"{LogIcon.ACTION} ActionChains 物理键盘按键输入成功: {text}")
        return True

    @allure.step("input -> 极速内存注入文本: {text}")
    def fast_send_keys(self, locator: Any, text: str) -> None:
        """
        利用驱动底层极速接口直接覆盖写入文本，绕过输入法逐字模拟按键：
        - HarmonyOS / iOS: 复用 send_keys_to_element(clear=True)（空框 0 开销短路，非空安全清空后整串/分片注入）；
        - Android: 走 UiAutomator2 底层 replaceElementValue 接口直接内存替换注入。
        """
        ele = self.find_element(locator)
        if not ele:
            logger.warning(f"{LogIcon.WARN} 未找到元素: {locator}")
            raise NoSuchElementException(f"未找到元素: {locator}")
        if self._platform_name in ("harmonyos", "ios"):
            self.send_keys_to_element(ele, text, clear=True)
            return
        element_id = getattr(ele, "id", None) or getattr(ele, "_id", "")
        self.driver.execute_script("mobile: replaceElementValue", {"elementId": element_id, "text": text})
        logger.info(f"{LogIcon.ACTION} 极速注入文本成功: {text}")

    @allure.step("侧边内滑返回")
    def swipe_back(self, side: str = "left", timeout: float = 0.2, y_ratio: float = 0.5) -> None:
        """
        执行系统边缘向内滑动返回手势（支持鸿蒙 NEXT / Android 左右两侧内滑，iOS 仅支持左缘右滑）。
        :param side: 起始边缘方向，可选 'left'（左缘右滑）或 'right'（右缘左滑）
        :param timeout: 手势完成后的短暂过渡等待（秒）
        :param y_ratio: 滑动纵坐标占屏高比例（默认 0.5，自动钳制在 0.2~0.8 避开状态栏与底部条）
        """
        if side not in ("left", "right"):
            raise ValueError(f"不支持的侧滑返回方向: {side!r}，可选值为 'left' / 'right'")

        actual_side = "left" if self._platform_name == "ios" else side
        size = self.get_window_size_cached()
        default_w, default_h = (1224, 2776) if self._platform_name == "harmonyos" else (390, 844)
        w = int(size.get("width", default_w))
        h = int(size.get("height", default_h))
        y = int(h * max(0.2, min(0.8, float(y_ratio))))

        if actual_side == "left":
            start_x = 2 if self._platform_name == "harmonyos" else 4
            end_x = int(w * (0.35 if self._platform_name == "harmonyos" else 0.75))
            duration = 200 if self._platform_name == "harmonyos" else 220
            direction_desc = "左缘右滑"
        else:
            start_x = max(0, w - 2)
            end_x = int(w * 0.65)
            duration = 200
            direction_desc = "右缘左滑"

        self.swipe(start_x, y, end_x, y, duration=duration, toptime=10)
        logger.info(
            f"{LogIcon.ACTION} [{self._platform_name}] 已执行{direction_desc}返回手势: "
            f"({start_x}, {y}) -> ({end_x}, {y})"
        )
        if timeout > 0:
            time.sleep(timeout)

    def _find_ios_top_back_button(self, timeout: float = 0.25) -> Optional[WebElement]:
        """
        iOS 顶部返回按钮分级探测：
        1. 优先走 IOS_PREDICATE（具名返回键，覆盖聊天页/自定义顶栏，~0.5s）；
        2. 其次走 IOS_CLASS_CHAIN（原生 NavigationBar 首按钮，覆盖我的收藏/群管理/设置页，~0.5s）；
        3. 均未命中再回退全树 XPath（覆盖无名自定义顶栏），避免常规页面每次返回耗费 6~10s XML 序列化。
        """
        fast_timeout = min(0.15, max(0.05, float(timeout)))
        for fast_loc in (_CommonLocatorIos.IOS_FAST_BACK_NAMED, _CommonLocatorIos.IOS_FAST_BACK_NAVBAR):
            btn = self.find_element(
                fast_loc,
                condition="visibility",
                timeout=fast_timeout,
                raise_exception=False,
                expect_missing=True,
            )
            if btn is not None:
                return btn
        return self.find_element(
            CommonLocator.TOP_IV_BACK_BTN,
            condition="visibility",
            timeout=timeout,
            raise_exception=False,
            expect_missing=True,
        )

    @allure.step("智能UI安全返回")
    def back(self, prefer_ui: bool = True, timeout: float = 0.3) -> None:
        """
        三端统一智能安全返回（以应用 UI 导航栈为核心，兼容 Android / iOS / HarmonyOS）：
        1. 软键盘抑制：检测到软键盘打开时先行尝试收起，防止遮挡页面控件或鸿蒙 driver.back() 仅收起键盘；
        2. UI 按钮精准回退（prefer_ui=True）：极速定位顶部左上角返回按钮点击回退，规避 iOS driver.back() 失效问题；
        3. 系统返回兜底：未命中 UI 返回按钮时执行 driver.back()；iOS 走左缘右滑手势，鸿蒙系统返回异常时回落右缘左滑兜底。
        """
        # 1. 软键盘若开启则先轻量收起（仅 Android 支持标准 is_keyboard_shown；鸿蒙在未命中顶部 UI 返回、即将调用 driver.back() 前再按需收起，避免常规 UI 返回额外触发 hidumper）
        if self._platform_name == "android":
            try:
                if hasattr(self.driver, "is_keyboard_shown") and self.driver.is_keyboard_shown():
                    self.driver.hide_keyboard()
                    time.sleep(0.15)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass

        # 2. UI 顶部返回按钮优先回退（iOS / 鸿蒙尤须优先走页面导航栈）
        if prefer_ui:
            try:
                probe_timeout = min(0.4, max(0.2, float(timeout)))
                if self._platform_name == "ios":
                    back_btn = self._find_ios_top_back_button(timeout=probe_timeout)
                else:
                    back_btn = self.find_element(
                        CommonLocator.TOP_IV_BACK_BTN,
                        condition="visibility",
                        timeout=probe_timeout,
                        raise_exception=False,
                        expect_missing=True,
                    )
                if back_btn is not None:
                    self._fast_click_element(back_btn)
                    logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 通过顶部 UI 返回按钮安全回退")
                    if timeout > 0:
                        time.sleep(timeout)
                    return
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as ui_err:
                logger.debug(f"{LogIcon.WARN} 顶部 UI 返回按钮探测异常，回落系统返回: {ui_err}")

        # 3. 系统返回兜底（iOS 无物理返回键，且 XCUITest driver.back() 找不到原生 NavigationBar 时会静默返回不抛异常，直接走 W3C 左缘右滑手势）
        if self._platform_name == "ios":
            try:
                # 使用 W3C 零长按滑动（mobile: dragFromToForDuration 的 duration 为起点长按秒数且要求 >=0.5s，不适合边缘侧滑返回）
                self.swipe_back(side="left", timeout=timeout)
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as swipe_err:
                logger.warning(f"{LogIcon.WARN} [ios] 左缘右滑兜底返回失败: {swipe_err}")
            return

        # 鸿蒙走系统 driver.back() 前先按需收起软键盘，防止首次 back 仅收起键盘而非退出页面
        if self._platform_name == "harmonyos":
            self.hide_keyboard_robust(max_retries=1)

        try:
            self.driver.back()
            logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 执行系统返回 driver.back()")
            if timeout > 0:
                time.sleep(timeout)
            return
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 系统返回未响应或执行失败: {e}")
            if self._platform_name == "harmonyos":
                try:
                    # 右缘左滑避开 IM 左侧侧滑抽屉，作为鸿蒙系统返回异常时的最后兜底
                    self.swipe_back(side="right", timeout=timeout)
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as swipe_err:
                    logger.warning(f"{LogIcon.WARN} [harmonyos] 侧边内滑兜底返回失败: {swipe_err}")

    @allure.step("按键操作: 触发物理/软键盘按键")
    def press_keycode(self, keycode: int = 66, input_locator: Any = None) -> bool:
        """
        [通用动作] 模拟发送物理/软键盘 Keycode 按键 (默认 66 为 ENTER/SEARCH 键，4 为 BACK 返回键)。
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

            if self._platform_name == "harmonyos" and keycode in (66, 84, 67):
                hos_keycode = 2055 if keycode == 67 else 2054
                try:
                    self.driver.execute_script("mobile: pressKey", {"keycode": hos_keycode})
                    logger.info(f"{LogIcon.ACTION} [harmonyos] 通过 mobile: pressKey({hos_keycode}) 触发按键 (Android keycode={keycode})")
                    return True
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as hos_err:
                    logger.debug(f"{LogIcon.WARN} [harmonyos] 原生按键异常，回落输入控件按键: {hos_err}")

            # 方式 C: 通用输入控件语义键回落（仅映射回车/搜索与退格，杜绝未知 keycode 误发回车）
            if input_locator is not None and keycode in (66, 84, 67):
                fallback_key = Keys.BACKSPACE if keycode == 67 else Keys.ENTER
                logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 使用 send_keys 触发按键 (keycode={keycode})")
                self.send_keys(input_locator, fallback_key, clear=False)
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
            except FATAL_DRIVER_EXCEPTIONS:
                raise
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
                logger.info(
                    f"{LogIcon.ACTION} 软键盘仍处于打开状态，启用 KEYCODE_BACK (Keycode 4) 执行第 {retries + 1} 次系统收起..."
                )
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
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 收起软键盘异常: {e}")
            return False

