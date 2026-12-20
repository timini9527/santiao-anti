import re
import time
from selenium.common.exceptions import NoSuchElementException
from pages.personal.personal_page import PersonalPage
from locators.personal.personal_locator import _PersonalLocator
from locators.personal.other_locator import _OtherLocator
from core.logger_utils import logger, LogIcon
from pages.common.common_page import CommonPage
from business_helpers.verify_color import VerifyColor


class OtherPage(PersonalPage, CommonPage):
    # MY_AREA = (By.ID, 'me_detail_my_area')
    # MY_AREA_OUT = (By.ID, 'me_detail_my_area_layout')
    # # 获取地区 - 多级区域选择
    # MY_MORE_AREA = (AppiumBy.ANDROID_UIAUTOMATOR, f'new UiSelector().text("重庆")')

    # 修改昵称
    def change_nickname(self, nickname: str) -> None:
        """修改昵称（iOS 顶部完成按钮不被键盘遮挡，且 WDA 无参 hide_keyboard 会误触完成/回车提前提交）"""
        logger.info(f"{LogIcon.ACTION} 修改昵称为: {nickname}")
        self.send_keys(_OtherLocator.EDIT_NICKNAME, nickname)
        if self._platform_name != "ios":
            self.hide_keyboard_robust()

    # 获取昵称
    def get_nickname(self) -> str:
        """获取昵称"""
        logger.info(f"{LogIcon.ACTION} 获取个人资料昵称")
        nickname = self.get_attribute(_PersonalLocator.ME_NICKNAME, 'text')
        logger.info(f"{LogIcon.ACTION} 昵称: {nickname}")
        return nickname

    # 空白昵称弹窗提示 和 其他弹窗提示
    def verify_toast(self, msg: str) -> bool:
        """空白昵称弹窗提示 和 其他弹窗提示"""
        logger.info(f"{LogIcon.ACTION} 验证弹窗 Toast 提示: {msg}")
        return self.get_toast(expected_toast=msg)

    # 验证前后修改昵称是否一致
    @staticmethod
    def verify_nickname(pre_nickname: str, aft_nickname: str) -> bool:
        """验证前后修改昵称是否一致"""
        logger.info(f"{LogIcon.ACTION} 验证前后修改昵称: 修改前={pre_nickname}, 修改后={aft_nickname}")
        return aft_nickname != pre_nickname

    # 获取手机号
    def get_phone_num(self) -> str:
        """获取手机号"""
        logger.info(f"{LogIcon.ACTION} 获取手机号")
        return self.get_detail_value(0)

    # 验证手机号显示正常
    @staticmethod
    def verify_phone_num_show(phone: str) -> bool:
        """验证手机号显示正常"""
        # ^\d+$ 表示从头到尾都必须是数字
        logger.info(f"{LogIcon.ACTION} 验证手机号显示格式: {phone}")
        return bool(re.match(r"^\d+$", phone))

    # 获取三条ID
    def get_st_id(self) -> str:
        """获取三条ID"""
        logger.info(f"{LogIcon.ACTION} 获取三条ID")
        return self.get_detail_value(1)

    # 修改三条ID
    def change_st_id(self, new_id: str) -> None:
        """修改三条ID（iOS 跳过 hide_keyboard，避免 WDA 误触顶部完成/回车提前提交）"""
        logger.info(f"{LogIcon.ACTION} 修改三条ID为: {new_id}")
        self.click(_OtherLocator.CHANGE_ST_ID)
        self.send_keys(_OtherLocator.EDIT_ST_ID, new_id)
        if self._platform_name != "ios":
            self.hide_keyboard_robust()
    
    def get_texts(self) -> list[str]:
        """获取所有文本"""
        logger.info(f"{LogIcon.ACTION} 获取所有文本")
        elements = self.find_elements(_OtherLocator.ME_TEXTS)
        texts = [self.read_element_attr(e, 'text') for e in elements]
        logger.info(f"{LogIcon.SUCCESS} 所有文本: {texts}")
        return texts

    # 获取二维码昵称
    def get_qrcode_nickname(self) -> str:
        """获取二维码页面显示的昵称"""
        logger.info(f"{LogIcon.ACTION} 获取二维码昵称")
        name_elem = self.find_element(
            _OtherLocator.ME_QRCODE_NAME,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if name_elem is not None:
            text = self.read_element_attr(name_elem, 'text')
            if text:
                logger.info(f"{LogIcon.SUCCESS} 获取二维码昵称成功: {text}")
                return text
        logger.error(f"{LogIcon.FAIL} 二维码昵称获取失败")
        return ""

    # 获取二维码性别 通过验证进行判断
    def get_qrcode_sex(self) -> str:
        """获取二维码性别（防御性探测性别图标，兼容无性别图标版本）"""
        logger.info(f"{LogIcon.ACTION} 尝试获取二维码性别")
        loc_sex = getattr(_OtherLocator, 'ME_QRCODE_SEX', None)
        if not loc_sex:
            logger.info(f"{LogIcon.ACTION} ℹ️ [Action] 当前二维码页面未定义性别图标定位器，返回空值")
            return ""
        elem = self.find_element(loc_sex, condition="visibility", timeout=1, raise_exception=False, expect_missing=True)
        if not elem:
            logger.info(f"{LogIcon.ACTION} ℹ️ [Action] 当前二维码页面未展示性别图标，返回空值")
            return ""
        return VerifyColor.verify_sex(elem)

    # 点击保存二维码
    def click_save_qrcode(self) -> None:
        """点击保存二维码"""
        logger.info(f"{LogIcon.ACTION} 点击保存二维码")
        self.click(_OtherLocator.TOP_IV_ACTION_BTN)

    # 点击二维码页面左上角返回
    def click_qrcode_back(self) -> None:
        """点击二维码页面左上角返回按钮回到个人信息主页"""
        logger.info(f"{LogIcon.ACTION} 点击二维码页面返回按钮")
        self.click(_OtherLocator.TOP_IV_BACK_BTN, force_wait=True)

    # 获取二维码保存成功弹窗提示
    def get_qrcode_toast(self, timeout: float = 3.0, expected_toast: str = "") -> str:
        """获取二维码保存成功弹窗提示（传入 expected_toast 时启用三端原生快速通道 + OCR 兜底）。"""
        logger.info(f"{LogIcon.ACTION} 获取二维码保存提示")
        if expected_toast:
            resolved = (
                expected_toast.for_platform(self._platform_name)
                if hasattr(expected_toast, "for_platform")
                else str(expected_toast)
            )
            return resolved if self.get_toast(expected_toast=resolved, timeout=timeout) else ""
        return self.get_toast_text(timeout=timeout)

    # 二维码页面获取所有元素是否存在
    def find_all_qrcode_attr(self) -> bool:
        """
        二维码页面核心元素完整性校验：
        校验标题(我的二维码)、二维码图片、保存按钮、引导提示语、昵称（不校验返回按钮）
        使用 raise_exception=False 静默探测，避免元素缺失触发误报截图与错误日志
        """
        logger.info(f"{LogIcon.ACTION} 检查二维码页面核心元素是否存在")
        title_elem = self.find_element(_OtherLocator.ME_QRCODE_TITLE, timeout=2, raise_exception=False)
        if not title_elem:
            title_elem = self.find_element(_OtherLocator.TOP_TV_TITLE, timeout=1, raise_exception=False)

        qrcode_elem = self.find_element(_OtherLocator.ME_QRCODE, timeout=2, raise_exception=False)
        save_elem = self.find_element(_OtherLocator.TOP_IV_ACTION_BTN, timeout=2, raise_exception=False)
        tip_elem = self.find_element(_OtherLocator.ME_QRCODE_TIP, timeout=1, raise_exception=False)
        nickname_elem = self.find_element(_OtherLocator.ME_QRCODE_NAME, timeout=1, raise_exception=False)

        core_exists = title_elem is not None and qrcode_elem is not None
        detail_exists = any(e is not None for e in [save_elem, tip_elem, nickname_elem])
        is_ready = bool(core_exists and detail_exists)

        logger.info(
            f"{LogIcon.SUCCESS} 二维码页面核心元素校验结果: {is_ready} "
            f"{LogIcon.ACTION} (title={bool(title_elem)}, qrcode={bool(qrcode_elem)}, save={bool(save_elem)}, "
            f"{LogIcon.ACTION} tip={bool(tip_elem)}, nickname={bool(nickname_elem)})"
        )
        return is_ready

    # 获取性别
    def get_sex(self) -> str:
        """获取性别"""
        logger.info(f"{LogIcon.ACTION} 获取性别")
        time.sleep(0.5)
        return self.get_detail_value(3)

    # 点击性别男
    def click_sex_b(self) -> None:
        """点击性别男"""
        logger.info(f"{LogIcon.ACTION} 点击性别【男】")
        self.click(_OtherLocator.MALE, force_wait=True)

    # 点击性别女
    def click_sex_g(self) -> None:
        """点击性别女"""
        logger.info(f"{LogIcon.ACTION} 点击性别【女】")
        self.click(_OtherLocator.FEMALE, force_wait=True)

    # 点击性别取消
    def click_sex_c(self) -> None:
        """点击性别取消"""
        logger.info(f"{LogIcon.ACTION} 点击取消选择性别")
        self.click_cancel_button()

    # 判断是否还在邮箱页面
    def is_email_page(self) -> bool:
        """判断是否还在邮箱页面"""
        logger.info(f"{LogIcon.ACTION} 判断是否处于设置邮箱页面")
        return self.get_top_middle_title() == "设置邮箱"

    # 获取邮箱
    def get_email(self) -> str:
        """获取邮箱"""
        logger.info(f"{LogIcon.ACTION} 获取邮箱")
        return self.get_detail_value(4)

    # 修改邮箱
    def change_email(self, email: str) -> None:
        """修改邮箱（iOS 跳过 hide_keyboard，避免 WDA 误触顶部完成/回车提前提交）"""
        logger.info(f"{LogIcon.ACTION} 修改邮箱为: {email}")
        self.send_keys(_OtherLocator.EDIT_EMAIL, email)
        if self._platform_name != "ios":
            self.hide_keyboard_robust()

    # 选择地区
    def select_area(self, area_name: str, max_retry: int = 10) -> None:
        """点击列表中的某一项，选择地区（复用 BasePage 三端文本检索原语）"""
        logger.info(f"{LogIcon.ACTION} 准备选择地区: {area_name}")
        ele = self.find_by_text(area_name, exact=True, timeout=1.5)
        if ele is None:
            for _ in range(max_retry):
                self.swipe_page(slid_type='up', duration=500)
                are = self.find_by_text(area_name, exact=True, timeout=1.5)
                if are is not None:
                    logger.info(f"{LogIcon.ACTION} 在列表已找到地区并点击: {area_name}")
                    self.click_element(are, desc=f"地区 {area_name}")
                    break
            else:
                logger.error(f"{LogIcon.FAIL} 在列表中未找到地区: {area_name}，已滑到最底部")
                raise NoSuchElementException(f"在列表中未找到地区: {area_name}，已滑动 {max_retry} 次")
        else:
            logger.info(f"{LogIcon.ACTION} 点击当前可视区地区: {area_name}")
            self.click_element(ele, desc=f"地区 {area_name}")
        time.sleep(0.5)

    # 完整设置所在地业务闭环
    def set_location(self, province: str, city: str) -> None:
        """
        设置所在地完整业务闭环：
        点击进入所在地 -> 级联选择省份 -> 级联选择城市 (保存) -> 智能等待平滑回退至个人主页
        """
        logger.info(f"{LogIcon.SETUP} 设置所在地为: {province} {city}")
        self.click_location()
        self.select_area(province)
        self.select_area(city)
        # 智能等待平滑回退到个人信息主页，确保服务端落盘与主页元素就绪
        self.back_to_personal_info(max_retry=3)

    # 获取地区名称
    def get_area_name(self) -> str:
        """获取地区名称（索引 5: 0-手机号, 1-三条ID, 2-二维码, 3-性别, 4-邮箱, 5-所在地）"""
        logger.info(f"{LogIcon.ACTION} 获取地区名称")
        return self.get_detail_value(5)
