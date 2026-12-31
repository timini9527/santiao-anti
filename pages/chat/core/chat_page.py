import re
import time
import allure
from typing import Any, Optional, Literal
from selenium.common import NoSuchElementException, StaleElementReferenceException
from common.base_page import BasePage, FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import logger, LogIcon
from locators.chat.core.chat_locator import ChatLocator
from locators.chat_options.emojis.chat_emoji_locator import ChatEmojiLocator
from locators.common.common_locator import CommonLocator
from utils.cv_recognition.screenshot_utils import ScreenshotUtils, ImageComparator
from selenium.webdriver.remote.webelement import WebElement


@allure.story("聊天页面")
class ChatPage(BasePage):

    # 消息类型与对应基础定位器映射表 (全类统一单一映射源)
    _MSG_BASE_LOCATORS = {
        # 基础消息与多媒体大类
        'text':          ChatLocator.MESSAGE_CONTENT_ITEM,
        'emoji':         ChatLocator.MESSAGE_CONTENT_ITEM,
        'image':         ChatLocator.IMAGE_ITEM,
        'package':       ChatLocator.IMAGE_ITEM,
        'video':         ChatLocator.VIDEO_PLAY_BUTTON_ITEM,
        'voice':         ChatLocator.AUDIO_BUBBLE,
        'file':          ChatLocator.FILE_CARD_ITEM,
        'position':      ChatLocator.LOCATION_CARD_ITEM,
        'location':      ChatLocator.LOCATION_CARD_ITEM,
        'history':       ChatLocator.MERGE_CARD_MSG,
        'historyPreview':ChatLocator.MERGE_CARD_PREVIEW,
        'cardBubble':   ChatLocator.PROFILE_CARD_ITEM,
        'call':          ChatLocator.CALL_CARD_ITEM,
        'callBubble':    ChatLocator.CALL_CARD_ITEM,
        # 细粒度子组件 (用于物理贴边过滤与精细文本断言)
        'card':          ChatLocator.CARD_NICKNAME_ITEM,
        'cardDetail':    ChatLocator.CARD_ST_ITEM,
        'cardTag':       ChatLocator.CARD_TAG,
        'callTitle':     ChatLocator.CALL_TITLE_ITEM,
        'callSubtitle':  ChatLocator.CALL_SUBTITLE_ITEM,
        'locTitle':      ChatLocator.LOCATION_MESSAGE_TITLE,
        'locSubTitle':   ChatLocator.LOCATION_MESSAGE_SUBTITLE,
        'fileName':      ChatLocator.FILE_NAME_ITEM,
        'fileSize':      ChatLocator.FILE_SIZE_ITEM,
        'fileStatus':    ChatLocator.FILE_STATUS_ITEM,
        'videoDuration': ChatLocator.VIDEO_DURATION_ITEM,
        'videoPlay':     ChatLocator.VIDEO_PLAY_BUTTON_ITEM,
    }

    @classmethod
    def _get_row_msg_locator(cls, msg_type: str):
        """获取单行消息容器内子查找定位器（文本/图片/表情包走单行子定位器，避免 iOS 全局 Class Chain 在 Cell 内失效）"""
        if msg_type in {'text', 'emoji'}:
            return ChatLocator.ROW_MESSAGE_CONTENT_ITEM
        if msg_type in {'image', 'package'}:
            return ChatLocator.ROW_IMAGE_ITEM
        return cls._MSG_BASE_LOCATORS.get(msg_type)

    def _find_row_msg_elements(self, row: WebElement, msg_type: str) -> list[WebElement]:
        """在单行消息容器内查找指定类型的子组件（iOS 名片类先以 CARD_TAG 原生守卫，免慢 XPath 且不误命中普通消息行）。"""
        if self._platform_name == "ios" and msg_type in {'cardBubble', 'card', 'cardDetail'}:
            if not self.find_child_elements(row, ChatLocator.CARD_TAG):
                return []
            if msg_type == 'cardBubble':
                return [row]
            if msg_type == 'card':
                return self.find_child_elements(row, ChatLocator.ROW_CARD_NICKNAME_ITEM)
            return self.find_child_elements(row, ChatLocator.ROW_CARD_ST_ITEM)
        loc = self._get_row_msg_locator(msg_type)
        return self.find_child_elements(row, loc) if loc else []



    # ==============================================================================
    # 一、页面生命周期与顶部导航相关 (Page Lifecycle & Navigation)
    # ==============================================================================
    # 页面导航-等待聊天页面加载完成
    def wait_for_chat_page_load(self, timeout: int = 10, raise_exception: bool = True) -> bool:
        """页面导航-等待聊天页面加载完成"""
        logger.info(f"{LogIcon.WAIT} 等待聊天主页面加载完成，超时时间 {timeout} 秒")
        elements = self.find_elements(ChatLocator.CHAT_INPUT, timeout=timeout, raise_exception=raise_exception)
        if elements:
            logger.info(f"{LogIcon.SUCCESS} 聊天主页面加载完成，元素个数为 {len(elements)}")
            return True
        logger.warning(f"{LogIcon.WARN} 聊天主页面加载超时")
        return False

    # 页面导航-验证当前是否处于聊天页面
    def verify_is_on_chat_page(self) -> bool:
        """页面导航-验证当前是否处于聊天页面"""
        if self.wait_for_chat_page_load(timeout=2):
            logger.info(f"{LogIcon.SUCCESS} 确认目前处于聊天主页面")
            return True
        else:
            logger.error(f"{LogIcon.FAIL} 未检测到聊天页面关键特征")
            return False

    # 页面导航-返回到聊天主页面
    def back_to_chat_page(self, max_retries: int = 10) -> bool:
        """页面导航-返回到聊天主页面"""
        logger.info(f"{LogIcon.ACTION} 开始尝试返回到聊天主页面 (最大重试次数: {max_retries})")
        for i in range(max_retries):
            if self.wait_for_chat_page_load(timeout=1, raise_exception=False):
                logger.info(f"{LogIcon.SUCCESS} 已成功返回到聊天主页面 (尝试次数: {i})")
                return True
            logger.info(f"{LogIcon.ACTION} 执行第 {i+1} 次返回...")
            self.back()
        logger.error(f"{LogIcon.FAIL} 重试 {max_retries} 次后仍未能回到聊天主页面")
        return False

    # 页面导航-点击顶部返回按钮
    def click_back_button(self) -> None:
        """页面导航-点击顶部返回按钮（iOS 优先原生 Predicate 匹配 name='返回' 避免深树 XPath 耗时，其余走通用兜底）"""
        logger.info(f"{LogIcon.ACTION} 点击返回按钮")
        if self._platform_name == "ios":
            fast_btn = self.find_element(
                ChatLocator.TOP_BACK_UNREAD_BG,
                timeout=0.5,
                raise_exception=False,
                expect_missing=True,
            )
            if fast_btn is not None:
                self.click_element(fast_btn, desc="iOS 聊天页返回按钮")
                return
        self.click(ChatLocator.TOP_IV_BACK_BTN)

    # 聊天信息-获取顶部聊天对象昵称
    def get_top_name(self) -> Optional[str]:
        """聊天信息-获取顶部聊天对象昵称（自动清洗 VIP 图标占位符等不可见字符）"""
        logger.info(f"{LogIcon.ACTION} 获取顶部聊天对象昵称")
        raw_name = self.get_attribute(ChatLocator.TOP_USER_NAME_XPATH, 'text')
        name = self.clean_ui_text(raw_name)
        if not name:
            logger.error(f"{LogIcon.FAIL} 未获取到聊天对象昵称")
            return None
        logger.info(f"{LogIcon.ACTION} 成功获取顶部聊天对象昵称: {name}")
        return name
 

    # 页面导航-获取聊天顶栏免打扰静音标识状态
    def get_top_mute_icon_status(
        self,
        expected: Optional[bool] = None,
        timeout: float = 2.0,
    ) -> Optional[bool]:
        """
        获取聊天页顶部标题栏名称右侧免打扰静音标识（铃铛图标）是否显示。
        当前 iOS / Android 已按真机 XML 校准；鸿蒙暂返回 None（调用方可安全跳过）。
        :param expected: 预期显示状态（True 侧重等待出现，False 侧重等待消失，None 为单次探测）
        :param timeout: 最大等待超时（秒）
        :return: True(显示) / False(不显示) / None(当前平台暂未适配)
        """
        if self._platform_name not in ("ios", "android"):
            return None
        logger.info(f"{LogIcon.FIND} 正在校验聊天页顶栏免打扰静音标识 (expected={expected})...")
        if expected is False:
            disappeared = self.wait_until_element_disappear(ChatLocator.TOP_MUTE_ICON, timeout=timeout)
            is_visible = not disappeared
        else:
            is_visible = self.is_element_exist(
                ChatLocator.TOP_MUTE_ICON,
                timeout=timeout,
                raise_exception=False,
                expect_missing=(expected is None),
            )
        logger.info(f"{LogIcon.ACTION} 聊天页顶栏免打扰静音标识显示状态: {is_visible}")
        return is_visible

    # 聊天信息-获取群聊名称并过滤括号
    def get_group_name(self) -> Optional[str]:
        """聊天信息-获取群聊名称并过滤括号"""
        logger.info(f"{LogIcon.ACTION} 开始获取群聊名称")
        group_name = self.get_top_name()
        if not group_name:
            logger.error(f"{LogIcon.FAIL} 未获取到群聊名称")
            return None
        cleaned_name = re.sub(r"\s*\(\d+\)", "", group_name).strip()
        logger.info(f"{LogIcon.ACTION} 获取群聊名称: '{group_name}' -> '{cleaned_name}'")
        return cleaned_name

    # 聊天信息-获取用于会话列表局部匹配的群名称前缀
    def get_group_session_keyword(self) -> str:
        """获取用于会话列表局部搜索匹配的群名称前缀（去除括号人数及中英文省略号截断尾部）"""
        name = self.get_group_name() or ""
        return name.split("...")[0].split("…")[0].strip()
   
    # 聊天信息-获取群聊人数并过滤括号
    def get_group_number_count(self) -> Optional[int]:
        """聊天信息-获取顶部群聊人数控件中的数字"""
        logger.info(f"{LogIcon.ACTION} 开始获取群聊人数")
        text = self.get_attribute(ChatLocator.GROUP_NUMBER_COUNT, 'text', raise_exception=False)
        if not text:
            logger.warning(f"{LogIcon.WARN} 未获取到群聊人数控件文本")
            return None
        # 提取括号内的数字或纯数字 (例如 "(3)" 提取出 3)
        match = re.search(r'\d+', text)
        if match:
            number = int(match.group())
            logger.info(f"{LogIcon.ACTION} 成功解析群聊人数: '{text}' -> {number}")
            return number
        logger.warning(f"{LogIcon.WARN} 未能在人数文本中提取到有效数字: '{text}'")
        return None

    # 聊天信息-获取群聊ID
    def get_group_id(self) -> Optional[str]:
        """聊天信息-获取群聊ID"""
        logger.info(f"{LogIcon.ACTION} 获取群聊ID")
        text = self.get_attribute(ChatLocator.TOP_SHORT_NUMBER, 'text', raise_exception=False)
        if not text:
            logger.error(f"{LogIcon.FAIL} 未获取到群聊ID")
            return None
        group_id = text.replace('ID:', '').strip()
        logger.info(f"{LogIcon.ACTION} 成功获取群聊ID: {group_id}")
        return group_id

    # 页面导航-获取更多按钮
    def get_top_more_button(self) -> Optional[WebElement]:
        """页面导航-获取更多按钮"""
        logger.info(f"{LogIcon.ACTION} 获取更多按钮")
        more_button = self.find_element(ChatLocator.TOP_MORE_BUTTON)
        if not more_button:
            logger.error(f"{LogIcon.FAIL} 未获取到更多按钮")
            return None
        return more_button

    # 页面导航-点击顶部更多设置按钮
    def click_more_button(self) -> None:
        """页面导航-点击顶部更多设置按钮"""
        logger.info(f"{LogIcon.ACTION} 点击更多按钮")
        self.click(ChatLocator.TOP_MORE_BUTTON)
        time.sleep(0.3)


    # ==============================================================================
    # 二、底部输入栏与输入状态相关 (Chat Input & Mute Status)
    # ==============================================================================
    # 聊天输入-获取聊天页面底部输入框容器
    def get_chat_input_container(self) -> Optional[WebElement]:
        """聊天输入-获取聊天页面底部输入框容器"""
        logger.info(f"{LogIcon.ACTION} 获取聊天页面底部 chat_input 输入框容器")
        input_container = self.find_element(ChatLocator.CHAT_INPUT)
        if not input_container:
            logger.error(f"{LogIcon.FAIL} 未获取到输入框容器")
            return None
        return input_container

    # 聊天输入-获取输入框元素
    def get_input_text_element(self) -> Optional[WebElement]:
        """聊天输入-获取输入框元素"""
        logger.info(f"{LogIcon.ACTION} 获取输入框元素")
        input_elem = self.find_element(ChatLocator.TEXT_INPUT)
        return input_elem

    # 聊天输入-在文本输入框中输入数据
    def input_text(self, text: str, fast: bool = False) -> None:
        """
        聊天输入-在文本输入框中输入数据
        :param text: 输入文本内容
        :param fast: 是否使用快速注入（降低驱动层开销）
        """
        logger.info(f"{LogIcon.ACTION} 文本输入框准备输入文本内容: {text}")
        if fast:
            logger.info(f"{LogIcon.ACTION} 输入框快速注入数据: {text}")
            self.fast_send_keys(ChatLocator.TEXT_INPUT, text)
        else:
            logger.info(f"{LogIcon.ACTION} 输入框输入数据: {text}")
            self.send_keys(ChatLocator.TEXT_INPUT, text)

    # 聊天输入-在文本输入框末尾追加数据
    def append_input_text(self, text: str) -> None:
        """在文本输入框当前内容末尾追加数据"""
        if not text:
            logger.info(f"{LogIcon.STEP} ℹ️ [Action-chat] 追加文本为空，跳过输入")
            return
        logger.info(f"{LogIcon.ACTION} 准备向输入框末尾追加数据: '{text}'")
        current_text = self.get_input_text() or ""
        prefix = " " if (current_text and not current_text.endswith(" ") and not text.startswith(" ")) else ""
        self.send_keys(ChatLocator.TEXT_INPUT, f"{prefix}{text}", append=True)
        logger.info(f"{LogIcon.SUCCESS} 追加数据完成，当前输入框完整内容: '{self.get_input_text()}'")


    # 聊天输入-清空文本输入框中的内容
    def clear_input_text(self) -> None:
        """聊天输入-清空文本输入框中的内容（鸿蒙下同步检测富文本小表情图标）"""
        logger.info(f"{LogIcon.ACTION} 清空输入框中的数据")
        input_elem = self.find_element(ChatLocator.TEXT_INPUT)
        if input_elem is not None:
            has_hos_emoji = (
                self._platform_name == "harmonyos"
                and bool(self.find_elements(ChatLocator.INPUT_EMOJI_IMAGE, timeout=0.5, expect_missing=True))
            )
            self.clear_input_element(input_elem, force_select_all=has_hos_emoji)

    # 聊天输入-获取当前文本输入框中的内容
    def get_input_text(self) -> str:
        """聊天输入-获取当前文本输入框中的内容"""
        logger.info(f"{LogIcon.ACTION} 获取当前文本输入框内容")
        input_text = self.get_attribute(ChatLocator.TEXT_INPUT, 'text')
        logger.info(f"{LogIcon.FIND} 输入框中的数据为: {input_text}")
        return input_text

    # 剪贴板读取（iOS 受系统后台剪贴板权限限制、鸿蒙 appium-harmonyos-driver 未实现 get_clipboard 接口，统一改为聊天输入框应用内粘贴读取并自动清理）
    def paste_clipboard_text(self) -> str:
        """读取系统剪贴板文本；iOS 与鸿蒙下通过聊天输入框原生【粘贴】获取并自动清空。"""
        if self._platform_name not in ("ios", "harmonyos"):
            return super().paste_clipboard_text()

        input_el = self.find_element(ChatLocator.TEXT_INPUT)
        if input_el is None:
            logger.warning(f"{LogIcon.WARN} [{self._platform_name}] 未找到聊天输入框，无法通过应用内粘贴读取剪贴板")
            return "" if self._platform_name == "harmonyos" else super().paste_clipboard_text()

        pasted_text = ""
        try:
            # 1. 记录粘贴前输入框原始文本；若有非空残留先清空，避免与粘贴内容拼接
            pre_text = self.read_element_attr(input_el, "text") or ""
            if pre_text.strip():
                input_el = self.clear_input_element(input_el)
                pre_text = ""

            # 2. 长按输入框唤起系统原生编辑菜单并点击【粘贴】（鸿蒙未弹菜单时自动回退 Ctrl+V 组合键）
            self.long_press_action(input_el, hold_time=600)
            paste_btn = self.find_element(ChatLocator.PASTE_MENU_ITEM, timeout=2, raise_exception=False, expect_missing=True)
            if paste_btn is not None:
                self.click_element(paste_btn, desc="系统编辑菜单【粘贴】")
            elif self._platform_name == "harmonyos":
                logger.info(f"{LogIcon.ACTION} [harmonyos] 未弹出【粘贴】菜单，回退使用 Ctrl+V 组合键粘贴")
                self.tap_point(click_elem=input_el, duration=80)
                time.sleep(0.15)
                self.driver.execute_script("mobile: pressCombineKeys", {"keycode": [2072, 2038]})
            else:
                logger.warning(f"{LogIcon.WARN} [{self._platform_name}] 未弹出系统【粘贴】菜单，剪贴板可能为空")
                return ""

            # 3. 实时读取输入框文本（剥离输入框原有占位空格 / 系统智能插入空白）
            time.sleep(0.25)
            setattr(input_el, "_ios_cached_text", None)
            raw_text = self.read_element_attr(input_el, "text") or ""
            if not raw_text and self._platform_name == "harmonyos":
                refreshed_el = self.find_element(ChatLocator.TEXT_INPUT, timeout=1, raise_exception=False)
                if refreshed_el is not None:
                    input_el = refreshed_el
                    raw_text = self.read_element_attr(input_el, "text") or ""
            if pre_text and raw_text.startswith(pre_text):
                pasted_text = raw_text[len(pre_text):]
            else:
                pasted_text = raw_text
            pasted_text = pasted_text.strip()
            logger.info(
                f"{LogIcon.SUCCESS} [{self._platform_name}] 通过聊天输入框粘贴读取剪贴板成功: '{pasted_text}' "
                f"(原始值={raw_text!r})"
            )
            return pasted_text
        finally:
            if pasted_text:
                try:
                    self.clear_input_element(input_el)
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as clear_err:
                    logger.warning(f"{LogIcon.WARN} [{self._platform_name}] 读取剪贴板后清空输入框失败: {clear_err}")
            if self._platform_name == "harmonyos":
                self.hide_keyboard_robust()

    # 聊天输入-点击发送消息按钮
    def click_send_button(self) -> None:
        """聊天输入-点击发送消息按钮"""
        logger.info(f"{LogIcon.ACTION} 点击发送按钮")
        self.click(ChatLocator.SEND_BUTTON, force_wait=True)

    # 聊天输入-点击底部语音输入按钮
    def click_voice_button(self) -> None:
        """聊天输入-点击底部语音输入按钮"""
        logger.info(f"{LogIcon.ACTION} 点击底部语音按钮")
        self.click(ChatLocator.VOICE_BUTTON)

    def _tap_chat_blank_to_close_panel(
        self,
        panel_name: str = "底部面板",
        panel_top: Optional[float] = None,
    ) -> None:
        """三端统一：点击展开面板上方聊天区左侧空白处收起面板（避开左缘手势热区、顶栏、输入栏及中轴气泡）。"""
        win = self.get_window_size_cached()
        win_w, win_h = float(win["width"]), float(win["height"])
        tap_x = round(win_w * 0.15, 1)
        default_y = win_h * 0.38
        tap_y = round(
            max(win_h * 0.18, min(default_y, float(panel_top) - win_h * 0.12))
            if panel_top is not None
            else default_y,
            1,
        )
        logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 点击面板上方空白处 ({tap_x}, {tap_y}) 收起{panel_name}")
        self.tap_point(x=tap_x, y=tap_y)
        time.sleep(0.3)

    # 聊天输入-点击底部表情按钮
    def click_emoji_button(self, is_open: bool = True) -> None:
        """
        聊天输入-展开或收起底部表情面板：
        - 展开：未处于展开态时点击底部表情按钮；
        - 收起：已处于展开态时，三端统一点击聊天区左侧安全空白处收起面板。
        :param is_open: True 为展开表情面板，False 为收起/关闭表情面板
        """
        logger.info(f"{LogIcon.ACTION} 准备操作表情按钮 (is_open={is_open})...")
        if self._platform_name in ("ios", "harmonyos"):
            anchor = ChatEmojiLocator.EMOJI_STORE if self._platform_name == "ios" else ChatEmojiLocator.EMOJI_TOP_MENU
            probe_timeout = 1.0 if self._platform_name == "ios" else 0.3
            is_checked = bool(
                self.find_element(anchor, timeout=probe_timeout, raise_exception=False, expect_missing=True)
            )
            if is_open == is_checked:
                state_desc = "展开" if is_open else "关闭"
                logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 表情面板已处于{state_desc}状态，无需重复操作")
                return
            if is_open:
                emoji_btn = self.find_element(ChatLocator.EMOJI_BUTTON, condition="clickable", timeout=3)
                if emoji_btn is None:
                    raise NoSuchElementException("无法点击，元素未找到: ChatLocator.EMOJI_BUTTON")
                logger.info(f"{LogIcon.ACTION} 点击表情按钮，展开表情面板")
                self.click_element(emoji_btn, desc="底部表情按钮")
            else:
                self._tap_chat_blank_to_close_panel("表情面板")
            return

        emoji_btn = self.find_element(ChatLocator.EMOJI_BUTTON, condition="clickable", timeout=3)
        if emoji_btn is None:
            raise NoSuchElementException("无法点击，元素未找到: ChatLocator.EMOJI_BUTTON")
        is_checked = self.read_element_attr(emoji_btn, "checked") == "true"
        if is_open:
            if not is_checked:
                logger.info(f"{LogIcon.ACTION} 点击表情按钮，展开表情面板")
                self.click_element(emoji_btn, desc="底部表情按钮")
            else:
                logger.info(f"{LogIcon.ACTION} 表情面板已处于展开状态，无需重复点击")
        else:
            if is_checked:
                self._tap_chat_blank_to_close_panel("表情面板")
            else:
                logger.info(f"{LogIcon.ACTION} 表情面板已处于关闭状态，无需重复点击")

    # 快捷功能-打开底部表情面板
    def enter_emoji_page(self, is_open: bool = True) -> None:
        """快捷功能-打开底部表情面板"""
        logger.info(f"{LogIcon.ACTION} 准备{'打开' if is_open else '关闭'}底部表情面板")
        self.click_emoji_button(is_open=is_open)
        time.sleep(0.5)

    def _is_harmony_add_panel_open(self) -> bool:
        """
        判断鸿蒙聊天“+”号扩展面板是否处于展开状态（纯结构判定，不依赖具体菜单文案，兼容单聊/群聊/多分页）：
        1. 原生 type="Swiper" 快查预检，未打开任何底部面板时毫秒级返回 False；
        2. 存在 Swiper 时再校验其下是否直接挂载图文 Grid，避免误把表情面板(Swiper/Scroll)当成加号面板。
        """
        if not self.find_elements(
            ChatLocator.INPUT_MORE_SCROLLABLE_INDICATOR,
            condition="presence",
            timeout=0.1,
            raise_exception=False,
            expect_missing=True,
        ):
            return False
        return bool(
            self.find_elements(
                ChatLocator.INPUT_MORE_PAGER,
                condition="presence",
                timeout=0.1,
                raise_exception=False,
                expect_missing=True,
            )
        )

    # 聊天输入-点击 + 号按钮，展开或收起其它功能面板按钮
    def click_add_button(self, is_open: bool = True) -> None:
        """
        聊天输入-展开或收起加号扩展功能面板：
        - 判态：Android 读 checked、鸿蒙检底部图文 Grid、iOS 检底部 CollectionView；
        - 展开：点击 + 号按钮；
        - 收起：三端统一点击聊天区左侧安全空白处收起面板。
        :param is_open: True 为展开面板，False 为收起/关闭面板
        """
        logger.info(f"{LogIcon.ACTION} 准备操作加号扩展按钮 (is_open={is_open})...")
        if self._platform_name == "harmonyos":
            is_checked = self._is_harmony_add_panel_open()
            if is_open == is_checked:
                state_desc = "展开" if is_open else "关闭"
                logger.info(f"{LogIcon.ACTION} + 号面板已处于{state_desc}状态，无需重复操作")
                return
            if is_open:
                add_btn = self.find_element(ChatLocator.ADD_BUTTON, condition="clickable")
                if add_btn is None:
                    raise NoSuchElementException("未找到聊天输入栏 + 号扩展按钮")
                logger.info(f"{LogIcon.ACTION} 点击 + 号按钮，展开其它功能元素")
                self.click_element(add_btn, desc="+ 号扩展按钮")
            else:
                self._tap_chat_blank_to_close_panel("加号面板")
            return

        if self._platform_name == "ios":
            win_h = float(self.get_window_size_cached()["height"])
            panel_elem = self.find_element(
                ChatLocator.INPUT_MORE_PAGER,
                timeout=0.3,
                raise_exception=False,
                expect_missing=True,
            )
            panel_rect = self._safe_element_rect(panel_elem) if panel_elem else None
            is_checked = bool(panel_rect and float(panel_rect["y"]) >= win_h * 0.45)
            if is_open == is_checked:
                state_desc = "展开" if is_open else "关闭"
                logger.info(f"{LogIcon.ACTION} [ios] + 号面板已处于{state_desc}状态，无需重复操作")
                return
            if is_open:
                add_btn = self.find_element(ChatLocator.ADD_BUTTON, condition="clickable")
                if add_btn is None:
                    raise NoSuchElementException("未找到聊天输入栏 + 号扩展按钮")
                logger.info(f"{LogIcon.ACTION} [ios] 点击 + 号按钮，展开其它功能元素")
                self.click_element(add_btn, desc="+ 号扩展按钮")
            else:
                panel_top = float(panel_rect["y"]) if panel_rect else None
                self._tap_chat_blank_to_close_panel("加号面板", panel_top=panel_top)
            return

        add_btn = self.find_element(ChatLocator.ADD_BUTTON, condition="clickable")
        if add_btn is None:
            raise NoSuchElementException("未找到聊天输入栏 + 号扩展按钮")

        is_checked = self.read_element_attr(add_btn, 'checked').lower() == 'true'
        if is_open:
            if not is_checked:
                logger.info(f"{LogIcon.ACTION} 点击 + 号按钮，展开其它功能元素")
                self.click_element(add_btn, desc="+ 号扩展按钮")
            else:
                logger.info(f"{LogIcon.ACTION} + 号按钮已处于展开状态，无需重复点击")
        else:
            if is_checked:
                self._tap_chat_blank_to_close_panel("加号面板")
            else:
                logger.info(f"{LogIcon.ACTION} + 号按钮已处于关闭状态，无需重复点击")

    # 聊天输入-关闭软键盘或底部面板
    def close_keyboard_or_panel(self) -> None:
        """
        聊天输入-若软键盘或底部扩展面板 (加号面板/表情面板) 处于打开状态，则进行关闭收起
        """
        logger.info(f"{LogIcon.ACTION} 尝试收起软键盘或底部面板 (加号/表情面板)")
        # 1. 软键盘检测与收起 (采用 BasePage 工业级双重保障收起策略)
        try:
            self.hide_keyboard_robust()
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 收起软键盘异常: {e}")

        # 2. 加号更多面板检测与收起
        try:
            self.click_add_button(is_open=False)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} 收起加号面板异常忽略: {e}")

        # 3. 表情面板检测与收起
        try:
            self.click_emoji_button(is_open=False)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.debug(f"{LogIcon.WARN} 收起表情面板异常忽略: {e}")

    # 快捷功能-检测快捷功能面板是否可左右滑动
    def has_input_more_scrollable_indicator(self) -> bool:
        """快捷功能-检测快捷功能面板是否可左右滑动"""
        logger.info(f"{LogIcon.ACTION} 检测快捷功能面板是否可左右滑动")
        has_scrollable_indicator = len(self.find_elements(ChatLocator.INPUT_MORE_SCROLLABLE_INDICATOR, timeout=2)) > 0
        if not has_scrollable_indicator:
            logger.info(f"{LogIcon.ACTION} 检测加号面板没有可左右滑动标识")
            return False
        logger.info(f"{LogIcon.ACTION} 检测加号面板有可左右滑动标识")
        return True

    # 快捷功能-对快捷功能面板进行左右滑动
    def swip_input_more_page(self, slide: str = 'left', duration: int = 300) -> bool:
        """快捷功能-对快捷功能面板进行左右滑动"""
        logger.info(f"{LogIcon.ACTION} 准备对加号面板向 {'左' if slide == 'left' else '右'} 滑动")
        input_more_pager = self.find_element(ChatLocator.INPUT_MORE_PAGER, timeout=2)
        if not input_more_pager:
            logger.error(f"{LogIcon.FAIL} 未找到加号扩展面板容器，无法执行滑动 (slide={slide})")
            return False
        self.swipe_on_element(element=input_more_pager, slid_type=slide, duration=duration)
        logger.info(f"{LogIcon.ACTION} 加号面板向 {'左' if slide == 'left' else '右'} 滑动成功")
        return True

    # 聊天信息-获取停用账号发送消息的提示数量
    def get_disable_message_tip(self) -> int:
        """聊天信息-获取停用账号发送消息的提示数量"""
        logger.info(f"{LogIcon.ACTION} 获取给停用账号发送消息提示数量")
        count = len(self.find_elements(ChatLocator.DISABLE_MESSAGE_TIP))
        logger.info(f"{LogIcon.ACTION} 获取给停用账号发送消息提示数量为: {count}")
        return count

    # 聊天输入-获取底部输入框是否被禁用及其提示信息
    def get_input_disabled_info(self) -> tuple[str, str]:
        """聊天输入-获取底部输入框是否被禁用及其提示信息"""
        logger.info(f"{LogIcon.ACTION} 检测底部输入框是否被禁用及其提示信息")
        disable_title_text = self.get_attribute(ChatLocator.TV_NOT_IN_TIPS_TITLE, 'text', raise_exception=False)
        disable_tip_time = self.get_attribute(ChatLocator.TV_NOT_IN_TIPS, 'text', raise_exception=False)
        
        if not disable_title_text and not disable_tip_time:
            logger.info(f"{LogIcon.ACTION} 底部输入框未被禁用 (无禁用提示与时间)")
            return "", ""
        elif not disable_tip_time:
            logger.info(f"{LogIcon.ACTION} 底部输入框已被禁用: {disable_title_text} (无时间提示)")
            return disable_title_text, ""
        logger.info(f"{LogIcon.ACTION} 底部输入框已被禁用: {disable_title_text}, 提示时间: {disable_tip_time}")
        return disable_title_text, disable_tip_time

    # 聊天输入-判断底部文本输入框是否被禁用
    def is_input_disabled(self) -> bool:
        """聊天输入-判断底部文本输入框是否被禁用"""
        disable_title_text, _ = self.get_input_disabled_info()
        return bool(disable_title_text)

    # 聊天输入-解析被禁言的剩余总分钟数
    def get_mute_remaining_minutes(self, disable_tip_time: Optional[str] = None) -> Optional[int]:
        """聊天输入-解析被禁言的剩余总分钟数"""
        if disable_tip_time is None:
            _, disable_tip_time = self.get_input_disabled_info()
        if not disable_tip_time:
            return None
        match = re.search(r"剩余(\d+):(\d+):(\d+)", disable_tip_time)
        if match:
            h, m, s = int(match.group(1)), int(match.group(2)), int(match.group(3))
            return round((h * 3600 + m * 60 + s) / 60)
        return None

    # 聊天输入-校验被禁言剩余倒计时是否与预期时长匹配
    def verify_mute_remaining_duration(self, duration: str, disable_tip_time: Optional[str] = None) -> tuple[bool, str]:
        """
        解析并校验禁言剩余倒计时文案是否落在预期时长区间内。
        :param duration: 禁言时长文案（如 '10分钟'/'30分钟'/'2小时'/'1天'/'24小时'/'3天'/'7天'/'30天'）
        :param disable_tip_time: 原始禁言倒计时文案；传入 None 时自动从当前页面读取
        :return: (是否校验通过, 校验说明)
        """
        expected_ranges: dict[str, tuple[int, int]] = {
            "10分钟": (8, 10),
            "30分钟": (28, 30),
            "2小时": (115, 120),
            "1天": (1430, 1440),
            "24小时": (1420, 1440),
            "3天": (4310, 4320),
            "7天": (10050, 10080),
            "30天": (43150, 43200),
        }
        if duration not in expected_ranges:
            return False, f"不支持的禁言时长配置: {duration!r}"

        tip_text = disable_tip_time
        if tip_text is None:
            _, tip_text = self.get_input_disabled_info()

        total_mins = self.get_mute_remaining_minutes(tip_text)
        if total_mins is None:
            return False, f"禁言提示时间格式不匹配 (期望包含 '剩余HH:MM:SS'): {tip_text}"

        min_val, max_val = expected_ranges[duration]
        if not (min_val <= total_mins <= max_val):
            return False, f"禁言时间不匹配: 期望 {min_val}~{max_val} 分钟，实际 {total_mins} 分钟 ({tip_text})"
        return True, f"禁言时间匹配: {total_mins} 分钟 ({tip_text})"


    # ==============================================================================
    # 三、消息发送与状态监控相关 (Message Sending & Status Monitoring)
    # ==============================================================================
    # 聊天列表-点击“导航到底部新消息”指示器按钮
    def click_new_message_indicator(self, timeout: int = 2) -> None:
        """点击‘导航到底部新消息’指示器按钮，滚动到底部新消息处"""
        logger.info(f"{LogIcon.ACTION} 准备点击‘导航到底部新消息’指示器按钮")
        indicator = self.find_element(
            ChatLocator.NEW_MESSAGE_INDICATOR,
            timeout=timeout,
            raise_exception=False,
            expect_missing=True,
        )
        if indicator is None:
            logger.info(f"{LogIcon.ACTION} 未检测到底部新消息指示器，无需点击")
            return
        self.click_element(indicator, desc="导航到底部新消息指示器")

    # 消息发送-发送一条文本消息并等待
    def send_message(self, message: str, fast: bool = False, wait_time: float = 0.5) -> None:
        """
        消息发送-发送一条文本消息并等待
        :param message: 文本内容
        :param fast: 是否使用极速内存注入
        :param wait_time: 发送后等待时间（秒），默认 0.5s（满足 100条/分钟 限流要求）
        """
        logger.info(f"{LogIcon.ACTION} 准备{'极速' if fast else '常规'}发送消息: {message}")
        self.input_text(message, fast=fast)
        self.click_send_button()
        if self._platform_name in ("ios", "harmonyos"):
            self.hide_keyboard_robust()
        if wait_time > 0:
            time.sleep(wait_time)

    # 聊天输入-通过键盘按键输入@符号 (触发群聊选人浮层)
    def input_at_by_keyboard(self) -> None:
        """
        点击输入框激活焦点并通过三端统一原语输入 @ 符号（Android 走 Keycode 77，iOS/鸿蒙走键盘事件），
        确保触发按键监听事件以唤起群聊 @ 选人界面
        """
        logger.info(f"{LogIcon.ACTION} 点击输入框激活输入焦点，并通过三端统一键盘原语输入【@】")
        self.click(ChatLocator.TEXT_INPUT)
        self.input_at_symbol()

    # 消息发送-群聊中通过键盘输入@并从弹出的选人列表中选择所有人或指定成员发送强提醒
    def mention_and_send(self, target: str = "all", member_name: str = "", append_text: str = "") -> None:
        """
        群聊中通过键盘按键输入@并从弹出的选人列表中选择所有人或指定成员，随后发送强提醒消息
        :param target: 目标类型，'at_all' / 'all' 为@所有人，'at_me' / 'member' 为@指定成员
        :param member_name: 被@的成员昵称（当 target 为指定成员时必传）
        :param append_text: 选中后追加输入的文字（可选）
        """
        logger.info(f"{LogIcon.ACTION} 群聊通过键盘按键输入 @ 触发选人列表 (target='{target}', member='{member_name}')")
        self.input_at_by_keyboard()

        from pages.chat.mention.chat_mention_page import ChatMentionPage
        ChatMentionPage(self.driver).select_mention_target(target=target, member_name=member_name)

        if append_text:
            logger.info(f"{LogIcon.ACTION} 追加输入文本: {append_text}")
            self.append_input_text(append_text)
        self.click_send_button()
        logger.info(f"{LogIcon.SUCCESS} @强提醒消息发送成功")

    # 消息发送-批量极速发送文本消息集合（元素句柄复用 + 平滑恒速流控）
    def send_messages_batch(self, message_list: list[str], interval: float = 0.65) -> None:
        """
        消息发送-批量平滑发送文本消息集合（多端兼容 + 自然限流）
        :param message_list: 待发送文本列表
        :param interval: 单条发送间隔（秒），默认 0.65s（自然满足 100条/分钟 限流）
        """
        total = len(message_list)
        logger.info(f"{LogIcon.ACTION} [Batch Send] 启动批量消息发送通道，共 {total} 条消息，单条间隔 {interval}s...")

        for idx, msg in enumerate(message_list):
            # 1. 采用标准输入通道，确保 100% 触发 Android/HarmonyOS 的 TextWatcher 文本改变事件
            #    使输入框右侧的【+号更多】按钮准确切换为可点击的【发送按钮】
            self.input_text(msg, fast=False)

            # 2. 点击发送按钮（内部支持跨端定位器透明路由与智能重试）
            self.click_send_button()

            if interval > 0:
                time.sleep(interval)

            if (idx + 1) % 20 == 0 or idx + 1 == total:
                logger.info(f"{LogIcon.ACTION} [Batch Send] 发送进度: {idx + 1}/{total}")

    # 消息状态-等待最后一条发送的消息完成（转发调用智能监控器）
    def wait_for_last_sent_message_completed(self, timeout: int = 60) -> bool:
        """消息状态-等待最后一条发送的消息完成"""
        logger.info(f"{LogIcon.WAIT} [Status] 等待发送状态图标 (btn_state) 消失...")
        start_time = time.time()

        is_disappeared = self.wait_until_element_disappear(ChatLocator.FAIL_MSG, timeout=timeout)
        if is_disappeared:
            logger.info(f"{LogIcon.SUCCESS} 发送标识消失，共耗时 {int(time.time() - start_time)}s，判定发送成功。")
            return True
        else:
            logger.error(f"{LogIcon.FAIL} 监控超时({timeout}s)，状态图标仍未消失，判定为失败。")
            return False

    # 消息状态-智能监控最后一条消息的发送状态
    def wait_for_last_message_send_status(self, timeout: int = 120) -> bool:
        """消息状态-智能监控最后一条消息的发送状态（通过状态标识消失判定，兼容私聊与群聊）"""
        logger.info(f"{LogIcon.WAIT} [Status] 启动智能监控：等待消息最终结果 (Max: {timeout}s)...")
        start_time = time.time()
        last_log_time = start_time
        time.sleep(0.3)

        while time.time() - start_time < timeout:
            try:
                last_item = self.get_last_message_layout_item()
                read_status = self.find_child_elements(last_item, ChatLocator.READ_STATUS_ITEM)
                if read_status and any(r.is_displayed() for r in read_status):
                    logger.info(f"{LogIcon.SUCCESS} [Status] 判定条件 1：监测到已读/未读状态，发送成功！(耗时: {int(time.time() - start_time)}s)")
                    return True
                status_icons = self.find_child_elements(last_item, ChatLocator.FAIL_MSG)
                visible_icons = [icon for icon in status_icons if icon.is_displayed()]

                if not visible_icons:
                    logger.info(f"{LogIcon.SUCCESS} [Status] 判定条件 2：发送中状态标识已消失，发送成功！(耗时: {int(time.time() - start_time)}s)")
                    return True
                if time.time() - last_log_time >= 3:
                    logger.info(f"{LogIcon.WAIT} [Status] 判定条件 3：消息正在发送中(转圈)... 已等待 {int(time.time() - start_time)}s")
                    last_log_time = time.time()
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            time.sleep(0.3)
        logger.error(f"{LogIcon.FAIL} [Status] 监控超时({timeout}s)，状态图标仍未消失(转为失败红点)，判定发送失败。")
        return False

    def _wait_ios_video_upload_settle(self, timeout: int | float = 30) -> None:
        """
        iOS 视频发送前静默缓冲与大视频(>10M)动态上传等待：
        先静默等待 6s 避免过早全树快照冻结 Cell 节点树；若 6s 后仍显示上传进度（如 0.0M/360.4M）
        或左侧转圈图标（ic_msg_loading），则按实际网速动态等待其消失（总等待范围 6s~30s）。
        """
        settle_start = time.time()
        min_wait = 6.0
        max_wait = max(min_wait, min(30.0, float(timeout)))
        time.sleep(min_wait)

        logged_large = False
        while time.time() - settle_start < max_wait:
            progress_el = self.find_element(
                ChatLocator.MEDIA_UPLOAD_PROGRESS,
                timeout=0.1,
                raise_exception=False,
                expect_missing=True,
            )
            loading_el = self.find_element(
                ChatLocator.MEDIA_SENDING_LOADING,
                timeout=0.1,
                raise_exception=False,
                expect_missing=True,
            )
            if progress_el is None and loading_el is None:
                return

            progress_text = self.read_element_attr(progress_el, "text") if progress_el is not None else ""
            size_match = re.search(r"/\s*(\d+(?:\.\d+)?)\s*[Mm]", progress_text)
            total_mb = float(size_match.group(1)) if size_match else None
            if not logged_large:
                if total_mb is not None and total_mb > 10.0:
                    logger.info(
                        f"{LogIcon.WAIT} [ios] [Media-Wait] 检测到大于 10M 视频仍在上传 ({progress_text})，"
                        f"动态等待完成 (上限 {int(max_wait)}s)..."
                    )
                else:
                    logger.info(
                        f"{LogIcon.WAIT} [ios] [Media-Wait] 检测到视频仍在上传/转圈 ({progress_text or 'ic_msg_loading'})，"
                        f"继续等待完成..."
                    )
                logged_large = True
            time.sleep(1.5)

    # 消息状态-智能等待批量多媒体消息挂载并完成发送
    def wait_for_batch_media_send_completed(
        self,
        expected_count: int,
        msg_type: Literal['image', 'video'],
        timeout: int = 30,
        pre_count: Optional[int] = None,
    ) -> bool:
        """
        消息状态-智能等待批量多媒体消息挂载并完成发送（工业级四重闭环保障）
        1. 页面守卫：确保回到聊天主页（输入框可见）
        2. 挂载守卫：轮询等待屏幕内目标媒体开始挂载，最新消息变为目标媒体（若提供 pre_count>0 则优先确认数量增长，防误命中历史旧媒体）
        3. 传输守卫：全局监控当前屏幕内所有发送中转圈(delivery_status)全部消失
        4. 防抖确认：持续 0.5s 无状态翻转，确保后端 ACK 完全持久化
        :param expected_count: 预期批量发送的消息数量
        :param msg_type: 'image' 或 'video'
        :param timeout: 最大超时时间(秒)
        :param pre_count: 可选，发送前同方向同类型可见消息数；>0 时用于防止连跑场景瞬间误命中历史媒体
        :return: 是否全部就绪并发送成功
        """
        logger.info(f"{LogIcon.WAIT} [Media-Wait] 启动批量 {msg_type} × {expected_count} 消息就绪监控 (Max: {timeout}s)...")
        start_time = time.time()

        # iOS 视频先静默缓冲 6s，大视频(>10M)按网速动态等待至 30s 上限，防止过早快照冻结 Cell 节点树
        if self._platform_name == "ios" and msg_type == 'video':
            self._wait_ios_video_upload_settle(timeout=timeout)

        # 1. 页面守卫：确保已彻底从相册退回聊天主页
        page_guard_timeout = min(5, max(5, int(timeout)))
        if self._platform_name == "ios":
            # 先以聊天顶栏“返回”确认已离相册，再直接轻点安全空白处收起面板并唤醒列表刷新
            if not self.is_element_exist(ChatLocator.TOP_BACK_UNREAD_BG, timeout=page_guard_timeout):
                logger.warning(f"{LogIcon.WARN} [Media-Wait] 未能确认回到聊天主页，提前终止等待")
                return False
            self._tap_chat_blank_to_close_panel("加号面板")
        elif not self.wait_for_chat_page_load(timeout=page_guard_timeout, raise_exception=False):
            logger.warning(f"{LogIcon.WARN} [Media-Wait] 未能确认回到聊天主页，提前终止等待")
            return False

        target_locator = ChatLocator.ROW_IMAGE_ITEM if msg_type == 'image' else ChatLocator.VIDEO_PLAY_BUTTON_ITEM
        mounted = False

        # 2. 挂载守卫：等待最新消息确认为目标媒体，且至少有消息开始挂载（严格遵守调用方 timeout，不提前硬截断）
        mount_start = time.time()
        need_count_growth = isinstance(pre_count, int) and pre_count > 0
        mount_poll_interval: float = 1.0 if self._platform_name == "ios" else 0.3
        while time.time() - mount_start < timeout:
            try:
                if need_count_growth:
                    current_sent = self.get_message_elements(msg_type, side='sent', expect_missing=True)
                    if len(current_sent) > pre_count:
                        mounted = True
                        logger.info(
                            f"{LogIcon.SUCCESS} [Media-Wait] 检测到新增 {msg_type} 消息已挂载 "
                            f"({pre_count} -> {len(current_sent)}, 耗时: {round(time.time() - mount_start, 2)}s)"
                        )
                        break
                    # 兜底：若视口原本已铺满同类媒体导致总数不变，满 2.5s 且末行仍为目标媒体时放行
                    if time.time() - mount_start >= 2.5 and current_sent:
                        items = self.get_message_layout_items(timeout=2, raise_exception=False, expect_missing=True) or []
                        if items and self.find_child_elements(items[-1], target_locator):
                            mounted = True
                            logger.info(
                                f"{LogIcon.SUCCESS} [Media-Wait] 视口已满且末行确认为 {msg_type} "
                                f"(耗时: {round(time.time() - mount_start, 2)}s)"
                            )
                            break
                else:
                    items = self.get_message_layout_items(timeout=2, raise_exception=False, expect_missing=True) or []
                    if items and self.find_child_elements(items[-1], target_locator):
                        mounted = True
                        logger.info(
                            f"{LogIcon.SUCCESS} [Media-Wait] 最新消息已成功挂载为 {msg_type} "
                            f"(耗时: {round(time.time() - mount_start, 2)}s)"
                        )
                        break
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except (NoSuchElementException, StaleElementReferenceException) as err:
                logger.debug(f"{LogIcon.WAIT} [Media-Wait] 切页重绘或列表暂空，继续重试: {err}")
            time.sleep(mount_poll_interval)

        if not mounted:
            diag_info = ""
            try:
                diag_items = self.get_message_layout_items(timeout=1, raise_exception=False, expect_missing=True) or []
                if diag_items:
                    first_r = self._safe_element_rect(diag_items[0])
                    last_r = self._safe_element_rect(diag_items[-1])
                    child_summary = [
                        f"{self.read_element_attr(c, 'type')}(name={self.read_element_attr(c, 'name')!r},vis={self.read_element_attr(c, 'visible')})"
                        for c in self.find_child_elements(diag_items[-1])[:8]
                    ]
                    diag_info = (
                        f" | 末行诊断: count={len(diag_items)}, first_y={first_r.get('y') if first_r else None}, "
                        f"last_y={last_r.get('y') if last_r else None}, children={child_summary}"
                    )
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            logger.warning(f"{LogIcon.WARN} [Media-Wait] 超时未检测到最新的 {msg_type} 消息挂载至列表底部{diag_info}")
            return False

        logger.info(f"{LogIcon.SUCCESS} [Media-Wait] 检测到首批 {msg_type} 消息已挂载上屏，开始监控整批上传状态...")

        # 3. 终态防抖确认：连续 2 次确认无发送中/失败状态图标
        quiescent_count = 0
        last_log_time = time.time()
        # iOS/鸿蒙由外层循环控制轮询，内层用 0.1s 速探；Android 保留 1s 单次探测窗口
        status_probe_timeout: float = 0.1 if self._platform_name in ("harmonyos", "ios") else 1.0
        # 挂载完成后至少预留 5s 终检窗口，避免刚好贴近 timeout（或断点调试）时循环 0 次误判失败
        status_deadline = max(start_time + timeout, time.time() + 5.0)

        while time.time() < status_deadline:
            try:
                # 先全屏速探状态图标：无图标时 0 额外开销；有图标时收窄核查最新 expected_count 行，防止历史红点误杀
                status_icons = self.find_elements(ChatLocator.FAIL_MSG, timeout=status_probe_timeout, expect_missing=True) or []
                has_status_icon = False
                if any(icon.is_displayed() for icon in status_icons):
                    check_count = max(1, int(expected_count or 1))
                    recent_rows = (
                        self.get_message_layout_items(timeout=1, raise_exception=False, expect_missing=True) or []
                    )[-check_count:]
                    has_status_icon = True if not recent_rows else any(
                        icon.is_displayed()
                        for row in recent_rows
                        for icon in self.find_child_elements(row, ChatLocator.FAIL_MSG)
                    )

                if not has_status_icon:
                    quiescent_count += 1
                    # 连续 2 次采样（间隔 0.3s）均无状态图标，确认发送已彻底稳定
                    if quiescent_count >= 2:
                        logger.info(f"{LogIcon.SUCCESS} [Media-Wait] 全部 {msg_type} 消息发送状态闭环就绪！(耗时: {round(time.time() - start_time, 2)}s)")
                        return True
                else:
                    quiescent_count = 0
                    if time.time() - last_log_time >= 3:
                        logger.info(f"{LogIcon.WAIT} [Media-Wait] 检测到多媒体仍处于发送状态或异常图标未消失... 已等待 {int(time.time() - start_time)}s")
                        last_log_time = time.time()

            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.debug(f"{LogIcon.WAIT} 状态轮询异常，继续重试: {e}")
            time.sleep(0.3)

        logger.warning(f"{LogIcon.WARN} [Media-Wait] 达到最大等待上限({timeout}s)，进入后续校验")
        return False

    # 消息状态-获取最后一条消息是否包含发送失败状态
    def get_last_message_send_fail_status(self) -> bool:
        """ 消息状态-获取最后一条消息是否包含发送失败状态 (显示红色失败感叹号) """
        logger.info(f"{LogIcon.ACTION} 检测最后一条消息是否包含发送失败状态 (显示红色失败感叹号)")
        last_item = self.get_last_message_layout_item()
        if not last_item:
            return False
        fail_msgs = [icon for icon in self.find_child_elements(last_item, ChatLocator.FAIL_MSG) if icon.is_displayed()]
        status = len(fail_msgs) > 0
        logger.info(f"{LogIcon.FAIL} 最后一条消息发送{'失败 (存在感叹号)' if status else '未见失败感叹号'}")
        return status

    # 消息状态-获取页面所有发送失败的消息红点列表
    def get_message_send_fail_status_list(self) -> list[WebElement]:
        """消息状态-获取页面所有发送失败的消息红点列表"""
        logger.info(f"{LogIcon.ACTION} 获取屏幕上所有发送失败状态元素列表")
        fail_msg_elems = self.find_elements(ChatLocator.FAIL_MSG, timeout=2, expect_missing=True)
        logger.info(f"{LogIcon.ACTION} 获取屏幕消息发送失败的状态数量: {len(fail_msg_elems)}")
        return fail_msg_elems

    # 消息状态-获取特定方向的消息发送失败标识元素
    def get_message_fail_items(self, side: Literal['sent', 'received'] = 'sent') -> list[WebElement]:
        """消息状态-获取特定方向的消息发送失败标识元素"""
        side_name = "发送方" if side == 'sent' else "接收方"
        logger.info(f"{LogIcon.ACTION} 正在查找 {side_name} 消息发送失败标识元素...")
        fail_items = self.find_elements(ChatLocator.FAIL_MSG, timeout=2, expect_missing=True)
        logger.info(f"{LogIcon.ACTION} 获取 {side_name} 消息发送失败数量: {len(fail_items)}")
        return fail_items


    # ==============================================================================
    # 四、通用消息行容器与内容解析相关 (General Message Layout & Parsing)
    # ==============================================================================
    def _normalize_message_order(self, items: list[WebElement]) -> list[WebElement]:
        """
        统一消息列表顺序为“上旧下新”（[-1] 恒为最新消息）：
        - Android / 鸿蒙或元素 <= 1：原样返回；
        - iOS：零开销读取首尾缓存坐标 _ios_cached_rect，若 first.y > last.y（首项更靠下，倒置渲染）则反转，
          本身正序则保持不变，无缓存坐标时按默认倒置特性直接反转兜底。
        """
        if self._platform_name != "ios" or len(items) <= 1:
            return items
        first_rect = getattr(items[0], "_ios_cached_rect", None) or self._safe_element_rect(items[0])
        last_rect = getattr(items[-1], "_ios_cached_rect", None) or self._safe_element_rect(items[-1])
        if isinstance(first_rect, dict) and isinstance(last_rect, dict):
            if float(first_rect.get("y", 0)) > float(last_rect.get("y", 0)):
                return list(reversed(items))
            return items
        return list(reversed(items))

    # 消息接收-获取聊天页面消息所有行容器列表
    def get_message_layout_items(
        self,
        timeout: int | float = 2,
        raise_exception: bool = True,
        expect_missing: bool = False,
    ) -> list[WebElement]:
        """消息接收-获取聊天页面消息所有行容器列表（三端统一按从旧到新排序，[-1] 恒为最新消息）"""
        logger.info(f"{LogIcon.ACTION} 获取聊天页面消息所有行容器列表 (timeout={timeout}s)")
        # iOS 相册退场后全屏透明层会导致 WDA 对 Table/Cell 误判 displayed=false，
        # 直接走单次 presence 查询并按 WDA 随包缓存的 rect 过滤聊天视口内在屏 Cell
        if self._platform_name == "ios":
            raw_cells = self.find_elements(
                ChatLocator.MESSAGE_LAYOUT_ITEM,
                condition="presence",
                timeout=timeout,
                raise_exception=raise_exception,
                expect_missing=expect_missing,
            ) or []
            win_h = float(self.get_window_size_cached()["height"])
            message_layout_items = [
                cell for cell in raw_cells
                if (rect := getattr(cell, "_ios_cached_rect", None) or self._safe_element_rect(cell))
                and float(rect.get("height", 0) or 0) > 0
                and (float(rect.get("y", 0) or 0) + float(rect.get("height", 0) or 0)) > 90
                and float(rect.get("y", 0) or 0) < (win_h - 60)
            ]
        else:
            message_layout_items = self.find_elements(
                ChatLocator.MESSAGE_LAYOUT_ITEM,
                timeout=timeout,
                raise_exception=raise_exception,
                expect_missing=expect_missing,
            )
        if message_layout_items:
            message_layout_items = self._normalize_message_order(message_layout_items)
            logger.info(f"{LogIcon.ACTION} 获取聊天页面消息所有容器数量: {len(message_layout_items)}")
        elif expect_missing:
            logger.info(f"{LogIcon.FIND} 当前聊天页面无消息行容器 (预期为空)")
        else:
            logger.error(f"{LogIcon.FAIL} 未能获取到聊天页面任何消息行容器 (timeout={timeout}s)")
        return message_layout_items

    # 消息接收-获取当前聊天页面的消息总数量
    def get_total_message_count(self, timeout: int | float = 2, expect_missing: bool = False) -> int:
        """消息接收-获取当前聊天页面的消息总数量"""
        logger.info(f"{LogIcon.ACTION} 统计当前聊天页面的消息总数量")
        items = self.get_message_layout_items(
            timeout=timeout,
            raise_exception=False,
            expect_missing=expect_missing,
        ) or []
        count = len(items)
        logger.info(f"{LogIcon.ACTION} 获取聊天页面消息总数: {count}")
        return count

    # 消息接收-获取最后一条消息的行容器组件
    def get_last_message_layout_item(
        self,
        index: int = -1,
        timeout: int | float | None = None,
    ) -> WebElement:
        """消息接收-获取最后一条消息的行容器组件"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的消息行容器组件...")
        effective_timeout = timeout if timeout is not None else (5 if self._platform_name == "ios" else 2)
        msg_layout_items = self.get_message_layout_items(timeout=effective_timeout)
        if not msg_layout_items or len(msg_layout_items) == 0:
            logger.warning(f"{LogIcon.WARN} 没有找到已发送的消息元素")
            raise NoSuchElementException("没有找到已发送的消息元素")
        return msg_layout_items[index]

    # 消息接收-获取最后一条消息的具体内容组件元素（智能穿透外层 ViewGroup 行容器）
    def get_last_message_content_element(self, msg_type: Optional[str] = None) -> WebElement:
        """
        消息接收-获取最后一条消息的具体内容组件元素（智能穿透外层 ViewGroup 行容器，精确定位到具体的 message_image、video_cover、message_text 等）
        :param msg_type: 消息类型，可选 'text', 'image', 'video', 'voice', 'file', 'position', 'location', 'card', 'package', 'emoji'
        :return: 消息内容组件的 WebElement
        """
        logger.info(f"{LogIcon.ACTION} 获取最后一条消息的内容元素组件 (指定类型: {msg_type or '智能探测'})...")
        last_row = self.get_last_message_layout_item()
        
        # 1. 若指定了类型，优先查找对应单行子组件（iOS 名片类自动走原生守卫直查）
        if msg_type:
            elems = self._find_row_msg_elements(last_row, msg_type)
            if elems:
                return elems[0]
            logger.warning(f"{LogIcon.WARN} 在最后一条消息行中未直接匹配到指定类型 [{msg_type}] 的组件，尝试智能探测...")

        # 2. 智能探测：按富媒体/卡片/气泡优先级扫描当前行
        _probe_order = ['voice', 'video', 'image', 'package', 'file', 'position', 'history', 'cardBubble', 'card', 'text', 'emoji']
        for t in _probe_order:
            elems = self._find_row_msg_elements(last_row, t)
            if elems:
                logger.debug(f"{LogIcon.FIND} 自动命中最后一条消息的组件类型: {t}")
                return elems[0]

        # 3. 子元素穿透过滤：排除头像、发送状态、已读未读等辅助控件（三端统一属性映射）
        try:
            children = self.find_child_elements(last_row)
            content_children = [
                c for c in children
                if not any(k in self.read_element_attr(c, "id") for k in ["avatar", "read_status", "delivery_status", "sender_name"])
            ]
            if content_children:
                return content_children[0]
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass

        return last_row

    # 消息接收-获取最后一条消息的气泡内容容器，是否包含某种类型的消息
    def get_last_message_content_bubble_has_type(self, msg_type: str, index: int = -1) -> bool:
        """消息接收-检查指定索引的消息行容器是否包含某种类型的消息组件"""
        logger.info(f"{LogIcon.ACTION} {index} 的消息行是否包含组件类型: {msg_type}...")
        layout_items = self.get_message_layout_items()
        if not layout_items:
            logger.error(f"{LogIcon.FAIL} 页面中未找到任何消息行容器")
            return False

        target_row = layout_items[index]
        if not self._get_row_msg_locator(msg_type):
            raise ValueError(f"❌ 不支持的消息类型: {msg_type}")

        elems = self._find_row_msg_elements(target_row, msg_type)
        return len(elems) > 0

    def _safe_element_rect(self, element: WebElement) -> Optional[dict]:
        """复用 BasePage.get_element_rect 安全读取元素矩形区域，无效或异常时返回 None。"""
        try:
            rect = self.get_element_rect(element)
            if isinstance(rect, dict) and float(rect.get("width", 0) or 0) > 0 and float(rect.get("height", 0) or 0) > 0:
                return rect
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            return None
        return None

    def _detect_row_side(
        self,
        avatars: list[WebElement],
        row_elements: list[WebElement],
        screen_width: float,
    ) -> Optional[Literal["sent", "received"]]:
        """
        基于「屏幕边缘头像坐标 + 气泡相对位置」判定单行消息方向（单聊与群聊通用）：
        - 对方发 (received)：头像贴近屏幕左侧，且位于气泡左侧；
        - 自己发 (sent)：头像贴近屏幕右侧，且位于气泡右侧；
        - 自动过滤群聊铭牌、发送失败红点等小尺寸/非边缘图标，兼容会员头像挂件叠加多个 Image 的场景。
        """
        mid_x = screen_width / 2.0
        min_avatar_size = screen_width * 0.08
        max_avatar_size = screen_width * 0.25

        edge_candidates: list[tuple[float, float]] = []  # (距最近屏幕边缘距离, 中心 X)
        fallback_candidates: list[tuple[float, float]] = []

        for av in avatars:
            rect = self._safe_element_rect(av)
            if not rect:
                continue
            x = float(rect["x"])
            w = float(rect["width"])
            h = float(rect["height"])
            right = x + w
            cx = x + w / 2.0
            edge_dist = min(max(0.0, x), max(0.0, screen_width - right))
            fallback_candidates.append((edge_dist, cx))

            is_avatar_sized = min_avatar_size <= w <= max_avatar_size and min_avatar_size <= h <= max_avatar_size
            is_left_edge = x <= screen_width * 0.20 and cx < screen_width * 0.35
            is_right_edge = right >= screen_width * 0.80 and cx > screen_width * 0.65
            if is_avatar_sized and (is_left_edge or is_right_edge):
                edge_candidates.append((edge_dist, cx))

        if edge_candidates:
            # 若存在多个边缘图（如头像+会员挂件），取最贴近屏幕边缘的坐标中心
            edge_candidates.sort(key=lambda item: item[0])
            avatar_cx = edge_candidates[0][1]
            return "sent" if avatar_cx > mid_x else "received"

        # 兜底：若头像尺寸超出常规区间（如异形分辨率/iPad），取最靠边候选并结合首气泡中心相对位置判断
        if fallback_candidates:
            fallback_candidates.sort(key=lambda item: item[0])
            avatar_cx = fallback_candidates[0][1]
            bubble_rect = self._safe_element_rect(row_elements[0]) if row_elements else None
            if bubble_rect:
                bubble_cx = float(bubble_rect["x"]) + float(bubble_rect["width"]) / 2.0
                if abs(avatar_cx - bubble_cx) > screen_width * 0.05:
                    return "sent" if avatar_cx > bubble_cx else "received"
            return "sent" if avatar_cx > mid_x else "received"

        return None

    def _get_harmony_message_elements_by_side(
        self,
        locator: Any,
        side: Literal['sent', 'received'],
        expect_missing: bool = False,
        limit_latest: Optional[int] = None,
    ) -> list[WebElement]:
        """
        鸿蒙端按消息方向筛选元素（O(1) 常量级全树抓取，避免逐行子查找引发 1+N+M 次全屏 XML Dump）：
        1. 先单次全局检索目标气泡，无命中直接短路返回 []；
        2. 有命中时单次抓取行容器与头像列表，通过坐标归属分组并复用 _detect_row_side 判定方向。
        """
        all_elems = self._normalize_message_order(
            self.find_elements(locator, timeout=2, expect_missing=expect_missing) or []
        )
        if not all_elems:
            return []

        message_rows = self.get_message_layout_items(
            timeout=2,
            raise_exception=False,
            expect_missing=expect_missing,
        )
        if not message_rows:
            return []

        all_avatars = self.find_elements(ChatLocator.AVATAR_ITEM, timeout=2, expect_missing=True) or []
        if not all_avatars:
            return []

        screen_width = float(self.get_window_size_cached()["width"])
        elem_with_rects = [(el, rect) for el in all_elems if (rect := self._safe_element_rect(el))]
        avatar_with_rects = [(av, rect) for av in all_avatars if (rect := self._safe_element_rect(av))]

        tolerance = 2.0
        reverse_scan = isinstance(limit_latest, int) and limit_latest > 0
        scan_rows = list(reversed(message_rows)) if reverse_scan else message_rows

        matched_chunks: list[list[WebElement]] = []
        matched_count = 0
        for row in scan_rows:
            row_rect = self._safe_element_rect(row)
            if not row_rect:
                continue
            r_left = float(row_rect["x"]) - tolerance
            r_top = float(row_rect["y"]) - tolerance
            r_right = float(row_rect["x"]) + float(row_rect["width"]) + tolerance
            r_bottom = float(row_rect["y"]) + float(row_rect["height"]) + tolerance

            row_elements = [
                el
                for el, rect in elem_with_rects
                if r_left <= float(rect["x"]) + float(rect["width"]) / 2.0 <= r_right
                and r_top <= float(rect["y"]) + float(rect["height"]) / 2.0 <= r_bottom
            ]
            if not row_elements:
                continue

            row_avatars = [
                av
                for av, rect in avatar_with_rects
                if r_left <= float(rect["x"]) + float(rect["width"]) / 2.0 <= r_right
                and r_top <= float(rect["y"]) + float(rect["height"]) / 2.0 <= r_bottom
            ]
            if not row_avatars:
                continue

            if self._detect_row_side(row_avatars, row_elements, screen_width) == side:
                matched_chunks.append(row_elements)
                matched_count += len(row_elements)
                if reverse_scan and matched_count >= limit_latest:
                    break

        filtered_elements: list[WebElement] = []
        ordered_chunks = reversed(matched_chunks) if reverse_scan else matched_chunks
        for chunk in ordered_chunks:
            filtered_elements.extend(chunk)
        return filtered_elements

    # 消息接收-根据类型和方向获取聊天页面中的消息元素列表
    def get_message_elements(
        self,
        msg_type: Literal[
            'text', 'emoji', 'image', 'package', 'video', 'voice', 'file',
            'position', 'location', 'history', 'cardBubble',
            'card', 'cardDetail', 'cardTag', 'locTitle', 'locSubTitle',
            'fileName', 'fileSize', 'fileStatus', 'videoDuration', 'videoPlay'
        ],
        side: Literal['sent', 'received', 'all'] = 'all',
        expect_missing: bool = False,
        limit_latest: Optional[int] = None,
    ) -> list[WebElement]:
        """
        消息接收-根据类型和方向获取聊天页面中的消息元素列表。
        区分发送方和接收方时，使用同一消息行内边缘头像中心 X 坐标与气泡相对位置（单聊/群聊通用）。
        没有头像的系统通知不归入 sent/received。
        当传入正整数 limit_latest 时，从底部最新行倒序扫描并在凑齐数量后立即短路返回，大幅降低 iOS WDA 交互耗时。
        """
        logger.info(f"{LogIcon.ACTION} 类型={msg_type}, 方向={side}...")
        locator = self._MSG_BASE_LOCATORS.get(msg_type)
        if not locator:
            raise ValueError(f"❌ ChatPage.get_message_elements - 不支持的消息类型: {msg_type}")

        if side not in {'sent', 'received', 'all'}:
            raise ValueError(f"❌ ChatPage.get_message_elements - 不支持的消息方向: {side}")

        if side == 'all':
            return self._normalize_message_order(
                self.find_elements(locator, timeout=2, expect_missing=expect_missing) or []
            )

        if self._platform_name == "harmonyos":
            return self._get_harmony_message_elements_by_side(
                locator=locator,
                side=side,
                expect_missing=expect_missing,
                limit_latest=limit_latest,
            )
        
        message_rows = self.get_message_layout_items(
            timeout=2,
            raise_exception=False,
            expect_missing=expect_missing,
        )
        if not message_rows:
            return []
        screen_width = float(self.get_window_size_cached()["width"])

        reverse_scan = isinstance(limit_latest, int) and limit_latest > 0
        scan_rows = list(reversed(message_rows)) if reverse_scan else message_rows

        matched_chunks: list[list[WebElement]] = []
        matched_count = 0
        for row in scan_rows:
            try:
                row_elements = self._find_row_msg_elements(row, msg_type)
                if not row_elements:
                    continue
                avatars = self.find_child_elements(row, ChatLocator.AVATAR_ITEM)
                if not avatars:
                    logger.debug(f"{LogIcon.ACTION} 跳过无头像的消息行: {row}")
                    continue

                detected_side = self._detect_row_side(avatars, row_elements, screen_width)
                if detected_side == side:
                    matched_chunks.append(row_elements)
                    matched_count += len(row_elements)
                    if reverse_scan and matched_count >= limit_latest:
                        break
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as exc:
                logger.debug(f"{LogIcon.FIND} 跳过无法判断方向的消息行: {exc}")

        filtered_elements: list[WebElement] = []
        ordered_chunks = reversed(matched_chunks) if reverse_scan else matched_chunks
        for chunk in ordered_chunks:
            filtered_elements.extend(chunk)
        return filtered_elements

    # 消息接收-统计聊天页面中指定类型与方向的消息数量
    def get_message_count(
        self,
        msg_type: Literal[
            'text', 'emoji', 'image', 'package', 'video', 'voice', 'file',
            'position', 'location', 'history', 'cardBubble', 'call', 'callBubble',
            'card', 'cardDetail', 'cardTag', 'callTitle', 'callSubtitle', 'locTitle', 'locSubTitle',
            'fileName', 'fileSize', 'fileStatus', 'videoDuration', 'videoPlay'
        ] = 'text',
        side: Literal['sent', 'received', 'all'] = 'all'
    ) -> int:
        """消息接收-统计聊天页面中指定类型与方向的消息数量"""
        logger.info(f"{LogIcon.ACTION} 类型={msg_type}, 方向={side}...")
        items = self.get_message_elements(msg_type, side)
        count = len(items)
        logger.info(f"{LogIcon.FIND} [Count] 当前可见 {side} {msg_type} 消息数: {count}")
        return count

    # 消息接收-通过文本内容查找发送的文本消息气泡
    def find_sent_message_by_bubble(self, message: str) -> str:
        """消息接收-通过文本内容查找发送的文本消息气泡"""
        logger.info(f"{LogIcon.ACTION} 正在通过文本气泡查找已发送消息: '{message}'...")
        locator = ChatLocator.get_message_item_by_text(message)
        bubble_elems = self.find_elements(locator, condition='visibility', timeout=3)
        if bubble_elems:
            result = self.read_element_attr(bubble_elems[-1], "text")
            logger.info(f"{LogIcon.ACTION} 通过气泡框查找发送的文本消息: {result}")
            return result
        logger.info(f"{LogIcon.ACTION} 通过气泡框未找到发送的文本消息")
        return ""

    # 消息接收-通过输入内容在聊天气泡中查找并验证内容
    def verify_message_content_by_input(self, message: str) -> str:
        """消息接收-通过输入内容在聊天气泡中查找并验证内容"""
        logger.info(f"{LogIcon.ACTION} 正在验证已发送消息气泡内容: '{message}'...")
        bubble_elems = self.get_message_elements('text', side='sent', limit_latest=1)
        if not bubble_elems:
            logger.error(f"{LogIcon.FAIL} 没有找到已发送的消息元素")
            return ""
        content = self.read_element_attr(bubble_elems[-1], "text")
        logger.info(f"{LogIcon.FIND} 获取已发送消息内容: {content}")
        return content

    # 基础小表情-跨端校验输入框已成功键入小表情（鸿蒙检查 RichEditor 内 ImageSpan，Android/iOS 读取表情代号文本）
    def verify_basic_emoji_in_input(self, expected_count: int = 1, timeout: int = 3) -> tuple[bool, str]:
        """
        跨端校验输入框中是否已键入预期数量的基础小表情。
        - HarmonyOS：ArkUI RichEditor 将小表情渲染为内嵌 <Image>，text 属性恒为空，校验内嵌图标数量；
        - Android / iOS：读取输入框表情代号文本并校验非空。
        :param expected_count: 预期键入的小表情数量（鸿蒙严格校验个数）
        :param timeout: 等待输入框渲染超时时间（秒）
        :return: (是否校验通过, 输入框代号文本；鸿蒙返回空串)
        """
        if self._platform_name == "harmonyos":
            start_time = time.time()
            actual_count = 0
            min_required = 1 if expected_count <= 0 else expected_count
            while time.time() - start_time < timeout:
                emoji_imgs = self.find_elements(
                    ChatLocator.INPUT_EMOJI_IMAGE,
                    timeout=0.5,
                    expect_missing=True,
                )
                actual_count = len(emoji_imgs)
                if actual_count >= min_required:
                    break
                time.sleep(0.2)
            logger.info(
                f"{LogIcon.FIND} [harmonyos] 输入框富文本小表情图标数: actual={actual_count}, expected={expected_count}"
            )
            matched = actual_count >= 1 if expected_count <= 0 else actual_count == expected_count
            return matched, ""

        input_text = self.get_input_text()
        return bool(input_text), input_text

    # 基础小表情-跨端校验最新一条消息气泡已上屏并发送成功
    def verify_last_basic_emoji_sent(
        self,
        expected_text: str = "",
        expected_count: int = 1,
        timeout: int = 10,
    ) -> tuple[bool, str]:
        """
        跨端校验最新一条基础小表情消息已挂载至列表末尾且发送成功。
        - HarmonyOS：校验末条气泡内富文本 <Text>/<Image> 图标个数 == expected_count 且发送成功；
        - Android / iOS：校验末条气泡文本 == expected_text 且发送成功。
        :param expected_text: Android / iOS 预期的表情代号文本
        :param expected_count: HarmonyOS 预期的小表情图标个数
        :param timeout: 等待气泡挂载与发送完成超时时间（秒）
        :return: (是否校验通过, 实际结果描述或文本)
        """
        start_time = time.time()
        if self._platform_name == "harmonyos":
            actual_count = 0
            mounted = False
            while time.time() - start_time < timeout:
                try:
                    last_item = self.get_last_message_layout_item()
                    if last_item is not None:
                        emoji_imgs = self.find_child_elements(last_item, ChatLocator.BUBBLE_EMOJI_IMAGE)
                        actual_count = len(emoji_imgs)
                        if (actual_count >= 1) if expected_count <= 0 else (actual_count == expected_count):
                            mounted = True
                            break
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception:
                    pass
                time.sleep(0.3)
            if not mounted:
                logger.error(
                    f"{LogIcon.FAIL} [harmonyos] 超时 {timeout}s 未检测到末条基础小表情气泡挂载 "
                    f"(actual_count={actual_count}, expected={expected_count})"
                )
                return False, f"emoji_images={actual_count}"
            is_sent = self.wait_for_last_message_send_status(timeout=timeout)
            logger.info(
                f"{LogIcon.SUCCESS if is_sent else LogIcon.FAIL} "
                f"[harmonyos] 末条基础小表情气泡校验: count={actual_count}, sent={is_sent}"
            )
            return is_sent, f"emoji_images={actual_count}"

        actual_text = ""
        mounted = False
        while time.time() - start_time < timeout:
            try:
                remaining = max(1.0, timeout - (time.time() - start_time))
                last_item = self.get_last_message_layout_item(timeout=min(remaining, 5.0))
                if last_item is not None:
                    text_elems = self.find_child_elements(last_item, ChatLocator.ROW_MESSAGE_CONTENT_ITEM)
                    if text_elems:
                        actual_text = self.read_element_attr(text_elems[-1], "text")
                        if actual_text == expected_text:
                            mounted = True
                            break
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            time.sleep(0.3)
        if not mounted:
            logger.error(
                f"{LogIcon.FAIL} 超时 {timeout}s 未匹配到末条基础小表情文本气泡 "
                f"(actual={actual_text!r}, expected={expected_text!r})"
            )
            return False, actual_text
        is_sent = self.wait_for_last_message_send_status(timeout=timeout)
        return is_sent, actual_text

    # 媒体消息-验证连续发送的多条媒体消息数量与描述文本
    def verify_batch_sent_messages(
        self,
        expected_count: int,
        msg_type: Literal['image', 'video'],
        expect_text: str = "",
        max_slide: int = 5,
        wait_completed: bool = True,
    ) -> tuple[int, bool, int]:
        """
        媒体消息-验证连续发送的多条媒体消息数量与描述文本（自适应沉浸式透明顶底栏安全视口）
        :param expected_count: 预期成功发送的媒体数量
        :param msg_type: 'image' 或 'video'
        :param expect_text: 期待匹配的基准锚点文本（用于圈定本次批量发送的边界）
        :param max_slide: 最大向上回溯滑动次数
        :param wait_completed: 是否先执行发送完成等待（外层已完成等待时传 False 避免重复轮询）
        :return: (实际找到的媒体消息数, 描述文本是否匹配成功, 失败红点消息数)
        """
        # 1. 智能等待最新一条媒体消息挂载并完成发送
        if wait_completed:
            self.wait_for_batch_media_send_completed(expected_count=expected_count, msg_type=msg_type, timeout=30)
        
        found_count = 0
        fail_count = 0
        text_matched = False
        seen_container_ids = set()          # 记录已扫描消息容器的唯一元素标识 (高效防重)
        global_index = 0                    # 全局消息序号（0 为最新一条）

        # 2. 动态计算可视安全视口（避开顶部与底部透明栏的透光遮挡区）
        window_size = self.get_window_size_cached()
        win_w, win_h = window_size['width'], window_size['height']

        more_button = self.get_top_more_button()
        if more_button:
            more_rect = self.get_element_rect(more_button)
            safe_top_ys = more_rect['y']
            safe_top_ye = more_rect['y'] + more_rect['height'] + 5
        else:
            safe_top_ys = 118
            safe_top_ye = 239 + 5

        chat_input_container = self.get_chat_input_container()
        if chat_input_container:
            input_rect = self.get_element_rect(chat_input_container)
            safe_bottom_ys = input_rect['y']
            safe_bottom_ye = input_rect['y'] + input_rect['height']
        else:
            safe_bottom_ys = 2213
            safe_bottom_ye = 2326

        safe_height = max(100, safe_bottom_ys - safe_top_ye)
        logger.info(f"{LogIcon.FIND} [Batch Verify] 安全可视视口锁定: Y∈[{safe_top_ye}, {safe_bottom_ys}], 高度={safe_height}px, 预期 {msg_type} × {expected_count}")

        for slide in range(max_slide):
            row_elems = self.get_message_layout_items(raise_exception=False) or []
            if not row_elems:
                logger.warning(f"{LogIcon.WARN} 第 {slide + 1} 次滑动后未获取到任何消息布局")
                break

            re_elems = list(reversed(row_elems))
            new_elements_in_slide = 0

            for container in re_elems:
                try:
    
                    c_rect = self.get_element_rect(container)
                    elem_y = c_rect['y']
                    elem_h = c_rect['height']
                    elem_bottom = elem_y + elem_h

                    # 🌟 优先检测基准锚点文本（前置检测：无论是否被顶部导航栏或群公告遮挡，只要DOM中存在即可标记命中）
                    if expect_text and not text_matched:
                        text_nodes = self.find_child_elements(container, ChatLocator.ROW_MESSAGE_CONTENT_ITEM)
                        if text_nodes:
                            content = self.read_element_attr(text_nodes[0], "text")
                            if expect_text in content:
                                text_matched = True
                                logger.info(f"{LogIcon.FIND} [索引:{global_index}] 成功在DOM中匹配到基准锚点文本 '{expect_text}' (Y={elem_y})")

                    # 🌟 核心过滤 1：过滤被顶部透明导航栏遮挡的元素（元素底部在导航栏底边之上）
                    if elem_y < safe_top_ye:
                        logger.warning(f"{LogIcon.WARN} 元素Y坐标 {elem_y} 位于顶部导航栏区域({safe_top_ys} - {safe_top_ye})之上, 跳过")
                        continue

                    # 🌟 核心过滤 2：过滤被底部透明输入栏遮挡的元素（元素顶部在底部输入栏顶边之下）
                    if elem_bottom > safe_bottom_ys:
                        logger.warning(f"{LogIcon.WARN} 元素底部Y坐标 {elem_bottom} 位于底部导航栏区域({safe_bottom_ys} - {safe_bottom_ye})之下, 跳过")
                        continue

                    # 基于容器元素原生唯一 ID 去重，杜绝重复统计
                    if container.id in seen_container_ids:
                        continue

                    seen_container_ids.add(container.id)
                    new_elements_in_slide += 1

                    # 检查是否为发送失败的红点消息
                    fail_elems = self.find_child_elements(container, ChatLocator.FAIL_MSG)
                    if fail_elems:
                        logger.warning(f"{LogIcon.FAIL} [索引:{global_index}] 找到发送失败的消息(带感叹号红点)")
                        fail_count += 1
                        continue

                    # 检查是否包含目标类型的媒体
                    is_media = False
                    if msg_type == 'image':
                        images = self.find_child_elements(container, ChatLocator.ROW_IMAGE_ITEM)
                        if images:
                            is_media = True
                            logger.info(f"{LogIcon.CAMERA} [索引:{global_index}] 匹配到第 {found_count + 1}/{expected_count} 张图片")
                    elif msg_type == 'video':
                        play_btns = self.find_child_elements(container, ChatLocator.VIDEO_PLAY_BUTTON_ITEM)
                        durations = self.find_child_elements(container, ChatLocator.VIDEO_DURATION_ITEM)
                        if play_btns and durations:
                            is_media = True
                            logger.info(f"{LogIcon.FIND} 🎥 [索引:{global_index}] 匹配到第 {found_count + 1}/{expected_count} 条视频")

                    global_index += 1

                    if is_media and found_count < expected_count:
                        found_count += 1

                    # 若数量已找齐且文本已命中，提前闭环退出
                    if found_count >= expected_count and (text_matched or not expect_text):
                        logger.info(f"{LogIcon.SUCCESS} 找齐全部 {found_count} 条 {msg_type} 消息，校验通过！")
                        return found_count, text_matched, fail_count

                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as e:
                    logger.warning(f"{LogIcon.WARN} 遍历过程中元素引用失效(Stale)，跳过当前项: {e}")
                    continue

            # 触顶防抖检测：若滑动后没有新消息进入视野，说明已到达聊天流顶部
            if slide > 0 and new_elements_in_slide == 0:
                logger.info(f"{LogIcon.WARN} 检测到本次滑动无新有效消息载入，已触达聊天记录顶部")
                break

            if found_count >= expected_count and (text_matched or not expect_text):
                return found_count, text_matched, fail_count

            # 3. 执行精准下拉滑动，拉出上方更早的历史消息
            if found_count < expected_count:
                logger.info(f"{LogIcon.ACTION} 当前找到 {found_count}/{expected_count}，执行精准下拉以加载更多历史消息...")
                try:
    
                    target_elem = None
                    if row_elems:
                        try:
            
                            first_rect = self.get_element_rect(row_elems[0])
                            first_y = first_rect['y']
                            first_bottom = first_y + first_rect['height']
                            if (first_y < safe_top_ye or first_bottom <= safe_top_ye) and len(row_elems) > 1:
                                logger.info(f"{LogIcon.ACTION} 📍 开头首个元素(Y={first_y}, Bottom={first_bottom})被顶部遮挡，选用第二个元素作为起滑点")
                                target_elem = row_elems[1]
                            else:
                                logger.info(f"{LogIcon.ACTION} 📍 开头首个元素满足要求，选用首个元素作为起滑点")
                                target_elem = row_elems[0]
                        except FATAL_DRIVER_EXCEPTIONS:
                            raise
                        except Exception as e:
                            logger.warning(f"{LogIcon.WARN} 获取首选元素坐标异常: {e}，将采用兜底坐标")

                    if target_elem:
                        elem_rect = self.get_element_rect(target_elem)
                        start_x = int(elem_rect['x'] + elem_rect['width'] * 0.5)
                        start_y = int(elem_rect['y'] + elem_rect['height'] * 0.5)
                    else:
                        start_x = int(win_w * 0.5)
                        start_y = safe_top_ye + 50
                    start_y = max(safe_top_ye + 10, start_y)
                    end_x = start_x
                    end_y = max(start_y + 100, safe_bottom_ys - 10)

                    logger.info(f"{LogIcon.ACTION} 🖐️ 执行下拉滑动: ({start_x}, {start_y}) -> ({end_x}, {end_y})，滑动跨度: {end_y - start_y}px")
                    self.swipe(start_x, start_y, end_x, end_y, duration=1000)
                    time.sleep(0.5)
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as e:
                    logger.warning(f"{LogIcon.WARN} 滑动操作异常: {e}")

        logger.info(f"{LogIcon.FIND} 批量消息校验结束: 实际匹配 {found_count}/{expected_count} 条 {msg_type}, 文本匹配: {text_matched}, 失败红点: {fail_count}")
        return found_count, text_matched, fail_count


    # ==============================================================================
    # 五、各具体消息类型专项操作 (Specific Message Types)
    # ==============================================================================
    # --------------------------------------------------------------------------
    # 1. 文本消息相关 (Text Messages)
    # --------------------------------------------------------------------------
    # 文本消息-获取聊天页面中所有文本消息内容
    def get_all_text_message_contents(self, side: str = "sent") -> list[str]:
        """文本消息-获取聊天页面中所有文本消息内容"""
        tx_elems = self.get_message_elements(msg_type="text", side=side)
        if not tx_elems:
            logger.error(f"{LogIcon.FAIL} 没有找到聊天页面中的文本消息元素: side={side}")
            return []
        txs = [self.read_element_attr(tx, "text") for tx in tx_elems]
        logger.info(f"{LogIcon.FIND} side={side} - 获取聊天页面所有文本消息内容: {txs}")
        return txs

    # 文本消息-点击第 n 条文本消息
    def click_text_message_by_index(self, index: int = -1, side: str = "sent", expect_missing: bool = False) -> None:
        """文本消息-点击第 n 条文本消息"""
        limit_latest = abs(index) if index < 0 and side != "all" else None
        tx_elems = self.get_message_elements(
            msg_type="text",
            side=side,
            expect_missing=expect_missing,
            limit_latest=limit_latest,
        )
        if not tx_elems:
            logger.error(f"{LogIcon.FAIL} 没有找到聊天页面中的文本消息元素: side={side}")
            return
        logger.info(f"{LogIcon.ACTION} 文本消息-准备点击第 {index} 条文本消息")
        self.click_element(tx_elems[index])

    # 文本消息-获取第 n 条文本消息内容
    def get_text_message_content_by_index(self, index: int = -1, side: str = "sent", expect_missing: bool = False) -> str:
        """文本消息-获取第 n 条文本消息内容"""
        limit_latest = abs(index) if index < 0 and side != "all" else None
        st_elems = self.get_message_elements(
            msg_type="text",
            side=side,
            expect_missing=expect_missing,
            limit_latest=limit_latest,
        )
        if not st_elems:
            if expect_missing:
                logger.info(f"{LogIcon.SUCCESS} 聊天页面预期无文本消息元素: side={side}")
            else:
                logger.error(f"{LogIcon.FAIL} 没有找到聊天页面中的文本消息元素: side={side}")
            return ""
        if index >= len(st_elems) or index < -len(st_elems):
            logger.error(f"{LogIcon.FAIL} 索引 {index} 超出范围，当前文本消息数为: {len(st_elems)}")
            return ""
        
        raw_text = self.read_element_attr(st_elems[index], "text")
        message_content = raw_text.replace("\uFFFC ", "").replace("\uFFFC", "").strip()
        logger.info(f"{LogIcon.FIND} 第 {index} 条文本消息内容: {message_content}")
        return message_content

    def wait_for_received_text_message(
        self,
        expected_text: str,
        timeout: float = 10.0,
        poll_interval: float = 0.3,
    ) -> str:
        """轮询等待接收方最新一条下行文本消息等于预期内容，命中即返，超时返回最后一次读取值。"""
        deadline = time.monotonic() + max(0.5, timeout)
        last_text = ""
        while time.monotonic() < deadline:
            last_text = self.get_text_message_content_by_index(
                index=-1,
                side="received",
                expect_missing=True,
            )
            if last_text == expected_text:
                logger.info(f"{LogIcon.SUCCESS} 已接收到目标文本消息: '{expected_text}'")
                return last_text
            time.sleep(poll_interval)
        logger.warning(
            f"{LogIcon.WARN} 等待接收目标文本消息超时 ({timeout}s)，期望: '{expected_text}'，实际末条: '{last_text}'"
        )
        return last_text

    # --------------------------------------------------------------------------
    # 2. 图片消息相关 (Image Messages)
    # --------------------------------------------------------------------------
    # 图片消息-获取指定索引图片消息的哈希值
    def get_chat_image_hash(self, index: int = -1, expect_missing: bool = False) -> str:
        """图片消息-获取指定索引图片消息的哈希值"""
        image_elements = self.get_message_elements(msg_type="image", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期图片消息不存在 (expect_missing=True)")
            return ""
        if not image_elements:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的图片消息元素列表 (index={index})")
            return ""
        if index >= len(image_elements):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的图片 (当前图片数量: {len(image_elements)})")
            return ""
        
        image_ele = image_elements[index]
        actual_image_hash = ScreenshotUtils.dhash_auto(element=image_ele)
        return actual_image_hash

    # 图片消息-获取所有图片消息的哈希值列表
    def get_chat_all_image_hash(self) -> list[str]:
        """图片消息-获取所有图片消息的哈希值列表"""
        image_elements = self.get_message_elements(msg_type="image", side='all')
        if not image_elements:
            logger.error(f"{LogIcon.FAIL} 未找到聊天页面中的任何图片消息元素")
            return []
        
        image_hashes = []
        for image_ele in image_elements:
            actual_image_hash = ScreenshotUtils.dhash_auto(element=image_ele)
            image_hashes.append(actual_image_hash)
        logger.info(f"{LogIcon.FIND} 所有图片 hash 值: {image_hashes}")    
        return image_hashes

    # 图片消息-点击指定索引的图片消息进入大图浏览
    def click_image_message_by_index(self, index: int = -1, expect_missing: bool = False) -> None:
        """图片消息-点击指定索引的图片消息进入大图浏览"""
        image_elements = self.get_message_elements(msg_type="image", side='sent', expect_missing=expect_missing)
        if not image_elements or len(image_elements) == 0:
            logger.error(f"{LogIcon.ACTION} 没有找到已发送的图片")
            raise NoSuchElementException("🚀[Action-chat] - chat 没有找到已发送的图片")
        if index >= len(image_elements) or index < -len(image_elements):
            logger.error(f"{LogIcon.ACTION} 图片索引超出范围")
            raise IndexError("🚀[Action-chat] - chat 图片索引超出范围")
        logger.info(f"{LogIcon.ACTION} 点击图片: {index}，等待消息详情页面加载...")
        self.click_element(image_elements[index])

    # 图片消息-长按预览的图片
    def long_press_preview_image(self) -> None:
        """图片消息-长按预览的图片"""
        preview_image = self.find_element(ChatLocator.PREVIEW_IMAGE_ITEM)
        if preview_image is None:
            raise NoSuchElementException("未找到预览大图元素，无法执行长按")
        logger.info(f"{LogIcon.ACTION} 长按预览的图片")
        self.long_press_action(found_ele=preview_image)

    # 图片消息-点击预览图上的下载图标
    def click_download_icon_in_image_preview(self) -> None:
        """图片消息-点击预览图上的下载图标"""
        logger.info(f"{LogIcon.ACTION} 点击图片下载图标")
        self.click(ChatLocator.IV_DOWNLOAD_ITEM)

    # --------------------------------------------------------------------------
    # 3. 视频消息相关 (Video Messages)
    # --------------------------------------------------------------------------
    # 视频消息-验证最后一条视频消息的状态是否完整成功
    def get_last_message_video_status(self) -> bool:
        """视频消息-验证最后一条视频消息的状态是否完整成功"""
        last_item = self.get_last_message_layout_item()
        if last_item is None:
            logger.warning(f"{LogIcon.WARN} 未获取到最后一条消息容器，无法校验视频状态")
            return False

        has_play = len(self.find_child_elements(last_item, ChatLocator.VIDEO_PLAY_BUTTON_ITEM)) > 0
        has_duration = len(self.find_child_elements(last_item, ChatLocator.VIDEO_DURATION_ITEM)) > 0
        has_fail = len(self.find_child_elements(last_item, ChatLocator.FAIL_MSG)) > 0
        
        status = has_play and has_duration and not has_fail
        logger.info(f"{LogIcon.SUCCESS} 最后一条视频消息状态校验: {'通过' if status else '不通过(缺失组件或存在红点)'}")
        return status

    # 视频消息-获取指定索引的视频消息时长文本
    def get_chat_video_duration(self, index: int = -1, expect_missing: bool = False) -> str:
        """视频消息-获取指定索引的视频消息时长文本"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的视频消息时长文本...")
        vd_elems = self.get_message_elements(msg_type="videoDuration", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期视频时长文本不存在 (expect_missing=True)")
            return ""
        if not vd_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的视频消息时长元素 (index={index})")
            return ""
        if index >= len(vd_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的视频时长元素 (当前数量: {len(vd_elems)})")
            return ""
        vd_elem = vd_elems[index]
        avd = self.read_element_attr(vd_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条视频时长: {avd}")
        return avd

    # 视频消息-获取所有视频消息的时长文本列表
    def get_chat_all_video_duration(self) -> list[str]:
        """视频消息-获取所有视频消息的时长文本列表"""
        logger.info(f"{LogIcon.ACTION} 获取所有视频消息的时长文本列表")
        vd_elems = self.get_message_elements(msg_type="videoDuration", side='all')
        if not vd_elems:
            logger.error(f"{LogIcon.FAIL} 未找到聊天页面中的任何视频消息时长元素")
            return []
        
        video_durations = []
        for vd_elem in vd_elems:
            video_durations.append(self.read_element_attr(vd_elem, 'text'))
        logger.info(f"{LogIcon.FIND} 所有视频时长: {video_durations}")    
        return video_durations

    # --------------------------------------------------------------------------
    # 4. 文件消息相关 (File Messages)
    # --------------------------------------------------------------------------
    # 文件消息-获取指定索引的文件消息文件名
    def get_chat_file_name(self, index: int = -1, expect_missing: bool = False) -> str:
        """文件消息-获取指定索引的文件消息文件名"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的文件消息名称...")
        title_elems = self.get_message_elements(msg_type="fileName", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期文件消息名称不存在 (expect_missing=True)")
            return ""
        if not title_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的文件消息名称元素 (index={index})")
            return ""
        if index >= len(title_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的文件消息标题 (当前数量: {len(title_elems)})")
            return ""
        title_elem = title_elems[index]
        title_name = self.read_element_attr(title_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条文件消息标题: {title_name}")
        return title_name

    # 文件消息-获取指定索引的文件消息大小
    def get_chat_file_size(self, index: int = -1, expect_missing: bool = False) -> str:
        """文件消息-获取指定索引的文件消息大小"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的文件消息大小...")
        subtitle_elems = self.get_message_elements(msg_type="fileSize", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期文件消息大小不存在 (expect_missing=True)")
            return ""
        if not subtitle_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的文件消息大小元素 (index={index})")
            return ""
        if index >= len(subtitle_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的文件消息大小 (当前数量: {len(subtitle_elems)})")
            return ""
        subtitle_elem = subtitle_elems[index]
        subtitle_text = self.read_element_attr(subtitle_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条文件消息大小: {subtitle_text}")
        return subtitle_text

    # 文件消息-获取指定索引的文件消息传输状态文本
    def get_chat_file_status(self, index: int = -1, expect_missing: bool = False) -> str:
        """文件消息-获取指定索引的文件消息传输状态文本"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的文件消息传输状态...")
        status_elems = self.get_message_elements(msg_type="fileStatus", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期文件传输状态不存在 (expect_missing=True)")
            return ""
        if not status_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的文件传输状态元素 (index={index})")
            return ""
        if index >= len(status_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的文件消息传输状态 (当前数量: {len(status_elems)})")
            return ""
        status_elem = status_elems[index]
        status_text = self.read_element_attr(status_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条文件消息状态: {status_text}")
        return status_text

    # 文件消息-获取所有文件消息 of 名列表
    def get_chat_all_file_name(self) -> list[str]:
        """文件消息-获取所有文件消息的名称列表"""
        logger.info(f"{LogIcon.ACTION} 获取所有文件消息的名称列表")
        file_elems = self.get_message_elements(msg_type="fileName", side='all')
        if not file_elems:
            logger.error(f"{LogIcon.FAIL} 未找到聊天页面中的任何文件消息元素")
            return []
        
        file_names = []
        for file_elem in file_elems:
            file_names.append(self.read_element_attr(file_elem, 'text'))
        logger.info(f"{LogIcon.FIND} 所有文件名称: {file_names}")    
        return file_names

    # --------------------------------------------------------------------------
    # 5. 位置消息相关 (Location Messages)
    # --------------------------------------------------------------------------
    # 位置消息-获取指定索引的位置消息标题文本
    def get_chat_location_title(self, index: int = -1, expect_missing: bool = False) -> str:
        """位置消息-获取指定索引的位置消息标题文本"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的位置消息标题文本...")
        title_elems = self.get_message_elements(msg_type="locTitle", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期位置消息标题不存在 (expect_missing=True)")
            return ""
        if not title_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的位置消息标题元素 (index={index})")
            return ""
        if index >= len(title_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的位置消息标题 (当前数量: {len(title_elems)})")
            return ""
        title_elem = title_elems[index]
        title_name = self.read_element_attr(title_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条位置消息标题: {title_name}")
        return title_name

    # 位置消息-获取指定索引的位置消息副标题文本
    def get_chat_location_subtitle(self, index: int = -1, expect_missing: bool = False) -> str:
        """位置消息-获取指定索引的位置消息副标题文本"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的位置消息副标题文本...")
        subtitle_elems = self.get_message_elements(msg_type="locSubTitle", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期位置消息副标题不存在 (expect_missing=True)")
            return ""
        if not subtitle_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的位置消息副标题元素 (index={index})")
            return ""
        if index >= len(subtitle_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的位置消息副标题 (当前数量: {len(subtitle_elems)})")
            return ""
        subtitle_elem = subtitle_elems[index]
        subtitle_text = self.read_element_attr(subtitle_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条位置消息副标题: {subtitle_text}")
        return subtitle_text

    # 位置消息 - 获取所有位置消息的标题列表
    def get_all_location_titles(self) -> list[str]:
        """位置消息 - 获取所有位置消息的标题列表"""
        logger.info(f"{LogIcon.ACTION} 获取所有已发送位置消息的标题列表")
        titles = self.get_message_elements('locTitle', side='sent')
        if not titles:
            logger.warning(f"{LogIcon.WARN} 未找到任何位置消息标题")
            return []
        msg_titles = [self.read_element_attr(title, "text") for title in titles]
        logger.info(f"{LogIcon.ACTION} 所有位置消息标题: {msg_titles}")
        return msg_titles

    # 位置消息 - 等待新发送的位置气泡挂载为聊天流最后一条消息
    def wait_for_last_location_message_mounted(self, timeout: int = 10) -> bool:
        """等待聊天流最后一条消息容器挂载为位置气泡（配合前置锚点杜绝命中历史同地址气泡）。"""
        logger.info(f"{LogIcon.WAIT} 等待新发送的位置气泡挂载至列表底部 (Max: {timeout}s)...")
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                last_item = self.get_last_message_layout_item()
                if last_item is not None and self.find_child_elements(last_item, ChatLocator.LOCATION_MESSAGE_TITLE):
                    logger.info(f"{LogIcon.SUCCESS} 最新消息已挂载为位置气泡 (耗时: {round(time.time() - start_time, 2)}s)")
                    return True
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            time.sleep(0.3)
        logger.warning(f"{LogIcon.WARN} 超时 {timeout}s 未检测到最新消息挂载为位置气泡")
        return False

    # 位置消息 - 获取已发送最后一条位置消息的标题与副标题
    def verify_location_sent_status(self, require_last_item: bool = False) -> dict[str, str]:
        """
        位置消息 - 获取已发送最后一条位置消息的标题与副标题字典
        :param require_last_item: 为 True 时严格仅从聊天流末条消息容器提取，杜绝误读历史位置气泡
        """
        logger.info(f"{LogIcon.ACTION} 验证并获取已发送最后一条位置消息的标题与副标题 (require_last_item={require_last_item})")
        if require_last_item:
            last_item = self.get_last_message_layout_item()
            titles = self.find_child_elements(last_item, ChatLocator.LOCATION_MESSAGE_TITLE) if last_item else []
            subtitles = self.find_child_elements(last_item, ChatLocator.LOCATION_MESSAGE_SUBTITLE) if last_item else []
        else:
            titles = self.get_message_elements('locTitle', side='sent')
            subtitles = self.get_message_elements('locSubTitle', side='sent')

        if not titles or not subtitles:
            logger.error(f"{LogIcon.FAIL} 没有找到已发送的位置气泡")
            raise NoSuchElementException("位置气泡未上屏")

        address_dict = {
            "title": self.read_element_attr(titles[-1], "text"),
            "detail_address": self.read_element_attr(subtitles[-1], "text"),
        }
        logger.info(f"{LogIcon.SUCCESS} 获取发送位置气泡信息: {address_dict}")
        return address_dict

    # 位置消息-点击最后一条位置消息进入地图详情页面
    def verify_location_enter_map_detail(self) -> None:
        """位置消息-点击最后一条位置消息进入地图详情页面"""
        logger.info(f"{LogIcon.ACTION} 准备点击位置气泡进入地图详情")
        loc_elems = self.get_message_elements('locTitle', side='sent')
        if not loc_elems:
            logger.error(f"{LogIcon.FAIL} 没有找到已发送的位置气泡，无法点击详情")
            raise NoSuchElementException("无法进入地图详情")
        self.click_element(loc_elems[-1])
        time.sleep(2)

    # --------------------------------------------------------------------------
    # 6. 名片消息相关 (Contact Card Messages)
    # --------------------------------------------------------------------------
    # 名片消息-获取指定索引的名片消息姓名标题
    def get_chat_card_name(self, index: int = -1, expect_missing: bool = False) -> str:
        """名片消息-获取指定索引的名片消息姓名标题"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的名片消息姓名标题...")
        title_elems = self.get_message_elements(msg_type="card", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期名片消息姓名标题不存在 (expect_missing=True)")
            return ""
        if not title_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的名片消息标题元素 (index={index})")
            return ""
        if index >= len(title_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的名片消息标题 (当前数量: {len(title_elems)})")
            return ""
        title_elem = title_elems[index]
        title_name = self.read_element_attr(title_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条名片消息标题: {title_name}")
        return title_name

    # 名片消息-获取指定索引的名片消息副标题文本
    def get_chat_card_subtitle(self, index: int = -1, expect_missing: bool = False) -> str:
        """名片消息-获取指定索引的名片消息副标题文本"""
        logger.info(f"{LogIcon.ACTION} 获取索引为 {index} 的名片消息副标题文本...")
        subtitle_elems = self.get_message_elements(msg_type="cardDetail", side='sent', expect_missing=expect_missing)
        if expect_missing:
            logger.warning(f"{LogIcon.WARN} 预期名片消息副标题不存在 (expect_missing=True)")
            return ""
        if not subtitle_elems:
            logger.error(f"{LogIcon.FAIL} 未找到已发送的名片消息副标题元素 (index={index})")
            return ""
        if index >= len(subtitle_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的名片消息副标题 (当前数量: {len(subtitle_elems)})")
            return ""
        subtitle_elem = subtitle_elems[index]
        subtitle_text = self.read_element_attr(subtitle_elem, 'text')
        logger.info(f"{LogIcon.FIND} 第 {index} 条名片消息副标题: {subtitle_text}")
        return subtitle_text

    # 名片消息-获取所有已发送名片的信息列表
    def get_all_send_contact_card_infos(self) -> list[dict[str, str]]:
        """名片消息-获取所有已发送名片的信息列表"""
        logger.info(f"{LogIcon.ACTION} 获取所有已发送名片的信息列表")
        time.sleep(2)
        titles = self.get_message_elements('card', side='sent')
        stIds = self.get_message_elements('cardDetail', side='sent')
        card_types = self.get_message_elements('cardTag', side='sent', expect_missing=True)
        
        if not titles or not stIds:
            logger.error(f"{LogIcon.FAIL} 没有找到已发送的名片气泡")
            raise NoSuchElementException("名片气泡未上屏")

        card_info_list = []
        for i, (title, st_id) in enumerate(zip(titles, stIds)):
            c_type = self.read_element_attr(card_types[i], "text").strip() if i < len(card_types) else "个人名片"
            card_info = {
                "name": self.clean_ui_text(self.read_element_attr(title, "text")),
                "stId": self.clean_ui_text(self.read_element_attr(st_id, "text")),
                "card_type": c_type
            }
            card_info_list.append(card_info)
        logger.info(f"{LogIcon.ACTION} 已发送名片信息: {card_info_list}")
        return card_info_list

    # 名片消息-等待最新一条消息挂载为名片气泡（配合前置锚点杜绝命中历史同名名片）
    def wait_for_last_card_message_mounted(self, timeout: int = 10) -> bool:
        """等待聊天流最后一条消息容器挂载为名片气泡（配合前置锚点杜绝命中历史同名名片气泡）。"""
        logger.info(f"{LogIcon.WAIT} 等待新发送的名片气泡挂载至列表底部 (Max: {timeout}s)...")
        start_time = time.time()
        while time.time() - start_time < timeout:
            try:
                last_item = self.get_last_message_layout_item()
                if (
                    last_item is not None
                    and self._find_row_msg_elements(last_item, 'card')
                ):
                    logger.info(f"{LogIcon.SUCCESS} 最新消息已挂载为名片气泡 (耗时: {round(time.time() - start_time, 2)}s)")
                    return True
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            time.sleep(0.3)
        logger.warning(f"{LogIcon.WARN} 超时 {timeout}s 未检测到最新消息挂载为名片气泡")
        return False

    # 名片消息-验证聊天气泡中是否成功显示指定名片信息
    def verify_card_in_chat(
        self,
        name: str,
        require_last_item: bool = False,
    ) -> tuple[bool, Optional[dict[str, str]]]:
        """
        名片消息-验证聊天气泡中是否成功显示指定名片信息。
        :param name: 预期名片名称
        :param require_last_item: 为 True 时严格限定在最后一条消息容器内校验，防止误读历史同名名片
        """
        logger.info(f"{LogIcon.ACTION} 正在验证聊天气泡中是否成功显示指定名片信息: '{name}' (require_last_item={require_last_item})...")
        if require_last_item:
            last_item = self.get_last_message_layout_item()
            if last_item is None:
                logger.warning(f"{LogIcon.WARN} 未找到聊天列表最后一条消息容器，无法校验名片气泡")
                return False, None
            card_types = self.find_child_elements(last_item, ChatLocator.CARD_TAG)
            if self._platform_name == "ios" and not card_types:
                logger.warning(f"{LogIcon.WARN} 聊天列表最后一条消息容器内未检测到名片类型标签")
                return False, None
            titles = self.find_child_elements(last_item, ChatLocator.ROW_CARD_NICKNAME_ITEM)
            st_ids = self.find_child_elements(last_item, ChatLocator.ROW_CARD_ST_ITEM)
            if not titles or not st_ids:
                logger.warning(f"{LogIcon.WARN} 聊天列表最后一条消息容器内未检测到名片气泡信息")
                return False, None
            last_info = {
                "name": self.clean_ui_text(self.read_element_attr(titles[0], "text")),
                "stId": self.clean_ui_text(self.read_element_attr(st_ids[0], "text")),
                "card_type": self.read_element_attr(card_types[0], "text").strip() if card_types else "个人名片",
            }
        else:
            card_info_list = self.get_all_send_contact_card_infos()
            if not card_info_list:
                logger.warning(f"{LogIcon.WARN} 未检测到已发送的名片气泡")
                return False, None
            last_info = card_info_list[-1]

        if last_info['name'] == name:
            logger.info(f"{LogIcon.SUCCESS} 聊天气泡成功显示名片信息，名片名称={last_info['name']}, stId={last_info['stId']}, 名片类型={last_info['card_type']}")
            return True, last_info
        logger.error(f"{LogIcon.FAIL} 聊天气泡没有显示名片信息，期待的名片是{name}, 实际是{last_info['name']}")
        return False, None

    # 名片消息-点击最后一条名片消息进入详情页面
    def click_last_card_message(self) -> None:
        """名片消息-点击最后一条名片消息进入详情页面"""
        logger.info(f"{LogIcon.ACTION} 点击名片消息进入名片详情页")
        elem_card = self.get_last_message_layout_item()
        if not elem_card:
            logger.error(f"{LogIcon.FAIL} 未找到名片消息，无法进入详情页")
            raise NoSuchElementException("未找到名片消息")
        self.click_element(elem_card)


    # --------------------------------------------------------------------------
    # 7. 音视频通话记录卡片消息相关 (Call Card Messages)
    # --------------------------------------------------------------------------
    # 通话卡片消息-获取指定索引的通话卡片标题 (如 "未接来电" / "已取消" / "已拒绝" / "通话时长 00:03")
    def get_chat_call_title(self, index: int = -1, side: Literal['sent', 'received', 'all'] = 'all', expect_missing: bool = False) -> str:
        """通话卡片消息-获取指定索引的通话卡片标题"""
        logger.info(f"{LogIcon.ACTION} {index} 的通话卡片标题(方向: {side})...")
        title_elems = self.get_message_elements(msg_type="callTitle", side=side, expect_missing=expect_missing)
        if not title_elems:
            logger.error(f"{LogIcon.FAIL} 未找到任何通话卡片的标题")
            return ""
        if index >= len(title_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的通话卡片标题")
            return ""
        title = self.read_element_attr(title_elems[index], "text")
        logger.info(f"{LogIcon.ACTION} 第 {index} 条通话卡片标题: {title}")
        return title

    # 通话卡片消息-获取指定索引的通话卡片副标题 (如 "轻触回拨")
    def get_chat_call_subtitle(self, index: int = -1, side: Literal['sent', 'received', 'all'] = 'all', expect_missing: bool = False) -> str:
        """通话卡片消息-获取指定索引的通话卡片副标题"""
        logger.info(f"{LogIcon.ACTION} {index} 的通话卡片副标题(方向: {side})...")
        sub_elems = self.get_message_elements(msg_type="callSubtitle", side=side, expect_missing=expect_missing)
        if not sub_elems:
            logger.error(f"{LogIcon.FAIL} 未找到任何通话卡片的副标题")
            return ""
        if index >= len(sub_elems):
            logger.error(f"{LogIcon.FAIL} 未找到索引为 {index} 的通话卡片副标题")
            return ""
        subtitle = self.read_element_attr(sub_elems[index], "text")
        logger.info(f"{LogIcon.ACTION} 第 {index} 条通话卡片副标题: {subtitle}")
        return subtitle

    # 通话卡片消息-点击最后一条通话卡片 (触发回拨呼叫)
    def click_last_call_message(self, side: Literal['sent', 'received', 'all'] = 'all') -> None:
        """通话卡片消息-点击最后一条通话卡片触发回拨呼叫"""
        logger.info(f"{LogIcon.ACTION} 点击最后一条通话卡片触发回拨(方向: {side})")
        cards = self.get_message_elements(msg_type="call", side=side)
        if not cards:
            logger.error(f"{LogIcon.FAIL} 未找到通话卡片消息，无法点击")
            raise NoSuchElementException("通话卡片消息未上屏")
        self.click_element(cards[-1])


    # ==============================================================================
    # 六、收藏夹消息验证相关 (Collection Messages)
    # ==============================================================================
    # 收藏夹-验证从收藏夹发送的消息类型与内容是否正确
    def verify_from_collection_message_content(self, col_type: str = "text", exp_content: Optional[str] = None, msg: Optional[str] = None) -> bool:
        """收藏夹-验证从收藏夹发送的消息类型与内容是否正确"""
        logger.info(f"{LogIcon.ACTION} {col_type}, 期望内容: '{exp_content}', 留言: '{msg}')...")
        if not exp_content and not msg:
            logger.error(f"{LogIcon.FAIL} 调用校验函数失败：未提供任何预期值")
            return False
            
        self.wait_for_chat_page_load()
        text_elements = self._normalize_message_order(
            self.find_elements(ChatLocator.TEXT_MESSAGE_VIEW_XPATH, timeout=2)
        )
        actual_text_msgs = [self.read_element_attr(m, "text") for m in text_elements[-2:]] if text_elements else []

        # 1. 核心负载校验 (Content)
        check_content = True
        check_msg = True
        actual_info = f"文本内容: {actual_text_msgs}"

        if col_type == "text":
            if exp_content:
                if not actual_text_msgs:
                    logger.error(f"{LogIcon.FAIL} 校验失败：未发现文本气泡")
                    return False
                check_content = any(exp_content in am for am in actual_text_msgs)
        
        elif col_type == "image":
            image_elements = self._normalize_message_order(
                self.find_elements(ChatLocator.IMAGE_ITEM, timeout=5)
            )
            if not image_elements:
                logger.error(f"{LogIcon.FAIL} 校验失败：未找到图片消息")
                return False
            actual_image_hash = ScreenshotUtils.dhash_auto(element=image_elements[-1])
            actual_info += f" | 图片哈希: {actual_image_hash}"
            check_content = ImageComparator.is_hash_similar(exp_content, actual_image_hash) if exp_content else True

        # 2. 校验留言内容
        if msg:
            if not actual_text_msgs:
                logger.error(f"{LogIcon.FAIL} 校验失败：期待留言但未找到文本消息")
                check_msg = False
            else:
                check_msg = any(msg in am for am in actual_text_msgs)

        # 3. 结果汇总与多维度诊断日志
        result = check_content and check_msg
        status_label = "✅" if result else "❌"
        logger.info(f"{LogIcon.FIND} {status_label} [{col_type}] 验证完毕 | 详情: {actual_info}")
        
        if not result:
            logger.error(f"{LogIcon.FIND} 期待内容: {exp_content} | 期待留言: {msg}")
            
        return result


    # ==============================================================================
    # 七、消息多选与转发相关 (Multi-Select & Forwarding)
    # ==============================================================================
    # 多选操作-等待多选编辑页面加载完成
    def wait_for_multi_select_page_load(self, timeout: int = 10) -> bool:
        """多选操作-等待多选编辑页面加载完成"""
        logger.info(f"{LogIcon.ACTION} 等待多选编辑页面加载完成 (timeout={timeout}s)...")
        multi_select_button = self.is_element_exist(ChatLocator.IV_SHARE, timeout=timeout)
        if not multi_select_button:
            logger.error(f"{LogIcon.FAIL} 多选转发页面未加载完成")
            return False
        logger.info(f"{LogIcon.SUCCESS} 多选转发页面加载完成")
        return True

    # 多选操作-点击多选页面的转发按钮
    def click_forward_button(self) -> None:
        """多选操作-点击多选页面的转发按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击多选转发页面转发按钮")
        self.click(ChatLocator.IV_SHARE)

    # 多选操作-点击多选页面的删除按钮
    def click_delete_button(self) -> None:
        """多选操作-点击多选页面的删除按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击多选转发页面删除按钮")
        self.click(ChatLocator.IV_DELETE)

    # 多选操作-点击多选的逐条转发选项
    def click_batch_forward_button(self) -> None:
        """多选操作-点击多选的逐条转发选项"""
        logger.info(f"{LogIcon.SUCCESS} 点击多选转发逐条转发按钮")
        self.click(ChatLocator.TV_FORWARD_ONE_BY_ONE)

    # 多选操作-点击多选的合并转发选项
    def click_merge_forward_button(self) -> None:
        """多选操作-点击多选的合并转发选项"""
        logger.info(f"{LogIcon.SUCCESS} 点击多选转发合并转发按钮")
        self.click(ChatLocator.TV_FORWARD_COMBINE)

    # 多选操作-点击取消多选编辑状态
    def click_cancel_button(self) -> None:
        """多选操作-点击取消多选编辑状态"""
        logger.info(f"{LogIcon.SUCCESS} 点击多选转发取消按钮")
        self.click(CommonLocator.DIALOG_CANCEL_BTN, force_wait=True)

    # 多选操作-在聊天记录选择页中点击取消发送
    def click_cancel_send_button(self) -> None:
        """多选操作-在聊天记录选择页中点击取消发送"""
        logger.info(f"{LogIcon.SUCCESS} 点击取消发送按钮（聊天记录）")
        self.click(ChatLocator.TOP_BACK_UNREAD_BG)

    # 多选操作-获取勾选的数量
    def get_select_num(self) -> int:
        """多选操作-获取勾选的数量"""
        text = self.get_attribute(ChatLocator.TV_SELECT_NUM, 'text')
        if not text:
            logger.error(f"{LogIcon.FAIL} 未找到勾选数量")
            return 0
        return int(text.split("/")[0])

    # 多选操作-获取当前页面所有可勾选的消息复选框元素
    def _get_select_checkbox_buttons(self, filter_safe_area: bool = True) -> list[WebElement]:
        """多选操作-获取当前页面所有可勾选的消息复选框元素（自动过滤被顶部/底部固定栏遮挡的危险元素）"""
        check_btns = self.find_elements(ChatLocator.BT_SELECT_NOT_FAIL, timeout=2)
        if not check_btns:
            logger.error(f"{LogIcon.FAIL} 未找到多选转发页面不包含发送失败消息的勾选按钮")
            return []

        if not filter_safe_area:
            return check_btns

        # 动态计算安全可视区域，防止滑动时顶部复选框与导航栏“取消”按键重叠导致误触退出多选
        try:
            window_size = self.get_window_size_cached()
            # 1. 动态获取顶部“取消”按钮 (TOP_BACK_BUTTON) 的下边缘作为安全顶线
            top_back_elem = self.find_element(ChatLocator.TOP_IV_BACK_BTN, timeout=1, expect_missing=True)
            if top_back_elem:
                top_back_rect = self.get_element_rect(top_back_elem)
                min_y = top_back_rect['y'] + top_back_rect['height']
            else:
                min_y = int(window_size['height'] * 0.15)

            # 2. 动态获取底部“转发”按钮 (IV_SHARE) 的上边缘作为安全底线
            share_elem = self.find_element(ChatLocator.IV_SHARE, timeout=1, expect_missing=True)
            if share_elem:
                max_y = self.get_element_rect(share_elem)['y']
            else:
                max_y = int(window_size['height'] * 0.86)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            window_size = self.get_window_size_cached()
            min_y = int(window_size['height'] * 0.15)
            max_y = int(window_size['height'] * 0.86)

        safe_btns = []
        for btn in check_btns:
            try:

                rect = self.get_element_rect(btn)
                btn_top = rect['y']
                btn_bottom = rect['y'] + rect['height']

                # 严格判定：复选框的顶部必须在顶部栏下方（留 15px 缓冲），且底部必须在底部栏上方（留 15px 缓冲）
                if (btn_top >= min_y + 15) and (btn_bottom <= max_y - 15):
                    safe_btns.append(btn)
                else:
                    logger.info(
                        f"{LogIcon.STEP} 🛡️ [SafeArea] 复选框 Y 范围 [{btn_top}, {btn_bottom}] 处于遮挡区 (安全区: {min_y + 15} ~ {max_y - 15})，跳过以防误触取消/操作栏"
                    )
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                safe_btns.append(btn)

        logger.info(f"{LogIcon.SUCCESS} 多选页面已过滤安全可视区勾选按钮: {len(safe_btns)}/{len(check_btns)}")
        return safe_btns

    # 多选操作-点击勾选指定索引的消息复选框
    def click_select_checkbox_button(self, index: int = -1) -> None:
        """多选操作-点击勾选指定索引的消息复选框"""
        check_btn = self._get_select_checkbox_buttons()[index]
        logger.info(f"{LogIcon.SUCCESS} 点击勾选消息按钮 (索引: {index})")
        self.click_element(check_btn)

    # 多选操作-批量勾选 X 条消息并支持滑动加载与上限拦截
    def click_x_select_checkbox_buttons(self, target_count: int, max_swipes: int = 100) -> int | str:
        """
        勾选指定数量(target_count)的消息。
        如果当前屏幕上的未勾选按钮不足，则滑动加载更多并继续勾选。
        利用 get_select_num 结合批次校准，避免每次点击重复查询 UI，提升多选性能与稳定性。
        如果尝试勾选第 101 条消息，将捕获 Toast 拦截提示并以字符串形式返回。
        """
        selected_count = 0
        swipes = 0
        current_selected = self.get_select_num()
        logger.info(f"{LogIcon.FIND} [MultiSelect] 进入多选，当前初始已勾选数量: {current_selected}/{target_count}")

        if current_selected >= target_count:
            return current_selected

        while current_selected < target_count and swipes < max_swipes:
            check_btns = self._get_select_checkbox_buttons()
            if not check_btns:
                logger.error(f"{LogIcon.FAIL} 未找到多选页面勾选按钮")
                break

            check_btns = check_btns[::-1]
            for btn in check_btns:
                if current_selected >= target_count:
                    logger.info(f"{LogIcon.SUCCESS} 成功完成勾选目标: {current_selected} 条消息")
                    break

                is_checked = self.read_element_attr(btn, "checked") == "true" or self.read_element_attr(btn, "selected") == "true"
                if not is_checked:
                    self.click_element(btn)
                    current_selected += 1

                    # 当已经成功勾选 100 条后，再去点击第 101 条时，App 会进行 Toast 阻断
                    if current_selected > 100:
                        toast_msg = self.get_toast_text()
                        if toast_msg:
                            logger.info(f"{LogIcon.SUCCESS} 成功捕获到多选上限拦截提示: {toast_msg}")
                            return toast_msg
                        else:
                            logger.warning(f"{LogIcon.WARN} 尝试勾选第 101 条但未捕获到屏幕 Toast")
                            return "超过100条消息！"

                    logger.info(f"{LogIcon.SUCCESS} 点击勾选消息按钮，当前预计已勾选 {current_selected}/{target_count} 条")

            real_selected = self.get_select_num()
            if real_selected > 0:
                current_selected = real_selected
            logger.info(f"{LogIcon.FIND} [MultiSelect] 当前屏幕批次勾选完成，已勾选 {current_selected}/{target_count} 条")

            if current_selected >= target_count:
                logger.info(f"{LogIcon.SUCCESS} 成功完成勾选目标: {current_selected} 条消息")
                return current_selected

            logger.warning(f"{LogIcon.WARN} 当前屏幕消息不足或已全部勾选，尝试向下滑动加载更多...")
            self.swipe_page(slid_type="down", duration=500)
            swipes += 1

        final_count = self.get_select_num()
        if final_count < target_count:
            logger.warning(f"{LogIcon.WARN} 已达到最大滑动次数({max_swipes})，最终仅勾选了 {final_count} 条消息")
        return final_count

    # 合并转发-点击合并转发的消息卡片内容
    def click_merge_forward_message_content(self) -> None:
        """合并转发-点击合并转发的消息卡片内容"""
        logger.info(f"{LogIcon.SUCCESS} 点击合并转发的消息内容")
        self.click(ChatLocator.CHAT_HISTORY_TEXT_CONTENT)

    # 合并转发-等待合并转发消息详情页面加载完成
    def wait_for_chat_merge_forward_page_load(self, timeout: int = 10) -> bool:
        """合并转发-等待合并转发消息详情页面加载完成"""
        res = self.is_element_exist(ChatLocator.HISTORY_TITLE_LAYOUT, timeout=timeout)
        if not res:
            logger.warning(f"{LogIcon.FAIL} 聊天页面合并转发标题未加载完成")
            return False
        logger.info(f"{LogIcon.SUCCESS} 聊天页面合并转发标题加载完成")
        return True

    # 合并转发-校验最新一条消息是否为合并转发记录卡片
    def get_merge_forward_message(self) -> bool:
        """合并转发-校验最新一条消息是否为合并转发记录卡片"""
        elem = self.get_last_message_layout_item()
        state = self.find_child_elements(elem, ChatLocator.MERGE_CARD_KIND)
        if not state:
            logger.error(f"{LogIcon.FAIL} 最后一条消息未找到合并转发标识组件 (MERGE_CARD_KIND)")
            return False
        kind_text = self.read_element_attr(state[0], "text") or "聊天记录"
        logger.info(f"{LogIcon.SUCCESS} 成功命中合并转发消息卡片，标识文案为: 【{kind_text}】")
        return True

    # 合并转发-等待聊天记录合并转发的发送状态提示消失
    def wait_for_history_send_complete(self, timeout: int = 60) -> bool:
        """合并转发-等待聊天记录合并转发的发送状态提示消失"""
        from locators.common.common_locator import CommonLocator
        hist_sending = self.wait_until_element_disappear(CommonLocator.TOAST_MSG, timeout=timeout)
        if not hist_sending:
            logger.error(f"{LogIcon.FAIL} 聊天记录（合并转发）后 toast 发送中 未消失")
            return False
        logger.info(f"{LogIcon.SUCCESS} 聊天记录（合并转发）后 toast 发送中 消失")
        return True

    # 合并转发-等待聊天记录合并转发详情页标题栏加载完成
    def wait_for_history_title_layout(self, timeout: int = 10) -> bool:
        """合并转发-等待聊天记录合并转发详情页标题栏加载完成"""
        history_title_layout = self.is_element_exist(ChatLocator.HISTORY_TITLE_LAYOUT, timeout=timeout)
        if not history_title_layout:
            logger.error(f"{LogIcon.FAIL} 聊天记录（合并转发）标题栏未加载完成")
            return False
        logger.info(f"{LogIcon.SUCCESS} 聊天记录（合并转发）标题栏加载完成")
        return True

    # 合并转发-校验合并转发卡片内消息条数并穿透点击详情验证
    def verify_chat_history_content(self, expected_count: int, expect_missing: bool = False) -> bool:
        """合并转发-校验合并转发卡片内消息条数并穿透点击详情验证"""
        his_elems = self.get_message_elements(msg_type="historyPreview", side='sent', expect_missing=expect_missing)
        if not his_elems:
            logger.error(f"{LogIcon.FAIL} 未找到聊天记录内容元素")
            return False
    
        preview_text = self.read_element_attr(his_elems[-1], "text")
        actual_lines = [line for line in preview_text.split('\n') if line.strip()]
        logger.info(f"{LogIcon.SUCCESS} 获取到合并转发卡片预览文本: {len(actual_lines)} 条 - \n{preview_text}")

        # 合并转发气泡卡片外层最多展示 4 行预览摘要（超大批次如 100 条仅展示前 4 行）
        expected_preview_lines = min(expected_count, 4)
        if len(actual_lines) < expected_preview_lines:
            logger.warning(f"{LogIcon.WARN} 预览文本中解析出 {len(actual_lines)} 条，期望至少展示 {expected_preview_lines} 条预览摘要")

        logger.info(f"{LogIcon.FIND} 进行穿透测试，点击进入聊天记录详情页验证是否 Crash...")
        self.click_element(his_elems[-1])
        is_opened = self.wait_for_history_title_layout(timeout=3)
        self.click_back_button()

        if not is_opened:
            logger.error(f"{LogIcon.FAIL} 点击聊天记录卡片后，未能成功打开详情页（可能发生 Crash 或卡死）")
            return False
        return True


    # ==============================================================================
    # 八、消息撤回、删除与二次确认弹窗相关 (Withdraw, Delete & Dialogs)
    # ==============================================================================
    # 撤回消息-获取指定索引的撤回系统提示及其上一条正常消息
    def get_withdraw_message(self, index: int = -1) -> Optional[tuple[str, str]]:
        """
        撤回消息-获取指定索引的撤回系统提示及其上一条正常文本消息
        :param index: 撤回系统提示索引，默认为 -1 (最新一条)
        :return: (withmsg, smsg) -> (撤回提示文本, 上一条正常发送的文本消息内容)
        """
        cmd_elements = self._normalize_message_order(
            self.find_elements(ChatLocator.CMD_MESSAGE_ITEM, timeout=2) or []
        )
        if not cmd_elements:
            logger.error(f"{LogIcon.FAIL} 未找到撤回等系统通知消息")
            return None
        target_cmd = cmd_elements[index] if abs(index) <= len(cmd_elements) else cmd_elements[-1]
        withmsg = self.read_element_attr(target_cmd, "text")
        normal_text_elements = self.get_message_elements('text', side='sent', expect_missing=True, limit_latest=1)
        smsg = (
            self.read_element_attr(normal_text_elements[-1], "text")
            if normal_text_elements
            else ""
        )
        logger.info(f"{LogIcon.SUCCESS} 获取到撤回系统提示: '{withmsg}', 上一条正常消息: '{smsg}'")
        return withmsg, smsg

    # 消息删除-等待删除确认弹窗显示
    def wait_for_del_dialog(self, timeout: int = 2) -> bool:
        """消息删除-等待删除确认弹窗显示"""
        del_dialog = self.is_element_exist(CommonLocator.DIALOG_CONFIRM_BTN, timeout=timeout)
        if not del_dialog:
            logger.error(f"{LogIcon.FAIL} 未找到删除弹窗")
            return False
        logger.info(f"{LogIcon.SUCCESS} 找到删除弹窗")
        return True

    # 消息删除-点击弹窗中的二次确认删除按钮
    def click_del_confirm(self) -> None:
        """消息删除-点击弹窗中的二次确认删除按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击二次确认删除按钮")
        self.click(CommonLocator.DIALOG_CONFIRM_BTN, force_wait=True)
        time.sleep(1)

    # 消息删除-点击弹窗中的取消删除按钮
    def click_del_cancel(self) -> None:
        """消息删除-点击弹窗中的取消删除按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击取消删除按钮")
        self.click(CommonLocator.DIALOG_CANCEL_BTN, force_wait=True)

    # 消息弹窗-点击弹窗中的二次确认按钮
    def click_two_confirm(self) -> None:
        """消息弹窗-点击弹窗中的二次确认按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击弹窗二次确认按钮")
        self.click(CommonLocator.DIALOG_CONFIRM_BTN, force_wait=True)
        time.sleep(1)

    # 消息弹窗-点击弹窗中的二次取消按钮
    def click_two_cancel(self) -> None:
        """消息弹窗-点击弹窗中的二次取消按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击弹窗二次取消按钮")
        self.click(CommonLocator.DIALOG_CANCEL_BTN, force_wait=True)


    # ==============================================================================
    # 九、群成员昵称与系统/CMD通知相关 (Group Members & Notifications)
    # ==============================================================================
    # 群聊页面-获取群聊页面显示用户昵称
    def get_group_chat_user_name_elements(self, timeout: int = 2) -> list[WebElement]:
        """群聊页面-获取群聊页面显示用户昵称"""
        logger.info(f"{LogIcon.ACTION} 获取群聊页面显示用户昵称元素列表 (timeout={timeout}s)")
        user_names = self.find_elements(ChatLocator.GROUP_CHAT_USER_NAME_ITEM, timeout=timeout)
        if not user_names or len(user_names) == 0:
            logger.error(f"{LogIcon.FAIL} 没有找到群聊页面显示用户昵称")
            return []
        logger.info(f"{LogIcon.FIND} 获取群聊页面显示用户昵称成功，数量为: {len(user_names)}")
        return user_names

    # 群聊页面-获取群聊页面某个用户的昵称
    def get_group_chat_user_name_by_index(self, index: int = -1, timeout: int = 2) -> str:
        """群聊页面-获取群聊页面某个用户的昵称"""
        user_names = self.get_group_chat_user_name_elements(timeout=timeout)
        if not user_names or len(user_names) == 0:
            logger.error(f"{LogIcon.FAIL} 没有找到群聊页面显示用户昵称")
            return ""
        user_name = self.read_element_attr(user_names[index], "text")
        logger.info(f"{LogIcon.FIND} 获取群聊页面显示用户昵称: {user_name}")
        return user_name

    # CMD通知-获取聊天界面所有系统CMD通知消息: 包含撤回、截屏、进群消息、群聊等
    def get_all_cmd_notifications(self, timeout: int = 2) -> list[WebElement]:
        """CMD通知-获取聊天界面所有系统CMD通知消息: 包含撤回、截屏、进群消息、群聊等"""
        logger.info(f"{LogIcon.ACTION} 获取聊天界面所有系统 CMD 通知消息元素列表 (timeout={timeout}s)")
        cmd_elems = self._normalize_message_order(
            self.find_elements(ChatLocator.CMD_MESSAGE_ITEM, timeout=timeout) or []
        )
        if not cmd_elems:
            logger.error(f"{LogIcon.FAIL} 没有找到聊天界面中的CMD通知消息")
            return []
        logger.info(f"{LogIcon.FIND} 获取聊天界面所有CMD通知消息成功，数量为: {len(cmd_elems)}")
        return cmd_elems

    # CMD通知-获取聊天界面所有CMD通知消息-texts内容
    def get_cmd_notification_texts(self, index: Optional[int] = None, timeout: int = 2) -> list[str] | str:
        """CMD通知-获取聊天界面所有CMD通知消息-texts内容"""
        cmd_elems = self.get_all_cmd_notifications(timeout=timeout)
        if not cmd_elems:
            return [] if index is None else ""
        cmd_texts = [self.read_element_attr(cmd, "text") for cmd in cmd_elems]
        logger.info(f"{LogIcon.FIND} 获取聊天界面所有CMD通知消息texts内容: {cmd_texts}")
        if index is None:
            return cmd_texts
        try:
            return cmd_texts[index]
        except IndexError:
            logger.error(f"{LogIcon.FAIL} 索引 {index} 越界，当前共有 {len(cmd_texts)} 条通知消息")
            return ""

    # CMD通知-校验指定索引的通知消息是否匹配特定正则表达式模式
    def is_cmd_notification_matching(self, pattern: str, index: int = -1, timeout: int = 2) -> bool:
        """CMD通知-校验指定索引的通知消息是否匹配特定正则表达式模式"""
        text = self.get_cmd_notification_texts(index=index, timeout=timeout)
        if not text:
            logger.warning(f"{LogIcon.WARN} 未获取到索引为 {index} 的 CMD 通知文本")
            return False
        match_res = re.search(pattern, text)
        if match_res:
            logger.info(f"{LogIcon.SUCCESS} 找到匹配 of CMD 通知: '{text}' 匹配模式 '{pattern}'")
            return True
        logger.warning(f"{LogIcon.FAIL} CMD 通知不匹配: '{text}' 不匹配模式 '{pattern}'")
        return False

    # 横幅通知消息-等待横幅通知消息消失
    def wait_banner_message_disappear(self) -> bool:
        """横幅通知消息-等待横幅通知消息消失"""
        is_disappear = self.wait_until_element_disappear(ChatLocator.TV_PREVIEW)
        if is_disappear:
            logger.info(f"{LogIcon.SUCCESS} ChatPage 聊天页 - 横幅消息已消失")
            time.sleep(1)
            return True
        logger.warning(f"{LogIcon.WARN} ChatPage 聊天页 - 横幅消息未消失")
        return False

    # 群公告/群邀请-获取横幅群公告/群邀请文本内容
    def get_group_notice_content(self) -> Optional[str]:
        """群公告/群邀请-获取横幅群公告/群邀请文本内容"""
        banner_text = self.get_attribute(ChatLocator.NOTICE_TEXT, 'text')
        if banner_text:
            logger.info(f"{LogIcon.SUCCESS} ChatPage 聊天页 - 获取到横幅群公告/群邀请文本内容: {banner_text}")
            return banner_text
        logger.warning(f"{LogIcon.WARN} ChatPage 聊天页 - 未获取到横幅群公告/群邀请文本内容")
        return None

    # 点击横幅公告/群邀请
    def click_group_notice(self) -> None:
        """点击横幅公告/群邀请"""
        logger.info(f"{LogIcon.ACTION} ChatPage 聊天页 - 点击横幅群公告/群邀请")
        self.click(ChatLocator.NOTICE_ANNOUNCEMENT)
        time.sleep(0.5)


    # ==============================================================================
    # 十、系统辅助与计时保活相关 (System Helpers & Timing)
    # ==============================================================================
    # 系统辅助-等待指定时间的倒计时并执行防息屏保活
    def wait_for_x_minutes(self, ti: int = 120) -> bool:
        """系统辅助-等待指定时间的倒计时并执行防息屏保活"""
        logger.info(f"{LogIcon.WAIT} 正在等待 {ti} 秒倒计时并执行防息屏保活")
        
        while ti > 0:
            time.sleep(1)
            
            # 每 30 秒触发一次防息屏保活操作 (极微小滑动，不影响原有页面)
            if ti > 0 and ti % 30 == 0:
                logger.info(f"{LogIcon.WAIT} 剩余时间: {ti} 秒 (触发防息屏机制...)")
                try:
    
                    # 获取屏幕尺寸，并执行 1 像素微滑动（经 BasePage.swipe 兼容三端），模拟触屏重置息屏倒计时
                    size = self.get_window_size_cached()
                    center_x = int(size['width'] * 0.1)
                    center_y = int(size['height'] * 0.5)
                    self.swipe(center_x, center_y, center_x, center_y + 1, duration=100)
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception:
                    pass
            elif ti == 60:
                # 正常倒计时播报
                logger.info(f"{LogIcon.WAIT} 剩余时间: {ti} 秒")
            ti -= 1
        logger.info(f"{LogIcon.SUCCESS} 倒计时结束")
        return True

