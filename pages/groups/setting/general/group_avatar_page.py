from selenium.webdriver.remote.webelement import WebElement
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from common.toast_enums import ToastMsg
from core.logger_utils import logger, LogIcon
from locators.common.common_locator import CommonLocator
from locators.groups.setting.general.group_avatar_locator import _GroupAvatarLocator
from locators.groups.setting.general.group_setting_locator import _GroupSettingLocator
from pages.groups.setting.general.group_setting_page import GroupSettingPage
from utils.cv_recognition.screenshot_utils import ScreenshotUtils


class GroupAvatarPage(GroupSettingPage):
    """群头像设置与修改页面操作类"""
    
    # 群头像-等待群头像页面加载完成
    def wait_group_avatar_page_load(self, timeout: int = 5) -> bool:
        """   群头像-等待群头像页面加载完成   """
        logger.info(f"{LogIcon.WAIT} 等待群头像页面加载完成 (超时: {timeout}s)")
        state = self.is_element_exist(_GroupAvatarLocator.GROUP_HEADER, timeout=timeout)
        if state:
            logger.info(f"{LogIcon.SUCCESS} 群头像页面加载完成")
        else:
            logger.warning(f"{LogIcon.WARN} 群头像页面加载超时")
        return state

    # 群头像-点击左上角返回键
    def click_back_to_group_setting(self) -> None:
        """   群头像-点击左上角返回键   """
        logger.info(f"{LogIcon.ACTION} 返回到群设置页面")
        self.click(_GroupAvatarLocator.TOP_IV_BACK_BTN)

    # 群头像-点击相册内部左上角返回按钮
    def click_back_to_group_avatar_page(self) -> None:
        """   群头像-点击相册内部左上角返回按钮   """
        logger.info(f"{LogIcon.ACTION} 返回到群头像页面")
        self.click(_GroupAvatarLocator.TOP_IV_BACK_BTN)

    # 群头像-点击右上角“完成”按钮（确认）
    def click_confirm_change_group_avatar(self) -> None:
        """   群头像-点击右上角“完成”按钮，确认修改群头像   """
        logger.info(f"{LogIcon.SUCCESS} 点击右上角【完成】确认群头像修改")
        self.click(_GroupAvatarLocator.TOP_IV_ACTION_BTN, timeout=2)

    # 群头像-获取当前群头像的图片哈希值
    def get_group_avatar_hash(self) -> str:
        """
        获取当前群头像的图片哈希值（用于断言修改前后头像是否发生了物理改变）
        Returns:
            str: 图像的 dhash 哈希值，若未找到则返回空字符串
        """
        logger.info(f"{LogIcon.CAMERA} 开始获取群头像元素的 dhash 哈希值")
        avatar_ele = self.find_element(_GroupAvatarLocator.GROUP_HEADER, timeout=2)
        if not avatar_ele:
            logger.warning(f"{LogIcon.WARN} 未能在页面中找到群头像 ImageView")
            return ""
        try:
            img_hash = ScreenshotUtils.dhash_auto(element=avatar_ele)
            logger.info(f"{LogIcon.SUCCESS} 成功获取群头像 hash: {img_hash}")
            return img_hash
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 获取群头像 hash 出现异常: {e}")
            return ""

    # 群头像-等待选择面板弹窗
    def wait_for_album_dialog(self, timeout: int = 5) -> bool:
        """   群头像-等待选择面板弹窗   """
        logger.info(f"{LogIcon.WAIT} 等待选择面板弹窗 (超时: {timeout}s)")
        state = self.is_element_exist(_GroupAvatarLocator.DESIGN_BOTTOM_SHEET, timeout=timeout)
        if state:
            logger.info(f"{LogIcon.SUCCESS} 选择面板弹窗加载完成")
        else:
            logger.warning(f"{LogIcon.WARN} 选择面板弹窗加载超时")
        return state

    # 群头像-点击拍照
    def click_group_avatar_take_photo(self) -> None:
        """   群头像-点击拍照   """
        logger.info(f"{LogIcon.CAMERA} 点击拍照")
        self.click(_GroupAvatarLocator.ACTION_TAKE_PHOTO)

    # 群头像-点击从相册选择
    def click_group_avatar_pick_gallery(self) -> None:
        """   群头像-点击从相册选择   """
        logger.info(f"{LogIcon.ACTION} 🖼️ [Action-GroupAvatarPage] 点击从相册选择")
        self.click(_GroupAvatarLocator.ACTION_PICK_GALLERY)

    # 群头像-点击保存图片
    def click_group_avatar_save_image(self) -> None:
        """   群头像-点击保存图片   """
        logger.info(f"{LogIcon.ACTION} 💾 [Action-GroupAvatarPage] 点击保存图片")
        self.click(_GroupAvatarLocator.ACTION_SAVE_IMAGE)

    # 群头像-点击取消
    def click_group_avatar_cancel(self) -> None:
        """   群头像-点击取消   """
        logger.info(f"{LogIcon.FAIL} 点击取消")
        self.click(_GroupAvatarLocator.DIALOG_CANCEL_BTN)

    # 群头像-等待相册选择面板加载完成
    def wait_album_panel_load(self, timeout: int = 5) -> bool:
        """   群头像-等待相册选择面板加载完成   """
        logger.info(f"{LogIcon.WAIT} 等待相册选择面板加载完成 (超时: {timeout}s)")
        state = self.is_element_exist(_GroupAvatarLocator.RECYCLER, timeout=timeout)
        if state:
            logger.info(f"{LogIcon.SUCCESS} 相册选择面板加载完成")
        else:
            logger.warning(f"{LogIcon.WARN} 相册选择面板加载超时")
        return state

    # 群头像-获取相册页面Item
    def get_album_page_item(self, timeout: int = 5) -> list[WebElement]:
        """   群头像-获取相册页面Item   """
        logger.info(f"{LogIcon.WAIT} 🖼️ [Action-GroupAvatarPage] 获取相册页面Item (超时: {timeout}s)")
        # iOS PHOTO_ITEM 定位器已内置 visible == 1，走 presence 避免对 30+ 缩略图逐个发起 /displayed RPC
        condition = "presence" if self._platform_name == "ios" else "visibility"
        elements = self.find_elements(_GroupAvatarLocator.IMAGE_PICTURE, timeout=timeout, condition=condition)
        if not elements:
            logger.warning(f"{LogIcon.WARN} 未获取到任何相册页面Item")
            return []
        logger.info(f"{LogIcon.SUCCESS} 成功获取 {len(elements)} 个相册页面Item")
        return elements

    # 群头像-选择相册-点击第一张图片
    def click_album_image_by_index(self, index: int = 0) -> None:
        """
        群头像-选择相册-点击第 index 张图片，默认最新第 1 张：
        - iOS 相册按时间自上而下排布（最新照片在底部），index=0 走末尾单节点直达通道免去全量列表拉取；
          其他索引自动过滤被导航栏遮挡的首行并倒序对齐最新优先口径；
        - iOS 点击缩略图后会进入预览确认页，自动点击右下角【完成】按钮提交。
        """
        logger.info(f"{LogIcon.ACTION} 🖼️ [Action-GroupAvatarPage] 点击相册第 {index + 1} 张图片")
        target_el: WebElement | None = None
        if self._platform_name == "ios" and index == 0:
            target_el = self.find_element(
                _GroupAvatarLocator.LATEST_IMAGE_PICTURE,
                condition="presence",
                timeout=5,
                raise_exception=False,
            )
        if target_el is None:
            elements = self.get_album_page_item()
            if not elements:
                logger.warning(f"{LogIcon.WARN} 未获取到任何相册页面Item")
                return
            if self._platform_name == "ios":
                # iOS TZImagePicker 首行缩略图上半截会延伸至半透明 NavigationBar (y<=101) 下方，中心点落入“返回”按钮热区
                safe_elements: list[WebElement] = []
                for el in elements:
                    rect = self.get_element_rect(el)
                    if not rect:
                        continue
                    center_y = float(rect.get("y", 0) or 0) + float(rect.get("height", 0) or 0) / 2.0
                    if center_y > 105.0:
                        safe_elements.append(el)
                if safe_elements:
                    elements = safe_elements
                # iOS 相册为自上而下按时间递增（最新图片在底部），反转列表使 index=0 统一指向最新第 1 张图
                elements = list(reversed(elements))
            if index >= len(elements) or index < -len(elements):
                logger.warning(f"{LogIcon.WARN} 索引越界，当前共 {len(elements)} 张图片，请求索引 {index}")
                return
            target_el = elements[index]
        self.click_element(target_el, desc=f"群头像相册图片 #{index}")
        if self._platform_name == "ios":
            done_btn = self.find_element(
                _GroupAvatarLocator.PREVIEW_CONFIRM_BTN,
                timeout=3,
                raise_exception=False,
                expect_missing=True,
            )
            if done_btn is not None:
                self.click_element(done_btn, desc="群头像预览页【完成】按钮")

    # 群头像-跨端校验头像更新提示并等待上传完成
    def verify_avatar_update_feedback(self, timeout: float = 5.0) -> bool:
        """
        跨端校验群头像更新反馈提示：
        - Android / 鸿蒙：严格校验弹出【头像更新成功】Toast；
        - iOS：仅弹【上传中】加载提示且无成功提示，走纯原生快查（跳过耗时 OCR 兜底）：
          捕获到【上传中】后自动等待其消失再返回 True；若极速上传已消失亦安全放行交由后续头像哈希对比兜底。
        """
        if self._platform_name == "ios":
            uploading_text = ToastMsg.AVATAR_UPDATE_SUCCESS.for_platform("ios")
            uploading_locator = CommonLocator.get_dynamic_toast_msg(uploading_text)
            if self.is_element_exist(uploading_locator, timeout=min(timeout, 0.8), condition="presence"):
                self.wait_until_element_disappear(uploading_locator, timeout=max(timeout, 10.0))
            else:
                logger.info(f"{LogIcon.WAIT} [ios] 未捕获到瞬时【{uploading_text}】提示（可能已上传完成），交由后续头像哈希对比校验")
            return True
        return self.verify_toast_exist(ToastMsg.AVATAR_UPDATE_SUCCESS, timeout=timeout)

    # 群头像-安全重置群头像（供测试后置清理调用）
    def reset_group_avatar_safely(self, index: int = -1) -> bool:
        """
        安全重置群头像：
        - 自动判断当前是否位于【群头像】大图预览页；若停留在群详情页则先点击群头像进入后再重置；
        - 仅吞掉页面清理阶段的常规 UI 异常，致命驱动/Session 异常继续向上抛出。
        """
        try:
            if not self.is_element_exist(_GroupAvatarLocator.GROUP_HEADER, timeout=2):
                if self.is_element_exist(_GroupSettingLocator.TOP_GROUP_CODE, timeout=2):
                    self.click_group_avatar()
                    if not self.wait_group_avatar_page_load(timeout=5):
                        logger.warning(f"{LogIcon.WARN} 重置群头像前未能进入群头像页，跳过清理")
                        return False
                else:
                    logger.warning(f"{LogIcon.WARN} 当前既不在群头像页也不在群详情页，跳过头像重置")
                    return False
            self.click_confirm_change_group_avatar()
            if not self.wait_for_album_dialog(timeout=5):
                logger.warning(f"{LogIcon.WARN} 重置群头像时未能弹出底部选择面板")
                return False
            self.click_group_avatar_pick_gallery()
            if not self.wait_album_panel_load(timeout=5):
                logger.warning(f"{LogIcon.WARN} 重置群头像时相册选择面板加载超时")
                return False
            self.click_album_image_by_index(index=index)
            self.verify_avatar_update_feedback(timeout=5.0)
            return self.wait_group_avatar_page_load(timeout=5)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 安全重置群头像失败（不影响主流程断言）: {e}")
            return False

    # 群头像-拍照内部
    def wait_capture_page_load(self, timeout: int = 5) -> bool:
        """   群头像-拍照内部-等待拍照页面加载完成   """
        logger.info(f"{LogIcon.WAIT} 等待拍照页面加载完成 (超时: {timeout}s)")
        state = self.is_element_exist(_GroupAvatarLocator.BTN_CAPTURE, timeout=timeout)
        if state:
            logger.info(f"{LogIcon.SUCCESS} 拍照页面加载完成")
        else:
            logger.warning(f"{LogIcon.WARN} 拍照页面加载超时")
        return state

    # 群头像-拍照内部-点击拍照按钮
    def click_capture_photo(self) -> None:
        """   群头像-拍照内部-点击拍照按钮   """
        logger.info(f"{LogIcon.CAMERA} 点击拍照按钮")
        self.click(_GroupAvatarLocator.BTN_CAPTURE)
    
    # 群头像-拍照内部-点击确认按钮
    def click_confirm(self) -> None:
        """   群头像-拍照内部-点击确认按钮   """
        logger.info(f"{LogIcon.SUCCESS} 点击确认按钮")
        self.click(_GroupAvatarLocator.IV_CONFIRM)
    
    # 群头像-拍照内部-点击取消按钮
    def click_cancel(self) -> None:
        """   群头像-拍照内部-点击取消按钮   """
        logger.info(f"{LogIcon.FAIL} 点击取消按钮")
        self.click(_GroupAvatarLocator.IV_CANCEL)

    # 群头像-拍照内部-点击切换镜头按钮
    def click_camera_switch(self) -> None:
        """   群头像-拍照内部-点击切换镜头按钮   """
        logger.info(f"{LogIcon.ACTION} 点击切换镜头按钮")
        self.click(_GroupAvatarLocator.IV_CAMERA_SWITCH)

    # 群头像-拍照内部-点击返回按钮
    def click_capture_back(self) -> None:
        """   群头像-拍照内部-点击返回按钮   """
        logger.info(f"{LogIcon.ACTION} 点击返回按钮")
        self.click(_GroupAvatarLocator.IV_ARROW_DOWN)

