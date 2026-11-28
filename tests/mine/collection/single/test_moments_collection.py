import allure
import pytest
from pages.main.main_page import MainPage
from pages.mine.collection.collection_page import CollectionPage
from core.logger_utils import logger

@pytest.mark.usefixtures('message_page')
@allure.epic('IM核心功能测试')
@allure.feature('我的收藏-朋友圈收藏')
class TestCollection:

    @pytest.fixture(autouse=True)
    def setup(self, driver_sender):
        """
        每个测试类开始前，自动获取 self.collPage 实例并绑定到 self
        """
        self.collPage = CollectionPage(driver_sender)
        self.mainPage = MainPage(driver_sender)

    @allure.step('进入我的收藏页面')
    def common_enter_my_collection(self):
        """ 进入我的收藏页面 """
        with allure.step('进入我的收藏页面'):
            self.mainPage.go_to_main_page()
            self.collPage.enter_my_collection()

    @pytest.mark.p2
    @pytest.mark.skip(reason='朋友圈收藏文本消息用例尚未实现')
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('朋友圈页面收藏文本消息')
    @allure.title('朋友圈页面收藏文本消息-状态：未完成')
    def test_collection_friend_text(self):
        pass

    @pytest.mark.p2
    @pytest.mark.skip(reason='朋友圈收藏图片消息用例尚未实现')
    @allure.severity(allure.severity_level.NORMAL)
    @allure.story('朋友圈页面收藏图片消息')
    @allure.title('朋友圈页面收藏图片消息-状态：未完成')
    def test_collection_friend_image(self):
        pass