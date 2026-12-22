from datetime import datetime, timedelta
from typing import Optional
from common.base_page import BasePage
from core.logger_utils import logger, LogIcon
from locators.groups.setting.qrcode.group_qrcode_locator import _GroupQrCodeLocator

class GroupQrCodePage(BasePage):
    """群二维码子页面操作类"""

    # 等待群二维码页面加载
    def wait_for_qrcode_page_load(self, timeout: int = 10) -> bool:
        """等待群二维码页面加载"""
        logger.info(f"{LogIcon.WAIT} GroupQrCodePage - 等待群二维码页面加载 (超时: {timeout}s)")
        res = self.wait_for_element_text(_GroupQrCodeLocator.TOP_TV_TITLE, expected_text="群二维码", timeout=timeout)
        logger.info(f"{LogIcon.WAIT} GroupQrCodePage - 页面加载{'成功' if res else '超时'}")
        return res

    # 二维码卡片布局是否可见
    def is_qr_card_layout_visible(self) -> bool:
        """二维码卡片布局是否可见"""
        logger.info(f"{LogIcon.FIND} 👁️ [Action] GroupQrCodePage - 检查二维码卡片布局是否可见")
        res = self.is_element_exist(_GroupQrCodeLocator.QR_CARD_LAYOUT)
        return res

    # 群头像是否可见
    def is_group_header_visible(self) -> bool:
        """群头像是否可见"""
        logger.info(f"{LogIcon.FIND} 👁️ [Action] GroupQrCodePage - 检查群头像是否可见")
        res = self.is_element_exist(_GroupQrCodeLocator.GROUP_HEADER)
        return res

    # 获取二维码界面上显示的群名称
    def get_group_name(self) -> str:
        """获取二维码界面上显示的群名称"""
        logger.info(f"{LogIcon.FIND} 📖 [Action] GroupQrCodePage - 获取群名称")
        res = self.get_attribute(_GroupQrCodeLocator.GROUP_NAME, "text")
        return res or ""

    # 群二维码是否可见
    def is_group_code_visible(self) -> bool:
        """群二维码是否可见"""
        logger.info(f"{LogIcon.FIND} 👁️ [Action] GroupQrCodePage - 检查群二维码是否可见")
        res = self.is_element_exist(_GroupQrCodeLocator.GROUP_CODE)
        return res

    # 获取系统信息文案
    def get_system_info(self) -> str:
        """获取系统信息文案"""
        logger.info(f"{LogIcon.FIND} 📖 [Action] GroupQrCodePage - 获取系统信息")
        res = self.get_attribute(_GroupQrCodeLocator.SYSTEM_INFO, "text")
        return res or ""

    # 获取当前展示的群二维码有效期截止文案
    def get_validity_text(self) -> str:
        """获取当前展示的群二维码有效期截止文案"""
        logger.info(f"{LogIcon.FIND} 📖 [Action] GroupQrCodePage - 获取有效期文字")
        res = self.get_attribute(_GroupQrCodeLocator.QR_TIME_TIPS, "text")
        return res or ""

    # 校验群二维码有效期文案是否与目标有效期一致
    @staticmethod
    def verify_validity_text(
        validity_type: str,
        validity_text: str,
        now: Optional[datetime] = None,
    ) -> tuple[bool, str]:
        """
        解析并校验二维码有效期截止文案是否符合预期类型。
        :param validity_type: 有效期类型（'30m'/'2h'/'24h'/'7d'/'30d'/'90d'/'forever'）
        :param validity_text: 页面展示的原始有效期文案
        :param now: 基准时间（默认当前系统时间，便于离线单测注入）
        :return: (是否校验通过, 说明信息)
        """
        logger.info(f"{LogIcon.FIND} 验证有效期文本: '{validity_text}', 预期类型: '{validity_type}'")
        if validity_type == "forever":
            if "永久" in validity_text:
                return True, f"永久有效期匹配: {validity_text}"
            return False, f"有效期文本 '{validity_text}' 中未包含 '永久'"

        delta_map = {
            "30m": timedelta(minutes=30),
            "2h": timedelta(hours=2),
            "24h": timedelta(days=1),
            "7d": timedelta(days=7),
            "30d": timedelta(days=30),
            "90d": timedelta(days=90),
        }
        if validity_type not in delta_map:
            return False, f"未知有效期类型: {validity_type}"

        base_time = now or datetime.now()
        expire_time = base_time + delta_map[validity_type]
        expected_month_day = f"{expire_time.month}月{expire_time.day}日"
        expected_month_day_alt = f"{expire_time.month}月{expire_time.day}日前"
        if expected_month_day not in validity_text and expected_month_day_alt not in validity_text:
            return False, f"月份和日期 '{expected_month_day}' 不在有效期文案 '{validity_text}' 中"

        if validity_type in ("30m", "2h", "24h"):
            # 允许 ±1 分钟跨分钟/跨小时误差
            time_matched = False
            for offset_min in (0, -1, 1):
                candidate = expire_time + timedelta(minutes=offset_min)
                p1 = f"{candidate.hour:02d}:{candidate.minute:02d}"
                p2 = f"{candidate.hour}:{candidate.minute:02d}"
                if p1 in validity_text or p2 in validity_text:
                    time_matched = True
                    break
            if not time_matched:
                return False, f"时间 '{expire_time.hour:02d}:{expire_time.minute:02d}' 不在有效期文案 '{validity_text}' 中"

        return True, f"有效期文案匹配: {validity_text}"

    # 点击修改有效日期入口
    def click_change_date_row(self) -> None:
        """点击修改有效日期入口"""
        logger.info(f"{LogIcon.ACTION} 📅 [Action] GroupQrCodePage - 点击【修改二维码有效期】")
        self.click(_GroupQrCodeLocator.LAYOUT_SELECT_TIME)

    # 点击卡片下载
    def click_card_download(self) -> None:
        """点击卡片下载（CARD_DOWN）"""
        logger.info(f"{LogIcon.ACTION} 💾 [Action] GroupQrCodePage - 点击【卡片下载】")
        self.click(_GroupQrCodeLocator.CARD_DOWN)

    # 点击卡片分享
    def click_card_share(self) -> None:
        """点击卡片分享（CARD_SHARE）"""
        logger.info(f"{LogIcon.ACTION} 📤 [Action] GroupQrCodePage - 点击【卡片分享】")
        self.click(_GroupQrCodeLocator.CARD_SHARE)

    # 点击保存群二维码按钮
    def click_save_qrcode(self) -> None:
        """点击保存群二维码按钮"""
        logger.info(f"{LogIcon.ACTION} 💾 [Action] GroupQrCodePage - 点击【保存群二维码】")
        self.click(_GroupQrCodeLocator.SAVE_QRCODE_BTN)

    # 点击分享群二维码按钮
    def click_share_qrcode(self) -> None:
        """点击分享群二维码按钮"""
        logger.info(f"{LogIcon.ACTION} 📤 [Action] GroupQrCodePage - 点击【分享群二维码】")
        self.click(_GroupQrCodeLocator.SHARE_QRCODE_BTN)

    # 有效期选项列表弹窗是否可见
    def is_validity_options_dialog_visible(self) -> bool:
        """有效期选项列表弹窗是否可见"""
        logger.info(f"{LogIcon.FIND} 👁️ [Action] GroupQrCodePage - 检查有效期选项列表是否可见")
        res = self.is_element_exist(_GroupQrCodeLocator.RECYCLER_VIEW)
        return res

    # 选择二维码有效期
    def select_validity_option(self, option: str) -> None:
        """选择二维码有效期。支持的值: '30m', '2h', '24h', '7d', '30d', '90d', 'forever'"""
        logger.info(f"{LogIcon.ACTION} 📆 [Action] GroupQrCodePage - 选择二维码有效期选项: {option}")
        option_locator = _GroupQrCodeLocator.validity_option_by_text(option)
        self.click(option_locator)
        self.click(_GroupQrCodeLocator.DIALOG_CONFIRM_BTN)

    # 点击返回按钮
    def click_back_button(self) -> None:
        """点击返回按钮"""
        logger.info(f"{LogIcon.ACTION} GroupQrCodePage - 点击返回")
        self.click(_GroupQrCodeLocator.TOP_IV_BACK_BTN)

    # 获取图片中的数据
    def get_image_data(self) -> list[str]:
        """获取二维码图片中的文本数据"""
        logger.info(f"{LogIcon.FIND} 📖 [Action] GroupQrCodePage - 获取图片中的数据")
        from utils.cv_recognition.ocr_utils import OcrUtils
        ocr_util = OcrUtils(self.driver)
        img_data = ocr_util.get_all_text(image_name="group_qrcode.png")
        logger.info(f"{LogIcon.FIND} 📖 [Action] GroupQrCodePage - 获取图片中的数据结果: '{img_data}'")
        return img_data
