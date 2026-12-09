from appium.webdriver.common.appiumby import AppiumBy
from locators.common.common_locator import CommonLocator, _CommonLoactroAndroid


class _ReportLocator(CommonLocator):
    PACKAGE_ID = 'com.santiaotalk.im:id'

    TV_REPORT_XPATH = (AppiumBy.XPATH, f'//*[@resource-id="{_CommonLoactroAndroid.TOP_TV_TITLE_ID}" and @text="投诉"]')

    # 动态获取具体投诉项（如：“色情”、“赌博”、“违法犯罪及违禁品”等），统一委托三端文本定位
    @staticmethod
    def get_option_by_text(text: str):
        return CommonLocator.get_element_by_text(text, exact=True)

    # 投诉描述输入框
    REPORT_DESC_INPUT = (AppiumBy.CLASS_NAME, 'android.widget.EditText')

    # 上传图片入口（待真机 DOM 采录具体定位器，严禁伪造未验证 ID）
    REPORT_UPLOAD_IMAGE: tuple[str, str] | None = None
    REPORT_UPLOAD_IMAGE_FROM_ALBUM = CommonLocator.get_element_by_text("从相册选择", exact=True)
    REPORT_UPLOAD_IMAGE_TAKE_PHOTO = CommonLocator.get_element_by_text("拍照", exact=True)
    REPORT_UPLOAD_IMAGE_CANCEL = CommonLocator.get_element_by_text("取消", exact=True)

    # 提交按钮
    REPORT_SUBMIT_BTN = CommonLocator.get_element_by_text("提交", exact=True)
    
