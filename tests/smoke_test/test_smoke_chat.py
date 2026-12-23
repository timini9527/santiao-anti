import os
import time
from collections.abc import Callable, Generator
from typing import Any, TypeVar
from uuid import uuid4

import allure
import pytest
import pytest_check as check

from common.base_page import FATAL_DRIVER_EXCEPTIONS
from common.cmd_msg_enums import CmdMsg
from core.logger_utils import LogIcon, logger
from pages.chat.core.chat_long_press_page import ChatLongPressPage
from pages.chat.core.chat_page import ChatPage
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.search.chat_search_page import ChatSearchPage
from pages.chat.setting.chat_setting_page import ChatSettingPage
from pages.home.home_page import HomePage
from pages.home.left_menus.privacy_protection_page import PrivacyProtectionPage
from pages.home.side_slip_page import SideSlipPage
from pages.main.main_page import MainPage
from pages.mine.collection.chat_collection_page import ChatCollectionPage
from pages.mine.collection.collection_page import CollectionPage
from strategy.chat.chat_strategy import PRIVATE_USER1, PRIVATE_USER2
from utils.account_pool import resolve_login_vars
from utils.file_reader.data_loader import load_yaml_data





# 冒烟用例单条文本发送状态轮询上限（秒），避免沿用 120s 默认值拖垮冒烟总时长
SMOKE_SEND_TIMEOUT: int = 10
# 产品规则：发送消息后 2 分钟内长按仅显示【撤回】，超过 2 分钟后才显示【删除】（预留 5s 时钟冗余）
DELETE_UNLOCK_WAIT_SECONDS: float = 125.0
# 等待满 2 分钟期间的驱动保活心跳间隔（秒），防止静默等待触发熄屏或 Appium 会话超时
DELETE_WAIT_KEEPALIVE_INTERVAL: float = 20.0
# 同次冒烟运行中预埋的待删除消息状态（利用后续用例耗时自然跨越 2 分钟，减少空等）
_DELETE_SEED_STATE: dict[str, Any] = {}
# 聊天密码默认测试口令（优先读取环境变量，未配置时回退默认 6 位密码）
DEFAULT_CHAT_PASSWORD: str = os.environ.get("CHAT_PASSWORD", "111111")
# 单聊测试数据集（安全兜底，避免配置缺失导致模块导入阶段崩溃）
CHAT_DATA: dict[str, Any] = (load_yaml_data("chat/chat.yaml") or {}).get("test_data") or {}
_T = TypeVar("_T")


def _poll_until(
    getter: Callable[[], _T],
    predicate: Callable[[_T], bool],
    timeout: float = 3.0,
    interval: float = 0.25,
) -> _T:
    """在限定超时内短轮询读取状态，命中预期条件即刻返回；超时返回最后一次读取值。"""
    deadline = time.monotonic() + timeout
    latest = getter()
    while not predicate(latest) and time.monotonic() < deadline:
        time.sleep(interval)
        latest = getter()
    return latest


def _unique_tag() -> str:
    """生成 6 位短随机标识，用于隔离本次用例数据，避免命中历史消息或残留剪贴板。"""
    return uuid4().hex[:6]


def _get_default_text_payload() -> str:
    """从 chat.yaml 安全读取基础文本消息，数据缺失时使用默认文本兜底。"""
    text_cases = CHAT_DATA.get("text_message") or []
    if text_cases and isinstance(text_cases[0], dict):
        data_block = text_cases[0].get("data") or {}
        if data_block.get("payload"):
            return str(data_block["payload"])
    return "你好，这是一条自动化测试消息。"


class BaseSmokeChat:
    """单聊冒烟测试公共基类，管理核心 Page 对象、进入设置辅助与后置回主页清理。"""

    @pytest.fixture(autouse=True)
    def setup_base(self, driver_sender: Any) -> Generator[None, None, None]:
        """初始化所有单聊冒烟用例共享的核心页面对象，并在结束后恢复到主页。"""
        self.mainPage = MainPage(driver_sender)
        self.homePage = HomePage(driver_sender)
        self.chatListPage = ChatListPage(driver_sender)
        self.chatPage = ChatPage(driver_sender)
        self.chatSettingPage = ChatSettingPage(driver_sender)
        yield
        try:
            self.mainPage.go_to_main_page()
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 后置清理返回主页失败，可能影响后续用例状态: {err}")

    def _open_setting_from_chat(self) -> None:
        """从当前聊天会话页进入聊天信息设置页，并断言设置页加载成功。"""
        self.chatSettingPage.click_more_button()
        assert self.chatSettingPage.wait_for_setting_page_load(), "❌ 未能进入单聊设置（聊天信息）页面"

    def _enter_setting(self, name: str) -> None:
        """从会话列表进入指定单聊并打开聊天信息设置页。"""
        self.chatListPage.enter_chat(name)
        self._open_setting_from_chat()

    def _unlock_and_open_setting(self, target_name: str, password: str) -> bool:
        """从主页点击已加锁会话、输入聊天密码解锁并进入聊天信息设置页。"""
        if not self.homePage.click_conversation_by_name(target_name):
            return False
        self.homePage.input_chat_password(password)
        self._open_setting_from_chat()
        return True

    def _send_unique_message(
        self,
        prefix: str,
        target_name: str = PRIVATE_USER1.name,
        sep: str = "_",
        enter_chat: bool = True,
    ) -> str:
        """进入指定单聊发送带唯一标识的消息并强校验发送成功，防止后续断言或操作误命中历史消息。"""
        payload = f"{prefix}{sep}{_unique_tag()}"
        if enter_chat:
            self.chatListPage.enter_chat(target_name)
        self.chatPage.send_message(payload)
        is_sent = self.chatPage.wait_for_last_message_send_status(timeout=SMOKE_SEND_TIMEOUT)
        assert is_sent, f"❌ 测试消息在 {SMOKE_SEND_TIMEOUT}s 内未确认发送成功: {payload}"
        return payload

    def _preseed_delete_message_if_needed(self, request: pytest.FixtureRequest) -> None:
        """
        若后续队列包含删除用例（且不再包含清空 PRIVATE_USER2 的用例）且尚未尝试预埋，
        提前向独立会话发一条待删消息以利用中间用例耗时跨越 2 分钟。
        预埋属于提速优化，非致命异常完全隔离，绝不污染其他无关用例的 setup。
        """
        if _DELETE_SEED_STATE.get("attempted"):
            return
        items = request.session.items
        try:
            curr_idx = items.index(request.node)
        except ValueError:
            return
        upcoming_names = [
            item.originalname
            for item in items[curr_idx + 1 :]
            if item.path == request.node.path
        ]
        if "test_long_press_action_delete" not in upcoming_names:
            return
        if "test_clear_chat_records" in upcoming_names:
            return

        _DELETE_SEED_STATE["attempted"] = True
        logger.info(f"{LogIcon.SETUP} 提前向 {PRIVATE_USER2.name} 预埋待删除消息，用于压缩 2 分钟等待时间...")
        try:
            payload = self._send_unique_message("临时待删-除的消息", target_name=PRIVATE_USER2.name)
            _DELETE_SEED_STATE.update(
                {
                    "target": PRIVATE_USER2.name,
                    "payload": payload,
                    "sent_at": time.monotonic(),
                }
            )
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 预埋待删除消息失败，将降级由删除用例自行发送: {err}")
        finally:
            try:
                self.mainPage.go_to_main_page()
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as err:
                logger.warning(f"{LogIcon.WARN} 预埋后返回主页失败: {err}")

    def _wait_with_keepalive(self, seconds: float) -> None:
        """分段等待至消息发送满 2 分钟，期间定时轻点顶部非交互区保活，同时防系统熄屏与 Appium 会话超时。"""
        if seconds <= 0:
            return
        logger.info(f"{LogIcon.WAIT} 等待消息发送满 2 分钟以解锁【删除】菜单，需补等 {seconds:.1f}s...")
        win = self.chatPage.get_window_size_cached()
        keepalive_x = int(win["width"] * 0.5)
        keepalive_y = int(win["height"] * 0.08)
        deadline = time.monotonic() + seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(DELETE_WAIT_KEEPALIVE_INTERVAL, remaining))
            if deadline - time.monotonic() > 0:
                try:
                    self.chatPage.tap_point(x=keepalive_x, y=keepalive_y, duration=50)
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as err:
                    logger.debug(f"{LogIcon.WAIT} 等待期间触摸保活异常: {err}")



@allure.epic("IM核心功能测试")
@allure.feature("冒烟测试-单聊-基础与设置")
class TestSmokeChatCore(BaseSmokeChat):
    """单聊文本消息收发及单聊设置项（昵称、聊天密码、截屏/撤回通知、清空记录）冒烟用例。"""

    def _safe_restore_chat_password(self) -> None:
        """兜底关闭本用例开启的聊天密码，避免异常掩盖主断言结果。"""
        try:
            self.mainPage.go_to_main_page()
            if not self._unlock_and_open_setting(PRIVATE_USER1.name, DEFAULT_CHAT_PASSWORD):
                logger.warning(f"{LogIcon.WARN} 后置清理未在主页找到会话 {PRIVATE_USER1.name}，跳过密码关闭")
            elif str(self.chatSettingPage.get_switch_chat_pwd_status()).strip().lower() == "true":
                self.chatSettingPage.click_switch_chat_pwd()
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 后置清理关闭聊天密码失败: {err}")

    def _safe_restore_notification_switch(self, switch_label: str, getter_name: str, toggler_name: str, init_status: str) -> None:
        """兜底恢复单聊通知开关初始状态，避免清理异常掩盖主断言结果。"""
        try:
            if not self.chatSettingPage.wait_for_setting_page_load(timeout=2):
                self.mainPage.go_to_main_page()
                self._enter_setting(PRIVATE_USER1.name)
            curr_status = str(getattr(self.chatSettingPage, getter_name)()).strip().lower()
            if curr_status != init_status:
                getattr(self.chatSettingPage, toggler_name)()
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 后置清理恢复{switch_label}失败: {err}")

    @pytest.mark.p0
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.smoke
    @allure.story("发送文本消息")
    @allure.title("发送文本消息-状态：已完成")
    def test_send_text_message(self) -> None:
        """发送带唯一后缀的文本消息，验证发送状态成功且最新气泡内容一致。"""
        with allure.step("1. 进入私聊会话并发送唯一文本消息"):
            payload = self._send_unique_message(_get_default_text_payload())
        with allure.step("2. 校验最新发出消息上屏且内容匹配"):
            text = self.chatPage.get_text_message_content_by_index(index=-1, side="sent")
            check.equal(text, payload, f"❌ 消息实际值 '{text}' 与预期值 '{payload}' 不匹配")


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    @allure.story("查看好友昵称")
    @allure.title("单聊设置 - 获取聊天对象昵称-状态：已完成")
    def test_get_chat_nickname(self) -> None:
        """进入单聊设置页，校验展示的好友昵称与当前会话对象一致。"""
        with allure.step("1. 进入单聊设置"):
            self._enter_setting(PRIVATE_USER1.name)
        with allure.step("2. 获取并校验好友昵称"):
            nickname = self.chatSettingPage.get_friend_name()
            check.equal(nickname, PRIVATE_USER1.name, f"❌ 预期昵称: {PRIVATE_USER1.name}, 实际昵称: {nickname}")


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story("聊天密码开关")
    @allure.title("单聊设置 - 聊天密码开关-状态：已完成")
    def test_chat_password_switch(self) -> None:
        """开启单聊聊天密码并校验主页摘要掩码，再通过输入密码解锁并还原开关状态。"""
        enabled_by_test = False
        try:
            with allure.step("1. 进入单聊设置并校验初始开关状态"):
                self._enter_setting(PRIVATE_USER1.name)
                init_status = str(self.chatSettingPage.get_switch_chat_pwd_status()).strip().lower()
                assert init_status in ("true", "false"), f"❌ 获取聊天密码初始状态失败，返回值: '{init_status}'"
                if init_status == "true":
                    pytest.skip("聊天密码已开启，跳过测试，避免改变已有环境状态")
            with allure.step("2. 开启聊天密码开关（若未设置聊天密码则先完成初始化）"):
                self.chatSettingPage.click_switch_chat_pwd()
                if self.chatSettingPage.is_chat_pwd_unset_dialog_visible(timeout=2.0):
                    logger.info(f"{LogIcon.ACTION} 检测到未设置聊天密码弹窗，点击确定跳转完成聊天密码设置...")
                    self.chatSettingPage.confirm_chat_pwd_unset_dialog()
                    privacy_page = PrivacyProtectionPage(self.chatSettingPage.driver)
                    assert privacy_page.wait_for_chat_pwd_set_page_load(timeout=5.0), (
                        "❌ 点击未设置聊天密码弹窗【确定】后未进入【聊天密码】设置页面"
                    )
                    login_password = resolve_login_vars(
                        platform=self.chatSettingPage.platform,
                        driver=self.chatSettingPage.driver,
                    )["password"]
                    privacy_page.set_chat_password(
                        login_password=login_password,
                        chat_password=DEFAULT_CHAT_PASSWORD,
                    )
                    assert self.chatSettingPage.wait_for_setting_page_load(timeout=5.0), (
                        "❌ 设置聊天密码提交后未返回【聊天信息】设置页面"
                    )
                    if str(self.chatSettingPage.get_switch_chat_pwd_status()).strip().lower() != "true":
                        self.chatSettingPage.click_switch_chat_pwd()
                current_status = str(self.chatSettingPage.get_switch_chat_pwd_status()).strip().lower()
                assert current_status == "true", f"❌ 开启聊天密码开关失败，当前状态为: '{current_status}'"
                enabled_by_test = True
            with allure.step("3. 回到主页校验会话摘要已掩码"):
                self.mainPage.go_to_main_page()
                content = self.homePage.get_message_by_name(
                    PRIVATE_USER1.name,
                    expected_text="******",
                    timeout=5,
                )
                assert "******" in str(content), f"❌ 聊天密码未生效，主页内容未加密: {content}"
            with allure.step("4. 输入聊天密码解锁并还原开关"):
                assert self._unlock_and_open_setting(PRIVATE_USER1.name, DEFAULT_CHAT_PASSWORD), (
                    f"❌ 主页会话列表未找到目标会话: {PRIVATE_USER1.name}"
                )
                self.chatSettingPage.click_switch_chat_pwd()
                final_status = str(self.chatSettingPage.get_switch_chat_pwd_status()).strip().lower()
                if final_status == "false":
                    enabled_by_test = False
                check.equal(final_status, "false", f"❌ 聊天密码开关未能还原为关闭状态，实际为: '{final_status}'")
        finally:
            if enabled_by_test:
                with allure.step("后置清理：关闭本用例开启的聊天密码"):
                    self._safe_restore_chat_password()


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    @allure.story("单聊通知开关")
    @allure.title("单聊通知开关")
    @pytest.mark.parametrize(
        ("switch_label", "getter_name", "toggler_name"),
        [
            pytest.param("截屏通知开关", "get_switch_screenshot_status", "click_switch_screenshot", id="screenshot_notification"),
            pytest.param("撤回通知开关", "get_switch_recall_status", "click_switch_recall", id="recall_notification"),
        ],
    )
    def test_setting_notification_switch(self, switch_label: str, getter_name: str, toggler_name: str) -> None:
        """参数化验证单聊设置页各类通知开关的切换与还原能力。"""
        allure.dynamic.story(switch_label)
        allure.dynamic.title(f"单聊设置 - {switch_label}-状态：已完成")

        get_status = getattr(self.chatSettingPage, getter_name)
        toggle_switch = getattr(self.chatSettingPage, toggler_name)

        init_status = ""
        changed = False
        try:
            with allure.step("1. 进入单聊设置"):
                self._enter_setting(PRIVATE_USER1.name)
            with allure.step(f"2. 切换{switch_label}并校验状态变化"):
                init_status = str(get_status()).strip().lower()
                assert init_status in ("true", "false"), f"❌ 获取{switch_label}初始状态失败，返回值: '{init_status}'"
                toggle_switch()
                changed = True
                expected_toggled = "false" if init_status == "true" else "true"
                new_status = _poll_until(
                    lambda: str(get_status()).strip().lower(),
                    lambda val: val == expected_toggled,
                    timeout=2.0,
                )
                assert new_status == expected_toggled, (
                    f"❌ {switch_label}状态未切换为 '{expected_toggled}'，实际为: '{new_status}'"
                )
            with allure.step(f"3. 还原{switch_label}并校验复原"):
                toggle_switch()
                final_status = _poll_until(
                    lambda: str(get_status()).strip().lower(),
                    lambda val: val == init_status,
                    timeout=2.0,
                )
                if final_status == init_status:
                    changed = False
                check.equal(final_status, init_status, f"❌ {switch_label}状态未还原")
        finally:
            if changed and init_status in ("true", "false"):
                with allure.step(f"后置清理：恢复{switch_label}初始状态"):
                    self._safe_restore_notification_switch(switch_label, getter_name, toggler_name, init_status)


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story("清空聊天记录")
    @allure.title("单聊设置 - 清空聊天记录-状态：已完成")
    def test_clear_chat_records(self) -> None:
        """向独立清理专用会话发送消息并执行清空聊天记录，验证清空后消息数为 0。"""
        with allure.step("1. 进入专用会话并发送待清理的消息"):
            self._send_unique_message("测试清空聊天记录功能", target_name=PRIVATE_USER2.name)
            msg_count = self.chatPage.get_total_message_count()
            assert msg_count > 0, f"❌ 发送消息后聊天消息数应大于 0，实际为: {msg_count}"
        with allure.step("2. 进入设置页面执行清空"):
            self._open_setting_from_chat()
            self.chatSettingPage.click_clear_chat_record()
            self.chatSettingPage.click_two_confirm()
            # 鸿蒙端确认清空后会自动返回聊天主界面，仅 Android/iOS 需要手动点击返回
            if self.chatSettingPage.platform != "harmonyos":
                self.chatSettingPage.click_iv_back_button()
        with allure.step("3. 验证聊天记录已清空"):
            assert self.chatPage.wait_for_chat_page_load(timeout=3), "❌ 清空聊天记录后未返回聊天主界面"
            new_msg_count = _poll_until(
                lambda: self.chatPage.get_total_message_count(timeout=0.5, expect_missing=True),
                lambda count: count == 0,
                timeout=1.5,
            )
            check.equal(new_msg_count, 0, f"❌ 清空后消息数量应为 0，实际为 {new_msg_count}")



@allure.epic("IM核心功能测试")
@allure.feature("冒烟测试-单聊-检索")
class TestSmokeChatSearch(BaseSmokeChat):
    """聊天记录全文文本检索、空结果边界及分类入口冒烟用例。"""

    @pytest.fixture(autouse=True)
    def setup_search(
        self,
        driver_sender: Any,
        setup_base: None,
        request: pytest.FixtureRequest,
    ) -> None:
        """按需初始化检索页面对象；整文件运行时在此处（清空用例之后）提前预埋待删除消息。"""
        self.chatSearchPage = ChatSearchPage(driver_sender)
        self._preseed_delete_message_if_needed(request)

    def _safe_cleanup_collected_text(self, payload: str) -> None:
        """兜底删除收藏夹中本用例产生的测试文本，避免清理异常掩盖主断言结果。"""
        try:
            self.mainPage.go_to_main_page()
            self.homePage.open_left_menu()
            self.sideSlipPage.click_my_collection()
            if (
                self.chatCollectionPage.wait_for_collection_page_load(timeout=5)
                and self.chatCollectionPage.get_collection_text_content() == payload
            ):
                self.collectionPage.del_collection_item(del_type="text", index=0)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 后置清理删除收藏项失败: {err}")

    def _open_search_from_setting(self) -> None:
        """从单聊设置页进入查找聊天记录页并校验页面加载完成。"""
        self.chatSettingPage.click_search_chat_record()
        assert self.chatSearchPage.wait_for_search_page_load(), "❌ 查找聊天记录页面加载失败"

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story("文本消息检索")
    @allure.title("文本内容检索 - 消息存在-状态：已完成")
    def test_search_by_text_content_and_locate(self) -> None:
        """发送含本次独占关键字的消息，检索命中并点击定位回原会话校验上屏内容。"""
        with allure.step("1. 进入私聊并发送包含独占关键字的测试消息"):
            test_msg = self._send_unique_message(
                "这是一条用于聊天记录搜索测试的独占关键字消息: SearchMarker",
                sep="",
            )
            keyword = test_msg.rsplit(": ", maxsplit=1)[-1]
        with allure.step("2. 进入设置页，打开查找聊天记录"):
            self._open_setting_from_chat()
            self._open_search_from_setting()
        with allure.step("3. 输入独占关键字检索并点击首条结果定位"):
            self.chatSearchPage.input_search_keyword(keyword)
            results_count = self.chatSearchPage.get_search_results_count()
            assert results_count > 0, f"❌ 未能检索到独占关键字: {keyword}"
            self.chatSearchPage.click_search_result_item(0)
        with allure.step("4. 验证精准定位回聊天主界面且包含目标关键字"):
            assert self.chatPage.wait_for_chat_page_load(), "❌ 未成功返回聊天主会话流页面"
            last_message = self.chatPage.get_text_message_content_by_index(index=-1, side="sent")
            check.is_in(keyword, last_message, f"❌ 未能在屏幕上找到定位消息，实际内容: '{last_message}'")


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    @allure.story("文本消息检索 - 消息不存在")
    @allure.title("文本内容检索 - 消息不存在(空边界)-状态：已完成")
    def test_search_text_content_not_exist(self) -> None:
        """检索随机生成的不存在关键字，校验搜索结果为空。"""
        non_exist_keyword = f"NonExist_9527_{_unique_tag()}"
        with allure.step("1. 进入私聊并进入查找聊天记录页"):
            self._enter_setting(PRIVATE_USER1.name)
            self._open_search_from_setting()
        with allure.step("2. 输入确保不存在的关键字并校验结果为空"):
            self.chatSearchPage.input_search_keyword(non_exist_keyword)
            results_count = self.chatSearchPage.get_search_results_count(
                expect_missing=True,
                timeout=1,
            )
            check.equal(results_count, 0, f"❌ 预期无搜索结果，但实际找到了 {results_count} 条记录")


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    @allure.story("快速分类检索入口")
    @allure.title("快速分类检索入口可用性校验-状态：已完成")
    def test_search_by_category_entry(self) -> None:
        """校验查找聊天记录页的【图片】与【文件】分类检索入口均能正常进入并返回。"""
        with allure.step("1. 进入私聊并进入查找聊天记录页"):
            self._enter_setting(PRIVATE_USER2.name)
            self._open_search_from_setting()
        with allure.step("2. 点击【图片】分类并验证加载"):
            self.chatSearchPage.click_image_option()
            is_media_loaded = self.chatSearchPage.wait_for_media_page_load()
            check.is_true(is_media_loaded, "❌ 图片分类检索页面加载失败")
            self.chatSearchPage.back()
            assert self.chatSearchPage.wait_for_search_page_load(), "❌ 从图片分类返回检索页失败"
        with allure.step("3. 点击【文件】分类并验证加载"):
            self.chatSearchPage.click_file_option()
            is_file_loaded = self.chatSearchPage.wait_for_file_page_load()
            check.is_true(is_file_loaded, "❌ 文件分类检索页面加载失败")
            self.chatSearchPage.back()
            assert self.chatSearchPage.wait_for_search_page_load(), "❌ 从文件分类返回检索页失败"



@allure.epic("IM核心功能测试")
@allure.feature("冒烟测试-单聊-长按菜单")
class TestSmokeChatLongPress(BaseSmokeChat):
    """消息气泡长按动作（复制、收藏、删除、撤回）冒烟用例。"""

    @pytest.fixture(autouse=True)
    def setup_long_press(
        self,
        driver_sender: Any,
        setup_base: None,
        request: pytest.FixtureRequest,
    ) -> None:
        """按需初始化长按菜单与收藏相关页面对象；仅跑长按类时提前预埋待删除消息。"""
        self.longPressPage = ChatLongPressPage(driver_sender)
        self.chatCollectionPage = ChatCollectionPage(driver_sender)
        self.collectionPage = CollectionPage(driver_sender)
        self.sideSlipPage = SideSlipPage(driver_sender)
        self._preseed_delete_message_if_needed(request)

    def _safe_cleanup_collected_text(self, payload: str) -> None:
        """兜底删除收藏夹中本用例产生的测试文本，避免清理异常掩盖主断言结果。"""
        try:
            self.mainPage.go_to_main_page()
            self.homePage.open_left_menu()
            self.sideSlipPage.click_my_collection()
            if (
                self.chatCollectionPage.wait_for_collection_page_load(timeout=5)
                and self.chatCollectionPage.get_collection_text_content() == payload
            ):
                self.collectionPage.del_collection_item(del_type="text", index=0)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as err:
            logger.warning(f"{LogIcon.WARN} 后置清理删除收藏项失败: {err}")


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story("长按菜单复制")
    @allure.title("长按菜单操作专项：复制-状态：已完成")
    def test_long_press_action_copy(self) -> None:
        """长按刚发出的唯一文本消息点击【复制】，验证粘贴结果与原文完全一致。"""
        with allure.step("1. 发送待测唯一文本消息"):
            payload = self._send_unique_message("测试气泡复-制功能文本")
        with allure.step("2. 长按消息气泡点击【复制】"):
            self.longPressPage.long_press_last_message(msg_type="text")
            is_ok = self.longPressPage.execute_and_verify_menu_item("复制")
            assert is_ok, "❌ 点击【复制】失败"
        with allure.step("3. 校验系统剪贴板内容"):
            paste_text = self.chatPage.paste_clipboard_text()
            check.equal(paste_text, payload, f"❌ 复制内容不一致，实际: '{paste_text}'，预期: '{payload}'")


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story("长按菜单收藏")
    @allure.title("长按菜单操作专项：收藏-状态：已完成")
    def test_long_press_action_collection(self) -> None:
        """长按唯一消息点击【收藏】，前往收藏夹校验文本一致并在 finally 中清理本条脏数据。"""
        payload = ""
        collected = False
        cleaned = False
        try:
            with allure.step("1. 发送待测唯一文本消息"):
                payload = self._send_unique_message("测试气泡收-藏功能文本")
            with allure.step("2. 长按消息气泡点击【收藏】"):
                self.longPressPage.long_press_last_message(msg_type="text")
                is_ok = self.longPressPage.execute_and_verify_menu_item("收藏")
                assert is_ok, "❌ 点击【收藏】失败"
                collected = True
            with allure.step("3. 前往收藏夹比对内容"):
                self.mainPage.go_to_main_page()
                self.homePage.open_left_menu()
                self.sideSlipPage.click_my_collection()
                assert self.chatCollectionPage.wait_for_collection_page_load(), "❌ 我的收藏页面加载失败"
                coll_text = self.chatCollectionPage.get_collection_text_content()
                check.equal(coll_text, payload, f"❌ 收藏夹文本不一致，实际: '{coll_text}'，预期: '{payload}'")
            with allure.step("4. 删除本次测试产生的收藏内容"):
                if coll_text == payload:
                    is_deleted = self.collectionPage.del_collection_item(del_type="text", index=0)
                    check.is_true(is_deleted, "❌ 删除本次测试产生的收藏内容失败")
                    cleaned = bool(is_deleted)
        finally:
            if collected and not cleaned and payload:
                with allure.step("后置清理：兜底删除本用例产生的收藏内容"):
                    self._safe_cleanup_collected_text(payload)


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story("长按菜单删除")
    @allure.title("长按菜单操作专项：删除消息-状态：已完成")
    def test_long_press_action_delete(self) -> None:
        """验证发送 2 分钟内仅显示【撤回】不显示【删除】，超过 2 分钟后长按点击【删除】成功移除消息。"""
        target_name = PRIVATE_USER2.name
        payload = ""
        sent_at = 0.0

        with allure.step("1. 进入私聊并确认待删除消息就绪（优先复用前置预埋消息）"):
            entered_target_chat = False
            if _DELETE_SEED_STATE.get("target") == target_name and _DELETE_SEED_STATE.get("payload"):
                self.chatListPage.enter_chat(target_name)
                entered_target_chat = True
                last_msg = self.chatPage.get_text_message_content_by_index(
                    index=-1,
                    side="sent",
                    expect_missing=True,
                )
                if last_msg == _DELETE_SEED_STATE["payload"]:
                    payload = str(_DELETE_SEED_STATE["payload"])
                    sent_at = float(_DELETE_SEED_STATE["sent_at"])
                    logger.info(
                        f"{LogIcon.SUCCESS} 复用前置预埋消息 '{payload}'，已过 {time.monotonic() - sent_at:.1f}s"
                    )
                else:
                    _DELETE_SEED_STATE.clear()

            if not payload:
                payload = self._send_unique_message(
                    "临时待删-除的消息",
                    target_name=target_name,
                    enter_chat=not entered_target_chat,
                )
                sent_at = time.monotonic()
                _DELETE_SEED_STATE.update(
                    {
                        "target": target_name,
                        "payload": payload,
                        "sent_at": sent_at,
                    }
                )
                last_msg = self.chatPage.get_text_message_content_by_index(index=-1, side="sent")
                assert last_msg == payload, f"❌ 发送待删除的消息内容不匹配，实际: '{last_msg}'，预期: '{payload}'"

        remaining = DELETE_UNLOCK_WAIT_SECONDS - (time.monotonic() - sent_at)
        if remaining > 10.0:
            with allure.step("2. 校验发送 2 分钟内仅显示【撤回】且不显示【删除】，并等待满 2 分钟"):
                self.longPressPage.long_press_last_message(msg_type="text")
                has_revoke = self.longPressPage.is_menu_item_visible("撤回", timeout=2.0)
                has_delete = self.longPressPage.is_menu_item_visible("删除", timeout=1.0)
                check.is_true(has_revoke, "❌ 消息发送 2 分钟内长按菜单未显示【撤回】")
                check.is_false(has_delete, "❌ 消息发送 2 分钟内长按菜单不应显示【删除】")
                self.longPressPage.dismiss_long_press_menu()
                self._wait_with_keepalive(DELETE_UNLOCK_WAIT_SECONDS - (time.monotonic() - sent_at))
        elif remaining > 0:
            with allure.step("2. 补足剩余等待时间至发送满 2 分钟"):
                self._wait_with_keepalive(remaining)

        with allure.step("3. 发送满 2 分钟后长按消息点击【删除】并校验该内容已成功抹除"):
            self.longPressPage.long_press_last_message(msg_type="text")
            if not self.longPressPage.is_menu_item_visible("删除", timeout=1.5):
                logger.warning(f"{LogIcon.WARN} 满 125s 仍未展示【删除】，兼容端云时钟偏差补等 10s 后重试一次...")
                self.longPressPage.dismiss_long_press_menu()
                self._wait_with_keepalive(10.0)
                self.longPressPage.long_press_last_message(msg_type="text")
            is_ok = self.longPressPage.execute_and_verify_menu_item("删除")
            assert is_ok, "❌ 长按点击【删除】失败"
            post_last_msg = _poll_until(
                lambda: self.chatPage.get_text_message_content_by_index(
                    index=-1,
                    side="sent",
                    expect_missing=True,
                ),
                lambda msg: msg != payload,
                timeout=2.0,
            )
            check.not_equal(post_last_msg, payload, "❌ 删除消息后，最后一条消息内容仍为已删除的文本")
            if post_last_msg != payload:
                _DELETE_SEED_STATE.clear()


    @pytest.mark.p0
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.smoke
    @allure.story("长按菜单撤回")
    @allure.title("长按菜单操作专项：撤回消息-状态：已完成")
    def test_long_press_action_recall(self) -> None:
        """长按刚发出的唯一消息点击【撤回】并确认，校验原消息已消失且出现撤回系统提示。"""
        with allure.step("1. 进入私聊并发送待撤回的唯一消息"):
            payload = self._send_unique_message("临时待撤-回的消息")
        with allure.step("2. 长按消息点击【撤回】并确认"):
            self.longPressPage.long_press_last_message(msg_type="text")
            is_ok = self.longPressPage.execute_and_verify_menu_item("撤回")
            assert is_ok, "❌ 长按点击【撤回】失败"
            self.longPressPage.click_dialog_confirm()
        with allure.step("3. 验证原消息已撤回且撤回通知上屏"):
            post_last_msg = _poll_until(
                lambda: self.chatPage.get_text_message_content_by_index(
                    index=-1,
                    side="sent",
                    expect_missing=True,
                ),
                lambda msg: msg != payload,
                timeout=2.0,
            )
            check.not_equal(post_last_msg, payload, "❌ 撤回消息后，最后一条发出气泡仍为原消息内容")
            withdraw_result = self.chatPage.get_withdraw_message()
            check.is_not_none(withdraw_result, "❌ 未能捕获到任何撤回系统提示")
            if withdraw_result is not None:
                notice_msg, _ = withdraw_result
                expected_recall = CmdMsg.RECALL_MESSAGE.for_platform(self.chatPage.platform)
                check.is_in(
                    expected_recall,
                    notice_msg,
                    f"❌ 聊天流中未发现'{expected_recall}'提示，实际获取: '{notice_msg}'",
                )