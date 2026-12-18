import time
from common.base_page import BasePage
from locators.friend.add_friend.add_friend_locator import _AddFriendLocator
from core.logger_utils import logger, LogIcon
from selenium.webdriver.remote.webelement import WebElement




class AddFriendPage(BasePage):
    """添加朋友页面对象"""

    # 添加朋友 - 等待添加朋友页面出现
    def wait_for_add_friend_page(self, timeout: int = 10, raise_exception: bool = False) -> bool:
        """添加朋友 - 等待添加朋友页面出现（兼容 Android「添加好友/群」、iOS「添加朋友」与鸿蒙/旧版「添加好友」）"""
        isExit = self.wait_for_element_text(
            _AddFriendLocator.TOP_TV_TITLE,
            expected_text=("添加好友/群", "添加朋友", "添加好友"),
            timeout=timeout,
            raise_exception=raise_exception,
        )
        if isExit:
            logger.info(f"{LogIcon.WAIT} 等待添加朋友页面")
        else:
            logger.error(f"{LogIcon.FAIL} 未能成功进入添加朋友页面")
        return isExit

    # 添加朋友 - 点击返回
    def click_back(self) -> None:
        """ 添加朋友 - 点击返回 """
        logger.info(f"{LogIcon.ACTION} 添加朋友页 - 点击返回")
        self.click(_AddFriendLocator.TOP_IV_BACK_BTN)
    
    # 添加朋友 - 点击完成按钮
    def click_finish(self) -> None:
        """ 添加朋友 - 点击完成按钮 """
        logger.info(f"{LogIcon.ACTION} 添加朋友页 - 点击完成按钮")
        self.click(_AddFriendLocator.TOP_IV_ACTION_BTN)


    # =================================================================================
    # 搜索功能
    # =================================================================================
    # 添加朋友 - 获取搜索框内部文本
    def get_search_input_text(self) -> str:
        """添加朋友 - 获取搜索框内部文本（鸿蒙驱动不支持 getAttribute('hint')，命中精确 hint 定位器且 text 为空时回退占位常量）"""
        logger.info(f"{LogIcon.FIND} 获取搜索框内部文本")
        elem = self.find_element(_AddFriendLocator.SEARCH_ENTRY_XPATH, timeout=2)
        text = self.read_element_attr(elem, "text") if elem is not None else ""
        if not text and elem is not None and self._platform_name == "harmonyos":
            text = _AddFriendLocator.SEARCH_ENTRY_ID
        if text:
            logger.info(f"{LogIcon.FIND} 添加朋友页 - 搜索框内部文本: {text}")
        else:
            logger.error(f"{LogIcon.FAIL} 添加朋友页 - 搜索框内部文本获取失败")
        return text or ""
        
    # 添加朋友 - 点击搜索框
    def click_search_input(self) -> None:
        """添加朋友 - 点击搜索入口容器（Android 点击可点击的 cl_search，iOS/鸿蒙同步走 SEARCH_ENTRY）"""
        logger.info(f"{LogIcon.SETUP} 添加朋友页 - 点击搜索框")
        self.click(_AddFriendLocator.SEARCH_ENTRY)
    
    # 添加朋友 - 搜索框输入内容，并搜索好友
    def search_friend_by_content(self, friend_content: str) -> None:
        """
        添加朋友 - 输入搜索关键字（手机号或STID或群ID等）并点击搜索项
        Args:
            friend_content: 搜索的手机号或 STID 或 群ID等
        """
        logger.info(f"{LogIcon.FIND} 添加朋友页 - 准备搜索内容: {friend_content}")
        self.click_search_input()
        if friend_content:
            self.send_keys(_AddFriendLocator.ET_SEARCH, friend_content)

    # 添加朋友 - 搜索好友并点击进入详情页
    def search_friend(self, friend_content: str) -> None:
        """ 添加朋友 - 输入搜索关键字、确认搜索并点击搜索结果进入资料详情页 """
        logger.info(f"{LogIcon.FIND} 执行搜索并进入资料页流程: {friend_content}")
        self.search_friend_by_content(friend_content)
        self.click_confirm_search()
        self.click_search_result_item()
    
    # 添加朋友 - 点击取消
    def click_cancel(self) -> None:
        """ 添加朋友 - 点击取消 """
        logger.info(f"{LogIcon.ACTION} 添加朋友页 - 点击取消")
        self.click(_AddFriendLocator.TV_CANCEL)

    # 添加朋友 - 点击确认搜索
    def click_confirm_search(self) -> None:
        """ 添加朋友 - 点击确认搜索（iOS/鸿蒙若输入后已直接渲染实时搜索结果且无确认项，则自动跳过） """
        logger.info(f"{LogIcon.SETUP} 添加朋友页 - 点击确认搜索")
        confirm_el = self.find_element(
            _AddFriendLocator.TV_SEARCH_KEY_MARK,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if confirm_el is not None:
            self.click_element(confirm_el, desc="确认搜索项")
            return
        if self._platform_name in ("ios", "harmonyos") and (
            self.get_search_result_item(raise_exception=False) is not None
            or self.is_element_exist(
                _AddFriendLocator.RESULT_ITEM_TV_MESSAGE,
                timeout=0.5,
                raise_exception=False,
            )
        ):
            logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 输入后已直接展示搜索结果或提示，跳过确认搜索点击")
            return
        self.click(_AddFriendLocator.TV_SEARCH_KEY_MARK)

    # 添加朋友 - 判断确认搜索项是否可见
    def is_confirm_search_visible(self, timeout: int = 1) -> bool:
        """添加朋友 - 判断确认搜索项是否可见"""
        logger.info(f"{LogIcon.FIND} 检查确认搜索项是否可见 (超时: {timeout}s)")
        visible = self.is_element_exist(_AddFriendLocator.TV_SEARCH_KEY_MARK, timeout=timeout, raise_exception=False)
        if visible:
            logger.info(f"{LogIcon.SUCCESS} 添加朋友页 - 确认搜索项可见")
        else:
            logger.warning(f"{LogIcon.WARN} 添加朋友页 - 确认搜索项不可见")
        return visible
    
    # 添加朋友 - 获取搜索结果昵称 item
    def get_search_result_item(self, raise_exception: bool = True) -> WebElement | None:
        """ 添加朋友 - 获取搜索结果item """
        logger.info(f"{LogIcon.FIND} 获取搜索结果item")
        # iOS 搜索结果行内昵称被整行透明 Button 覆盖，WDA 标记 visible=false，需走 presence 查找
        cond = "presence" if self._platform_name == "ios" else "visibility"
        item = self.find_element(
            _AddFriendLocator.RESULT_ITEM_TV_NAME,
            condition=cond,
            timeout=2,
            raise_exception=raise_exception,
        )
        if item:
            logger.info(f"{LogIcon.FIND} 搜索结果item获取成功")
        else:
            logger.warning(f"{LogIcon.WARN} 搜索结果item获取失败")
        return item

    # 添加朋友 - 获取搜索结果item中的昵称
    def get_search_result_item_name(self) -> str:
        """ 添加朋友 - 获取搜索结果item中的昵称 """
        logger.info(f"{LogIcon.FIND} 获取搜索结果item中的昵称")
        item = self.get_search_result_item()
        if item:
            name = self.read_element_attr(item, "text")
            if name:
                logger.info(f"{LogIcon.FIND} 搜索结果item中的昵称: {name}")
                return name
            else:
                logger.error(f"{LogIcon.FAIL} 搜索结果item中的昵称获取失败")
                return ""
        else:
            logger.error(f"{LogIcon.FAIL} 搜索结果item获取失败")
            return ""
    
    # 添加朋友 - 点击搜索结果item
    def click_search_result_item(self) -> None:
        """ 添加朋友 - 点击搜索结果item """
        logger.info(f"{LogIcon.SETUP} 添加朋友页 - 准备点击搜索结果item")
        if self._platform_name == "ios":
            row_btn = self.find_element(_AddFriendLocator.CL_ITEM, timeout=3, raise_exception=False)
            if row_btn is not None:
                logger.info(f"{LogIcon.SETUP} [ios] 添加朋友页 - 点击搜索结果整行按钮")
                self.click_element(row_btn, desc="添加朋友搜索结果行")
                time.sleep(1)
                return
        item = self.get_search_result_item()
        if item:
            logger.info(f"{LogIcon.SETUP} 添加朋友页 - 点击搜索结果item")
            self.click_element(item, desc="添加朋友搜索结果项")
        else:
            logger.error(f"{LogIcon.FAIL} 搜索结果item获取失败，无法点击")
        time.sleep(1)
    
    # 添加朋友 - 输入备注
    def input_remark(self, remark: str) -> None:
        """ 添加朋友 - 输入备注 """
        logger.info(f"{LogIcon.ACTION} 添加朋友页 - 输入备注: {remark}")
        self.send_keys(_AddFriendLocator.INPUT_REMARK, remark)

    # 添加朋友 - 发送申请
    def click_send_apply(self, remark: str) -> None:
        """ 添加朋友 - 发送申请 """
        logger.info(f"{LogIcon.SETUP} 添加朋友页 - 发送申请 (备注: {remark})")
        self.input_remark(remark)
        self.click_finish()

    # 添加朋友 - 获取搜索结果item中的消息
    def get_search_result_item_message(self) -> str:
        """ 添加朋友 - 获取搜索结果item中的消息 """
        logger.info(f"{LogIcon.FIND} 获取搜索结果item中的消息")
        message = self.get_attribute(_AddFriendLocator.RESULT_ITEM_TV_MESSAGE, "text")
        if message:
            logger.info(f"{LogIcon.FIND} 搜索结果item中的消息: {message}")
        else:
            logger.warning(f"{LogIcon.WARN} 搜索结果item中的消息获取失败")
        return message or ""

    # =================================================================================
    # 发送好友验证页面
    # =================================================================================
    # 添加朋友 - 等待发送朋友验证页面出现
    def wait_for_send_friend_verify_page(self, timeout: int = 10) -> bool:
        """ 添加朋友 - 等待发送朋友验证页面出现 """
        logger.info(f"{LogIcon.WAIT} 等待发送朋友验证页面出现 (超时: {timeout}s)")
        isExit = self.wait_for_element_text(
            _AddFriendLocator.TOP_TV_TITLE,
            expected_text=("朋友验证", "申请添加朋友"),
            timeout=timeout,
            raise_exception=False,
        )
        if isExit:
            logger.info(f"{LogIcon.WAIT} 等待发送朋友验证页面成功")
        else:
            logger.error(f"{LogIcon.FAIL} 未能成功进入发送朋友验证页面")
        return isExit

    # =================================================================================
    # 顶部导航功能 (二维码、扫一扫)
    # =================================================================================
    def click_title_qrcode(self) -> None:
        """添加朋友页 - 点击顶部二维码图标"""
        logger.info(f"{LogIcon.SETUP} 点击顶部二维码图标")
        self.click(_AddFriendLocator.IV_TITLE_QRCODE)

    def click_title_scan(self) -> None:
        """添加朋友页 - 点击顶部扫一扫图标"""
        logger.info(f"{LogIcon.SETUP} 点击顶部扫一扫图标")
        self.click(_AddFriendLocator.IV_TITLE_SCAN)

