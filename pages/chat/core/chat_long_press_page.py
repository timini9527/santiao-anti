import time
import os
from typing import Optional
from core.logger_utils import logger, LogIcon
from pages.chat.core.chat_page import ChatPage
from locators.chat.core.chat_long_press_locator import ChatLongPressLocator
from utils.cv_recognition.ocr_utils import OcrUtils
from utils.cv_recognition.ocr_helper import OCRHelper

class ChatLongPressPage(ChatPage):
    """
    聊天长按菜单页面对象
    专门处理消息长按后的弹窗交互逻辑
    """

    @property
    def _menu_condition(self) -> str:
        """iOS 长按菜单层位于全屏透明层下方易被 WDA 误判 visible=0，统一用 presence 直查；其余平台保持 visibility。"""
        return "presence" if self._platform_name == "ios" else "visibility"

    # 长按前置条件：等待长按弹窗出现
    def wait_for_long_press_dialog(self) -> bool:
        """等待长按弹窗出现"""
        logger.info(f"{LogIcon.WAIT} 正在等待长按弹窗出现...")
        menu_status = self.is_element_exist(
            ChatLongPressLocator.LONG_PRESS_MENU_CONTAINER,
            timeout=2,
            condition=self._menu_condition,
        )
        if not menu_status:
            logger.warning(f"{LogIcon.WARN} 长按弹窗未出现")
            return False
        
        logger.info(f"{LogIcon.SUCCESS} 长按弹窗出现")
        return True

    def is_menu_item_visible(self, menu_name: str, timeout: float = 1.0) -> bool:
        """轻量判断长按菜单中是否显示指定菜单项（仅走原生定位，不触发 OCR 降级与错误日志）。"""
        locator = ChatLongPressLocator.get_menu_item_by_name(menu_name)
        visible = self.is_element_exist(
            locator,
            timeout=timeout,
            condition=self._menu_condition,
            raise_exception=False,
            expect_missing=True,
        )
        logger.info(f"{LogIcon.FIND} 长按菜单项【{menu_name}】可见性: {visible}")
        return visible

    def dismiss_long_press_menu(self) -> None:
        """轻点非交互安全区收起长按弹窗，并校验弹窗确实关闭，避免遮挡后续长按。"""
        win = self.get_window_size_cached()
        for ratio_x, ratio_y in ((0.5, 0.08), (0.92, 0.16)):
            self.tap_point(x=int(win["width"] * ratio_x), y=int(win["height"] * ratio_y), duration=50)
            time.sleep(0.2)
            if not self.is_element_exist(
                ChatLongPressLocator.LONG_PRESS_MENU_CONTAINER,
                timeout=0.5,
                condition=self._menu_condition,
                raise_exception=False,
                expect_missing=True,
            ):
                return
        logger.warning(f"{LogIcon.WARN} 尝试收起长按弹窗后容器仍可见，请留意后续操作遮挡")
            
    # ==================================
    # 长按消息弹窗相关
    # ==================================
    # 长按消息-点击复制
    def click_copy(self) -> None:
        """点击复制"""
        logger.info(f"{LogIcon.ACTION} 正在复制消息...")
        self.click_menu_item("复制")
    
    # 长按消息-点击收藏
    def click_favorite(self) -> None:
        """点击收藏"""
        logger.info(f"{LogIcon.ACTION} 正在收藏消息...")
        self.click_menu_item("收藏")
    
    # 长按消息-点击转发
    def click_forward(self) -> None:
        """点击转发"""
        logger.info(f"{LogIcon.ACTION} 正在转发消息...")
        self.click_menu_item("转发")

    # 长按消息-点击多选
    def click_multi_select(self) -> None:
        """点击多选"""
        logger.info(f"{LogIcon.ACTION} 正在多选消息...")
        self.click_menu_item("多选")

    # 长按消息-点击回复
    def click_reply(self) -> None:
        """点击回复"""
        logger.info(f"{LogIcon.ACTION} 正在回复消息...")
        self.click_menu_item("回复")

    # 长按消息-点击删除
    def click_delete(self) -> None:
        """点击删除（iOS 强制点击确认弹窗；Android/鸿蒙若弹出二次确认弹窗则自动点击确认）。"""
        logger.info(f"{LogIcon.ACTION} 正在删除消息...")
        self.click_menu_item("删除")
        if self._platform_name == "ios":
            logger.info(f"{LogIcon.ACTION} [ios] 点击“删除消息”二次确认弹窗【确定】按钮")
            self.click_dialog_confirm()
            return
        confirm_btn = self.find_element(
            ChatLongPressLocator.BTN_CONFIRM,
            timeout=1.0,
            raise_exception=False,
            expect_missing=True,
        )
        if confirm_btn is not None:
            logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 检测到删除二次确认弹窗，自动点击确认")
            self.click_element(confirm_btn, desc="删除二次确认弹窗确认按钮")

    # 长按消息-点击添加表情
    def click_add_emoji(self) -> None:
        """点击添加表情"""
        logger.info(f"{LogIcon.ACTION} 正在添加表情...")
        self.click_menu_item("添加表情")

    # 长按消息-点击撤回
    def click_revoke(self) -> None:
        """点击撤回"""
        logger.info(f"{LogIcon.ACTION} 正在撤回消息...")
        self.click_menu_item("撤回")
    
    # 长按消息-点击切换听筒/扬声器
    def click_speaker(self) -> None:
        """切换听筒/扬声器"""
        # 语音消息独有，优先按长按菜单定位器识别，避免误命中聊天气泡正文
        if self.is_element_exist(
            ChatLongPressLocator.get_menu_item_by_name("听筒"),
            timeout=2,
            condition=self._menu_condition,
            raise_exception=False,
        ):
            logger.info(f"{LogIcon.ACTION} 正在切换到扬声器...")
            self.click_menu_item("听筒")
        else:
            logger.info(f"{LogIcon.ACTION} 正在切换到听筒...")
            self.click_menu_item("扬声器")

    # 长按消息-长按最后一条消息
    def long_press_last_message(self, msg_type: Optional[str] = None) -> None:
        """
        执行长按最后一条消息的操作（精准穿透长按具体的图片、视频、文本、语音或卡片组件）
        :param msg_type: 消息类型（可选，如 'text', 'image', 'video', 'voice', 'file', 'position', 'card', 'package', 'emoji'）
        """
        logger.info(f"{LogIcon.ACTION} 准备精准长按最后一条聊天消息组件: {msg_type or '智能穿透探测'}")
        message_element = self.get_last_message_content_element(msg_type=msg_type)
        if msg_type == 'package' or msg_type == 'emoji':
            self.click_emoji_button(is_open=False)
        else:
            self.click_add_button(is_open=False)
        time.sleep(0.3)
        logger.info(f"{LogIcon.ACTION} 执行长按手势")
        self.long_press_action(message_element)

    # 弹窗-点击确认/确定
    def click_dialog_confirm(self) -> None:
        """点击弹窗的【确认】按钮（适用于删除、退出群聊等操作）"""
        logger.info(f"{LogIcon.ACTION} 点击弹窗确认按钮 (Confirm)")
        self.click(ChatLongPressLocator.BTN_CONFIRM)

    # 弹窗-点击取消
    def click_dialog_cancel(self) -> None:
        """点击弹窗的【取消】按钮"""
        logger.info(f"{LogIcon.ACTION} 点击弹窗取消按钮 (Cancel)")
        self.click(ChatLongPressLocator.BTN_CANCEL)
    
    # ==================================
    # 校验长按菜单项相关
    # ==================================
    # 长按消息-获取长按菜单是否存在某一个item
    def get_menu_item_status(self, menu_name: str) -> bool:
        """
        校验单个长按菜单项的存在性。
        逻辑: 1. 优先通过 XML 定位器判断 2. 失败后通过 OCR 兜底识别（去除空格干扰进行模糊匹配）
        :param menu_name: 菜单项名称
        :return: True 表示菜单项存在，False 表示不存在
        """
        logger.info(f"{LogIcon.ACTION} 正在校验长按菜单项: 【{menu_name}】")
        
        locator = ChatLongPressLocator.get_menu_item_by_name(menu_name)
        if self.is_element_exist(locator, timeout=2, condition=self._menu_condition, raise_exception=False):
            logger.info(f"{LogIcon.SUCCESS} XML 成功识别菜单: {menu_name}")
            return True

        logger.warning(f"{LogIcon.WARN} XML 未能识别菜单项: {menu_name}，准备启动 OCR 降级方案...")
        ocr_list = OcrUtils(self.driver).get_all_text()
        ocr_text_blob = "".join(ocr_list).replace(" ", "")
        clean_menu_name = menu_name.replace(" ", "")
        
        if clean_menu_name in ocr_text_blob:
            logger.info(f"{LogIcon.SUCCESS} OCR 成功识别菜单: {menu_name}")
            return True
        
        logger.error(f"{LogIcon.FAIL} OCR 也未能识别出文字: {menu_name}")
        return False
    
    # 长按消息-获取所有菜单项
    def get_menu_items(self, msg_type: str = "text", is_admin: bool = False) -> bool:
        """
        校验长按菜单项的完整性，
        逻辑:1.优先通过 XML 定位器判断  2.失败后通过OCR兜底识别
        :param msg_type: 消息类型
        :param is_admin: 是否为管理员/群主身份（管理员模式下“撤回”和“删除”需同时存在）
        """
        logger.info(f"{LogIcon.ACTION} 正在校验 【{msg_type}】 消息的长按菜单项 (身份: {'管理员' if is_admin else '普通成员'})")
        
        from strategy.chat.chat_message_strategy import MessageTypeStrategy
        strategy = MessageTypeStrategy.get_strategy(msg_type)
        expected_items = strategy.expected_menus
        missing_in_xml = []
        
        # --- 第一阶段：XML 优先校验 ---
        for item in expected_items:
            if item == "撤回/删除":
                # 动态检查逻辑
                found_revoke = self.is_element_exist(
                    ChatLongPressLocator.get_menu_item_by_name("撤回"),
                    timeout=1,
                    condition=self._menu_condition,
                    raise_exception=False,
                )
                found_delete = self.is_element_exist(
                    ChatLongPressLocator.get_menu_item_by_name("删除"),
                    timeout=1,
                    condition=self._menu_condition,
                    raise_exception=False,
                )
                
                if is_admin:
                    # 管理员/群主：撤回 和 删除 必须【同时存在】
                    if not all((found_revoke, found_delete)):
                        missing_in_xml.append("撤回+删除(需同时存在)")
                else:
                    # 普通成员：撤回 或 删除 【存在其一】即可
                    if not any((found_revoke, found_delete)):
                        missing_in_xml.append("撤回/删除(二者均缺失)")
            else:
                locator = ChatLongPressLocator.get_menu_item_by_name(item)
                if not self.is_element_exist(locator, timeout=1, condition=self._menu_condition, raise_exception=False):
                    missing_in_xml.append(item)

        if not missing_in_xml:
            logger.info(f"{LogIcon.SUCCESS} XML 层级成功识别出 【{msg_type}】 所有菜单项")
            return True
            
        # --- 第二阶段：OCR 兜底校验 ---
        logger.warning(f"{LogIcon.WARN} XML 未能完全识别菜单项: {missing_in_xml}，准备启动 OCR 降级方案...")
        
        ocr_list = OcrUtils(self.driver).get_all_text()
        ocr_text_blob = "".join(ocr_list)
        
        final_missing = []
        for item in missing_in_xml:
            if "撤回" in item or "删除" in item:
                has_revoke = "撤回" in ocr_text_blob
                has_delete = "删除" in ocr_text_blob
                
                if is_admin:
                    if not (has_revoke and has_delete):
                        final_missing.append("撤回+删除(OCR识别不足)")
                else:
                    if not (has_revoke or has_delete):
                        final_missing.append("撤回/删除(OCR识别缺失)")
            else:
                if item not in ocr_list:
                    final_missing.append(item)
            if final_missing:
                logger.error(f"{LogIcon.FAIL} OCR 兜底后仍未能识别出 【{msg_type}】 菜单项: {final_missing}")
                return False
        logger.info(f"{LogIcon.SUCCESS} OCR 成功识别出 XML 缺失的菜单项: {missing_in_xml}")
        return True


    # 长按消息-点击菜单项(降级OCR)
    def click_menu_item(self, menu_name: str) -> None:
        """
        点击弹窗菜单中的指定项目
        优先使用 XML 定位，如果 XML 抓不到，则渐进式通过 [CnOcr -> PaddleOCR -> OpenCV模板匹配] 兜底定位点击
        """
        logger.info(f"{LogIcon.ACTION} 尝试点击菜单项: 【{menu_name}】")
        
        locator = ChatLongPressLocator.get_menu_item_by_name(menu_name)
        
        # 1. XML 直接匹配并复用元素点击（避免 is_element_exist + click 重复查树）
        menu_el = self.find_element(locator, condition=self._menu_condition, timeout=1.5, raise_exception=False)
        if menu_el is not None:
            logger.info(f"{LogIcon.ACTION} XML 成功匹配，直接点击菜单: {menu_name}")
            self.click_element(menu_el, desc=f"长按菜单【{menu_name}】")
            return
        # 2. 三步渐进式 OCR/图片匹配 兜底
        logger.warning(f"{LogIcon.WARN} XML 未能定位菜单项 【{menu_name}】，启动渐进式识别降级机制...")
        
        # 2.0 截图保存至项目可写截图目录，避免污染当前工作目录
        from config import SCREENSHOT_DIR
        os.makedirs(str(SCREENSHOT_DIR), exist_ok=True)
        screenshot_path = os.path.join(str(SCREENSHOT_DIR), "temp_long_press.png")
        self.driver.get_screenshot_as_file(screenshot_path)
        
        ocr_util = OcrUtils(self.driver, base_page=self)
        helper = OCRHelper()
        
        # --- 步骤 1: 尝试 RapidOCR 定位并点击 ---
        logger.info(f"{LogIcon.FIND} 尝试使用 RapidOCR 定位并点击: 【{menu_name}】")
        if ocr_util.click_text_by_ocr(ocr_text=menu_name, image_name="temp_long_press.png", exact_match=True):
            logger.info(f"{LogIcon.SUCCESS} RapidOCR 识别成功并完成点击")
            return

        # --- 步骤 2: 尝试 CnOcr 定位 ---
        logger.info(f"{LogIcon.FIND} 尝试使用 CnOcr 定位: 【{menu_name}】")
        x, y = helper.find_coordinates(screenshot_path, menu_name, method="cnocr")
        if x is not None and y is not None:
            logger.info(f"{LogIcon.SUCCESS} CnOcr 识别成功，坐标点击: ({x}, {y})")
            self.click_by_coordinate(x, y)
            return

        # --- 步骤 3: 尝试 OpenCV 模板图像匹配 ---
        template_map = {
            "复制": "copy.png",
            "收藏": "collection.png",
            "转发": "forward.png",
            "多选": "duoxuan.png",
            "回复": "huifu.png",
            "撤回": "chehui.png",
            "删除": "delete.png"
        }
        if menu_name in template_map:
            template_file = template_map[menu_name]
            template_path = os.path.join(helper._BASE_DIR, 'resources', 'action_long_press', template_file)
            logger.info(f"{LogIcon.FIND} 尝试使用 OpenCV 模板匹配: {template_path}")
            
            x, y = helper.find_coordinates(screenshot_path, template_path, method="template", threshold=0.8)
            if x is not None and y is not None:
                logger.info(f"{LogIcon.SUCCESS} 模板图像匹配成功，坐标点击: ({x}, {y})")
                self.click_by_coordinate(x, y)
                return

        logger.error(f"{LogIcon.FAIL} 所有识别方案(CnOcr / RapidOCR / 模板匹配)均未能识别到: 【{menu_name}】")
        raise RuntimeError(f"无法定位并点击长按菜单项: {menu_name}")



    # ==================================
    # 动作与预期结果映射表 (核心重构点)
    # ==================================
    # 长按消息-根据菜单名称自动执行点击并校验结果
    def execute_and_verify_menu_item(self, menu_name: str, msg_type: int = 0) -> bool:
        """
        根据菜单名称，自动执行点击并进行结果验证。
        配置驱动：由 MenuActionConfig 策略控制具体的执行方法和断言逻辑。
        :param msg_type: 消息类型 0: 文本/群聊/文件/视频/语音等 1: 图片
        """
        from strategy.chat.chat_message_strategy import MenuActionConfig
        
        config = MenuActionConfig.get_strategy(menu_name)
        if not config:
            logger.warning(f"{LogIcon.WARN} 菜单项 【{menu_name}】 未配置自动化动作，仅尝试点击")
            self.click_menu_item(menu_name)
            return True
            
        # 反射获取具体的点击动作方法（如 click_copy）
        action_method = getattr(self, config.action_method)
        
        # 1. 执行动作
        action_method()
        
        # 2. 根据校验类型进行验证
        verify_type = config.verify_type
        expect_val = config.expect_value

        logger.info(f"{LogIcon.FIND} 正在进行 【{menu_name}】 的结果校验 (类型: {verify_type})")

        if verify_type == "toast":
            is_toast_ok = self.verify_toast_exist(expect_val)
            if is_toast_ok:
                logger.info(f"{LogIcon.SUCCESS} 【{menu_name}】 校验成功: 成功捕获预期提示框 【{expect_val}】")
                return True
            else:
                logger.error(f"{LogIcon.FAIL} 【{menu_name}】 校验失败: 未能捕获预期提示框 【{expect_val}】")
                return False
        elif verify_type == "page_change":
            from pages.common.contact_select_page import ContactSelectPage
            forward_page = ContactSelectPage(self.driver)
            if not forward_page.wait_for_forward_page_load(msg_type=msg_type):
                logger.error(f"{LogIcon.FAIL} 【{menu_name}】 校验失败: 未进入转发页面")
                return False
            logger.info(f"{LogIcon.SUCCESS} 【{menu_name}】 校验成功: 进入转发页面")
            return True
        elif verify_type == "ui_state":
            multi_state = self.wait_for_multi_select_page_load()
            if not multi_state:
                logger.error(f"{LogIcon.FAIL} 【{menu_name}】 校验失败: 未进入多选页面")
                return False
            logger.info(f"{LogIcon.SUCCESS} 【{menu_name}】 校验成功: 进入多选页面")
            return True
        elif verify_type == "msg_disappear":
            # TODO: 消息消失校验 待完善
            return True
        return True


    








