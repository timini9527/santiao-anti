from collections.abc import Callable
import allure
import pytest
import pytest_check as check
from core.logger_utils import logger, LogIcon
from pages.main.main_page import MainPage
from pages.home.home_page import HomePage
from pages.friend.add_friend.add_friend_page import AddFriendPage
from pages.friend.add_friend.new_friend_page import NewFriendPage
from pages.friend.profile.contact_detail_page import ContactDetailPage
from strategy.chat.chat_strategy import PRIVATE_USER1, PRIVATE_USER3


@allure.epic("IM核心功能测试")
@allure.feature("好友资料模块")
@allure.story("好友资料卡展示与备注设置")
class TestContactDetailDouble:
    """双端好友资料详情管理与备注设置测试集 (对应 0.5 好友资料模块)"""

    @pytest.fixture(autouse=True)
    def setup_base(self, driver_sender, driver_receiver):
        """双端前置：初始化页面对象，后置将双端安全退回首页"""
        # S 端 (发送方 Sender / 操作方)
        self.mainPageS = MainPage(driver_sender)
        self.homePageS = HomePage(driver_sender)
        self.contactDetailPageS = ContactDetailPage(driver_sender)
        self.addFriendPageS = AddFriendPage(driver_sender)

        # R 端 (接收方 Receiver / 协同方)
        self.mainPageR = MainPage(driver_receiver)
        self.homePageR = HomePage(driver_receiver)
        self.contactDetailPageR = ContactDetailPage(driver_receiver)
        self.newFriendPageR = NewFriendPage(driver_receiver)

        yield
        for mainPage in [self.mainPageS, self.mainPageR]:
            try:
                mainPage.go_to_main_page()
            except Exception as e:
                logger.error(f"{LogIcon.WARN} 返回首页失败: {e}")

    def _get_pages(self, side: str = 'S') -> tuple[MainPage, HomePage, ContactDetailPage]:
        """根据端别 (S/R) 获取对应的核心页面对象"""
        if side == 'S':
            return self.mainPageS, self.homePageS, self.contactDetailPageS
        return self.mainPageR, self.homePageR, self.contactDetailPageR

    def _click_contact_by_name(self, name: str, side: str = 'S', raise_exception: bool = True) -> bool:
        """在通讯录列表滚动查找并点击好友，随后等待详情页加载完成"""
        _, homePage, contactDetail = self._get_pages(side)
        click_ok = homePage.click_contact_by_name(name)
        if not click_ok:
            return False
        return contactDetail.wait_for_detail_page_load(timeout=8, raise_exception=raise_exception)

    def _go_to_contact_detail_from_list(self, name: str, side: str = 'S', raise_exception: bool = True) -> bool:
        """导航辅助方法：在通讯录列表中查找并进入指定好友的资料详情页"""
        mainPage, homePage, _ = self._get_pages(side)
        mainPage.go_to_main_page()
        homePage.click_bottom_expand_button()
        homePage.click_friend()
        homePage.wait_for_friend_page_load()
        return self._click_contact_by_name(name, side=side, raise_exception=raise_exception)

    @staticmethod
    def _safe_cleanup(desc: str, action: Callable[[], object]) -> None:
        """异常中断时的无害兜底清理：仅记录告警，不掩盖主流程失败堆栈"""
        try:
            action()
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} {desc}失败（不掩盖主流程失败原因）: {err}")

    def _ensure_are_friends(self, sender_name: str, receiver_name: str, receiver_phone: str) -> bool:
        """确保双方已经是好友关系，若不是则由 S 端发起添加并由 R 端通过验证；返回 S 端当前是否已停留在目标好友详情页。"""
        is_friend = self._go_to_contact_detail_from_list(receiver_name, side='S', raise_exception=False)
        if is_friend:
            return True

        logger.info(f"{LogIcon.ACTION} ℹ️ 双端当前非好友，正在执行好友关系恢复...")
        self.mainPageS.go_to_main_page()
        self.homePageS.click_add_button()
        self.homePageS.click_add_friend()
        assert self.addFriendPageS.wait_for_add_friend_page(timeout=10), "❌ S端未能进入添加好友页面"
        self.addFriendPageS.search_friend_by_content(receiver_phone)
        self.addFriendPageS.click_confirm_search()
        self.addFriendPageS.click_search_result_item()
        assert self.contactDetailPageS.wait_for_detail_page_load(), "❌ S端未能进入目标非好友资料详情页"
        self.contactDetailPageS.click_add_friend_button()
        assert self.addFriendPageS.wait_for_send_friend_verify_page(timeout=10), "❌ S端未能进入发送好友验证页面"
        self.addFriendPageS.input_remark("绑定好友")
        self.addFriendPageS.click_finish()

        # R 端接收好友申请
        self.mainPageR.go_to_main_page()
        self.homePageR.click_bottom_expand_button()
        self.homePageR.click_friend()
        self.homePageR.wait_for_friend_page_load()
        self.homePageR.click_new_friend()
        assert self.newFriendPageR.wait_for_new_friend_page_load(), "❌ R端未能进入新的朋友页面"
        assert self.newFriendPageR.click_accept_btn_by_name(sender_name), f"❌ R端同意 {sender_name} 好友申请失败"
        logger.info(f"{LogIcon.SUCCESS} 双端好友关系恢复成功")
        return False


    @pytest.mark.p1
    @pytest.mark.destructive
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story("好友关系与权限")
    @allure.title("FD_REL_002 - 删除好友后，校验两端非好友状态及消息限制")
    def test_non_friend_interaction_restrictions(self) -> None:
        """测试删除好友后，资料页操作入口流转为非好友状态并限制发消息，结束后自动恢复好友关系"""
        sender_name = PRIVATE_USER3.name
        receiver_name = PRIVATE_USER1.name
        receiver_phone = PRIVATE_USER1.phone
        if not (sender_name and receiver_name and receiver_phone):
            pytest.skip("当前环境未完整配置双端测试账号信息（SENDER_NAME / RECEIVER_NAME / RECEIVER_PHONE），跳过本用例")

        need_restore = False
        try:
            with allure.step("1. 前置：确保双端为好友后，由 S 端进入资料详情页将好友删除"):
                already_on_detail = self._ensure_are_friends(sender_name, receiver_name, receiver_phone)
                if not already_on_detail:
                    entered = self._go_to_contact_detail_from_list(receiver_name, side='S', raise_exception=False)
                    assert entered, f"❌ S端未能进入好友 {receiver_name} 的资料详情页"
                del_ok = self.contactDetailPageS.delete_contact()
                assert del_ok, f"❌ S端删除好友 {receiver_name} 失败"
                need_restore = True

            with allure.step("2. 校验 S 端重新搜索进入该用户资料卡时显示为 [非好友状态] 且无发消息入口"):
                self.mainPageS.go_to_main_page()
                self.homePageS.click_add_button()
                self.homePageS.click_add_friend()
                assert self.addFriendPageS.wait_for_add_friend_page(timeout=10), "❌ S端未能进入添加好友页面"
                self.addFriendPageS.search_friend_by_content(receiver_phone)
                self.addFriendPageS.click_confirm_search()
                self.addFriendPageS.click_search_result_item()

                assert self.contactDetailPageS.wait_for_detail_page_load(), "❌ S端重新进入非好友资料详情页超时"
                has_add_btn = (
                    self.contactDetailPageS.has_add_friend_button()
                    or self.contactDetailPageS.is_add_friend_unfriend_visible(timeout=1, raise_exception=False)
                )
                check.is_true(has_add_btn, "❌ A端删除B后，再次进入B的资料详情页未展示‘添加朋友/申请加好友’入口")
                check.is_false(
                    self.contactDetailPageS.has_send_message_button(timeout=1),
                    "❌ A端删除B后，B的资料详情页依然展示了【发送消息】按钮",
                )

            with allure.step("3. 校验 R 端查看 A 的资料详情页自动转为非好友且无发消息入口"):
                entered_r = self._go_to_contact_detail_from_list(sender_name, side='R', raise_exception=False)
                assert entered_r, f"❌ R端未能进入 {sender_name} 的资料详情页"
                has_add_btn_r = (
                    self.contactDetailPageR.has_add_friend_button()
                    or self.contactDetailPageR.is_add_friend_unfriend_visible(timeout=1, raise_exception=False)
                )
                check.is_true(has_add_btn_r, "❌ A端已删除B，B端查看A的资料页依然显示为好友状态（未解绑）")
                check.is_false(
                    self.contactDetailPageR.has_send_message_button(timeout=1),
                    "❌ A端已删除B，B端查看A的资料页依然展示了【发送消息】按钮",
                )
        finally:
            if need_restore:
                self._safe_cleanup(
                    "双端好友关系恢复",
                    lambda: self._ensure_are_friends(sender_name, receiver_name, receiver_phone),
                )
