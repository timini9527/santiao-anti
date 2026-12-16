from collections.abc import Generator
from typing import Any
from uuid import uuid4

import allure
import pytest
import pytest_check as check

from core.logger_utils import LogIcon, logger
from pages.chat.core.chat_page import ChatPage
from pages.chat.list.chat_list_page import ChatListPage
from pages.chat_options.emojis.chat_emoji_package_page import ChatEmojiPackagePage
from pages.chat_options.emojis.chat_emoji_page import ChatEmojiPage
from pages.chat_options.emojis.chat_emoji_store_page import ChatEmojiStorePage
from pages.chat_options.file.chat_file_page import ChatFilePage
from pages.chat_options.images.chat_image_page import ChatImagePage
from pages.chat_options.location.chat_position_page import ChatPositionPage
from pages.chat_options.videos.chat_video_page import ChatVideoPage
from pages.chat_options.voice.chat_voice_page import ChatVoicePage
from pages.common.contact_select_page import ContactSelectPage
from pages.friend.profile.chat_contact_card_page import ChatContactCardPage
from pages.friend.profile.contact_detail_page import ContactDetailPage
from pages.main.main_page import MainPage
from strategy.chat.chat_strategy import PRIVATE_USER1, PRIVATE_USER2
from strategy.chat_options.file_strategy import EXACT_IMAGE
from utils.cv_recognition.screenshot_utils import ScreenshotUtils




# 冒烟多媒体消息发送状态轮询上限（秒），避免沿用 120s 默认值拖垮冒烟总时长
SMOKE_IMAGE_SEND_TIMEOUT: int = 30
SMOKE_VIDEO_SEND_TIMEOUT: int = 30
SMOKE_LOCATION_SEND_TIMEOUT: int = 15
SMOKE_FILE_SEND_TIMEOUT: int = 20




class BaseSmokeChatOptions:
    """单聊多媒体与附件测试基类，统一初始化附件页面对象并在后置退回主页。"""

    @pytest.fixture(autouse=True)
    def setup_base(self, driver_sender: Any) -> Generator[None, None, None]:
        """初始化所有多媒体冒烟用例共享的页面对象，并在结束后恢复到主页。"""
        self.mainPage = MainPage(driver_sender)
        self.chatListPage = ChatListPage(driver_sender)
        self.chatPage = ChatPage(driver_sender)
        self.voicePage = ChatVoicePage(driver_sender)
        self.imagePage = ChatImagePage(driver_sender)
        self.videoPage = ChatVideoPage(driver_sender)
        self.positionPage = ChatPositionPage(driver_sender)
        self.filePage = ChatFilePage(driver_sender)
        self.emojiPage = ChatEmojiPage(driver_sender)
        self.emojiStorePage = ChatEmojiStorePage(driver_sender)
        self.emojiPackagePage = ChatEmojiPackagePage(driver_sender)
        self.contactCardPage = ChatContactCardPage(driver_sender)
        self.contactSelectPage = ContactSelectPage(driver_sender)
        self.contactDetailPage = ContactDetailPage(driver_sender)
        yield
        try:
            self.mainPage.go_to_main_page(timeout=0.3)
        except Exception as err:
            logger.warning(f'{LogIcon.WARN} 后置清理返回主页失败，可能影响后续用例状态: {err}')



@allure.epic('IM核心功能测试')
@allure.feature('冒烟测试-单聊-多媒体与附件')
class TestSmokeChatOptions(BaseSmokeChatOptions):
    """单聊发送各种多媒体与附件（语音、图片、视频、位置、文件、表情包、名片）冒烟用例。"""

    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送语音消息')
    @allure.title('基础语音发送测试-状态：已完成')
    def test_voice_send_success(self) -> None:
        """进入私聊切换语音输入，录制 5 秒语音发送并校验语音气泡正常上屏。"""
        hold_time = 5
        with allure.step('1. 进入私聊并开启语音输入'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.voicePage.ensure_voice_input_mode()
            pre_snapshot = self.voicePage.get_voice_list_snapshot()
        try:
            with allure.step(f'2. 长按录音并发送 ({hold_time}秒)'):
                self.voicePage.send_voice_message(hold_time=hold_time)
            with allure.step('3. 校验语音消息显示'):
                is_success = self.voicePage.verify_voice_message_display(
                    expected_time=hold_time,
                    pre_snapshot=pre_snapshot,
                    expect_sent=True,
                )
                check.is_true(is_success, '❌ 语音消息气泡未正常显示')
        finally:
            try:
                self.voicePage.restore_text_input_mode()
            except Exception as err:
                logger.warning(f'{LogIcon.WARN} 恢复文字输入态失败（不掩盖主断言结果）: {err}')


    @pytest.mark.p0
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.smoke
    @allure.story('发送图片消息')
    @allure.title('单张图片发送-纯发送-状态：已完成')
    def test_image_send_success(self) -> None:
        """发送唯一前置锚点隔断历史图片后从相册选图并记录预览指纹，发图后点击大图校验图像指纹一致性。"""
        anchor_text = f'冒烟测试: 单张图片发送_{uuid4().hex[:6]}'
        with allure.step('1. 进入会话发送前置锚点并打开相册'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 图片前置锚点消息未在 10s 内确认发送成功'
            self.imagePage.open_panel_to_album()
            assert self.imagePage.wait_for_image_page_load(timeout=10), '❌ 相册图片选择页未成功加载'
        with allure.step('2. 选择单张图片并获取预览指纹'):
            result = self.imagePage.select_single_image(mode=1)
            assert result, '❌ 勾选图片失败'
            self.imagePage.click_preview_button()
            preview_signature = self.imagePage.get_preview_signature()
            assert preview_signature, '❌ 未能获取发送前大图预览指纹'
        with allure.step('3. 点击发送图片并等待消息成功上屏'):
            self.imagePage.click_send_button()
            is_sent = self.chatPage.wait_for_batch_media_send_completed(
                expected_count=1,
                msg_type='image',
                timeout=SMOKE_IMAGE_SEND_TIMEOUT,
            )
            assert is_sent, f'❌ 图片消息未在 {SMOKE_IMAGE_SEND_TIMEOUT}s 内发送完成'
        with allure.step('4. 点击已发送图片气泡并校验图像指纹一致性'):
            self.imagePage.click_last_sent_image()
            try:
                sent_signature = self.imagePage.get_preview_signature()
                assert sent_signature, '❌ 未能获取发送后大图预览指纹'
                distance = ScreenshotUtils.hamming_distance(preview_signature, sent_signature)
                logger.info(
                    f'{LogIcon.FIND} [Image Hash Compare] 发送前 Hash: {preview_signature}, '
                    f'发送后 Hash: {sent_signature}, 汉明距离: {distance}'
                )
                check.is_true(distance <= 5, f'❌ 大图预览与发送出去的图片不一致 (汉明距离 {distance} > 5)')
            finally:
                try:
                    self.imagePage.exit_image_preview()
                except Exception as err:
                    logger.warning(f'{LogIcon.WARN} 退出大图预览页失败（不掩盖主断言结果）: {err}')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送视频消息')
    @allure.title('单条视频发送并校验-状态：已完成')
    def test_video_send_success(self) -> None:
        """发送唯一前置锚点消息隔断历史视频后发送单条视频，校验数量、锚点边界、无失败红点及时长特征。"""
        anchor_text = f'冒烟测试: 单条视频发送_{uuid4().hex[:6]}'
        with allure.step('1. 进入会话并发送前置锚点消息'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 视频前置锚点消息未在 10s 内确认发送成功'
        with allure.step('2. 进入相册并选择视频'):
            self.videoPage.open_panel_to_album()
            assert self.videoPage.wait_for_image_page_load(timeout=10), '❌ 相册选择页未成功加载'
            result = self.videoPage.select_single_video(mode=1)
            assert result, '❌ 勾选视频失败，相册中未检测到可用视频'
            check.equal(self.videoPage.get_selected_image_count(raise_exception=False), 1, '❌ 勾选后角标数量显示不为 1')
            self.videoPage.click_send_button()
        with allure.step('3. 智能等待发送完成并多维度校验上屏'):
            is_sent = self.chatPage.wait_for_batch_media_send_completed(
                expected_count=1,
                msg_type='video',
                timeout=SMOKE_VIDEO_SEND_TIMEOUT,
            )
            assert is_sent, f'❌ 视频消息未在 {SMOKE_VIDEO_SEND_TIMEOUT}s 内发送完成'
            self.chatPage.click_add_button(is_open=False)
            video_count, text_matched, fail_count = self.chatPage.verify_batch_sent_messages(
                1,
                'video',
                anchor_text,
                wait_completed=False,
            )
            check.equal(video_count, 1, f'❌ 聊天区视频数量不匹配: actual={video_count}, expected=1')
            check.is_true(text_matched, '❌ 前置锚点消息未匹配')
            check.equal(fail_count, 0, '❌ 视频发送后检测到失败红点')
            video_duration = self.chatPage.get_chat_video_duration(index=-1)
            check.is_true(bool(video_duration), '❌ 未检测到上屏视频消息的时长特征')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送位置消息')
    @allure.title('发送定位消息-状态：已完成')
    def test_position_send_success(self) -> None:
        """发送唯一前置锚点隔断历史位置后发送当前位置，校验末条位置气泡内容及地图详情页展示一致。"""
        anchor_text = f'冒烟测试: 发送位置_{uuid4().hex[:6]}'
        with allure.step('1. 进入会话发送前置锚点并打开位置选择页'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 位置前置锚点消息未在 10s 内确认发送成功'
            self.positionPage.open_panel_enter_location_page()
            load_status = self.positionPage.wait_for_location_page_load(timeout=10)
            if load_status == 'quota_limited':
                pytest.skip('地图服务使用已达上限（提示：太快了，休息一下吧！），跳过位置发送校验')
            assert load_status == 'loaded', '❌ 位置选择页 POI 列表未在 10s 内加载完成'
        with allure.step('2. 获取当前选中的 POI 信息并发送'):
            poi_title, poi_detail = self.positionPage.get_selected_location_info()
            assert poi_title and poi_detail, f'❌ 未获取到有效位置信息: title={poi_title}, detail={poi_detail}'
            self.positionPage.click_send_button()
            assert self.chatPage.wait_for_chat_page_load(timeout=10), '❌ 发送位置后未成功返回聊天页面'
            self.chatPage.click_add_button(is_open=False)
        with allure.step('3. 校验最新位置气泡挂载、发送成功及地址一致'):
            is_mounted = self.chatPage.wait_for_last_location_message_mounted(timeout=SMOKE_LOCATION_SEND_TIMEOUT)
            assert is_mounted, f'❌ 新发送的位置气泡在 {SMOKE_LOCATION_SEND_TIMEOUT}s 内未挂载至列表底部'
            is_sent = self.chatPage.wait_for_last_message_send_status(timeout=SMOKE_LOCATION_SEND_TIMEOUT)
            assert is_sent, f'❌ 位置消息在 {SMOKE_LOCATION_SEND_TIMEOUT}s 内未确认发送成功'
            actual_bubble = self.chatPage.verify_location_sent_status(require_last_item=True)
            check.is_in(
                poi_title,
                actual_bubble['title'],
                f"❌ 位置气泡标题不匹配! Exp: [{poi_title}] 未出现在 Act: [{actual_bubble['title']}] 中",
            )
            check.equal(
                poi_detail,
                actual_bubble.get('detail_address'),
                f"❌ 位置气泡详细地址不匹配! Exp: {poi_detail}, Act: {actual_bubble.get('detail_address')}",
            )
        with allure.step('4. 进入地图详情页校验展示并安全返回'):
            self.chatPage.verify_location_enter_map_detail()
            try:
                result = self.positionPage.verify_map_location_info(poi_title, poi_detail)
                check.is_true(result, f'❌ 地图详情页显示位置信息不一致: title={poi_title}, detail={poi_detail}')
            finally:
                try:
                    self.chatPage.click_back_button()
                except Exception as err:
                    logger.warning(f'{LogIcon.WARN} 退出地图详情页失败（不掩盖主断言结果）: {err}')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送文件消息')
    @allure.title('发送文件-固定文件名搜索-状态：已完成')
    def test_file_send_success(self) -> None:
        """发送唯一前置锚点隔断历史同名文件后搜索发送固定文件，校验末条文件气泡挂载、发送成功及文件名精确一致。"""
        target_file = EXACT_IMAGE.exact_file_name
        anchor_text = f'冒烟测试: 发送文件_{uuid4().hex[:6]}'
        with allure.step('1. 进入会话发送前置锚点并打开文件选择页'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 文件前置锚点消息未在 10s 内确认发送成功'
            self.filePage.open_panel_enter_file_page()
            assert self.filePage.wait_for_file_page_load(timeout=10), '❌ 未能成功进入文件选择页'
        with allure.step(f'2. 搜索并选择固定文件发送后返回聊天页: {target_file}'):
            file_is_selected = self.filePage.search_and_select_file_by_name(target_file)
            assert file_is_selected, f'❌ 搜索并选择固定文件失败: {target_file}'
            assert self.chatPage.wait_for_chat_page_load(timeout=10), '❌ 发送文件后未返回聊天主页面'
            self.filePage.close_add_panel_after_send()
        with allure.step('3. 校验末条文件气泡挂载、发送成功及文件名 100% 精准匹配'):
            is_mounted = self.filePage.wait_for_last_file_message_mounted(timeout=SMOKE_FILE_SEND_TIMEOUT)
            assert is_mounted, f'❌ 新发送的文件气泡在 {SMOKE_FILE_SEND_TIMEOUT}s 内未挂载至列表底部'
            is_success = self.chatPage.wait_for_last_message_send_status(timeout=SMOKE_FILE_SEND_TIMEOUT)
            assert is_success, f'❌ 文件消息未在 {SMOKE_FILE_SEND_TIMEOUT}s 内发送完成'
            actual_file_name = self.filePage.get_last_file_name_in_chat(require_last_item=True)
            check.equal(actual_file_name, target_file, f'❌ 发送的文件名不一致。预期: {target_file}, 实际: {actual_file_name}')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送基础小表情消息')
    @allure.title('发送基础小表情消息-正向流程-状态：已完成')
    def test_basic_emoji_send_success(self) -> None:
        """发送唯一前置锚点隔断历史气泡后键入首个基础小表情并发送，跨端校验输入态与上屏气泡。"""
        anchor_text = f'冒烟测试: 基础小表情_{uuid4().hex[:6]}'
        with allure.step('1. 进入会话发送前置锚点并打开表情面板'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 小表情前置锚点消息未在 10s 内确认发送成功'
            self.chatPage.enter_emoji_page()
        with allure.step('2. 选择第一个基础小表情并校验输入框已键入'):
            self.emojiPage.sent_emoji('first')
            has_emoji, input_text = self.chatPage.verify_basic_emoji_in_input(expected_count=1)
            assert has_emoji, '❌ 未能在输入框中成功键入基础小表情'
        with allure.step('3. 点击发送并校验末条气泡上屏与发送成功'):
            self.chatPage.click_send_button()
            is_sent, actual_detail = self.chatPage.verify_last_basic_emoji_sent(
                expected_text=input_text,
                expected_count=1,
                timeout=10,
            )
            check.is_true(
                is_sent,
                f'❌ 基础小表情上屏或发送校验失败！Act: {actual_detail}, Exp: {input_text or "emoji_images=1"}',
            )


    # TODO：表情包商店这里，新UI三端需要优化
    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送表情包消息')
    @allure.title('发送表情包消息及业务流转验证-状态：已完成')
    def test_emoji_send_success(self) -> None:
        """确保已存在可用表情包（若无则前往表情商店下载），发送贴图并校验大表情气泡渲染成功。"""
        pkg_index = 1
        send_strategy = 'first'
        send_count = 1
        with allure.step('1. 进入会话并打开表情包面板'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.enter_emoji_page()
        with allure.step('2. 确保存在可发送的表情包'):
            package_count = self.emojiPackagePage.get_emoji_package_count()
            if package_count == 0:
                self.emojiStorePage.open_emoji_store()
                added_pkg_names, add_status = self.emojiStorePage.add_emoji_packages('sequential', 1)
                if not added_pkg_names:
                    logger.warning(f'{LogIcon.WARN} 当前商店页面没有可供添加的表情包')
                    pytest.skip('当前商店页面没有可供添加的表情包')
                if not add_status:
                    logger.warning(f'{LogIcon.WARN} 添加表情包失败')
                    pytest.skip('添加表情包失败')
                self.emojiStorePage.back_to_emoji_page()
        with allure.step(f'3. 选择第 {pkg_index} 个表情包并发送 {send_count} 个贴图'):
            switch_status = self.emojiPackagePage.switch_to_emoji_package(pkg_index)
            assert switch_status, f'❌ 切换到第 {pkg_index} 个表情包失败'
            sent_emoji_info = self.emojiPackagePage.sent_emoji_package(send_strategy, send_count)
            assert sent_emoji_info, '❌ 未成功点击发送任何表情包贴图'
        with allure.step('4. 收起表情面板并验证大表情气泡渲染成功'):
            self.chatPage.enter_emoji_page(is_open=False)
            verify_status = self.emojiPackagePage.verify_emoji_message_rendered(send_count)
            check.is_true(verify_status, '❌ 发送表情包后，聊天消息列表中未成功渲染大表情气泡')


    @pytest.mark.p1
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @allure.story('发送好友名片')
    @allure.title('发送好友名片-正向流程-状态：已完成')
    def test_contact_card_send_success(self) -> None:
        """发送唯一前置锚点隔断历史名片后发送好友名片，校验末条名片气泡、资料详情页及跳转会话标题一致。"""
        anchor_text = f'冒烟测试: 发送名片_{uuid4().hex[:6]}'
        with allure.step('1. 进入会话发送前置锚点并打开名片选择页'):
            self.chatListPage.enter_chat(PRIVATE_USER1.name)
            self.chatPage.send_message(anchor_text)
            assert self.chatPage.wait_for_last_message_send_status(timeout=10), '❌ 名片前置锚点消息未在 10s 内确认发送成功'
            self.contactCardPage.open_panel_enter_contact_card_page()
            is_loaded = self.contactSelectPage.wait_for_contact_select_page_load()
            assert is_loaded, '❌ 名片联系人选择页加载失败'
        with allure.step(f'2. 选择好友名片并确认发送：{PRIVATE_USER2.name}'):
            is_selected = self.contactSelectPage.click_contact_by_name(name=PRIVATE_USER2.name)
            assert is_selected, f'❌ 未能成功选择好友名片 {PRIVATE_USER2.name}'
            self.contactSelectPage.click_confirm()
            assert self.chatPage.wait_for_chat_page_load(timeout=10), '❌ 确认发送名片后未返回聊天主页面'
            self.chatPage.click_add_button(is_open=False)
        with allure.step('3. 校验末条名片气泡挂载、发送成功及内容匹配'):
            is_mounted = self.chatPage.wait_for_last_card_message_mounted(timeout=10)
            assert is_mounted, '❌ 新发送的名片气泡在 10s 内未挂载至列表底部'
            is_sent = self.chatPage.wait_for_last_message_send_status(timeout=10)
            assert is_sent, '❌ 名片消息在 10s 内未确认发送成功'
            result, card_info = self.chatPage.verify_card_in_chat(PRIVATE_USER2.name, require_last_item=True)
            assert result, f'❌ 末条聊天气泡中未发现好友 {PRIVATE_USER2.name} 的名片'
        with allure.step('4. 点击最后一条名片消息进入资料详情页'):
            self.chatPage.click_last_card_message()
        with allure.step('5. 验证资料详情页信息并记录展示主名称'):
            is_success = self.contactDetailPage.verify_is_on_detail_page(card_info)
            check.is_true(is_success, '❌ 未进入资料详情页或信息不匹配')
            expected_chat_title = self.contactDetailPage.get_raw_nickname()
            assert expected_chat_title, '❌ 资料详情页未获取到好友主名称'
        with allure.step('6. 点击发送消息回到聊天页面并校验顶部标题'):
            self.contactDetailPage.click_send_message()
            assert self.chatPage.wait_for_chat_page_load(timeout=10), '❌ 未能成功返回聊天页面'
            chat_object_title = self.chatPage.get_top_name()
            check.equal(
                chat_object_title,
                expected_chat_title,
                f'❌ 返回聊天页面后，聊天对象名称与预期不匹配！Act: {chat_object_title}, Exp: {expected_chat_title}',
            )