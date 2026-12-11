import time
from typing import Optional
from appium.webdriver.webelement import WebElement
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import logger, LogIcon
from pages.chat.core.chat_page import ChatPage
from locators.chat_options.voice.chat_voice_locator import ChatVoiceLocator


class ChatVoicePage(ChatPage):
    """
    负责处理聊天页面下的语音相关功能：例如按住说话、试听、取消、听筒外放切换等
    """

    def ensure_voice_input_mode(self) -> None:
        """幂等切换至语音输入态（若已处于“按住说话”态则跳过点击，避免重跑时反向切回文字框）。"""
        if self.is_element_exist(ChatVoiceLocator.VOICE_PRESS_BUTTON, timeout=0.5, expect_missing=True):
            logger.info(f"{LogIcon.SUCCESS} 当前已处于语音输入态，无需重复切换")
            return
        self.click_voice_button()

    def restore_text_input_mode(self) -> None:
        """若当前仍处于语音输入态则切回文字输入态，避免影响同会话后续依赖输入框的用例。"""
        if self.is_element_exist(ChatVoiceLocator.VOICE_PRESS_BUTTON, timeout=0.5, expect_missing=True):
            logger.info(f"{LogIcon.ACTION} 检测到仍处于语音输入态，切换回文字输入态")
            self.click_voice_button()

    # 点击按住说话按钮
    def click_voice_press_button(self) -> None:
        """点击聊天页面底部的按住说话按钮，进入语音录制模式"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击按住说话按钮，进入语音录制模式...")
        self.click(ChatVoiceLocator.VOICE_PRESS_BUTTON)
        logger.info(f"{LogIcon.SUCCESS} 点击按住说话按钮完成")

    # 获取按住说话按钮
    def get_voice_press_button(self) -> Optional[WebElement]:
        """获取按住说话按钮元素，用于后续的位置计算和长按操作"""
        logger.info(f"{LogIcon.FIND} 获取按住说话按钮...")
        btn = self.find_element(ChatVoiceLocator.VOICE_PRESS_BUTTON, timeout=2)
        if btn:
            logger.info(f"{LogIcon.SUCCESS} 成功获取按住说话按钮")
        else:
            logger.warning(f"{LogIcon.WARN} 未找到按住说话按钮")
        return btn

    # 点击试听按钮/操作区
    def click_voice_press_button_listen(self) -> None:
        """点击试听按钮（录音过程中滑动至此区域后松手进入试听）"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击试听按钮，准备进入语音试听模式...")
        self.click(ChatVoiceLocator.VOICE_RECORD_PREVIEW_ACTION)
        logger.info(f"{LogIcon.SUCCESS} 点击试听按钮完成")

    # 获取试听按钮/操作区
    def get_voice_press_button_listen(self) -> Optional[WebElement]:
        """获取试听按钮元素，用于后续位移滑动的目标坐标计算"""
        logger.info(f"{LogIcon.FIND} 获取试听按钮元素...")
        btn = self.find_element(ChatVoiceLocator.VOICE_RECORD_PREVIEW_ACTION, timeout=2)
        if btn:
            logger.info(f"{LogIcon.SUCCESS} 成功获取试听按钮")
        else:
            logger.warning(f"{LogIcon.WARN} 未找到试听按钮，可能尚未进入录音状态")
        return btn

    # 点击取消发送按钮/操作区
    def click_voice_press_button_cancel(self) -> None:
        """点击取消发送按钮（录音过程中滑动至此区域后松手）"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击取消发送按钮...")
        self.click(ChatVoiceLocator.VOICE_RECORD_CANCEL_ACTION)
        logger.info(f"{LogIcon.SUCCESS} 点击取消发送按钮完成，本次录音已取消")

    # 获取取消发送按钮/操作区
    def get_voice_press_button_cancel(self) -> Optional[WebElement]:
        """获取取消发送按钮元素，用于后续位移滑动的目标坐标计算"""
        logger.info(f"{LogIcon.FIND} 获取取消发送按钮元素...")
        btn = self.find_element(ChatVoiceLocator.VOICE_RECORD_CANCEL_ACTION, timeout=2)
        if btn:
            logger.info(f"{LogIcon.SUCCESS} 成功获取取消发送按钮")
        else:
            logger.warning(f"{LogIcon.WARN} 未找到取消发送按钮，可能尚未进入录音状态")
        return btn

    # 点击试听下取消按钮
    def click_voice_press_button_retry(self) -> None:
        """点击试听界面下的取消按钮，放弃发送"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击试听取消按钮，放弃发送...")
        self.click(ChatVoiceLocator.VOICE_PREVIEW_CANCEL_ACTION)
        logger.info(f"{LogIcon.SUCCESS} 已点击试听取消按钮完成")
        time.sleep(0.5)

    # 点击试听下发送按钮
    def click_voice_press_button_send(self) -> None:
        """点击试听界面下的发送按钮，发送语音"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击试听发送按钮，发送语音...")
        self.click(ChatVoiceLocator.VOICE_PREVIEW_SEND_ACTION)
        logger.info(f"{LogIcon.SUCCESS} 已点击试听发送按钮完成")
        time.sleep(0.5)

    # 点击听筒或外放切换按钮
    def click_voice_press_button_speaker(self) -> None:
        """点击试听界面的听筒/外放切换按钮"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击试听页面的听筒/外放切换按钮...")
        self.click(ChatVoiceLocator.VOICE_PREVIEW_ROUTE_ACTION)
        logger.info(f"{LogIcon.SUCCESS} 已点击试听页面的听筒/外放切换按钮完成")

    # 获取听筒或外放切换按钮
    def get_voice_press_button_speaker_icon(self) -> Optional[WebElement]:
        """获取听筒/外放切换按钮元素"""
        logger.info(f"{LogIcon.FIND} 获取听筒/外放切换按钮元素...")
        btn = self.find_element(ChatVoiceLocator.VOICE_PREVIEW_ROUTE_ACTION, timeout=2)
        if btn:
            logger.info(f"{LogIcon.SUCCESS} 成功获取听筒/外放切换按钮")
        else:
            logger.warning(f"{LogIcon.WARN} 未找到听筒/外放切换按钮")
        return btn

    # 获取听筒或外放按钮文字
    def get_voice_press_button_speaker_text(self) -> str:
        """获取听筒/外放切换按钮当前显示的文字（用于判断当前播放模式）"""
        logger.info(f"{LogIcon.FIND} 获取听筒/外放模式文字...")
        text = self.get_attribute(ChatVoiceLocator.VOICE_PREVIEW_ROUTE_LABEL, 'text', raise_exception=False) or ""
        logger.info(f"{LogIcon.SUCCESS} 当前听筒/外放模式文字: 【{text}】")
        return text

    # 获取听筒或外放状态文案
    def get_voice_preview_route_status_text(self) -> str:
        """获取试听界面听筒/外放状态文案"""
        logger.info(f"{LogIcon.FIND} 获取试听界面听筒/外放状态文案...")
        text = self.get_attribute(ChatVoiceLocator.VOICE_PREVIEW_ROUTE_STATUS, 'text', raise_exception=False) or ""
        logger.info(f"{LogIcon.SUCCESS} 当前听筒/外放状态文案: 【{text}】")
        return text

    # 点击播放或暂停试听按钮
    def click_voice_press_button_play_or_pause(self) -> None:
        """点击试听界面的播放/暂停按钮"""
        logger.info(f"{LogIcon.SUCCESS} 准备点击试听页面的播放/暂停按钮...")
        self.click(ChatVoiceLocator.VOICE_PREVIEW_PLAY_ACTION)
        time.sleep(0.5)
        logger.info(f"{LogIcon.SUCCESS} 已点击试听页面的播放/暂停按钮完成")

    # 获取语音实时时长
    def get_voice_press_button_time(self) -> str:
        """获取录音或试听模式下的语音时长文字（如 11'' 或 00:11）"""
        logger.info(f"{LogIcon.FIND} 获取录音或试听模式下的语音时长...")
        text = self.get_attribute(ChatVoiceLocator.VOICE_RECORD_TIME, 'text', raise_exception=False) or ""
        logger.info(f"{LogIcon.SUCCESS} 语音时长显示: 【{text}】")
        return text

    # 获取录音提示文本
    def get_voice_text(self) -> str:
        """获取录音过程中提示框内显示的文字（如 '松开 发送' 等）"""
        logger.info(f"{LogIcon.FIND} 获取录音过程中提示框文字...")
        text = self.get_attribute(ChatVoiceLocator.VOICE_RECORD_HINT, 'text', raise_exception=False) or ""
        logger.info(f"{LogIcon.SUCCESS} 录音提示框文字: 【{text}】")
        return text

    # 获取语音消息不同文案显示
    def get_voice_message_text(self, text: str) -> str:
        """根据传入的标识文字获取对应语音消息气泡中的文案"""
        logger.info(f"{LogIcon.FIND} 获取语音消息气泡文案: [{text}]...")
        result = self.get_attribute(ChatVoiceLocator.get_voice_message_locator(text), 'text', raise_exception=False) or ""
        logger.info(f"{LogIcon.SUCCESS} 语音气泡消息文字 [{text}]: 【{result}】")
        return result

    # 获取最新语音消息发送状态
    def get_latest_voice_message_status(self, time_val: int) -> Optional[WebElement]:
        """获取最新一条语音消息的发送状态元素（有则代表发送失败，气泡上会显示红点）"""
        logger.info(f"{LogIcon.FIND} 获取最新一条语音消息的发送状态元素 (时长: {time_val}s)...")
        locator = ChatVoiceLocator.get_latest_voice_message_status_locator(time_val)
        elem = self.find_element(locator, timeout=2, expect_missing=True)
        if elem:
            logger.warning(f"{LogIcon.WARN} [{time_val}s] 语音消息存在失败状态红点（发送失败）")
        else:
            logger.info(f"{LogIcon.SUCCESS} [{time_val}s] 语音消息无失败状态红点，发送正常")
        return elem

    # 发送长按语音 (基础发送流程)
    def send_voice_message(self, hold_time: int = 60) -> dict:
        """
        发送长按语音 (包含长按并分段监听机制，纯 W3C 协议实现)
        :param hold_time: 悬停时长 (秒)
        :return: 返回一个字典，包含可能出现的 toast 提示
        """
        logger.info(f"{LogIcon.ACTION} 准备发送长按语音，时长: {hold_time}秒...")
        result = {"toast": "", "warning_text": ""}

        voice_button = self.get_voice_press_button()
        if not voice_button:
            raise RuntimeError("未找到按住说话按钮")

        if self._platform_name in ("harmonyos", "ios"):
            # appium-harmonyos-driver 未实现 W3C ActionChains 长按（id="finger" 为空操作），
            # 鸿蒙 / iOS 统一走驱动原生长按（鸿蒙 uinput -T -d/-u，iOS mobile: touchAndHold）
            if hold_time <= 0:
                logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 极短点击按住说话触发时长不足提示...")
                self.click_element(voice_button, "按住说话")
                result["toast"] = self.get_toast()
                return result
            logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 使用驱动原生长按录制语音 ({hold_time}秒)...")
            self.long_press_action(voice_button, hold_time=int(hold_time * 1000))
            logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 语音录制结束并已松手发送。")
            return result

        start_x, start_y = self.get_element_center(voice_button)

        if hold_time < 50:
            logger.info(f"{LogIcon.ACTION} 短时间录音 ({hold_time}秒)，直接使用 W3C 触屏长按...")
            actions, touch_input = self.init_w3c_actions()
            self.pointer_down_and_hold(actions, start_x, start_y, hold_time)
            self.pointer_up_at_location(touch_input, start_x, start_y)
            if hold_time == 0:
                result["toast"] = self.get_toast()
            return result

        # ========================================================
        # 1. 开启长时间录音
        # ========================================================
        logger.info(f"{LogIcon.ACTION} 开启长录音模式 ({hold_time}秒)，启动纯 W3C 长按监听...")
        actions, touch_input = self.init_w3c_actions()
        self.pointer_down_and_hold(actions, start_x, start_y, hold_time)
        self.pointer_up_at_location(touch_input, start_x, start_y)
        logger.info(f"{LogIcon.ACTION} 手指松开，语音录制结束。")
        if hold_time == 0:
            result["toast"] = self.get_toast()
        return result

    # 语音消息取消发送
    def verify_voice_message_cancel(self, press_time: int = 1, hold_time: int = 5) -> bool:
        """
        按住录音 -> 动态定位取消按钮 -> 滑动过去 -> 悬停 -> 松手取消
        """
        logger.info(f"{LogIcon.ACTION} 准备执行录音滑动取消: press={press_time}s, hold={hold_time}s...")
        actions, touch_input = self.init_w3c_actions()

        voice_btn = self.get_voice_press_button()
        if not voice_btn:
            raise RuntimeError("未找到按住说话按钮")

        start_x, start_y = self.get_element_center(voice_btn)
        logger.info(f"{LogIcon.ACTION} 第一阶段：按住录音按钮 ({start_x}, {start_y})")
        self.pointer_down_and_hold(actions, start_x, start_y, press_time)

        logger.info(f"{LogIcon.FIND} 录音中... 动态寻找取消按钮坐标...")
        cancel_btn = self.get_voice_press_button_cancel()
        if not cancel_btn:
            self.pointer_up_at_location(touch_input, start_x, start_y)
            raise RuntimeError("❌ 录音中未弹出取消按钮！")

        target_x, target_y = self.get_element_center(cancel_btn)
        logger.info(f"{LogIcon.FIND} 成功锁定取消按钮，坐标: ({target_x}, {target_y})")

        actions.w3c_actions.clear_actions()
        actions.w3c_actions.pointer_action.move_to_location(start_x, start_y)
        touch_input.create_pointer_move(x=target_x, y=target_y, duration=500, origin="viewport")

        logger.info(f"{LogIcon.ACTION} 滑动到取消按钮，并悬停 {hold_time} 秒...")
        actions.w3c_actions.pointer_action.pause(hold_time)
        actions.perform()

        logger.info(f"{LogIcon.ACTION} 松开手指，取消发送...")
        self.pointer_up_at_location(touch_input, target_x, target_y)
        time.sleep(0.5)
        return True

    # 语音消息滑动试听
    def slide_to_listen_mode(self, press_time: int = 1, hold_time: int = 5) -> bool:
        """
        按住录音 -> 动态定位试听按钮 -> 滑动过去 -> 悬停 -> 松手进入试听
        """
        logger.info(f"{LogIcon.ACTION} 准备执行录音滑动试听: press={press_time}s, hold={hold_time}s...")
        actions, touch_input = self.init_w3c_actions()

        voice_btn = self.get_voice_press_button()
        if not voice_btn:
            raise RuntimeError("未找到按住说话按钮")

        start_x, start_y = self.get_element_center(voice_btn)
        logger.info(f"{LogIcon.ACTION} 第一阶段：按住录音按钮 ({start_x}, {start_y})")
        self.pointer_down_and_hold(actions, start_x, start_y, press_time)

        logger.info(f"{LogIcon.FIND} 录音中... 动态寻找试听按钮坐标...")
        preview_btn = self.get_voice_press_button_listen()
        if not preview_btn:
            self.pointer_up_at_location(touch_input, start_x, start_y)
            raise RuntimeError("❌ 录音中未弹出试听按钮！")

        target_x, target_y = self.get_element_center(preview_btn)
        logger.info(f"{LogIcon.FIND} 成功锁定试听按钮，坐标: ({target_x}, {target_y})")

        actions.w3c_actions.clear_actions()
        actions.w3c_actions.pointer_action.move_to_location(start_x, start_y)
        touch_input.create_pointer_move(x=target_x, y=target_y, duration=500, origin="viewport")

        logger.info(f"{LogIcon.ACTION} 滑动到试听按钮，并悬停 {hold_time} 秒...")
        actions.w3c_actions.pointer_action.pause(hold_time)
        actions.perform()

        logger.info(f"{LogIcon.ACTION} 松开手指，准备进入试听模式...")
        self.pointer_up_at_location(touch_input, target_x, target_y)
        time.sleep(0.5)
        return True

    def _get_voice_msg_type(self) -> str:
        """返回各平台用于提取语音时长气泡的消息类型键（Android 复用 videoDuration，鸿蒙/iOS 走专属 voice）。"""
        return 'videoDuration' if self._platform_name == 'android' else 'voice'

    @staticmethod
    def _parse_voice_duration_seconds(raw_text: str) -> int:
        """将语音气泡时长文本（如 5\"、5'、5″、00:05）解析为整秒数。"""
        cleaned = (raw_text or "0").replace('"', '').replace("'", "").replace('″', '').strip()
        if ':' in cleaned:
            parts = cleaned.split(':')
            if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                return int(parts[0]) * 60 + int(parts[1])
        return int(cleaned)

    # 获取语音消息列表快照
    def get_voice_list_snapshot(self, role: str = 'sender') -> dict:
        """ 在执行 发送/取消 动作之前调用，拍摄当前语音消息列表的基准快照 """
        logger.info(f"{LogIcon.CAMERA} [{role}] 准备获取语音消息列表快照...")
        try:
            side = 'sent' if role == 'sender' else 'received'
            # 发送后若已有历史语音，首次查询可能瞬间命中旧气泡；为 expect_sent=True 增加短轮询等待新气泡上屏
            deadline = time.monotonic() + (3.0 if expect_sent else 0.0)
            elems = self.get_message_elements(self._get_voice_msg_type(), side=side, expect_missing=True)
            while expect_sent and time.monotonic() < deadline:
                if elems and len(elems) > pre_snapshot["count"]:
                    break
                time.sleep(0.3)
                elems = self.get_message_elements(self._get_voice_msg_type(), side=side, expect_missing=True)
            if not elems:
                logger.info(f"{LogIcon.CAMERA} [{role}] 语音消息列表快照：当前无消息（count=0）")
                return {"count": 0, "last_elem_id": None}

            snapshot = {
                "count": len(elems),
                "last_elem_id": elems[-1].id
            }
            logger.info(f"{LogIcon.CAMERA} [{role}] 语音消息列表快照：count={snapshot['count']}, last_id={snapshot['last_elem_id']}")
            return snapshot
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 获取语音消息快照时异常: {e}")
            return {"count": 0, "last_elem_id": None}

    # 验证语音消息显示
    def verify_voice_message_display(self, expected_time: int, pre_snapshot: dict, expect_sent: bool = True, role: str = 'sender') -> bool:
        """
        验证发出的最新语音消息
        :param expected_time: 预期的语音时长 (秒)
        :param pre_snapshot: 执行操作前获取的快照字典
        :param expect_sent: True 表示预期发送成功，False 表示预期取消发送(未发送)
        """
        logger.info(f"{LogIcon.FIND} 验证语音消息显示: expected={expected_time}s, expect_sent={expect_sent}, role={role}...")
        try:
            side = 'sent' if role == 'sender' else 'received'
            # 发送后若已有历史语音，首次查询可能瞬间命中旧气泡；为 expect_sent=True 增加短轮询等待新气泡上屏
            deadline = time.monotonic() + (3.0 if expect_sent else 0.0)
            elems = self.get_message_elements(self._get_voice_msg_type(), side=side, expect_missing=True)
            while expect_sent and time.monotonic() < deadline:
                if elems and len(elems) > pre_snapshot["count"]:
                    break
                time.sleep(0.3)
                elems = self.get_message_elements(self._get_voice_msg_type(), side=side, expect_missing=True)
            if not elems:
                if expect_sent:
                    logger.error(f"{LogIcon.FAIL} 验证失败：消息列表为空，未找到任何语音消息气泡")
                else:
                    logger.info(f"{LogIcon.SUCCESS} 验证通过：预期取消发送，消息列表为空符合预期")
                return False if expect_sent else True

            current_count = len(elems)
            current_last_elem = elems[-1]
            logger.info(f"{LogIcon.FIND} 快照对比 - 前: {pre_snapshot}, 当前: count={current_count}, last_id={current_last_elem.id}")

            voice_message = self.read_element_attr(current_last_elem, 'text') or "0"
            actual_time = self._parse_voice_duration_seconds(voice_message)
            logger.info(f"{LogIcon.WAIT} 语音时长对比: 实际={actual_time}s, 预期={expected_time}s")

            is_dom_changed = (current_count > pre_snapshot["count"]) or (current_last_elem.id != pre_snapshot["last_elem_id"])

            if expect_sent:
                if not is_dom_changed:
                    logger.error(f"{LogIcon.FAIL} 验证失败：DOM 没有任何变化，未生成新气泡！")
                    return False

                status_elem = self.get_latest_voice_message_status(actual_time)
                if status_elem:
                    logger.error(f"{LogIcon.FAIL} 验证失败：虽然生成了气泡，但带有红色发送失败感叹号！")
                    return False

                is_time_match = abs(actual_time - expected_time) <= 2
                if is_time_match:
                    logger.info(f"{LogIcon.SUCCESS} 验证通过：语音消息发送成功，{actual_time}s ≈ {expected_time}s（误差在 ±2s 内）")
                else:
                    logger.error(f"{LogIcon.FAIL} 验证失败：语音时长不匹配，实际 {actual_time}s，预期 {expected_time}s，超出 ±2s 容差")
                return is_time_match
            else:
                if is_dom_changed:
                    logger.error(f"{LogIcon.FAIL} 验证失败：预期取消发送，但聊天界面却刷出了新消息！")
                    return False
                logger.info(f"{LogIcon.SUCCESS} 验证通过：预期取消发送，语音消息列表未发生变化")
                return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 验证语音气泡时发生异常: {e}")
            return False

    # 验证是否进入试听模式
    def is_in_preview_mode(self) -> bool:
        """
        验证是否成功进入了试听模式 (特征：屏幕上出现试听界面的播放按钮或发送按钮)
        """
        logger.info(f"{LogIcon.FIND} 验证是否进入试听模式...")
        try:
            play_btn = self.find_element(ChatVoiceLocator.VOICE_PREVIEW_PLAY_ACTION, timeout=3)
            if play_btn is not None:
                logger.info(f"{LogIcon.SUCCESS} 当前已进入试听模式（播放/暂停按钮可见）")
                return True
            else:
                logger.warning(f"{LogIcon.WARN} 未检测到播放/暂停按钮，可能尚未进入试听模式")
                return False
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            logger.warning(f"{LogIcon.WARN} 试听模式检测异常，判定未进入试听模式")
            return False

    # 获取试听模式下的时间
    def get_preview_mode_time(self) -> int:
        """获取试听模式下的语音时长（秒）"""
        logger.info(f"{LogIcon.FIND} 获取试听模式下的语音时长...")
        listen_time = self.get_voice_press_button_time()
        if ":" in listen_time:
            minute, second = listen_time.split(":")
            total_seconds = int(minute) * 60 + int(second)
        else:
            cleaned = listen_time.replace('"', '').replace("'", "").strip()
            total_seconds = int(cleaned) if cleaned.isdigit() else 0
        logger.info(f"{LogIcon.SUCCESS} 试听模式语音总时长: {listen_time} → {total_seconds} 秒")
        return total_seconds

    # 验证播放模式和播放状态
    def is_in_playing_mode(self, play_mode: str, play_status: str = "") -> bool:
        """验证当前语音是否处于指定的播放模式"""
        logger.info(f"{LogIcon.FIND} 校验播放模式: play_mode={play_mode}, play_status={play_status}")
        play_btn = self.find_element(ChatVoiceLocator.VOICE_PREVIEW_PLAY_ACTION, timeout=2)

        if play_mode in ("play", "pause"):
            return play_btn is not None
        elif play_mode in ("earpiece", "speaker"):
            current_route_text = self.get_voice_press_button_speaker_text()
            if play_mode not in current_route_text.lower():
                logger.info(f"{LogIcon.ACTION} 准备点击切换听筒/外放模式...")
                self.click_voice_press_button_speaker()
            return True
        return False
