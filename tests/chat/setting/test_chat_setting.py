import allure
import pytest
import pytest_check as check
from core.logger_utils import logger, LogIcon
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.setting.chat_setting_page import ChatSettingPage
from pages.main.main_page import MainPage
from pages.home.home_page import HomePage
from pages.home.left_menus.privacy_protection_page import PrivacyProtectionPage
from pages.chat.core.chat_long_press_page import ChatLongPressPage
from strategy.chat.chat_strategy import PRIVATE_USER1, GROUP_STRATEGY, PRIVATE_USER2
from utils.account_pool import resolve_login_vars

@allure.epic('IM核心功能测试')
@allure.feature('聊天模块-单聊设置')
class TestChatSetting:

    @pytest.fixture(autouse=True)
    def setup(self, driver_sender):
        """初始化页面对象，进入单聊并打开设置页"""
        self.mainPage = MainPage(driver_sender)
        self.chatListPage = ChatListPage(driver_sender)
        self.chatSettingPage = ChatSettingPage(driver_sender)
        self.homePage = HomePage(driver_sender)
        self.longPressPage = ChatLongPressPage(driver_sender)
        yield
        try:
            self.mainPage.go_to_main_page()
        except Exception as e:
            logger.error(f'{LogIcon.FAIL} Teardown 失败，未能返回首页: {e}')

    def _enter_setting(self, name: str):
        """进入好友单聊并打开设置页面"""
        self.chatListPage.enter_chat(name)
        self.chatSettingPage.click_more_button()
        self.chatSettingPage.wait_for_setting_page_load()

    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('单聊设置 - 获取聊天对象昵称')
    @allure.title('单聊设置 - 获取聊天对象昵称-状态：已完成')
    @pytest.mark.parametrize('chat_strategy', [pytest.param(PRIVATE_USER1, id='param_1')])
    def test_get_chat_nickname(self, chat_strategy):
        """获取聊天对象的昵称并校验"""
        with allure.step('1、进入单聊并打开设置'):
            self._enter_setting(chat_strategy.name)
        with allure.step('2、获取聊天对象的昵称'):
            nickname = self.chatSettingPage.get_friend_name()
            check.equal(nickname, chat_strategy.name, f'预期昵称应为: {chat_strategy.name}, 实际为: {nickname}')

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('单聊设置 - 聊天密码开关')
    @allure.title('单聊设置 - 聊天密码开关-状态：已完成')
    @pytest.mark.parametrize('chat_strategy', [pytest.param(PRIVATE_USER1, id='单聊-聊天密码开关'), pytest.param(GROUP_STRATEGY, id='群聊-聊天密码开关')])
    def test_chat_password_switch(self, chat_strategy):
        """切换聊天密码开关并校验状态"""
        is_single = '群' not in chat_strategy.name
        with allure.step(f"1、进入 {('单聊' if is_single else '群聊')} 并打开设置"):
            self._enter_setting(chat_strategy.name)
        with allure.step(f"2、获取 {('单聊' if is_single else '群聊')} 聊天密码开关状态，如果已开启，跳过测试"):
            init_status = self.chatSettingPage.get_switch_chat_pwd_status()
            if str(init_status).lower() == 'true':
                self.chatSettingPage.click_switch_chat_pwd()
                pytest.skip('聊天密码已开启，跳过测试')
            self.chatSettingPage.click_switch_chat_pwd()
            if self.chatSettingPage.is_chat_pwd_unset_dialog_visible(timeout=2.0):
                logger.info(f'{LogIcon.ACTION} 检测到未设置聊天密码弹窗，点击确定跳转完成聊天密码设置...')
                self.chatSettingPage.confirm_chat_pwd_unset_dialog()
                privacy_page = PrivacyProtectionPage(self.chatSettingPage.driver)
                assert privacy_page.wait_for_chat_pwd_set_page_load(timeout=5.0), (
                    '❌ 点击未设置聊天密码弹窗【确定】后未进入【聊天密码】设置页面'
                )
                login_password = resolve_login_vars(
                    platform=self.chatSettingPage.platform,
                    driver=self.chatSettingPage.driver,
                )['password']
                privacy_page.set_chat_password(
                    login_password=login_password,
                    chat_password='111111',
                )
                assert self.chatSettingPage.wait_for_setting_page_load(timeout=5.0), (
                    '❌ 设置聊天密码提交后未返回【聊天信息】设置页面'
                )
                if str(self.chatSettingPage.get_switch_chat_pwd_status()).strip().lower() != 'true':
                    self.chatSettingPage.click_switch_chat_pwd()
        with allure.step('3、回到主页'):
            self.mainPage.go_to_main_page()
            content = self.homePage.get_message_by_name(
                chat_strategy.name,
                expected_text='******',
                timeout=5,
            )
            check.is_in('******', content, '❌ 聊天密码未生效，内容未加密')
        with allure.step('4、重新进入单聊输入聊天密码'):
            assert self.homePage.click_conversation_by_name(chat_strategy.name), f'❌ 主页未找到加密会话: {chat_strategy.name}'
            self.homePage.input_chat_password('111111')
        with allure.step('5、获取新的聊天密码开关状态'):
            self.chatSettingPage.click_more_button()
            self.chatSettingPage.wait_for_setting_page_load()
        with allure.step('6、校验聊天密码状态'):
            new_status = self.chatSettingPage.get_switch_chat_pwd_status()
            check.not_equal(new_status, init_status, '❌ 聊天密码状态未发生切换')
        with allure.step('7、点击聊天密码开关恢复原始状态'):
            self.chatSettingPage.click_switch_chat_pwd()
            check.equal(self.chatSettingPage.get_switch_chat_pwd_status(), init_status, '❌ 聊天密码状态未能成功恢复')

    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('单聊设置 - 截屏通知开关')
    @allure.title('单聊设置 - 截屏通知开关-状态：已完成')
    @pytest.mark.parametrize('chat_strategy', [pytest.param(PRIVATE_USER1, id='单聊-截屏通知'), pytest.param(GROUP_STRATEGY, id='群聊-截屏通知')])
    def test_screenshot_notification_switch(self, chat_strategy):
        """切换截屏通知开关并校验状态"""
        is_single = '群' not in chat_strategy.name
        with allure.step(f"1、进入 {('单聊' if is_single else '群聊')} 并打开设置"):
            self._enter_setting(chat_strategy.name)
        with allure.step('2、获取截屏通知开关状态，并确保其为开启状态'):
            init_status = self.chatSettingPage.get_switch_screenshot_status()
            if str(init_status).lower() != 'true':
                self.chatSettingPage.click_switch_screenshot()
            self.chatSettingPage.click_iv_back_button()
        with allure.step('3、进行截屏操作'):
            has_notice = self.chatListPage.trigger_system_screenshot()
            check.is_true(has_notice, '❌ 未能在指定时间内捕获到截屏通知')
        with allure.step('4、获取截屏通知消息'):
            notice_msg, _ = self.chatListPage.get_withdraw_message()
            # 兼容 Android/iOS（您在聊天中截图了）与鸿蒙（您在聊天中进行了截屏）双端文案
            check.is_true(
                any(k in notice_msg for k in ('您在聊天中截图了', '您在聊天中进行了截屏')),
                f"❌ 截屏通知消息不匹配，实际获取: '{notice_msg}'",
            )
        with allure.step('5、恢复截屏通知开关的最原始状态，并验证其状态'):
            self.chatSettingPage.click_more_button()
            if str(init_status).lower() == 'false':
                self.chatSettingPage.click_switch_screenshot()
            final_status = self.chatSettingPage.get_switch_screenshot_status()
            check.equal(final_status, init_status, '❌ 恢复原始状态失败')

    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('单聊设置 - 撤回通知开关')
    @allure.title('单聊设置 - 撤回通知开关-状态：已完成')
    @pytest.mark.parametrize('chat_strategy', [pytest.param(PRIVATE_USER1, id='单聊-撤回通知'), pytest.param(GROUP_STRATEGY, id='群聊-撤回通知')])
    def test_recall_notification_switch(self, chat_strategy):
        """切换撤回通知开关并校验状态"""
        is_single = '群' not in chat_strategy.name
        with allure.step(f"1、进入 {('单聊' if is_single else '群聊')} 会话"):
            self.chatListPage.enter_chat(chat_strategy.name)
        with allure.step('1.5、发送一条消息，用于后续验证撤回功能'):
            self.chatListPage.send_message('测试撤回通知功能')
            is_sent = self.chatListPage.wait_for_last_message_send_status()
            check.is_true(is_sent, f'❌ 消息撤回通知功能专项测试：消息未能成功发送上屏 或 发送失败')
        with allure.step('1.6、进入设置页面'):
            self.chatSettingPage.click_more_button()
            self.chatSettingPage.wait_for_setting_page_load()
        with allure.step('2、获取撤回通知开关状态，并确保其为开启状态'):
            init_status = self.chatSettingPage.get_switch_recall_status()
            if str(init_status).lower() != 'true':
                self.chatSettingPage.click_switch_recall()
            self.chatSettingPage.click_iv_back_button()
        with allure.step('3、对最后一条消息长按，点击【撤回】按钮'):
            self.longPressPage.long_press_last_message()
            is_ok = self.longPressPage.execute_and_verify_menu_item('撤回')
            check.is_true(is_ok, '❌ 长按点击【撤回】失败')
        with allure.step('4、获取撤回消息'):
            notice_msg, _ = self.chatListPage.get_withdraw_message()
            check.is_in('撤回了一条消息', notice_msg, "❌ 撤回消息中不包含'撤回了一条消息'字段")
        with allure.step('5、恢复撤回通知开关的最原始状态，并验证其状态'):
            self.chatSettingPage.click_more_button()
            if str(init_status).lower() == 'false':
                self.chatSettingPage.click_switch_recall()
            final_status = self.chatSettingPage.get_switch_recall_status()
            check.equal(final_status, init_status, '❌ 恢复原始状态失败')

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('单聊设置 - 清空聊天记录')
    @allure.title('单聊设置 - 清空聊天记录-状态：已完成')
    @pytest.mark.parametrize('chat_strategy', [pytest.param(PRIVATE_USER2, id='param_1')])
    def test_clear_chat_records(self, chat_strategy):
        """点击清空聊天记录"""
        with allure.step('1、进入特定好友的单聊会话'):
            self.chatListPage.enter_chat(chat_strategy.name)
            self.chatListPage.send_message('测试清空聊天记录功能')
        with allure.step('1、获取聊天页面消息数量'):
            msg_count = self.chatListPage.get_total_message_count()
            check.is_true(bool(msg_count), '❌ 获取聊天页面消息数量失败')
        with allure.step('2、进入设置页面'):
            self.chatSettingPage.click_more_button()
            self.chatSettingPage.wait_for_setting_page_load()
        with allure.step('3、清空聊天记录'):
            self.chatSettingPage.click_clear_chat_record()
            self.chatSettingPage.click_two_confirm()
            # 鸿蒙端确认清空后会自动返回聊天主界面，仅 Android/iOS 需要手动点击返回
            if self.chatSettingPage.platform != "harmonyos":
                self.chatSettingPage.click_iv_back_button()
        with allure.step('4、获取聊天页面消息数量'):
            new_msg_count = self.chatListPage.get_total_message_count(timeout=0.5, expect_missing=True)
            check.equal(new_msg_count, 0, f'❌ 清空聊天记录后，消息数量应为 0，实际为 {new_msg_count}')