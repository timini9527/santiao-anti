import allure
import pytest
import pytest_check as check
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.core.chat_page import ChatPage
from strategy.chat.chat_strategy import PRIVATE_USER1
from pages.main.main_page import MainPage
from core.logger_utils import logger, LogIcon
from pages.chat_options.emojis.chat_emoji_page import ChatEmojiPage






@allure.epic('IM核心功能测试')
@allure.feature('聊天面板-表情')
@allure.story('基础小表情与最近使用表情')
class TestChatBasicEmoji:

    _chat_target = None

    @pytest.fixture(scope="class", autouse=True)
    def setup_class_teardown(self, driver_sender):
        """
        类级别后置清理：表情模块全部用例执行完毕后，统一执行一次返回主页
        """
        yield
        try:
            self.__class__._chat_target = None
            MainPage(driver_sender).go_to_main_page()
            logger.info(f"{LogIcon.SETUP} [Class Teardown] 表情模块全部用例执行完毕，统一返回主页")
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} Teardown 失败，未能返回首页: {e}")

    @pytest.fixture(autouse=True)
    def setup(self, driver_sender):
        """初始化页面对象"""
        self.chatPage = ChatPage(driver_sender)
        self.chatListPage = ChatListPage(driver_sender)
        self.mainPage = MainPage(driver_sender)
        self.emojiPage = ChatEmojiPage(driver_sender)

    def _enter_chat_and_open_emoji(
        self,
        chat_name: str = PRIVATE_USER1.name,
        anchor_text: str | None = None,
        clear_input: bool = False,
    ):
        """进入指定的聊天会话并打开表情面板（支持同会话直接复用，发送锚点或清空输入框均在展开面板前执行）"""
        if self.__class__._chat_target != chat_name:
            if self.__class__._chat_target is not None:
                logger.info(f"{LogIcon.ACTION} [Session Switch] 检测到聊天对象从【{self.__class__._chat_target}】切换为【{chat_name}】，退回首页重新进入")
                self.mainPage.go_to_main_page()
            self.chatListPage.enter_chat(chat_name)
            self.__class__._chat_target = chat_name
        if anchor_text:
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 小表情前置锚点消息未在 10s 内确认发送成功'
        elif clear_input:
            self.chatPage.clear_input_text()
        self.chatPage.enter_emoji_page()



    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('发送全部表情消息并验证')
    @allure.title('发送全部表情消息并验证-状态：已完成')
    def test_send_all_emoji_message(self):
        with allure.step('1. 发送全部表情'):
            self._enter_chat_and_open_emoji(PRIVATE_USER1.name, anchor_text='小表情测试: 发送全部')
            self.emojiPage.sent_all_emoji()
            has_emoji, input_text = self.chatPage.verify_basic_emoji_in_input(expected_count=0)
            assert has_emoji, '❌ 未能在输入框中成功键入基础小表情'
            self.chatPage.click_send_button()
        with allure.step('2. 验证 表情UI显示'):
            is_sent, actual_detail = self.chatPage.verify_last_basic_emoji_sent(
                expected_text=input_text,
                expected_count=0,
                timeout=10,
            )
            check.is_true(
                is_sent,
                f'❌ 基础小表情上屏或发送校验失败！Act: {actual_detail}, Exp: {input_text or "emoji_images>=1"}',
            )


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('发送所有表情中的单个表情消息，验证1，8，当前页面随机一个，当前页面最后一个，最后一个')
    @allure.title('发送所有表情中的单个表情消息，验证1，8，当前页面随机一个，当前页面最后一个，最后一个-状态：已完成')
    @pytest.mark.parametrize('emoji_type, desc', [
        pytest.param('first', '第1个表情', id='第1个表情'), 
        pytest.param('eight', '第8个表情', id='第8个表情'), 
        pytest.param('random', '当前页随机表情', id='当前页随机表情'), 
        pytest.param('current_last', '当前页最后一个表情', id='当前页最后一个表情'), 
        pytest.param('absolute_last', '全部表情最后一个', id='全部表情最后一个')
    ])
    def test_send_single_emoji_message(self, emoji_type, desc):
        allure.dynamic.title(f'发送单个表情 - {desc}')
        with allure.step(f'1. 发送单个表情【{desc}】'):
            self._enter_chat_and_open_emoji(PRIVATE_USER1.name, anchor_text=f'小表情测试: {desc}')
            self.emojiPage.sent_emoji(emoji_type)
            has_emoji, input_text = self.chatPage.verify_basic_emoji_in_input(expected_count=1)
            assert has_emoji, '❌ 未能在输入框中成功键入基础小表情'
            self.chatPage.click_send_button()
        with allure.step('2. 验证表情UI显示'):
            is_sent, actual_detail = self.chatPage.verify_last_basic_emoji_sent(
                expected_text=input_text,
                expected_count=1,
                timeout=10,
            )
            check.is_true(
                is_sent,
                f'❌ 基础小表情上屏或发送校验失败！Act: {actual_detail}, Exp: {input_text or "emoji_images=1"}',
            )


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('从所有发送新的表情消息，验证最近使用的表情是否添加上：1/8/16')
    @allure.title('从所有发送新的表情消息，验证最近使用的表情是否添加上：1/8/16-状态：已完成')
    @pytest.mark.parametrize('emoji_type, count, desc', [
        pytest.param('sequential', 1, '发送 1 个表情', id='发送 1 个表情'), 
        pytest.param('sequential', 8, '连续发送 8 个表情', id='连续发送 8 个表情'), 
        pytest.param('random', 3, '随机发送 3 个表情', id='随机发送 3 个表情')
    ])
    def test_send_new_emoji_to_later_message(self, emoji_type, count, desc):
        allure.dynamic.title(f'验证最近使用表情 - {desc}')
        with allure.step(f'1. {desc}'):
            self._enter_chat_and_open_emoji(PRIVATE_USER1.name, clear_input=True)
            self.emojiPage.sent_emoji(emoji_type, count)
            input_text = self.chatPage.get_input_text()
            input_list = self.emojiPage.str_to_emoji_list(input_text)
            self.mainPage.go_to_main_page()
            self.__class__._chat_target = None
        with allure.step(f'2. 验证最近使用的表情是否成功添加了 {count} 个'):
            self._enter_chat_and_open_emoji(PRIVATE_USER1.name)
            self.emojiPage.sent_late_emoji(emoji_type, count)
            input_text_late = self.chatPage.get_input_text()
            input_list_late = self.emojiPage.str_to_emoji_list(input_text_late)
            check.is_true(set(input_list).issubset(set(input_list_late)), f'表情未成功添加到最近使用！发送的: {input_list}, 最近使用点出来的: {input_list_late}')
            self.chatPage.click_send_button()