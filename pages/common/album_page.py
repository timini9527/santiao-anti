import random
import time
from typing import List, Tuple
from selenium.webdriver.remote.webelement import WebElement
from common.base_page import BasePage
from core.logger_utils import logger, LogIcon
from locators.common.album_locator import CommonAlbumLocator


class CommonAlbumPage(BasePage):
    """系统相册与图片/视频选择的通用页面操作类 (可用于个人头像、群头像、聊天发图、发朋友圈等)"""

    def _order_album_elements(self, elems: List[WebElement]) -> List[WebElement]:
        """统一三端相册媒体顺序为从新到旧（iOS 相册默认滚在底部、最新在最下，需倒序对齐 Android/鸿蒙）。"""
        if not elems:
            return []
        return list(reversed(elems)) if self._platform_name == "ios" else elems

    def _get_album_next_page_swipe_type(self) -> str:
        """获取相册向更早媒体翻页的手势方向（iOS 从底部向上翻需下滑 down，Android/鸿蒙需上滑 up）。"""
        return "down" if self._platform_name == "ios" else "up"

    # 相册-获取当前屏幕显示的所有相册照片/视频缩略图元素列表
    def get_album_images(self) -> List[WebElement]:
        """
        获取当前屏幕显示的所有相册照片/视频缩略图元素列表
        Returns:
            List[WebElement]: 图片元素列表
        """
        images = self.find_elements(CommonAlbumLocator.PHOTO_ITEM, timeout=3, expect_missing=True)
        logger.info(f"{LogIcon.CAMERA} [CommonAlbumPage] 获取到相册图片数量: {len(images)}")
        return self._order_album_elements(images)

    # 相册-获取当前已选中的图片数量
    def get_selected_count(self) -> int:
        """
        获取当前已选中的图片数量
        Returns:
            int: 选中的数量
        """
        count_elem = self.find_element(
            CommonAlbumLocator.PHOTO_SELECTED_COUNT_TEXT,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if count_elem is not None:
            text = self.read_element_attr(count_elem, "text")
            try:
                count = int(text)
                logger.info(f"{LogIcon.FIND} [CommonAlbumPage] 当前已选图片数量: {count}")
                return count
            except ValueError:
                pass
        return 0

    # 相册-按照索引直接点击选择相册中的某张图片（点击图片本身会进入大图预览或裁剪）
    def click_album_image_by_index(self, index: int = 0) -> None:
        """
        按照索引直接点击选择相册中的某张图片（点击图片本身会进入大图预览或裁剪）
        Args:
            index: 图片索引，0 为第一张
        """
        logger.info(f"{LogIcon.CAMERA} [CommonAlbumPage] 准备点击相册中的第 {index + 1} 张图片")
        images = self.get_album_images()
        if not images:
            raise RuntimeError("❌ [CommonAlbumPage] 未能在相册中获取到任何图片元素！")
        if abs(index) >= len(images):
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 索引 {index} 溢出，降级点击第一张图片")
            index = 0
        logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行点击相册第 {index + 1} 张图片")
        self.click_element(images[index], desc=f"相册第 {index + 1} 张图片")
        time.sleep(1)

    # 相册-按照索引点击勾选按钮（即数字圈，用于多图选择发送）
    def click_photo_checkbox_by_index(self, index: int = 0) -> None:
        """
        按照索引点击勾选按钮（即数字圈，用于多图选择发送）
        Args:
            index: 图片索引，0 为第一张
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 准备勾选相册中的第 {index + 1} 张图片")
        locator = CommonAlbumLocator.PHOTO_CHECK_BUTTON
        if self.is_element_exist(CommonAlbumLocator.PHOTO_CHECK_BUTTON_CONTAINER, timeout=1):
            locator = CommonAlbumLocator.PHOTO_CHECK_BUTTON_CONTAINER
            
        check_btns = self._order_album_elements(
            self.find_elements(locator, timeout=2, expect_missing=True)
        )
        if not check_btns:
            raise RuntimeError("❌ [CommonAlbumPage] 未能在相册中找到任何勾选数字圈！")
            
        if abs(index) >= len(check_btns):
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 勾选索引 {index} 溢出，降级勾选第一张")
            index = 0
        logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行勾选相册第 {index + 1} 张图片")
        self.click_element(check_btns[index], desc=f"相册第 {index + 1} 张图片勾选圈")
        time.sleep(0.5)

    # 相册-使用策略模式在相册中选取并点击图片
    def select_image_by_strategy(self, strategy: str = "first") -> None:
        """
        使用策略模式在相册中选取并点击图片
        Args:
            strategy: "first" (第一张) / "second" (第二张) / "random" (随机) / "current_last" (当前屏最后一张) / "absolute_last" (滑动到底部最后一张)
        """
        logger.info(f"{LogIcon.CAMERA} [CommonAlbumPage] 准备选取相册图片，选图策略为: [{strategy}]")
        
        if strategy == "absolute_last":
            self.swipe_page_quickly(slid_type=self._get_album_next_page_swipe_type(), max_swipes=5)
            time.sleep(0.5)

        images = self.get_album_images()
        if not images:
            raise RuntimeError("❌ [CommonAlbumPage] 选图失败，相册中没有可点击的图片！")

        if strategy == "first":
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击第 1 张图片")
            self.click_element(images[0], desc="相册第 1 张图片")
        elif strategy == "second":
            if len(images) < 2:
                logger.warning(f"{LogIcon.WARN} 相册图片不足 2 张，降级点击第 1 张")
                self.click_element(images[0], desc="相册第 1 张图片")
            else:
                logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击第 2 张图片")
                self.click_element(images[1], desc="相册第 2 张图片")
        elif strategy == "random":
            target = random.choice(images)
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 随机点击图片")
            self.click_element(target, desc="相册随机图片")
        elif strategy in ["current_last", "absolute_last"]:
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击最后一张图片 (策略: {strategy})")
            self.click_element(images[-1], desc="相册最后一张图片")
        else:
            raise ValueError(f"❌ [CommonAlbumPage] 未知的选图策略: {strategy}")
        
        time.sleep(1)

    # 相册-控制是否勾选“原图”发送
    def toggle_original_image(self, status: bool = True) -> None:
        """
        控制是否勾选“原图”发送
        Args:
            status: True 表示勾选，False 表示取消勾选
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 准备切换“原图”状态为: {status}")
        original_elem = self.find_element(
            CommonAlbumLocator.PHOTO_ORIGINAL_TEXT,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if original_elem is None:
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 当前页面不存在“原图”勾选控件，跳过设置")
            return

        current_status = str(self.read_element_attr(original_elem, "checked")).lower() == 'true'
        if current_status != status:
            logger.info(f"{LogIcon.ACTION} [CommonAlbumPage] 执行切换“原图”勾选状态为: {status}")
            self.click_element(original_elem, desc="相册原图勾选控件")
        else:
            logger.info(f"{LogIcon.ACTION} [CommonAlbumPage] “原图”状态已为 {status}，无需重复点击")
        time.sleep(0.5)

    # 相册-点击右下角“发送/完成”按钮提交选择
    def click_send_or_complete(self) -> None:
        """ 点击右下角“发送/完成”按钮提交选择 """
        logger.info(f"{LogIcon.SUCCESS} 💾 [CommonAlbumPage] 点击【发送/完成】按钮")
        send_elem = self.find_element(
            CommonAlbumLocator.PHOTO_SEND_TEXT,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if send_elem is None:
            send_elem = self.find_element(
                CommonAlbumLocator.PHOTO_SEND_CONTAINER,
                timeout=1,
                raise_exception=False,
                expect_missing=True,
            )

        if send_elem is not None:
            self.click_element(send_elem, desc="相册发送/完成按钮")
        else:
            raise RuntimeError("❌ [CommonAlbumPage] 未找到【发送/完成】按钮")
        time.sleep(1)

    # 相册-点击左下角预览
    def click_preview_button(self) -> None:
        """ 点击左下角“预览”进入预览页 """
        logger.info(f"{LogIcon.FIND} [CommonAlbumPage] 点击左下角【预览】")
        self.click(CommonAlbumLocator.PHOTO_PREVIEW_TEXT, timeout=2)
        time.sleep(1)

    # 相册-执行图片裁剪确认或保存图片
    def confirm_crop_action(self) -> None:
        """ 执行图片裁剪确认或保存图片 """
        logger.info(f"{LogIcon.ACTION} ✂️ [CommonAlbumPage] 确认图片裁剪或保存图片")
        
        # 1. 优先尝试点击右上角完成/操作按钮 (FB_ACTION)
        action_btn = self.find_element(
            CommonAlbumLocator.TOP_IV_ACTION_BTN,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if action_btn is not None:
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击右上角完成/操作按钮")
            self.click_element(action_btn, desc="右上角完成/操作按钮")
        else:
            # 2. 兜底尝试点击系统或第三方裁剪库的确认按钮（定位器已收口至 CommonAlbumLocator）
            confirm_btn = self.find_element(
                CommonAlbumLocator.SYSTEM_CROP_CONFIRM_BTN,
                timeout=2,
                raise_exception=False,
                expect_missing=True,
            )
            if confirm_btn is not None:
                logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击系统裁剪确认按钮")
                self.click_element(confirm_btn, desc="系统裁剪确认按钮")
            else:
                logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 未检测到明显的裁剪确认或保存按钮，跳过直接进行下一步")
        time.sleep(1)

    # 相册-取消图片裁剪操作
    def cancel_crop_action(self) -> None:
        """ 取消图片裁剪操作 """
        logger.info(f"{LogIcon.ACTION} [CommonAlbumPage] 准备取消图片裁剪")
        cancel_btn = self.find_element(
            CommonAlbumLocator.SYSTEM_CROP_CANCEL_BTN,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if cancel_btn is not None:
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击裁剪取消按钮")
            self.click_element(cancel_btn, desc="裁剪取消按钮")
        else:
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 未找到取消按钮，执行物理 Back 返回")
            self.back()
        time.sleep(1)

    # 相册-在相册图片选择界面点击取消返回
    def click_album_cancel(self) -> None:
        """ 在相册图片选择界面点击取消返回 """
        logger.info(f"{LogIcon.ACTION} [CommonAlbumPage] 点击取消/返回退出相册选择")
        back_btn = self.find_element(
            CommonAlbumLocator.TOP_BACK_BUTTON,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if back_btn is not None:
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击左上角返回按钮")
            self.click_element(back_btn, desc="相册左上角返回按钮")
        else:
            common_back = self.find_element(
                CommonAlbumLocator.TOP_IV_BACK_BTN,
                timeout=2,
                raise_exception=False,
                expect_missing=True,
            )
            if common_back is not None:
                logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击通用返回按钮")
                self.click_element(common_back, desc="相册通用返回按钮")
            else:
                logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行物理 Back 返回")
                self.back()
        time.sleep(1)

    # 相册-处理超过张数限制（例如选择超过10张）的弹窗警告
    def handle_overlimit_dialog(self) -> Tuple[bool, str]:
        """
        处理超过张数限制（例如选择超过10张）的弹窗警告
        Returns:
            Tuple[bool, str]: (是否成功拦截并点击确认, 弹窗提示信息)
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 检测是否存在限额弹窗警告")
        content_elem = self.find_element(
            CommonAlbumLocator.TV_CONTENT,
            timeout=2,
            raise_exception=False,
            expect_missing=True,
        )
        if content_elem is not None:
            msg = self.read_element_attr(content_elem, "text")
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 检测到限额弹窗警告: '{msg}'")
            logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 点击限额弹窗确认按钮")
            self.click(CommonAlbumLocator.DIALOG_CONFIRM_BTN)
            return True, msg
        return False, ""

    # ==================================================================================================================
    # 定向过滤媒体选择优化方法
    # ==================================================================================================================
    # 相册-仅获取相册中的纯图片元素列表
    def get_album_only_images(self) -> List[WebElement]:
        """ 仅获取相册中的纯图片元素列表 """
        # iOS 侧该 XPath 末端已强制 @visible='true'，走 presence 避免逐格补发 N 次 GET /displayed
        cond = "presence" if self._platform_name == "ios" else "visibility"
        images = self.find_elements(
            CommonAlbumLocator.PHOTO_ONLY_IMAGE_ITEM, condition=cond, timeout=3, expect_missing=True
        )
        logger.info(f"{LogIcon.CAMERA} [CommonAlbumPage] 获取到仅图片元素数量: {len(images)}")
        return self._order_album_elements(images)

    # 相册-仅获取相册中的视频元素列表
    def get_album_only_videos(self) -> List[WebElement]:
        """ 仅获取相册中的视频元素列表 """
        videos = self.find_elements(CommonAlbumLocator.PHOTO_ONLY_VIDEO_ITEM, timeout=3, expect_missing=True)
        logger.info(f"{LogIcon.FIND} 🎥 [CommonAlbumPage] 获取到仅视频元素数量: {len(videos)}")
        return self._order_album_elements(videos)

    # 相册-仅勾选纯图片按钮
    def click_only_photo_checkbox_by_index(self, index: int = 0, max_swipes: int = 5) -> None:
        """
        按照索引仅勾选纯图片按钮 (支持首屏无纯图片时自动滑动翻页检索)
        Args:
            index: 纯图片索引，0 为第一张
            max_swipes: 首屏未找到时最大滑动查找屏数，默认 5 屏
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 准备勾选纯图片第 {index + 1} 张 (最大滑动探测: {max_swipes} 屏)")
        cond = "presence" if self._platform_name == "ios" else "visibility"
        swipe_dir = self._get_album_next_page_swipe_type()
        check_btns = self._order_album_elements(
            self.find_elements(
                CommonAlbumLocator.PHOTO_CHECK_BUTTON_NOT_MEDIA, condition=cond, timeout=2, expect_missing=True
            )
        )

        swipe_count = 0
        while not check_btns and swipe_count < max_swipes:
            swipe_count += 1
            logger.info(f"{LogIcon.ACTION} [CommonAlbumPage] 当前页面未检测到纯图片，执行翻页检索 (方向={swipe_dir}, 第 {swipe_count}/{max_swipes} 屏)...")
            self.swipe_page(slid_type=swipe_dir, duration=600, times=1, toptime=50)
            time.sleep(0.5)
            check_btns = self._order_album_elements(
                self.find_elements(
                    CommonAlbumLocator.PHOTO_CHECK_BUTTON_NOT_MEDIA, condition=cond, timeout=2, expect_missing=True
                )
            )
            if check_btns:
                logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 滑动后成功检测到 {len(check_btns)} 个纯图片资源！")
                break

        if not check_btns:
            raise RuntimeError(f"❌ [CommonAlbumPage] 检索 {max_swipes} 屏后，相册中仍未找到任何纯图片资源！")

        if abs(index) >= len(check_btns):
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 勾选仅图片索引 {index} 溢出 (当前可见 {len(check_btns)} 个)，降级勾选第一张")
            index = 0
        logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行勾选第 {index + 1} 张纯图片")
        self.click_element(check_btns[index], desc=f"纯图片第 {index + 1} 张勾选圈")
        time.sleep(0.1)

    # 相册-仅勾选视频按钮
    def click_only_video_checkbox_by_index(self, index: int = 0, max_swipes: int = 6) -> None:
        """
        按照索引仅勾选视频按钮 (支持当前页无视频时自动滑动翻页检索)
        Args:
            index: 视频索引，0 为第一个
            max_swipes: 当前页面未找到视频时，最大滑动检索屏数 (默认 6 屏)
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 准备勾选视频第 {index + 1} 个 (最大滑动探测: {max_swipes} 屏)")
        cond = "presence" if self._platform_name == "ios" else "visibility"
        swipe_dir = self._get_album_next_page_swipe_type()
        check_btns = self._order_album_elements(
            self.find_elements(
                CommonAlbumLocator.PHOTO_CHECK_BUTTON_VIDEO, condition=cond, timeout=2, expect_missing=True
            )
        )

        swipe_count = 0
        while not check_btns and swipe_count < max_swipes:
            swipe_count += 1
            logger.info(f"{LogIcon.ACTION} [CommonAlbumPage] 当前页面未检测到视频，执行翻页检索 (方向={swipe_dir}, 第 {swipe_count}/{max_swipes} 屏)...")
            self.swipe_page(slid_type=swipe_dir, duration=600, times=1, toptime=50)
            time.sleep(0.5)
            check_btns = self._order_album_elements(
                self.find_elements(
                    CommonAlbumLocator.PHOTO_CHECK_BUTTON_VIDEO, condition=cond, timeout=2, expect_missing=True
                )
            )
            if check_btns:
                logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 滑动翻页后成功检测到 {len(check_btns)} 个视频资源！")
                break

        if not check_btns:
            raise RuntimeError(f"❌ [CommonAlbumPage] 连续检索 {max_swipes} 屏后，相册中仍未找到任何视频资源！请确保设备相册中预置了视频文件。")

        if abs(index) >= len(check_btns):
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 勾选仅视频索引 {index} 溢出 (当前可见 {len(check_btns)} 个)，降级勾选第 1 个视频")
            index = 0
        logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行勾选第 {index + 1} 个视频")
        self.click_element(check_btns[index], desc=f"视频第 {index + 1} 个勾选圈")
        time.sleep(0.1)

    # 相册-勾选不含视频的媒体勾选圈
    def click_photo_checkbox_not_video_by_index(self, index: int = 0) -> None:
        """
        按照索引勾选非视频（包含图片、长图、webp、gif等）的媒体勾选圈
        Args:
            index: 非视频元素索引
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 准备勾选非视频媒体第 {index + 1} 个")
        cond = "presence" if self._platform_name == "ios" else "visibility"
        check_btns = self._order_album_elements(
            self.find_elements(
                CommonAlbumLocator.PHOTO_CHECK_BUTTON_NOT_VIDEO, condition=cond, timeout=3, expect_missing=True
            )
        )
        if not check_btns:
            raise RuntimeError("❌ [CommonAlbumPage] 未能在相册中找到任何非视频媒体勾选圈！")
            
        if abs(index) >= len(check_btns):
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 勾选非视频索引 {index} 溢出，降级勾选第一个")
            index = 0
        logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行勾选第 {index + 1} 个非视频媒体")
        self.click_element(check_btns[index], desc=f"非视频媒体第 {index + 1} 个勾选圈")
        time.sleep(0.5)

    # 相册-仅勾选长图、webp、gif等勾选圈
    def click_photo_checkbox_long_webp_gif_by_index(self, index: int = 0) -> None:
        """
        按照索引勾选长图、webp、gif等非普通图片的勾选圈
        Args:
            index: 长图/WebP/GIF元素索引
        """
        logger.info(f"{LogIcon.SETUP} [CommonAlbumPage] 准备勾选长图/WebP/GIF媒体第 {index + 1} 个")
        check_btns = self._order_album_elements(
            self.find_elements(CommonAlbumLocator.PHOTO_CHECK_BUTTON_LONG_WEBP_GIF, timeout=3, expect_missing=True)
        )
        if not check_btns:
            raise RuntimeError("❌ [CommonAlbumPage] 未能在相册中找到任何长图/WebP/GIF等特定勾选圈！")
            
        if abs(index) >= len(check_btns):
            logger.warning(f"{LogIcon.WARN} [CommonAlbumPage] 勾选长图/WebP/GIF索引 {index} 溢出，降级勾选第一个")
            index = 0
        logger.info(f"{LogIcon.SUCCESS} [CommonAlbumPage] 执行勾选第 {index + 1} 个长图/WebP/GIF媒体")
        self.click_element(check_btns[index], desc=f"长图/WebP/GIF第 {index + 1} 个勾选圈")
        time.sleep(0.5)
