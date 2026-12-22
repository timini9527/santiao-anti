import time
from typing import Any
import pytest
import allure
import pytest_check as check
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from common.cmd_msg_enums import CmdMsg
from pages.main.main_page import MainPage
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.core.chat_page import ChatPage
from pages.chat.core.chat_long_press_page import ChatLongPressPage
from core.logger_utils import logger, LogIcon
from strategy.chat.chat_message_strategy import MessageTypeStrategy, ChatMessageBuilder
from pages.home.side_slip_page import SideSlipPage
from pages.home.home_page import HomePage
from pages.mine.collection.chat_collection_page import ChatCollectionPage
from pages.mine.collection.collection_page import CollectionPage
from pages.common.contact_select_page import ContactSelectPage
from pages.common.session_select_page import SessionSelectPage
from pages.chat_options.emojis.chat_emoji_package_page import ChatEmojiPackagePage
from strategy.chat.chat_strategy import PRIVATE_USER1, GROUP_STRATEGY

# 产品规则：消息发送后 2 分钟内长按仅显示【撤回】，超过 2 分钟后才显示【删除】（预留 5s 时钟冗余）
DELETE_UNLOCK_WAIT_SECONDS: float = 125.0
# 等待满 2 分钟期间的触摸保活间隔（秒），兼顾防系统熄屏与防 Appium 会话超时
DELETE_WAIT_KEEPALIVE_INTERVAL: float = 20.0




@allure.epic('IM核心功能测试')
@allure.feature('聊天模块-长按菜单')
class TestChatLongPress:

    @pytest.fixture(autouse=True)
    def setup(self, driver_sender):
        self.mainPage = MainPage(driver_sender)
        self.chatListPage = ChatListPage(driver_sender)
        self.chatPage = ChatPage(driver_sender)
        self.longPressPage = ChatLongPressPage(driver_sender)
        self.messageBuilder = ChatMessageBuilder(driver_sender)
        self.collectionPage = ChatCollectionPage(driver_sender)
        self.mineCollectionPage = CollectionPage(driver_sender)
        self.homePage = HomePage(driver_sender)
        self.sideSlipPage = SideSlipPage(driver_sender)
        self.contactSelectPage = ContactSelectPage(driver_sender)
        self.sessionSelectPage = SessionSelectPage(driver_sender)
        self.emojiPackagePage = ChatEmojiPackagePage(driver_sender)
        yield
        with allure.step('后置步骤：返回主页'):
            self.mainPage.go_to_main_page()

    def _prepare_message(self, msg_type: str, raise_skip: bool = True) -> bool:
        """
        辅助方法：在当前会话中发送待测消息
        :param msg_type: 消息策略类型
        :param raise_skip: 若消息无法准备（如权限/Toast），是否直接触发 pytest.skip 跳过当前单用例
        :return: 准备并上屏成功返回 True，跳过返回 False
        """
        is_built = self.messageBuilder.build_message(msg_type)
        if is_built is False:
            logger.warning(f"{LogIcon.WARN} 消息【{msg_type}】因环境/Toast原因跳过准备")
            if raise_skip:
                pytest.skip(f"前置数据准备：受系统权限/Toast限制无法生成【{msg_type}】消息，跳过当前测试")
            return False
        is_sent = self.chatPage.wait_for_last_message_send_status()
        assert is_sent, f'❌ 前置准备阶段：消息【{msg_type}】未能成功发送上屏，强制终止后续测试'
        return True

    def _wait_with_keepalive(self, seconds: float) -> None:
        """分段等待至消息发送满 2 分钟，期间定时轻点顶部非交互区保活，同时防系统熄屏与会话超时。"""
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

    def _cleanup_collected_item(self, del_type: str) -> None:
        """兜底清理收藏夹顶部测试记录，避免清理异常掩盖主断言结果。"""
        try:
            self.mainPage.go_to_main_page()
            self.homePage.open_left_menu()
            self.sideSlipPage.click_my_collection()
            if self.collectionPage.wait_for_collection_page_load(timeout=5):
                self.mineCollectionPage.del_collection_item(del_type=del_type, index=0)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as err:
            logger.warning(f'{LogIcon.WARN} 后置清理删除收藏项失败: {err}')

    def _prepare_single_delete_message(self, m_type: str) -> tuple[bool, Any, float]:
        """单条待删除消息准备辅助方法，单类型准备异常时记录告警并恢复聊天页，避免阻塞其余类型。"""
        try:
            is_ready = self._prepare_message(m_type, raise_skip=False)
            if not is_ready:
                logger.warning(f"{LogIcon.WARN} 消息【{m_type}】准备未成功，跳过发送该类型，继续发送后续消息")
                self.chatPage.back_to_chat_page()
                return False, None, 0.0

            sent_at = time.monotonic()
            feature = self.messageBuilder.get_message_feature(m_type, expect_missing=False)
            if m_type == 'file':
                file_status = feature.get('文件状态', '')
                if file_status and '发送成功' not in file_status:
                    check.is_in('发送成功', file_status, '❌ 文件消息发送失败')
                    return False, None, sent_at
            return True, feature, sent_at
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except (Exception, pytest.skip.Exception) as e:
            logger.warning(f"{LogIcon.WARN} 发送【{m_type}】消息过程中发生异常: {e}，跳过发送该类型，继续发送后续消息")
            self.chatPage.back_to_chat_page()
            return False, None, 0.0

    def _delete_and_verify_single_message(self, idx: int, m_type: str, expected_before: Any) -> None:
        """逐条长按删除并校验消息已移除，异常转为软断言以便继续覆盖其余消息类型。"""
        try:
            self.longPressPage.long_press_last_message(msg_type=m_type)
            if idx == 0 and not self.longPressPage.is_menu_item_visible('删除', timeout=1.5):
                logger.warning(f"{LogIcon.WARN} 满 125s 仍未展示【删除】，兼容端云时钟偏差补等 10s 后重试一次...")
                self.longPressPage.dismiss_long_press_menu()
                self._wait_with_keepalive(10.0)
                self.longPressPage.long_press_last_message(msg_type=m_type)
            is_ok = self.longPressPage.execute_and_verify_menu_item('删除')
            check.is_true(is_ok, f'❌ {m_type} 长按点击【删除】失败')
            current = self.messageBuilder.get_message_feature(m_type, expect_missing=True)
            check.not_equal(current, expected_before, f'❌ 【{m_type}】删除后消息仍存在')
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 验证删除 {m_type} 时发生异常: {e}")
            check.is_true(False, f'❌ 验证删除 {m_type} 时发生异常: {e}')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('不同消息长按菜单的完整性校验')
    @allure.title('不同消息长按菜单的完整性校验-状态：已完成')
    @pytest.mark.parametrize(
        'msg_type',[
            pytest.param(t, id=f'消息类型-{t}')
            for t in ['text', 'voice', 'image', 'video', 'position', 'card', 'file', 'package']
        ])
    @pytest.mark.parametrize(
        'strategy',[
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_display_action(self, strategy: Any, msg_type: str) -> None:
        with allure.step(f'1. 前置准备：进入聊天页面并发送一条【{msg_type}】消息'):
            self.chatListPage.enter_chat(strategy.name)
            self.chatPage.send_message(f'【{msg_type}】长按菜单的完整性校验')
            self._prepare_message(msg_type, raise_skip=True)
        with allure.step('2. 结果验证：确保消息已成功上屏'):
            logger.info(f"{LogIcon.SUCCESS} 前置消息【{msg_type}】已成功上屏就绪")
        with allure.step('3. 执行操作：长按最后一条消息'):
            self.longPressPage.long_press_last_message(msg_type=msg_type)
        with allure.step(f'4. 校验【{msg_type}】长按菜单项'):
            is_items_ok = self.longPressPage.get_menu_items(msg_type, is_admin=strategy.is_admin)
            check.is_true(is_items_ok, f'❌ 消息【{msg_type}】长按菜单项未识别')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('长按菜单操作专项：复制')
    @allure.title('长按菜单操作专项：复制-状态：已完成')
    @pytest.mark.parametrize(
        'msg_type', [
            pytest.param('text', id='文本消息'),
            pytest.param('emoji', id='Emoji消息')
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_copy(self, strategy: Any, msg_type: str) -> None:
        """复制菜单只对文本和 Emoji 消息展示并执行。"""
        with allure.step(f'1. 进入聊天页面'):
            self.chatListPage.enter_chat(strategy.name)
        with allure.step(f'2. 前置准备：发送一条【{msg_type}】消息'):
            self._prepare_message(msg_type)
        with allure.step(f'3. 执行操作：长按【{msg_type}】消息并点击【复制】'):
            self.longPressPage.long_press_last_message(msg_type=msg_type)
            is_ok = self.longPressPage.execute_and_verify_menu_item('复制')
            check.is_true(is_ok, '❌ 长按点击【复制】失败')
        with allure.step('4. 结果验证：验证剪贴板中的文本内容'):
            if msg_type == 'text':
                expected_text = '发送收藏消息进行测试‼️⚠️🚀✔️✅♏🧑\u200d🚀🪲🍎✖️'
            else:
                expected_text = self.chatPage.get_text_message_content_by_index(index=-1)
            paste_text = self.chatPage.paste_clipboard_text()
            check.equal(paste_text, expected_text, f'❌ 复制内容不一致: {paste_text}')
            

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('长按菜单操作专项：收藏')
    @allure.title('长按菜单操作专项：收藏-状态：已完成')
    @pytest.mark.parametrize(
        'msg_type', [
            pytest.param('text', id='文本消息'),
            pytest.param('emoji', id='Emoji消息'),
            pytest.param('image', id='图片消息')
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_collection(self, strategy: Any, msg_type: str) -> None:
        """收藏菜单专项测试：仅支持文本、Emoji 和图片消息。"""
        collected = False
        cleaned = False
        del_type = 'image' if msg_type == 'image' else 'text'
        try:
            with allure.step(f'1. 进入聊天页面'):
                self.chatListPage.enter_chat(strategy.name)
            with allure.step(f'2. 前置准备：发送一条【{msg_type}】消息'):
                self._prepare_message(msg_type)
            with allure.step(f'3. 记录【{msg_type}】消息原始特征数据'):
                original_hash = None
                expected_text = ''
                if msg_type == 'image':
                    original_hash = self.chatPage.get_chat_image_hash(index=-1)
                    check.is_true(original_hash, '❌ 图片消息原始 hash 获取失败')
                elif msg_type == 'text':
                    expected_text = '发送收藏消息进行测试‼️⚠️🚀✔️✅♏🧑\u200d🚀🪲🍎✖️'
                else:
                    expected_text = self.chatPage.get_text_message_content_by_index(index=-1)
            with allure.step(f'4. 【{msg_type}】执行长按并点击【收藏】'):
                self.longPressPage.long_press_last_message(msg_type=msg_type)
                is_ok = self.longPressPage.execute_and_verify_menu_item('收藏')
                assert is_ok, '❌ 长按点击【收藏】失败'
                collected = True
            with allure.step(f'5. 【{msg_type}】跨页面比对：前往收藏夹验证数据'):
                self.mainPage.go_to_main_page()
                self.homePage.open_left_menu()
                self.sideSlipPage.click_my_collection()
                assert self.collectionPage.wait_for_collection_page_load(), '❌ 我的收藏页面加载失败'
                if msg_type in ['text', 'emoji']:
                    coll_tt = self.collectionPage.get_collection_text_content()
                    if coll_tt.endswith('…') or coll_tt.endswith('...'):
                        clean_coll_tt = coll_tt.rstrip('…').rstrip('...').strip()
                        check.is_true(
                            expected_text.startswith(clean_coll_tt),
                            f'❌ 收藏夹长文本缩略匹配失败: 列表预览=[{coll_tt}], 预期前缀=[{clean_coll_tt}], 完整文本=[{expected_text}]'
                        )
                    else:
                        check.equal(coll_tt, expected_text, f'❌ 收藏夹文本不一致: {coll_tt}')
                elif msg_type == 'image':
                    coll_img_hash = self.collectionPage.get_collection_image_hash()
                    is_similar = self.collectionPage.verify_image_similarity(hash1=coll_img_hash, hash2=original_hash, threshold=100)
                    check.is_true(is_similar, f'❌ 收藏夹图片不一致: 列表hash:{coll_img_hash}, 发送hash: {original_hash}')
            with allure.step(f'6. 清理本次测试产生的【{msg_type}】收藏记录'):
                cleaned = bool(self.mineCollectionPage.del_collection_item(del_type=del_type, index=0))
        finally:
            if collected and not cleaned:
                with allure.step('后置清理：兜底删除本用例产生的收藏记录'):
                    self._cleanup_collected_item(del_type)


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('长按菜单操作专项：转发')
    @allure.title('长按菜单操作专项：转发-状态：已完成')
    @pytest.mark.parametrize(
        'msg_type', [
            pytest.param(t, id=f'消息类型-{t}')
            for t in ['text', 'emoji', 'image', 'video', 'position', 'card', 'file', 'package']
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_forward(self, strategy: Any, msg_type: str) -> None:
        """转发菜单专项测试：支持除语音外的全部消息类型。"""
        with allure.step(f'1. 进入聊天页面'):
            self.chatListPage.enter_chat(strategy.name)
        with allure.step(f'2. 前置准备：发送一条【{msg_type}】消息'):
            self._prepare_message(msg_type)
        with allure.step('3. 预存原始数据'):
            pre_data = self.messageBuilder.get_message_feature(msg_type)
            if msg_type == 'file':
                check.is_in('发送成功', pre_data.get('文件状态', ''), f'❌ 文件消息发送失败')
        with allure.step('4. 执行长按并点击【转发】'):
            self.longPressPage.long_press_last_message(msg_type=msg_type)
            is_ok = self.longPressPage.execute_and_verify_menu_item('转发')
            check.is_true(is_ok, '❌ 长按点击【转发】失败')
        with allure.step(f'6. 选择好友【{strategy.name}】进行转发'):
            is_select = self.contactSelectPage.forward_select_contact_by_name(name=strategy.name)
            check.is_true(is_select, f'❌ 未能选择转发对象: {strategy.name}')
            self.sessionSelectPage.wait_for_share_dialog_load()
            is_toast = self.sessionSelectPage.send_share_and_verify_toast()
            check.is_true(is_toast, '❌ 转发消息后未捕获到【转发成功】Toast 提示')
            self.chatPage.wait_for_last_message_send_status()
            re_data = self.messageBuilder.get_message_feature(msg_type)
            if msg_type == 'package':
                is_similar = self.emojiPackagePage.compare_emoji_hashcode(re_data['表情哈希'], pre_data['表情哈希'])
                check.is_true(is_similar, f'❌ 转发表情内容不一致')
            elif msg_type == 'file':
                check.equal(re_data['文件名'], pre_data['文件名'], f'❌ 转发文件名不一致')
                check.is_in('发送成功', re_data['文件状态'], f"❌ 文件消息转发失败，状态为{re_data['文件状态']}")
            else:
                for key, expected_val in pre_data.items():
                    actual_val = re_data.get(key)
                    check.equal(actual_val, expected_val, f"❌ 转发 {key} 不一致: 期望 '{expected_val}', 实际 '{actual_val}'")


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('长按菜单操作专项：多选')
    @allure.title('长按菜单操作专项：多选-状态：已完成')
    @pytest.mark.parametrize(
        'msg_list', [
            pytest.param(['text', 'emoji', 'image', 'voice', 'video', 'position', 'card', 'file', 'package'], 
            id='全量消息类型')])
    @pytest.mark.parametrize(
        'msg_count', [
            pytest.param(None, id='跟随列表长度'),
            pytest.param(100, id='上限100与超限101')
        ])
    @pytest.mark.parametrize(
        'mult_type', [
            pytest.param(0, id='逐条转发-0'),
            pytest.param(1, id='合并转发-1')
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_multi_select(
        self,
        strategy: Any,
        mult_type: int,
        msg_list: list[str],
        msg_count: int | None,
    ) -> None:
        with allure.step('1. 进入聊天页面并等待就绪'):
            self.chatListPage.enter_chat(strategy.name)
            self.chatPage.wait_for_chat_page_load()

        with allure.step('2. 消息准备阶段（按需就绪，杜绝无谓重复开销）'):
            if msg_count is None:
                self.chatPage.send_message(f'【多选转发专项】开始准备全量测试消息')
                prepared_types = []
                for msg_type in msg_list:
                    strategy_model = MessageTypeStrategy.get_strategy(msg_type)
                    if '多选' not in strategy_model.expected_menus:
                        continue
                    if self._prepare_message(msg_type, raise_skip=False):
                        prepared_types.append(msg_type)
                if not prepared_types:
                    pytest.skip('❌ 未能成功准备任何支持多选的消息类型，跳过本用例')
                target_count = len(prepared_types)
                msg_list = prepared_types
            else:
                target_count = msg_count

        with allure.step('3. 长按最后一条消息唤起并执行【多选】'):
            self.longPressPage.long_press_last_message()
            is_ok = self.longPressPage.execute_and_verify_menu_item('多选')
            check.is_true(is_ok, '❌ 长按点击【多选】执行失败')

        with allure.step(f'4. 批量勾选消息 (目标: {target_count} 条)'):
            if msg_count is None:
                # 场景 1：跟随列表长度，勾选所有已准备的消息
                multi_selected_count = self.longPressPage.click_x_select_checkbox_buttons(target_count=target_count)
                check.equal(multi_selected_count, target_count, f'❌ 勾选多条消息失败，实际勾选数量为 {multi_selected_count}')
            else:
                # 场景 2：正逆向双重边界合并闭环校验 (100 条正向边界 + 101 条逆向拦截)
                # 4.1 正向边界验证：选满 100 条
                multi_selected_count = self.longPressPage.click_x_select_checkbox_buttons(target_count=100)
                check.equal(multi_selected_count, 100, f'❌ 选满 100 条边界失败，实际勾选为 {multi_selected_count}')

                # 4.2 逆向边界验证：保持 100 条现场不取消，原地尝试勾选第 101 条并捕获超限拦截 Toast
                toast_msg = self.longPressPage.click_x_select_checkbox_buttons(target_count=101)
                is_toast_caught = isinstance(toast_msg, str) and '100' in toast_msg
                check.is_true(is_toast_caught, f'❌ 第 101 条超限拦截失败，预期应弹窗拦截，实际返回为 {toast_msg}')

        with allure.step('5. 触发转发动作或超限合规收敛'):
            if mult_type == 0:
                if target_count is not None and target_count > 10:
                    # 逐条转发超出上限 (10条) 时，在完成上限100与超限101拦截后合规取消多选并退出
                    self.chatPage.click_cancel_send_button()
                    return
                else:
                    self.longPressPage.click_forward_button()
                    self.longPressPage.click_batch_forward_button()
            elif mult_type == 1:
                self.longPressPage.click_forward_button()
                self.longPressPage.click_merge_forward_button()
            else:
                self.chatPage.click_cancel_send_button()
                return

        with allure.step(f'6. 选择好友【{strategy.name}】进行转发'):
            is_select = self.contactSelectPage.forward_select_contact_by_name(name=strategy.name)
            check.is_true(is_select, f'❌ 未能选择转发对象: {strategy.name}')
            self.sessionSelectPage.wait_for_share_dialog_load()
            is_toast = self.sessionSelectPage.send_share_and_verify_toast()
            check.is_true(is_toast, '❌ 批量转发消息后未捕获到【转发成功】Toast 提示')
            self.chatPage.click_new_message_indicator(timeout=5)
            self.chatPage.wait_for_history_send_complete()

        with allure.step(f"7. 验证【{('逐条转发' if mult_type == 0 else '合并转发')}】后的消息"):
            is_sent = self.chatPage.wait_for_last_message_send_status()
            check.is_true(is_sent, f"❌ {('逐条转发' if mult_type == 0 else '合并转发')}后，末尾消息发送失败或未上屏")
            if mult_type == 0 and target_count <= 10:
                last_msg_type = msg_list[-1]
                if last_msg_type == 'package':
                    is_rendered = self.emojiPackagePage.verify_emoji_message_rendered()
                    check.is_true(is_rendered, f"❌ {'逐条转发'}的最后一条不是预期的 Package 动态表情")
            elif mult_type == 1:
                is_rendered = self.chatPage.get_merge_forward_message()
                check.is_true(is_rendered, f'❌ 合并转发后，末尾消息不是聊天记录消息')
                with allure.step('8. 穿透验证：解析合并转发预览文本与防 Crash 验证'):
                    is_history_correct = self.chatPage.verify_chat_history_content(expected_count=target_count)
                    check.is_true(is_history_correct, f'❌ 合并转发验证失败（预览条数不匹配或详情页崩溃）')


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('长按菜单操作专项：添加表情')
    @allure.title('长按菜单操作专项：添加表情-状态：已完成')
    @pytest.mark.parametrize(
        'msg_type', [
            pytest.param('package', id='表情包消息'),
            pytest.param('image', id='图片消息')
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_add_emoji(self, strategy: Any, msg_type: str) -> None:
        """添加表情专项测试：验证第三方表情包(Package)与图片消息(Image)长按添加表情功能。"""
        with allure.step('1. 进入聊天页面'):
            self.chatListPage.enter_chat(strategy.name)

        with allure.step('2. 前置准备：清理已添加表情包环境'):
            is_revoked = self.messageBuilder._prepare_collection_emoji_msg()
            check.is_true(is_revoked, '❌ 清理已添加表情包失败')

        with allure.step(f'3. 发送一条【{msg_type}】待测消息'):
            self._prepare_message(msg_type)

        with allure.step(f'4. 执行长按【{msg_type}】消息并点击【添加表情】'):
            self.longPressPage.long_press_last_message(msg_type=msg_type)
            is_ok = self.longPressPage.execute_and_verify_menu_item('添加表情')
            check.is_true(is_ok, f'❌ 长按点击【{msg_type}】的【添加表情】菜单失败')

        with allure.step('5. 结果验证：验证添加表情效果'):
            has_pkg = self.messageBuilder._prepare_has_pkg_msg()
            check.is_true(has_pkg, f'❌ 【{msg_type}】消息添加表情失败，自定义表情面板中未检索到新增项')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('长按菜单操作专项：撤回')
    @allure.title('长按菜单操作专项：撤回-状态：已完成')
    @pytest.mark.parametrize(
        'msg_type', [
            pytest.param(t, id=f'消息类型-{t}')
            for t in ['text', 'emoji', 'image', 'voice', 'video', 'position', 'card', 'file', 'package']
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_recall(self, strategy: Any, msg_type: str) -> None:
        with allure.step(f'1. 进入聊天页面'):
            self.chatListPage.enter_chat(strategy.name)
            base_msg_text = f'【{msg_type}】长按【撤回】功能专项'
            self.chatPage.send_message(base_msg_text)
        with allure.step(f'2. 校验【{msg_type}】长按菜单项'):
            strategy_model = MessageTypeStrategy.get_strategy(msg_type)
            if '撤回/删除' not in strategy_model.expected_menus:
                pytest.skip(f'⏭️ {msg_type} 消息类型不支持【撤回】，自动跳过')
        with allure.step(f'3. 前置准备：进入聊天页面并发送一条【{msg_type}】消息'):
            self._prepare_message(msg_type)
        with allure.step(f'4. 执行长按并点击【撤回】'):
            self.longPressPage.long_press_last_message(msg_type=msg_type)
            is_ok = self.longPressPage.execute_and_verify_menu_item('撤回')
            check.is_true(is_ok, '❌ 长按点击【撤回】失败')
            self.chatPage.click_two_confirm()
        with allure.step(f'5. 结果验证：验证撤回效果'):
            withdraw_result = self.chatPage.get_withdraw_message(index=-1)
            check.is_not_none(withdraw_result, f'❌ 【{msg_type}】消息撤回失败，未能捕获到任何撤回系统提示')
            if withdraw_result is not None:
                withmsg, smsg = withdraw_result
                expected_recall = CmdMsg.RECALL_MESSAGE.for_platform(self.chatPage.platform)
                check.is_in(expected_recall, withmsg, f'❌ 【{msg_type}】消息撤回失败，没有显示撤回标识，实际: {withmsg}')
                check.equal(smsg, base_msg_text, f'❌ 【{msg_type}】消息撤回失败，撤回消息与正常消息不匹配')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('长按菜单操作专项：删除')
    @allure.title('长按菜单操作专项：删除-状态：已完成')
    @pytest.mark.parametrize(
        'msg_list', [
            pytest.param(['text', 'emoji', 'image', 'voice', 'video', 'position', 'card', 'file', 'package'], id='全量消息类型')
        ])
    @pytest.mark.parametrize(
        'strategy', [
            pytest.param(PRIVATE_USER1, id='私聊模式'),
            pytest.param(GROUP_STRATEGY, id='群聊模式')
        ])
    def test_long_press_action_delete(self, strategy: Any, msg_list: list[str]) -> None:
        # TODO：发送表情包有问题，需要检查
        allure.dynamic.title(f'【删除专项】 {strategy.desc} - 批量处理')
        with allure.step(f'1. 进入聊天页面'):
            self.chatListPage.enter_chat(strategy.name)
            self.chatPage.send_message(f'【{msg_list}】长按【删除】功能专项')
            
        valid_msg_list = []
        with allure.step(f'2. 校验并筛选支持【删除】的菜单项'):
            for m_type in msg_list:
                strategy_model = MessageTypeStrategy.get_strategy(m_type)
                if '撤回/删除' in strategy_model.expected_menus or '删除' in strategy_model.expected_menus:
                    valid_msg_list.append(m_type)
                else:
                    logger.info(f"{LogIcon.STEP} {m_type} 消息类型不支持【删除】，过滤跳过")
                    
        if not valid_msg_list:
            pytest.skip('⏭️ 当前列表中无任何支持【删除】的消息类型，跳过用例')

        pre_data = {}
        successfully_sent_types = []
        last_sent_at = 0.0
        with allure.step(f'3. 集中火力：准备多条不同消息并预存数据'):
            for m_type in valid_msg_list:
                is_ok, feature, sent_at = self._prepare_single_delete_message(m_type)
                if sent_at:
                    last_sent_at = sent_at
                if is_ok:
                    pre_data[m_type] = feature
                    successfully_sent_types.append(m_type)

        if not successfully_sent_types:
            pytest.fail('❌ 所有类型的消息发送均失败，无法进行后续验证！')

        remaining = DELETE_UNLOCK_WAIT_SECONDS - (time.monotonic() - last_sent_at)
        if remaining > 0:
            with allure.step('3.5. 等待最新消息发送满 2 分钟以解锁【删除】菜单'):
                self._wait_with_keepalive(remaining)

        with allure.step(f'4. 批量验证并从下往上删除'):
            for idx, m_type in enumerate(reversed(successfully_sent_types)):
                logger.info(f"{LogIcon.ACTION} 正在执行删除验证，类型: {m_type}")
                self._delete_and_verify_single_message(idx, m_type, pre_data[m_type])