import pytest
import allure
import pytest_check as check
import time
from collections.abc import Iterator
from datetime import datetime
from typing import Any
from pages.main.main_page import MainPage
from pages.home.home_page import HomePage
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.core.chat_page import ChatPage
from pages.chat.core.chat_long_press_page import ChatLongPressPage
from pages.mine.collection.collection_page import CollectionPage
from pages.mine.collection.chat_collection_page import ChatCollectionPage
from pages.home.side_slip_page import SideSlipPage
from pages.chat_options.images.chat_image_page import ChatImagePage
from core.logger_utils import logger, LogIcon
from strategy.chat.chat_strategy import PRIVATE_USER1, PRIVATE_USER3
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from common.toast_enums import ToastMsg




class BaseSmokeCollectionSingle:
    """单端收藏夹测试基类，统一管理单端 Page 的初始化以及公共辅助方法"""

    @pytest.fixture(autouse=True)
    def setup_single(self, driver_sender):
        self.init_single_pages(driver_sender)
        yield
        try:
            self.mainPage.go_to_main_page()
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass

    def init_single_pages(self, driver):
        """显式初始化单端（及双端发送端）页面对象，确保 IDE 静态推导与跳转"""
        self.mainPage = MainPage(driver)
        self.chatListPage = ChatListPage(driver)
        self.chatPage = ChatPage(driver)
        self.longPressPage = ChatLongPressPage(driver)
        self.collectionPage = CollectionPage(driver)
        self.chatCollectionPage = ChatCollectionPage(driver)
        self.homePage = HomePage(driver)
        self.sideSlipPage = SideSlipPage(driver)
        self.imagePage = ChatImagePage(driver)

    def init_receiver_pages(self, driver):
        """显式初始化双端接收端页面对象，确保 IDE 静态推导与跳转"""
        self.mainPageR = MainPage(driver)
        self.chatListPageR = ChatListPage(driver)
        self.chatPageR = ChatPage(driver)
        self.longPressPageR = ChatLongPressPage(driver)
        self.collectionPageR = CollectionPage(driver)
        self.chatCollectionPageR = ChatCollectionPage(driver)

    def common_enter_my_collection(self):
        self.mainPage.go_to_main_page()
        self.sideSlipPage.open_left_menu()
        self.sideSlipPage.click_my_collection()
        self.chatCollectionPage.wait_for_collection_page_load()

    def _build_text(self, prefix: str) -> str:
        timestamp = datetime.now().strftime('%H%M%S%f')
        return f'{prefix} {PRIVATE_USER1.name} {timestamp}'

    def _send_text_and_collect(self, text: str):
        self.chatPage.send_message(text)
        is_sent = self.chatPage.wait_for_last_message_send_status()
        if not is_sent:
            pytest.fail('❌ 消息发送失败，无法继续收藏')
        self.longPressPage.long_press_last_message(msg_type='text')
        self.longPressPage.click_menu_item('收藏')
        assert self.collectionPage.verify_toast_exist(ToastMsg.COLLECT_SUCCESS), '❌ 收藏失败，未检测到收藏成功提示'

    def _send_image_and_collect(self) -> None:
        self.imagePage.open_panel_to_album()
        result = self.imagePage.select_single_image(mode=1)
        check.is_true(result, '选图失败')
        self.imagePage.click_send_button()
        is_sent = self.chatPage.wait_for_batch_media_send_completed(expected_count=1, msg_type='image', timeout=20)
        if not is_sent:
            pytest.fail('❌ 图片消息发送超时或失败，无法继续收藏')
        self.longPressPage.long_press_last_message(msg_type='image')
        self.longPressPage.click_menu_item('收藏')
        assert self.collectionPage.verify_toast_exist(ToastMsg.COLLECT_SUCCESS), '❌ 收藏图片失败，未检测到收藏成功提示'

    def _assert_latest_text_collection(self, expected_text: str) -> str:
        actual_text = self.chatCollectionPage.get_collection_text_content(0)
        if actual_text != expected_text:
            pytest.fail(f'❌ 最新收藏不是本用例创建的数据，停止操作。期望: {expected_text}, 实际: {actual_text}')
        return actual_text

    def _delete_latest_text_collection(self, expected_text: str, verify_first: bool = True) -> bool:
        target_elem = None
        if verify_first:
            target_elem = self.chatCollectionPage.get_collection_text_element(0)
            actual_text = self.chatCollectionPage.read_element_attr(target_elem, 'text') if target_elem is not None else ''
            if actual_text != expected_text:
                pytest.fail(f'❌ 最新收藏不是本用例创建的数据，停止操作。期望: {expected_text}, 实际: {actual_text}')
        is_deleted = self.collectionPage.del_collection_item(del_type='text', index=0, target_elem=target_elem)
        check.is_true(is_deleted, f'❌ 删除本用例收藏失败：{expected_text}')
        time.sleep(1)
        return is_deleted

    def _assert_latest_image_collection(self):
        first_image = self.chatCollectionPage.get_collection_image_element(0)
        if not first_image:
            pytest.fail('❌ 最新收藏不是图片条目，停止操作。')
        return first_image

    def _delete_latest_image_collection(self, target_elem=None) -> bool:
        if target_elem is None:
            target_elem = self._assert_latest_image_collection()
        is_deleted = self.collectionPage.del_collection_item(del_type='image', index=0, target_elem=target_elem)
        check.is_true(is_deleted, '❌ 删除本用例图片收藏失败')
        return is_deleted



@allure.epic('IM核心功能测试')
@allure.feature('冒烟测试-我的收藏-管理')
class TestSmokeCollectionSingle(BaseSmokeCollectionSingle):
    """单端收藏夹条目管理（收藏、删除、发送）冒烟用例"""

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('收藏条目删除')
    @allure.title('删除收藏夹中的单个条目流程 - 状态：已完成')
    def test_delete_collection_success(self) -> None:
        """发送并收藏文本消息后进入我的收藏删除该条目，校验条目已移除。"""
        with allure.step('1. 前置准备：发消息并收藏'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            unique_text = self._build_text('smoke_del_t')
            self._send_text_and_collect(unique_text)
        self.common_enter_my_collection()
        with allure.step('2. 确认最新收藏为本用例数据并删除'):
            self._delete_latest_text_collection(unique_text)
        with allure.step('3. 验证本用例收藏已被删除'):
            after_content = self.chatCollectionPage.get_collection_text_content(0, expect_missing=True)
            check.not_equal(after_content, unique_text, '❌ 删除校验失败：本用例收藏仍在最新位置')


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    @allure.story('连续删除本用例收藏')
    @allure.title('连续删除本用例创建的收藏条目-状态：已完成')
    def test_delete_created_collection_items(self) -> None:
        """连续创建两条文本收藏并按倒序逐条删除，校验本用例数据已清理。"""
        with allure.step('1. 连续发送并收藏两条测试消息'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            first_text = self._build_text('smoke_batch_t1')
            second_text = self._build_text('smoke_batch_t2')
            self._send_text_and_collect(first_text)
            self._send_text_and_collect(second_text)
        self.common_enter_my_collection()
        with allure.step('2. 按最新顺序只删除本用例创建的两条收藏'):
            self._delete_latest_text_collection(second_text)
            self._delete_latest_text_collection(first_text)
        with allure.step('3. 验证本用例创建的收藏已清理'):
            latest_text = self.chatCollectionPage.get_collection_text_content(0, expect_missing=True)
            check.is_not_in(latest_text, [first_text, second_text], '❌ 本用例创建的收藏未清理干净')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('聊天中发送收藏')
    @allure.title('从聊天页面中的收藏发送消息-状态：已完成')
    def test_send_collection_message(self) -> None:
        """创建文本收藏并从聊天扩展面板附言发送，校验上屏后清理本用例收藏。"""
        col_type = 'text'
        desc = f'Smoke_send_col_{int(time.time())}'
        source_text = self._build_text('smoke_send_source')
        with allure.step('1. 创建本用例专用收藏并进入收藏面板'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self._send_text_and_collect(source_text)
            self.chatCollectionPage.open_panel_enter_collection_page()
        with allure.step('2. 打开本用例刚创建的收藏项'):
            coll_content = self.chatCollectionPage.select_and_click_collection_item(col_type=col_type, index=0)
            if coll_content != source_text:
                pytest.fail(f'❌ 打开的收藏不是本用例数据，期望: {source_text}, 实际: {coll_content}')
        with allure.step('3. 输入附言并发送'):
            self.chatCollectionPage.send_collection_panel_input(desc)
            self.chatCollectionPage.click_send_collection_panel_send()
        with allure.step('4. 验证发送上屏'):
            self.chatListPage.click_add_button(is_open=False)
            flag = self.chatCollectionPage.verify_from_collection_message_content(col_type=col_type, exp_content=coll_content, msg=desc)
            check.is_true(flag, '❌ 收藏消息发送上屏验证失败')
        with allure.step('5. 清理本用例创建的收藏'):
            self.common_enter_my_collection()
            self._delete_latest_text_collection(source_text)



@allure.epic('IM核心功能测试')
@allure.feature('冒烟测试-我的收藏-聊天页面收藏')
class TestSmokeChatCollection(BaseSmokeCollectionSingle):
    """聊天消息的直接收藏校验冒烟用例"""

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('收藏单条文本消息')
    @allure.title('聊天页面收藏一条文本消息，状态：已完成')
    def test_collection_first_text(self) -> None:
        """在私聊中发送并收藏文本消息，校验落库后删除清理。"""
        with allure.step('1. 进入私聊并发送文本收藏'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            text = self._build_text('smoke_collect_text')
            self._send_text_and_collect(text)
        with allure.step('2. 验证我的收藏记录'):
            self.common_enter_my_collection()
            self._assert_latest_text_collection(text)
        with allure.step('3. 清理本用例创建的收藏'):
            self._delete_latest_text_collection(text, verify_first=False)


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('收藏单条图片消息')
    @allure.title('聊天页面收藏一条图片消息，状态：已完成')
    def test_collection_first_image(self) -> None:
        """在私聊中发送并收藏图片消息，校验落库后删除清理。"""
        with allure.step('1. 进入私聊并发送图片进行收藏'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self._send_image_and_collect()
        with allure.step('2. 验证我的收藏记录'):
            self.common_enter_my_collection()
            first_image = self._assert_latest_image_collection()
        with allure.step('3. 清理本用例创建的图片收藏'):
            self._delete_latest_image_collection(target_elem=first_image)



@allure.epic('IM核心功能测试')
@allure.feature('冒烟测试-我的收藏-双端协同')
class TestSmokeCollectionDouble(BaseSmokeCollectionSingle):
    """双端协同下的实时收藏与快捷发送校验冒烟用例"""

    @pytest.fixture(autouse=True)
    def setup_single(self) -> None:
        """覆写单端基类 autouse fixture，避免双端用例重复初始化与重复归位首页。"""
        return

    @pytest.fixture(autouse=True)
    def setup_double_env(self, driver_sender: Any, driver_receiver: Any) -> Iterator[None]:
        self.init_single_pages(driver_sender)
        self.init_receiver_pages(driver_receiver)
        with allure.step('前置准备：发送端与接收端均进入对应聊天室'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.wait_for_chat_page_load()
            self.chatListPageR.enter_chat(PRIVATE_USER3.name)
            self.chatPageR.wait_for_chat_page_load()
        yield
        with allure.step('后置清理：双端退出聊天室并返回首页'):
            try:
                self.mainPage.go_to_main_page()
                self.mainPageR.go_to_main_page()
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.warning(f'{LogIcon.WARN} 双端清理返回首页异常: {e}')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('双端协同实时收藏')
    @allure.title('收藏对方发送的文本消息-双端实时状态校验-状态：已完成')
    def test_collect_received_text_message_double(self) -> None:
        """
        冒烟测试-双端协同实时收藏文本消息：
        1. 接收端(Receiver)在会话中向发送端发送一条唯一标识文本消息并确认发送完成
        2. 发送端(Sender)轮询确认收到该目标消息，长按该消息并点击【收藏】
        3. 发送端进入【我的收藏】页面，校验该消息已成功同步落库（文本一致、被收藏人为接收端）
        4. 环境清理：发送端删除该条测试产生的收藏记录，确保数据幂等
        """
        unique_text = self._build_text('smoke_double_collect')

        with allure.step('1. 接收端向发送端发送文本消息并确认发出'):
            self.chatPageR.send_message(unique_text)
            assert self.chatPageR.wait_for_last_message_send_status(), '❌ 接收端文本消息发送超时或失败'

        with allure.step('2. 发送端确认接收、长按消息并执行收藏'):
            recv_text = self.chatPage.wait_for_received_text_message(unique_text, timeout=10.0)
            assert recv_text == unique_text, (
                f'❌ 发送端未收到预期消息，期望: {unique_text}, 实际: {recv_text}'
            )
            self.longPressPage.long_press_last_message(msg_type='text')
            self.longPressPage.click_favorite()
            assert self.collectionPage.verify_toast_exist(ToastMsg.COLLECT_SUCCESS), (
                '❌ 发送端长按收藏失败，未检测到收藏成功提示'
            )

        with allure.step('3. 发送端进入【我的收藏】页面校验落库数据'):
            self.common_enter_my_collection()
            self._assert_latest_text_collection(unique_text)
            details = self.collectionPage.get_collection_details_data(
                item_type='text',
                index=0,
                max_scrolls=1,
            )
            check.is_instance(details, dict, '❌ 未能获取最新文本收藏项的元数据详情')
            if isinstance(details, dict):
                check.equal(details.get('collected_person'), PRIVATE_USER1.name, '❌ 收藏项来源联系人不匹配')

        with allure.step('4. 环境清理：发送端删除该条测试产生的收藏记录'):
            self._delete_latest_text_collection(unique_text, verify_first=False)
            after_content = self.chatCollectionPage.get_collection_text_content(0, expect_missing=True)
            check.not_equal(after_content, unique_text, '❌ 删除校验失败：本用例收藏仍在最新位置')