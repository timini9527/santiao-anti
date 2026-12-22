import re
import time
from typing import List, Union

import allure
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from common.base.element_base import ElementBase
from common.base.page_core import FATAL_DRIVER_EXCEPTIONS
from core.locator_manager import LocatorPlatformManager
from core.logger_utils import LogIcon, logger
from locators.common.common_locator import CommonLocator


# 预编译文本清理正则，避免在频繁调用的 clean_ui_text 中重复编译，提升性能
_ASCII_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]")
_UNICODE_CONTROL_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufffc\ufffd]")


class DeviceBase(ElementBase):
    """Toast 双通道识别、剪贴板、网络模拟、系统截屏与 UI 文本清洗基类。"""

    @allure.step("获取当前屏幕匹配所有 Toast 弹窗内容")
    def get_toast(
        self,
        expected_toast: str = "",
        timeout: float = 3.0,
        enable_ocr_fallback: bool = False,
    ) -> Union[str, bool]:
        """
        获取当前屏幕上显示的任意 Toast 文本的内容（严格遵守全局 timeout 预算，可选开启 OCR 兜底）。
        :param expected_toast: 期望的 Toast 内容。为空时返回捕获到的文本字符串；不为空时返回布尔值(True/False)。
        :param timeout: 总超时时间（秒）
        :param enable_ocr_fallback: 是否在 XML 超时未命中后执行一次全屏 OCR 兜底扫描，默认 False（Toast 存活窗口短，超时后 OCR 基本必扑空且存在误匹配风险）
        """
        if hasattr(expected_toast, "for_platform"):
            expected_toast = expected_toast.for_platform(self._platform_name)

        LocatorPlatformManager.set_thread_platform(self._platform_name)
        locator = self._resolve_locator(CommonLocator.TOAST_MSG)
        logger.info(f"{LogIcon.WAIT} 开始监听提示框 (期望值: '{expected_toast}', 超时: {timeout}s)")

        deadline = time.time() + max(float(timeout), 0.0)

        # 0. iOS / 鸿蒙极速原生通道：指定期望文案时优先走各端原生直查定位器（IOS_PREDICATE / HosBy），
        #    规避慢速整树 XPath 或无图标胶囊 Toast 失配导致耗尽超时、错过 Toast 存活窗口；
        #    仅在总超时 > 1.0s 时预留 0.5s 给通用通道，若单次请求已耗尽全局 deadline 则直接终止不再补跑慢速 XPath
        use_fast_native = self._platform_name in ("harmonyos", "ios") and bool(expected_toast)
        if use_fast_native:
            fast_locator = self._resolve_locator(CommonLocator.get_dynamic_toast_msg(expected_toast))
            fast_end = deadline - 0.5 if timeout > 1.0 else deadline
            while time.time() < fast_end:
                try:
                    elems = self.driver.find_elements(*fast_locator)
                    if elems:
                        logger.info(
                            f"{LogIcon.SUCCESS} basePage-get_toast [{self._platform_name}] 原生通道捕获预期提示框: {expected_toast}"
                        )
                        return True
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception:
                    pass
                if time.time() >= fast_end:
                    break
                time.sleep(0.1)

        # 1. 通用通道：严格受全局 deadline 约束的 XML 定位器快速轮询探测
        while time.time() < deadline:
            remaining = deadline - time.time()
            if remaining <= 0:
                break
            try:
                element = WebDriverWait(self.driver, min(0.4, remaining), 0.05).until(
                    EC.presence_of_element_located(locator)
                )
                try:
                    toast_text = self.read_element_attr(element, "text")
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception:
                    toast_text = ""

                if toast_text:
                    if expected_toast:
                        if expected_toast in toast_text:
                            logger.info(f"{LogIcon.SUCCESS} basePage-get_toast XML 成功捕获预期提示框: {toast_text}")
                            return True
                        else:
                            logger.debug(
                                f"{LogIcon.FIND} XML 捕获到无关提示框: {toast_text}，继续监听期望值: '{expected_toast}'"
                            )
                    else:
                        logger.info(f"{LogIcon.SUCCESS} basePage-get_toast XML 成功捕获提示框: {toast_text}")
                        return toast_text
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            if time.time() >= deadline:
                break
            time.sleep(0.05)

        # 2. 可选兜底通道：仅当调用方显式开启 enable_ocr_fallback=True 时执行一次 OCR 降级扫描
        if expected_toast and enable_ocr_fallback:
            from utils.cv_recognition.ocr_utils import OcrUtils

            logger.info(f"{LogIcon.WAIT} XML 快速探测结束，未匹配到目标，开始执行 OCR 兜底扫描...")
            try:
                ocr = OcrUtils(self.driver, base_page=self)
                ocr_list = ocr.get_all_text()
                # 优化点：避免全局文本无间隔拼接引发误判，改为遍历每一行进行匹配
                if any(expected_toast in text for text in ocr_list):
                    logger.info(f"{LogIcon.SUCCESS} basePage-get_toast OCR 成功匹配到屏幕提示文字: '{expected_toast}'")
                    return True
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.debug(f"{LogIcon.WARN} OCR 提示框扫描异常: {e}")

        channel_desc = "(XML和OCR通道均未命中)" if (expected_toast and enable_ocr_fallback) else "(原生/XML通道未命中)"
        logger.warning(f"{LogIcon.WARN} basePage-get_toast 未能捕获到预期【{expected_toast}】的提示框 {channel_desc}")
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
    def verify_toast_exist(
        self,
        expected_toast: str,
        timeout: float = 3.0,
        enable_ocr_fallback: bool = False,
    ) -> bool:
        """
        在指定时间内校验是否存在包含指定期望文本的 Toast 弹窗（确保仅返回 bool）。
        :param expected_toast: 期望的 Toast 文本内容
        :param timeout: 超时时间（秒）
        :param enable_ocr_fallback: 是否在 XML 超时后执行 OCR 兜底扫描，默认 False
        :return: 存在且匹配返回 True，超时未命中返回 False
        """
        if not expected_toast:
            return False
        res = self.get_toast(
            expected_toast=expected_toast,
            timeout=timeout,
            enable_ocr_fallback=enable_ocr_fallback,
        )
        return bool(res)

    @allure.step("读取手机剪贴板内容")
    def paste_clipboard_text(self) -> str:
        """读取手机剪贴板内容 (Appium 原生支持)。"""
        clipboard_text = self.driver.get_clipboard_text()
        logger.info(f"{LogIcon.SUCCESS} 剪贴板读取成功: {clipboard_text}")
        return clipboard_text

    @allure.step("设置网络状态")
    def set_network_connection(self, network_status: str) -> None:
        """
        设置网络状态。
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
            "online": 6,
        }
        val = status_map.get(network_status.lower(), 6)
        try:
            self.driver.set_network_connection(val)
            logger.info(f"{LogIcon.SUCCESS} 成功设置网络状态为: {network_status} ({val})")
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 设置网络状态失败: {e}")

    @allure.step("设置弱网状态 (网络不好)")
    def set_weak_network(self, enable: bool = True) -> None:
        """
        设置弱网状态模拟（网络不好状态）。
        :param enable: True 启用弱网模式 (GPRS/限速)，False 恢复正常网络
        """
        if enable:
            logger.info(f"{LogIcon.ACTION} 启用弱网环境 (网络不好)")
            try:
                self.driver.set_network_speed("gprs")
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.warning(f"{LogIcon.WARN} 底层环境不支持 set_network_speed，降级为切断网络流模拟: {e}")
                self.set_network_connection("none")
        else:
            logger.info(f"{LogIcon.ACTION} 恢复正常全网连接")
            try:
                self.driver.set_network_speed("full")
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            self.set_network_connection("all")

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
        cleaned_text = _ASCII_CONTROL_RE.sub("", data)

        # 2. 清除常见的 Unicode 零宽字符/排版控制字符 (这些经常在 Android UI 中引起乱码)
        cleaned_text = _UNICODE_CONTROL_RE.sub("", cleaned_text)

        # 3. 剥离可能存在的两端空白字符
        cleaned_text = cleaned_text.strip()
        return cleaned_text

    @allure.step("触发系统级截屏")
    def trigger_system_screenshot(self) -> bool:
        """触发系统级截屏。"""
        # 1. 优先尝试使用物理按键 Keycode 120 (Print Screen / SysRq) 触发系统截屏
        try:
            logger.info(f"{LogIcon.ACTION} 尝试发送系统级 Print Screen 按键触发截屏...")
            self.driver.press_keycode(120)
            time.sleep(1)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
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
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 模拟写入截图文件失败: {e}")
            return False

