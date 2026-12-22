import pytest
import allure
import pytest_check as check
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import logger, LogIcon
from pages.main.main_page import MainPage
from pages.groups.setting.general.group_setting_page import GroupSettingPage
from pages.groups.setting.qrcode.group_qrcode_page import GroupQrCodePage
from pages.chat.core.chat_page import ChatPage
from pages.chat.list.chat_list_page import ChatListPage
from pages.common.contact_select_page import ContactSelectPage
from strategy.chat.chat_strategy import GROUP_STRATEGY
from common.toast_enums import ToastMsg

@allure.epic('IM核心功能测试')
@allure.feature('群聊模块-群二维码')
class TestGroupQrCode:
    """群二维码保存、分享与有效期修改测试"""

    @pytest.fixture(autouse=True)
    def setup_method(self, request, driver_sender):
        """初始化页面对象并在用例结束时自动返回首页"""
        self.mainPage = MainPage(driver_sender)
        self.groupSettingPage = GroupSettingPage(driver_sender)
        self.groupQrCodePage = GroupQrCodePage(driver_sender)
        self.chatPage = ChatPage(driver_sender)
        self.chatListPage = ChatListPage(driver_sender)
        self.contactSelectPage = ContactSelectPage(driver_sender)
        yield
        current_test = request.node.name
        is_validity_test = 'test_group_qrcode_change_validity' in current_test
        is_last_validity_branch = '永久' in current_test
        if is_validity_test:
            if is_last_validity_branch:
                logger.info(f'{LogIcon.SETUP} 二维码修改最后一个分支执行完毕，开始清理返回主页')
                try:
                    self.mainPage.go_to_main_page()
                except FATAL_DRIVER_EXCEPTIONS:
                    raise
                except Exception as e:
                    logger.error(f'{LogIcon.FAIL} Teardown 失败，未能返回首页: {e}')
            else:
                logger.info(f'{LogIcon.ACTION} 二维码修改参数化中间分支，保持当前页面用于复用')
        else:
            try:
                self.mainPage.go_to_main_page()
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception as e:
                logger.error(f'{LogIcon.FAIL} Teardown 失败，未能返回首页: {e}')

    @pytest.fixture
    def restore_qrcode_validity(self):
        """环境强隔离清理：确保不论用例是否执行失败，最终都能将有效期恢复为默认的 7d"""
        yield
        try:
            self._ensure_on_qrcode_page()
            current_validity = self.groupQrCodePage.get_validity_text()
            is_7d, _ = self.groupQrCodePage.verify_validity_text('7d', current_validity)
            if not is_7d:
                self.groupQrCodePage.click_change_date_row()
                self.groupQrCodePage.select_validity_option('7d')
                logger.info(f'{LogIcon.SETUP} 成功将群二维码有效期恢复为默认的 7天')
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f'{LogIcon.WARN} 恢复群二维码有效期环境失败: {e}')

    def _enter_group(self) -> None:
        """进入群聊"""
        self.chatListPage.enter_chat(GROUP_STRATEGY.name)

    def _ensure_on_qrcode_page(self) -> None:
        """确保当前处于群二维码页面，如不在则重新导航进入"""
        try:
            if self.groupQrCodePage.wait_for_qrcode_page_load(timeout=2):
                return
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            pass
        logger.info(f'{LogIcon.ACTION} 当前不在群二维码页面，正在重新导航进入...')
        self.mainPage.go_to_main_page()
        self._enter_group()
        self.chatPage.click_more_button()
        self.groupSettingPage.wait_for_setting_page_load()
        self.groupSettingPage.click_group_qr_code()
        self.groupQrCodePage.wait_for_qrcode_page_load()

    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('群二维码功能')
    @allure.title('保存与分享群二维码功能-状态：已完成')
    def test_group_qrcode_save_and_share(self) -> None:
        """校验群二维码页面渲染、保存到本地相册以及分享至群聊后识别二维码内容。"""
        with allure.step('1. 进入临时群'):
            self._enter_group()
            group_name = self.chatPage.get_group_name()
        with allure.step('2. 进入群设置，并点击群二维码'):
            self.chatPage.click_more_button()
            assert self.groupSettingPage.wait_for_setting_page_load(timeout=8), '❌ 未能进入群设置页面'
            self.groupSettingPage.click_group_qr_code()
            assert self.groupQrCodePage.wait_for_qrcode_page_load(timeout=8), '❌ 未能进入群二维码页面'
        with allure.step('3. 校验群二维码页面基础元素渲染是否正确'):
            check.is_true(self.groupQrCodePage.is_qr_card_layout_visible(), '❌ 二维码卡片布局不可见')
            check.is_true(self.groupQrCodePage.is_group_header_visible(), '❌ 群头像未显示')
            check.is_true(self.groupQrCodePage.is_group_code_visible(), '❌ 二维码图片未渲染')
            group_name_on_card = self.groupQrCodePage.get_group_name()
            check.equal(group_name_on_card, group_name, '❌ 二维码卡片上显示的群名称与当前群聊不一致')
        with allure.step('4. 测试保存群二维码到本地'):
            self.groupQrCodePage.click_save_qrcode()
            saved_ok = self.groupQrCodePage.verify_toast_exist(ToastMsg.SAVED_TO_ALBUM)
            check.is_true(saved_ok, '❌ 保存二维码后未检测到保存到相册提示')
            group_name_after_share = self.groupQrCodePage.get_group_name()
            check.is_in(group_name, group_name_after_share, '❌ 分享群二维码后，群名称不一致')
        with allure.step('5. 测试分享群二维码功能'):
            self.groupQrCodePage.click_share_qrcode()
            self.contactSelectPage.click_contact_by_name(name=GROUP_STRATEGY.name, select_type='share')
            self.contactSelectPage.click_action_button()
            send_ok = self.groupQrCodePage.verify_toast_exist(ToastMsg.SEND_SUCCESS)
            check.is_true(send_ok, '❌ 分享二维码后未检测到发送成功提示')
        with allure.step('6. 回到消息列表进入群聊'):
            self.mainPage.go_to_main_page()
            self._enter_group()
        with allure.step('7. 校验群聊消息列表最后一条消息'):
            self.chatPage.click_image_message_by_index()
            image_data = self.groupQrCodePage.get_image_data()
            check.is_in(group_name, image_data, '❌ 群聊消息列表最后一条消息不是邀请二维码')


    @pytest.mark.p2
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('群二维码功能')
    @allure.title('更改群二维码有效期功能-状态：已完成')
    @pytest.mark.parametrize('validity_type, validity_text', [pytest.param('30m', '30分钟', id='30分钟'), pytest.param('2h', '2小时', id='2小时'), pytest.param('24h', '24小时', id='24小时'), pytest.param('7d', '7天', id='7天'), pytest.param('30d', '30天', id='30天'), pytest.param('90d', '90天', id='90天'), pytest.param('forever', '永久', id='永久')])
    @pytest.mark.usefixtures('restore_qrcode_validity')
    def test_group_qrcode_change_validity(self, validity_type: str, validity_text: str) -> None:
        """测试更改群二维码有效截止日期"""
        with allure.step('1. 进入群聊二维码页面'):
            self._ensure_on_qrcode_page()
        with allure.step('2. 获取更改前的二维码有效期截止文案（默认为 7 天）'):
            initial_validity_text = self.groupQrCodePage.get_validity_text()
            ok_init, reason_init = self.groupQrCodePage.verify_validity_text('7d', initial_validity_text)
            check.is_true(ok_init, f'❌ {reason_init}')
        with allure.step(f'3. 点击修改有效期入口，选择 {validity_text}'):
            self.groupQrCodePage.click_change_date_row()
            self.groupQrCodePage.select_validity_option(validity_type)
            validity_text_new = self.groupQrCodePage.get_validity_text()
            ok_new, reason_new = self.groupQrCodePage.verify_validity_text(validity_type, validity_text_new)
            check.is_true(ok_new, f'❌ {reason_new}')


    @allure.story('群二维码功能')
    @allure.title('识别过期群二维码失效提示校验-状态：未完成')
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.skip(reason='等待后端接口')
    def test_expired_qrcode_tips(self) -> None:
        with allure.step('1. 生成并分享一个 30分钟 有效期的群二维码'):
            self._enter_group()
            self.chatPage.click_more_button()
            self.groupSettingPage.click_group_qr_code()
            self.groupQrCodePage.click_change_date_row()
            self.groupQrCodePage.select_validity_option('30m')
            qrcode_text = self.groupQrCodePage.get_validity_text()
        with allure.step('2. 后台篡改数据：将该二维码在数据库中设为过期'):
            pass
        with allure.step('3. 在聊天界面长按识别该二维码'):
            pass