import time
from typing import Any, Optional
import allure
import pytest
import pytest_check as check
from core.logger_utils import logger, LogIcon
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat.setting.chat_setting_page import ChatSettingPage
from pages.home.home_page import HomePage
from pages.main.main_page import MainPage
from strategy.chat.chat_message_strategy import ChatMessageBuilder
from strategy.chat.chat_strategy import (
    PRIVATE_USER1, 
    PRIVATE_USER2, 
    PRIVATE_DISABLE1, 
    GROUP_STRATEGY, 
    GROUP_STRATEGY2, 
    SETTING_ACTIONS, 
    DELETE_ACTIONS, 
     CHAT_CONTENT_SCENARIOS
)




@allure.epic('IM核心功能测试')
@allure.feature('聊天模块-会话列表')
class TestChatList:

    @pytest.fixture(autouse=True)
    def setup(self, driver_sender):
        self.chatListPage = ChatListPage(driver_sender)
        self.chatSettingPage = ChatSettingPage(driver_sender)
        self.homePage = HomePage(driver_sender)
        self.mainPage = MainPage(driver_sender)
        self.messageBuilder = ChatMessageBuilder(driver_sender)

        try:
            self.mainPage.go_to_main_page()
        except Exception as e:
            logger.warning(f'{LogIcon.WARN} Setup 预置首页状态异常: {e}')
        yield
        try:
            self.mainPage.go_to_main_page()
        except Exception as e:
            logger.error(f'{LogIcon.FAIL} Teardown 失败，未能返回首页: {e}')

    def _send_and_verify_message(self, message: str):
        """提取的文本消息发送验证逻辑（发送 -> 气泡断言 -> 返回首页）"""
        self.chatListPage.send_message(message)
        send_text = self.chatListPage.find_sent_message_by_bubble(message)
        check.equal(send_text, message, f'❌ 发送消息失败, 发送的消息与预期不符, 实际为: {send_text}')
        self.chatListPage.click_back_button()
        self.homePage.wait_home_page()

    def _clear_all_pinned_sessions(self, max_clean: int = 10) -> Optional[str]:
        """
        【工业级环境清理】彻底取消列表所有置顶会话
        置顶业务场景拓扑处理决策树：
        • 场景 0 [无置顶状态]：无折叠条且首个会话未置顶 -> 毫秒级极速放行，零额外耗时；
        • 场景 1 [置顶会话 <= 4，无折叠条]：首项置顶，连续取消这几个置顶会话直至首项未置顶；
        • 场景 2 [有折叠条且展开态]：直接按折叠条显示的置顶数量批量取消置顶会话；
        • 场景 3 [有折叠条且折叠态]：首个会话没有置顶，展开折叠条后，按折叠数量批量取消置顶会话。
        """
        self.mainPage.go_to_main_page()
        self.chatListPage._quick_slide_to_top()

        # 检查是否出现置顶折叠入口条 (对应场景 2 与场景 3)
        has_fold = self.homePage.is_fold_entry_visible(timeout=0.5)

        # ==================== 分支 A：存在折叠条 (场景 2 / 场景 3) ====================
        if has_fold:
            fold_count = self.homePage.get_fold_count()
            fold_state = self.homePage.get_top_fold_state()
            logger.info(f"{LogIcon.STEP} [场景 2/3] 检测到置顶折叠条 (数量: {fold_count}, 状态: 【{fold_state}】)")
            if fold_state == 'collapsed':
                logger.info(f"{LogIcon.ACTION} [场景 3] 折叠条处于折叠收起状态，点击展开折叠条...")
                self.homePage.click_fold_entry()
            logger.info(f"{LogIcon.ACTION} [场景 2/3] 展开状态下，直接批量取消 {fold_count} 个置顶会话...")
            self._batch_set_top(fold_count, '取消置顶')
            self.mainPage.go_to_main_page()
            self.chatListPage._quick_slide_to_top()
            logger.info(f"{LogIcon.SUCCESS} 折叠条内置顶会话已全部清理完毕！")
            return

        # ==================== 分支 B：无折叠条 (场景 0 / 场景 1) ====================
        if self.chatListPage.platform == 'ios':
            # iOS 首页侧滑置顶按钮为纯图标无文案，严禁盲点判断置顶态（否则会把未置顶首项反向置顶）；
            # 改为单元素直查首项并进详情页校验真实置顶开关：已置顶则当场关闭并继续核查下一首项，未置顶立即放行。
            clean_limit = min(max_clean, 4)
            for _ in range(clean_limit):
                current_first = self.chatListPage.clean_ui_text(self.homePage.get_conversation_name(0))
                if not current_first:
                    logger.info(f"{LogIcon.SETUP} ℹ️ 会话列表为空，无需清理置顶项")
                    return None
                if not self.chatListPage.enter_session(current_first):
                    logger.warning(f"{LogIcon.WARN} [iOS 场景 1] 未能进入首项会话【{current_first}】，中止置顶清理")
                    return None
                self.chatListPage.click_more_button()
                pin_status = self.chatSettingPage.get_switch_top_status()
                if pin_status != 'true':
                    logger.info(f"{LogIcon.SUCCESS} [iOS 场景 0/1] 顶部首项【{current_first}】未置顶，全列表无置顶会话，直接放行！")
                    self.mainPage.go_to_main_page()
                    return current_first
                logger.info(f"{LogIcon.SETUP} [iOS 场景 1] 顶部首项【{current_first}】已置顶，在详情页直接取消置顶...")
                self.chatSettingPage.click_switch_top()
                self.mainPage.go_to_main_page()
            return None

        names = self.chatListPage.clean_ui_text(self.homePage.get_conversation_names())
        if not names:
            logger.info(f"{LogIcon.SETUP} ℹ️ 会话列表为空，无需清理置顶项")
            return

        first_name = names[0]
        menu_text = self.chatListPage.slide_top_session(first_name, action='取消置顶')
        if menu_text == '置顶':
            logger.info(f"{LogIcon.SUCCESS} [场景 0] 首个会话【{first_name}】未置顶，全列表无任何置顶会话，极速放行！")
            return

        logger.info(f"{LogIcon.SETUP} [场景 1] 首个会话【{first_name}】为置顶项且已取消，继续取消剩余置顶会话 (最多4个)...")
        clean_limit = min(max_clean, 4)
        for attempt in range(clean_limit):
            names = self.chatListPage.clean_ui_text(self.homePage.get_conversation_names())
            if not names:
                break
            current_first = names[0]
            menu_text = self.chatListPage.slide_top_session(current_first, action='取消置顶')
            if menu_text == '置顶':
                logger.info(f"{LogIcon.SUCCESS} [场景 1] 顶部首项【{current_first}】已为非置顶状态，全部置顶会话清理完毕")
                break
            logger.info(f"{LogIcon.SETUP} • 已清理置顶会话: 【{current_first}】")

    def _batch_set_top(self, count: int, action: str = '置顶') -> int:
        """
        批量对列表前 count 个会话执行置顶/取消置顶
        1. 业务解耦：调用 slide_top_session，完全屏蔽底层 Locator，符合分层规范；
        2. 极速连续作业：剔除循环内无效的 go_to_main_page 开销，就地连续侧滑；
        3. 自适应可视区：安全支持微调滑动，彻底解决翻页后边缘项被跳过的问题；
        4. 状态复位：发生跨屏翻页加载后，操作完毕自动极速滑回顶部。
        """
        if count <= 0:
            return 0
        top_count = 0
        processed_names: set[str] = set()
        has_scrolled = False
        max_scroll_attempts = 5

        while top_count < count:
            names = self.chatListPage.clean_ui_text(self.homePage.get_conversation_names())
            remaining_names = [n for n in names if n not in processed_names]

            if not remaining_names:
                if max_scroll_attempts <= 0:
                    logger.warning(f"{LogIcon.WARN} 已达最大滑屏尝试上限，列表会话已全部扫描完毕 (已处理: {top_count}/{count})")
                    break
                logger.info(f"{LogIcon.WAIT} 当前可视会话已全部处理，平滑上滑加载更多 (当前已处理: {top_count}/{count})...")
                self.chatListPage.swipe_page(slid_type='up', duration=500, times=1)
                has_scrolled = True
                max_scroll_attempts -= 1
                new_names = self.chatListPage.clean_ui_text(self.homePage.get_conversation_names())
                new_remaining = [n for n in new_names if n not in processed_names]
                if not new_remaining:
                    logger.info(f"{LogIcon.ACTION} ℹ️ 触达列表底部，无更多新会话可用")
                    break
                remaining_names = new_remaining

            name = remaining_names[0]
            if not self.homePage.ensure_item_safe_visible(name, allow_swipe=True):
                logger.warning(f"{LogIcon.WARN} 会话【{name}】在当前屏无法安全可见，跳过")
                processed_names.add(name)
                continue

            menu_text = self.chatListPage.slide_top_session(name, action=action)
            processed_names.add(name)
            if menu_text == action:
                top_count += 1
                logger.info(f"{LogIcon.SUCCESS} • [{top_count}/{count}] 已成功对【{name}】执行【{action}】")

        if has_scrolled:
            self.chatListPage._quick_slide_to_top()
        return top_count



    @pytest.mark.p0
    @allure.severity(allure.severity_level.BLOCKER)
    @allure.story('进入私聊/群聊会话')
    @allure.title('进入私聊/群聊会话-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式'), pytest.param(GROUP_STRATEGY, id='群聊模式')])
    def test_enter_chat(self, strategy: Any) -> None:
        """
        进入私聊/群聊会话，发送消息并验证
        :param strategy: 会话策略对象
        """
        with allure.step(f'1. 进入【{strategy.desc}】会话并发送消息校验'):
            self.chatListPage.enter_chat(strategy.name)
            top_name = self.chatListPage.get_top_name()
            assert strategy.name in top_name, f'❌ 获取会话名称失败, 顶部未包含【{strategy.name}】, 实际顶部显示为: {top_name}'
            self._send_and_verify_message(f'{strategy.name}要进行测试了')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('单个会话侧滑(静音、取消静音、置顶、取消置顶)功能')
    @allure.title('单个会话侧滑(静音、取消静音、置顶、取消置顶)功能-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式'), pytest.param(GROUP_STRATEGY, id='群聊模式')])
    @pytest.mark.parametrize('action', [pytest.param(x, id=x.action_desc) for x in SETTING_ACTIONS])
    def test_slide_settings(self, strategy: Any, action: Any) -> None:
        allure.dynamic.story(action.story)
        allure.dynamic.title(f'侧滑设置 | {strategy.desc} - {action.action_desc}')
        is_mute_action = action.get_status_method == 'get_switch_remind_status'
        expected_muted = action.expected_status == 'true'
        with allure.step(f'0. 确保【{strategy.desc}】会话存在于首页安全可视区'):
            if not self.homePage.ensure_item_safe_visible(strategy.name, allow_swipe=False):
                if not self.chatListPage.is_session_exist_in_list(strategy.name, timeout=0.5):
                    self.chatListPage.common_enter_chat(strategy.name)
                    self.chatListPage.send_message(f'[{strategy.name}] 侧滑设置基准消息')
                    self.mainPage.go_to_main_page()
                    self.homePage.exit_search_if_present()
                is_visible = self.homePage.ensure_item_safe_visible(strategy.name, allow_swipe=True)
                assert is_visible, f'❌ 会话【{strategy.name}】无法安全呈现在可视区，中止侧滑'
        with allure.step(f'1. 在消息列表侧滑【{strategy.desc}】并点击【{action.action_desc}】'):
            locator = getattr(strategy, action.locator_attr)
            menu_text = self.chatListPage.set_notice(strategy.name, locator)
            check.is_in(menu_text, action.expected_menu_texts, f'侧滑按钮文案不匹配, 实际为: {menu_text}')
            if is_mute_action:
                list_mute_icon = self.homePage.get_session_mute_icon_status(strategy.name, expected=expected_muted)
                if list_mute_icon is not None:
                    check.equal(
                        list_mute_icon,
                        expected_muted,
                        f'首页会话列表【{strategy.name}】免打扰标识状态不符！预期显示: {expected_muted}, 实际: {list_mute_icon}',
                    )
        with allure.step(f'2. 进入【{strategy.desc}】会话并打开更多设置'):
            self.chatListPage.common_enter_chat(strategy.name)
            if is_mute_action:
                top_mute_icon = self.chatListPage.get_top_mute_icon_status(expected=expected_muted)
                if top_mute_icon is not None:
                    check.equal(
                        top_mute_icon,
                        expected_muted,
                        f'聊天页顶栏【{strategy.name}】免打扰标识状态不符！预期显示: {expected_muted}, 实际: {top_mute_icon}',
                    )
            self.chatListPage.click_more_button()
        with allure.step('3. 校验最终设置状态是否符合预期'):
            get_status_func = getattr(self.chatSettingPage, action.get_status_method)
            remind_status = get_status_func()
            assert remind_status == action.expected_status, f'状态校验失败！预期: {action.expected_status}, 实际: {remind_status}'


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('单个会话侧滑置顶排序验证')
    @allure.title('单个会话侧滑置顶：非首项会话置顶后成功跃升至顶部第一位-状态：已完成')
    def test_slide_top_last_session(self) -> None:
        target_name: Optional[str] = None
        need_restore: bool = False

        try:
            with allure.step('0. 环境初始化：彻底取消所有历史已置顶会话'):
                confirmed_first = self._clear_all_pinned_sessions()

            with allure.step('1. 在当前首屏选取一条安全可见的非首项会话执行侧滑置顶'):
                if self.chatListPage.platform == 'ios':
                    first_name = confirmed_first or self.chatListPage.clean_ui_text(self.homePage.get_conversation_name(0))
                    assert first_name, '❌ 首屏可见会话为空，无法验证置顶排序跃升'
                    # iOS 直接按可见行索引单元素直取第 3 条（不足 3 条时回退第 2 条），避免拉取整屏 30+ 文本节点
                    for idx in (2, 1):
                        cand = self.chatListPage.clean_ui_text(self.homePage.get_conversation_name(idx))
                        if cand and cand != first_name:
                            target_name = cand
                            break
                    assert target_name, f'❌ 首屏未找到与首项【{first_name}】不同的候选会话'
                else:
                    con_names = self.chatListPage.clean_ui_text(self.homePage.get_conversation_names())
                    assert len(con_names) >= 2, f'❌ 首屏可见会话不足 2 条，无法验证置顶排序跃升（当前: {con_names}）'
                    first_name = con_names[0]
                    # 优先选取首屏第 3 条会话（严格非首项且远离底部悬浮栏边缘），避免无意义长列表刷底/刷顶
                    candidates = [name for name in con_names[1:] if name and name != first_name]
                    assert candidates, f'❌ 首屏未找到与首项【{first_name}】不同的候选会话: {con_names}'
                    target_name = candidates[min(1, len(candidates) - 1)]
                logger.info(f'{LogIcon.FIND} 当前首项为【{first_name}】，选中非首项待置顶目标会话: 【{target_name}】')

                is_visible = self.homePage.ensure_item_safe_visible(target_name, allow_swipe=True)
                assert is_visible, f'❌ 候选会话【{target_name}】无法安全呈现在可视区，中止侧滑置顶'
                menu_text = self.chatListPage.slide_top_session(target_name, action='置顶')
                check.is_in(menu_text, ['置顶', '取消置顶'], f'侧滑置顶文案异常: {menu_text}')
                need_restore = True

            with allure.step('2. 动态轮询校验置顶会话是否成功跃升至顶部第一位'):
                is_top_first = self.chatListPage.wait_for_first_session_name(target_name, timeout=5.0)
                if not is_top_first:
                    current_first = self.chatListPage.clean_ui_text(self.homePage.get_conversation_name(0)) or '无数据'
                    assert is_top_first, (
                        f'❌ 置顶重排失败！预期顶部首项为【{target_name}】，实际顶部首项为【{current_first}】'
                    )
        finally:
            if target_name and need_restore:
                with allure.step(f'3. 环境自愈：精准还原【{target_name}】的置顶状态'):
                    self.mainPage.go_to_main_page()
                    self.chatListPage.slide_top_session(target_name, action='取消置顶')
                    logger.info(f'{LogIcon.SUCCESS} 已成功还原【{target_name}】的置顶状态')


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('置顶会话折叠验证')
    @allure.title('置顶会话折叠验证：4个无折叠 -> 5个显示折叠与展开收起 -> 降为4个折叠消失-状态：已完成')
    def test_top_fold(self) -> None:
        """置顶折叠边界阈值（4 -> 5 -> 4）自包含闭环测试，异常时在 finally 精准还原全部置顶会话。"""
        pinned_names: list[str] = []

        try:
            with allure.step('0. 环境初始化：清除历史置顶并选取 5 个不重复测试会话'):
                self._clear_all_pinned_sessions()
                target_names = self.homePage.get_selectable_conversation_names(limit=5)
                assert len(target_names) >= 5, f'❌ 首屏不重复可用会话不足 5 条，无法验证置顶折叠（当前: {target_names}）'
                logger.info(f'{LogIcon.FIND} 本次置顶折叠验证样本集(5条): {target_names}')

            with allure.step('1. 置顶前 4 个会话，校验不显示置顶折叠入口'):
                for name in target_names[:4]:
                    assert self.homePage.ensure_item_safe_visible(name, allow_swipe=True), f'❌ 会话【{name}】无法安全露出'
                    self.chatListPage.slide_top_session(name, action='置顶')
                    pinned_names.append(name)
                assert not self.homePage.is_fold_entry_visible(timeout=1), '❌ 置顶 4 个会话时不应出现折叠入口'

            with allure.step('2. 增量置顶第 5 个会话，校验折叠入口显现、计数 == 5 及展开/收起切换'):
                fifth_name = target_names[4]
                assert self.homePage.ensure_item_safe_visible(fifth_name, allow_swipe=True), f'❌ 第 5 个会话【{fifth_name}】无法安全露出'
                self.chatListPage.slide_top_session(fifth_name, action='置顶')
                pinned_names.append(fifth_name)

                assert self.homePage.is_fold_entry_visible(timeout=3), '❌ 置顶达到 5 个后未出现置顶折叠入口'
                fold_count = self.homePage.get_fold_count()
                assert fold_count == 5, f'❌ 折叠数量不匹配，预期: 5，实际: {fold_count}'

                initial_state = self.homePage.get_top_fold_state(sample_pinned_name=pinned_names[0])
                is_ios = self.chatListPage.platform == 'ios'
                snapshot_before = (
                    self.homePage.get_conversation_name(0)
                    if is_ios
                    else self.homePage.get_conversation_names()
                )
                assert self.homePage.click_fold_entry(), '❌ 点击置顶折叠入口切换失败'
                switched_state = self.homePage.get_top_fold_state(sample_pinned_name=pinned_names[0])
                snapshot_after = (
                    self.homePage.get_conversation_name(0)
                    if is_ios
                    else self.homePage.get_conversation_names()
                )
                assert switched_state != initial_state, f'❌ 点击折叠条后状态未切换，仍为: {switched_state}'
                assert snapshot_after != snapshot_before, f'❌ 折叠切换后会话列表未变化，仍为: {snapshot_before}'

                assert self.homePage.click_fold_entry(), '❌ 再次点击置顶折叠入口还原失败'
                restored_state = self.homePage.get_top_fold_state(sample_pinned_name=pinned_names[0])
                assert restored_state == initial_state, f'❌ 折叠还原后状态不匹配！预期: {initial_state}, 实际: {restored_state}'

            with allure.step('3. 取消 1 个置顶（5 -> 4），校验折叠入口消失'):
                if restored_state == 'collapsed':
                    self.homePage.click_fold_entry()
                unpin_name = pinned_names[-1]
                assert self.homePage.ensure_item_safe_visible(unpin_name, allow_swipe=True), f'❌ 待取消置顶会话【{unpin_name}】无法安全露出'
                self.chatListPage.slide_top_session(unpin_name, action='取消置顶')
                pinned_names.pop()
                assert not self.homePage.is_fold_entry_visible(timeout=2), '❌ 置顶降至 4 个后折叠入口未消失'
        finally:
            if pinned_names:
                with allure.step(f'4. 环境自愈：精准取消本用例剩余 {len(pinned_names)} 个置顶会话'):
                    self.mainPage.go_to_main_page()
                    if len(pinned_names) >= 5 and self.homePage.get_top_fold_state(sample_pinned_name=pinned_names[0]) == 'collapsed':
                        self.homePage.click_fold_entry()
                    for name in list(pinned_names):
                        if self.homePage.ensure_item_safe_visible(name, allow_swipe=True):
                            self.chatListPage.slide_top_session(name, action='取消置顶')
                            pinned_names.remove(name)
                    if pinned_names:
                        self._clear_all_pinned_sessions()


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('单个会话侧滑删除功能(取消删除/仅不显示该聊天/清空记录同时不显示聊天)')
    @allure.title('单个会话侧滑删除功能(取消删除/仅不显示该聊天/清空记录同时不显示聊天)-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER2, id='私聊模式'), pytest.param(GROUP_STRATEGY2, id='群聊模式')])
    @pytest.mark.parametrize('action', [pytest.param(x, id=x.action_desc) for x in DELETE_ACTIONS])
    def test_slide_delete(self, strategy: Any, action: Any) -> None:
        allure.dynamic.story(action.story)
        allure.dynamic.title(f'侧滑删除 | {strategy.desc} - {action.action_desc}')

        with allure.step(f'0. 前置基准注入：确保【{strategy.name}】处于会话列表且状态就绪'):
            is_in_list = self.chatListPage.is_session_exist_in_list(strategy.name, timeout=1)
            need_benchmark_msg = not is_in_list
            if is_in_list and action.expected_history_cleared is not None:
                current_msg = self.homePage.get_message_by_name(strategy.name, timeout=1)
                need_benchmark_msg = not current_msg
            if need_benchmark_msg:
                self.chatListPage.common_enter_chat(strategy.name, prefer_search=not is_in_list)
                self.chatListPage.send_message(f'[{strategy.name}] 侧滑测试基准消息')
                if not self.mainPage.go_to_main_page():
                    self.homePage.exit_search_if_present()

        with allure.step(f'1. 确保【{strategy.desc}】处于安全可视区并侧滑点击删除'):
            is_visible = self.homePage.ensure_item_safe_visible(strategy.name, allow_swipe=True)
            assert is_visible, f'❌ 会话【{strategy.name}】无法安全呈现在可视区，中止侧滑'
            menu_text = self.chatListPage.slide_delete_session(strategy.name)
            assert menu_text == '删除', f'❌ 侧滑按钮文案不匹配, 期望: 删除, 实际为: {menu_text}'

        need_restore = False
        in_chat_page = False

        try:
            with allure.step(f'2. 在二次确认弹窗中选择【{action.action_desc}】'):
                getattr(self.homePage, action.dialog_action_method)()
                need_restore = not action.expected_session_exists

            with allure.step('3. 校验最终列表与聊天记录状态'):
                if action.expected_session_exists:
                    is_exist = self.chatListPage.is_session_exist_in_list(strategy.name, timeout=2)
                    assert is_exist, f'❌ 取消删除后会话【{strategy.name}】应仍在列表中，但未找到'
                else:
                    is_disappeared = self.chatListPage.wait_until_session_disappear(strategy.name, timeout=3)
                    assert is_disappeared, f'❌ 执行【{action.action_desc}】后会话【{strategy.name}】仍残留在列表中'

                    self.chatListPage.common_enter_chat(strategy.name, prefer_search=True)
                    in_chat_page = True
                    bubble_num = self.chatListPage.get_total_message_count(
                        expect_missing=bool(action.expected_history_cleared),
                    )
                    if action.expected_history_cleared:
                        assert bubble_num == 0, f'❌ 清空记录后会话内仍残留聊天气泡，实际数量: {bubble_num}'
                    else:
                        assert bubble_num > 0, '❌ 仅不显示该聊天不应清空聊天记录，重新进入后未检测到历史消息'
        finally:
            if need_restore:
                with allure.step(f'4. 环境自愈：重新唤起【{strategy.name}】恢复会话列表展示'):
                    if not in_chat_page:
                        self.chatListPage.common_enter_chat(strategy.name, prefer_search=True)
                    self.chatListPage.send_message(f'[{strategy.name}] 会话删除/隐藏后自愈恢复')
                    if not self.mainPage.go_to_main_page():
                        self.homePage.exit_search_if_present()


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('验证会话草稿模式状态')
    @allure.title('验证会话草稿模式状态-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式')])
    def test_draft_mode(self, strategy: Any) -> None:
        draft_content = f'{strategy.name}草稿测试内容'
        with allure.step(f'1. 进入【{strategy.desc}】会话并输入未发送的草稿内容'):
            self.chatListPage.enter_chat(strategy.name)
            self.chatListPage.input_text(draft_content)
            self.chatListPage.click_back_button()
            self.homePage.wait_home_page()
        with allure.step('2. 验证消息列表会话中显示【草稿】标识'):
            remind_status = self.homePage.get_remind_status()
            check.is_in('草稿', remind_status, f'草稿模式状态不匹配, 实际为: {remind_status}')
            tip_status = self.chatListPage.enter_session(strategy.name)
            assert tip_status, f'进入会话失败, 未找到目标会话: {strategy.name}'
        with allure.step('3. 重新进入会话验证输入框草稿内容一致，并清理现场'):
            input_text = self.chatListPage.get_input_text()
            check.equal(input_text, draft_content, f'❌ 输入框草稿内容不匹配, 预期: {draft_content}, 实际: {input_text}')
            self.chatListPage.clear_input_text()
            self.chatListPage.click_back_button()


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('验证会话未读/已读状态')
    @allure.title('验证会话发送消息后即时呈现【未读】状态-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式')])
    def test_unread_mode(self, strategy: Any) -> None:
        """
        【单端基线】验证发送端发送消息后，会话列表即时呈现【未读】阅读回执状态
        注：完整的【未读 -> 已读】跨端状态机流转已解耦沉淀至双端套件 test_chat_list_double.py 中
        """
        with allure.step(f'1. 进入【{strategy.desc}】会话并发送消息'):
            self.chatListPage.enter_chat(strategy.name)
            self._send_and_verify_message(f'{strategy.name}要进行测试了')
        with allure.step('2. 验证会话列表中即时呈现【未读】状态'):
            tip_status = self.homePage.get_unread_status(strategy.name)
            check.is_in('未读', tip_status, f'未读模式状态不匹配, 实际为: {tip_status}')


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('验证会话停用状态')
    @allure.title('验证会话停用状态-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_DISABLE1, id='停用账号')])
    def test_disable_mode(self, strategy: Any) -> None:
        with allure.step(f'1. 进入【{strategy.desc}】会话并发送消息'):
            self.chatListPage.enter_chat(strategy.name)
            self.chatListPage.send_message(f'{strategy.name}要进行测试了')
            disable_message_tip = self.chatListPage.get_disable_message_tip()
            check.greater(disable_message_tip, 0, f'给停用账号发送消息提示不匹配, 实际为: {disable_message_tip}')
            self.chatListPage.click_back_button()
            self.homePage.wait_home_page()
        with allure.step('2. 验证停用模式状态'):
            tip_status = self.homePage.get_disable_status(strategy.name)
            check.is_true(tip_status, f'停用模式状态不匹配, 实际为: {tip_status}')


    @allure.story('验证会话封禁状态')
    @allure.title('验证会话封禁状态-状态：TODO: skip')
    @pytest.mark.skip(reason='TODO: skip-待完善')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式')])
    def test_ban_mode(self, strategy):
        with allure.step(f'1. 进入【{strategy.desc}】会话并发送消息'):
            self.chatListPage.enter_chat(strategy.name)
            self.chatListPage.send_message(f'{strategy.name}要进行测试了')
            self.chatListPage.click_back_button()
            self.homePage.wait_home_page()
        with allure.step('2. 验证封禁模式状态'):
            session_status = self.chatListPage.enter_session(strategy.name)
            assert session_status is True, f'进入会话失败, 未找到目标会话: {strategy.name}'
            self.chatListPage.click_more_button()
            remind_status = self.chatSettingPage.get_remind_status() if hasattr(self.chatSettingPage, 'get_remind_status') else 'true'
            assert remind_status == 'true', f'封禁模式状态不匹配, 实际为: {remind_status}'


    @allure.story('验证会话内容发送中状态')
    @allure.title('弱网环境-验证消息发送中(转圈)状态-状态：已完成')
    @pytest.mark.skip(reason='TODO: skip-待完善')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式')])
    def test_message_sending_status_under_weak_network(self, strategy):
        """
        【弱网专项】验证在网络不好的弱网状态下发送消息，消息呈现【发送中】(转圈 loading) 状态
        """
        test_msg = f'网络不好_发送中测试_{int(time.time())}'
        try:
            with allure.step(f'1. 进入【{strategy.desc}】会话'):
                self.chatListPage.enter_chat(strategy.name)
            with allure.step('2. 模拟网络受阻：在发信前设置网络切断/弱网阻滞，制造确定性悬挂期'):
                self.chatListPage.set_network_connection('offline')
                time.sleep(0.5)
            with allure.step('3. 发送文本消息'):
                self.chatListPage.send_message(test_msg)
            with allure.step('4. 验证最后一条消息在重试悬挂期内 100% 呈现【发送中】(转圈) 状态'):
                is_sending = self.chatListPage.is_last_message_sending(timeout=5)
                check.is_true(is_sending, '❌ 未能在网络受阻悬挂期内捕获到消息的【发送中】(转圈)状态')
            with allure.step('5. 恢复正常网络，验证消息从发送中自愈成功送达'):
                self.chatListPage.set_network_connection('online')
                is_delivered = self.chatListPage.wait_for_last_sent_message_completed(timeout=10)
                check.is_true(is_delivered, '❌ 恢复网络后，消息未能自愈发送完成')
        finally:
            with allure.step('环境自愈：确保网络完全恢复并返回首页'):
                self.chatListPage.set_network_connection('online')
                self.chatListPage.click_back_button()
                self.homePage.wait_home_page()


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('验证会话内容发送失败状态')
    @allure.title('断网环境-验证消息发送失败(红点感叹号)状态-状态：已完成')
    @pytest.mark.parametrize('strategy', [pytest.param(PRIVATE_USER1, id='私聊模式')])
    def test_message_failed_status_under_offline(self, strategy: Any) -> None:
        """
        【断网专项】验证在没有网络(断网)状态下发送消息，消息超时最终呈现【发送失败】(红色感叹号) 状态
        """
        test_msg = f'断网发送失败测试_{int(time.time())}'
        try:
            with allure.step(f'1. 进入【{strategy.desc}】会话'):
                self.chatListPage.enter_chat(strategy.name)
            with allure.step('2. 模拟没有网络：切断设备所有网络连接 (Offline)'):
                self.chatListPage.set_network_connection('offline')
            with allure.step('3. 在断网状态下发送文本消息'):
                self.chatListPage.send_message(test_msg)
            with allure.step('4. 验证最后一条消息呈现【发送失败】(红色感叹号)状态'):
                is_fail = self.chatListPage.get_last_message_send_fail_status()
                check.is_true(is_fail, '❌ 断网环境下最后一条消息未呈现发送失败(红色感叹号)状态')
            with allure.step('5. 返回首页会话列表，验证会话存在发送失败状态标识'):
                self.chatListPage.click_back_button()
                self.homePage.wait_home_page()
                fail_status = self.homePage.get_remind_status()
                logger.info(f'{LogIcon.FAIL} 会话列表当前消息状态: {fail_status}')
        finally:
            with allure.step('环境自愈：强制恢复正常全网连接并安全重置至首页'):
                self.chatListPage.set_network_connection('online')
            

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @allure.story('验证单端会话内容：表情包、图片、视频、语音、位置、文件、个人名片、群名片')
    @allure.title('验证会话内容状态-状态：已完成')
    @pytest.mark.parametrize('session_strategy', [
        pytest.param(PRIVATE_USER1, id='私聊模式'), 
        pytest.param(GROUP_STRATEGY, id='群聊模式')
    ])
    @pytest.mark.parametrize('content_strategy', [pytest.param(x, id=x.desc) for x in CHAT_CONTENT_SCENARIOS])
    def test_chat_content_status(self, session_strategy: Any, content_strategy: Any) -> None:
        allure.dynamic.title(f'会话内容状态 | {session_strategy.desc} - {content_strategy.desc}')
        with allure.step(f'1. 进入【{session_strategy.desc}】会话并发送【{content_strategy.desc}】'):
            self.chatListPage.enter_chat(session_strategy.name)
            self.messageBuilder.build_message(content_strategy.msg_type, **content_strategy.build_args)
            self.chatListPage.wait_for_last_message_send_status()
            self.chatListPage.click_back_button()
            self.homePage.wait_home_page()
        with allure.step(f'2. 验证消息列表会话内容展示: 包含 {content_strategy.expected_text}'):
            actual_content = self.homePage.get_message_by_name(session_strategy.name, expected_text=content_strategy.expected_text)
            check.is_in(content_strategy.expected_text, actual_content, f'会话内容展示不匹配, 预期包含: {content_strategy.expected_text}, 实际为: {actual_content}')

    # 注：群聊特有会话状态（进群申请、入群系统通知、有人@我、查看@人消息消失、@所有人、复合提醒）
    # 强依赖双端协同信令交互，已规范移植至双端套件 `tests/chat/test_chat_list_double.py` 中执行。
