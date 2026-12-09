import time
from typing import Any, Optional
from common.base_page import BasePage, FATAL_DRIVER_EXCEPTIONS
from locators.chat.search.chat_search_locator import ChatSearchLocator
from core.logger_utils import logger, LogIcon
from appium.webdriver.webelement import WebElement
from utils.cv_recognition.screenshot_utils import ScreenshotUtils


class ChatSearchPage(BasePage):
    """聊天记录搜索页面 Object"""

    # 等待搜索框出现，不抛异常，返回boolean值
    def wait_for_search_page_load(self, timeout: int = 10) -> bool:
        """等待搜索页面加载完成"""
        logger.info(f"{LogIcon.WAIT} 等待搜索输入框出现...")
        search_sta = self.is_element_exist(ChatSearchLocator.SEARCH_INPUT, timeout=timeout)
        if search_sta:
            logger.info(f"{LogIcon.WAIT} 搜索输入框已出现")
        else:
            logger.error(f"{LogIcon.FAIL} 搜索页面未加载")
        return search_sta

    # 输入搜索关键字
    def input_search_keyword(self, keyword: str) -> None:
        """输入搜索关键字"""
        logger.info(f"{LogIcon.ACTION} 准备输入搜索关键字: {keyword}...")
        self.send_keys(ChatSearchLocator.SEARCH_INPUT, keyword)
        time.sleep(1.0)  # 等待本地搜索过滤完成
        logger.info(f"{LogIcon.ACTION} 输入搜索关键字完成: {keyword}")

    # 获取搜索结果列表数量
    def get_search_results_count(
        self,
        expect_missing: bool = False,
        timeout: int | float = 2,
    ) -> int:
        """获取搜索结果列表项的数量。

        Args:
            expect_missing: 是否预期无匹配结果；为 True 时未查到结果按正常预期记录日志。
            timeout: 等待结果列表出现的超时时间（秒）。
        """
        logger.info(f"{LogIcon.FIND} 统计搜索匹配结果数量")
        results = self.find_elements(
            ChatSearchLocator.TV_CONTENT,
            timeout=timeout,
            expect_missing=expect_missing,
        )
        if not results:
            if expect_missing:
                logger.info(f"{LogIcon.SUCCESS} 预期无搜索结果，当前匹配结果数为 0")
            else:
                logger.warning(f"{LogIcon.WARN} 未找到任何搜索结果列表项")
            return 0
        logger.info(f"{LogIcon.SUCCESS} 找到 {len(results)} 条搜索结果")
        return len(results)

    # 点击搜索结果项
    def click_search_result_item(self, index: int = 0) -> None:
        """点击指定索引的搜索结果项，跳转回聊天页面"""
        logger.info(f"{LogIcon.ACTION} 点击第 {index + 1} 条搜索结果项以定位消息...")
        results = self.find_elements(ChatSearchLocator.TV_CONTENT, timeout=3)
        if len(results) > index:
            self.click_element(results[index], desc=f"第 {index + 1} 条搜索结果")
            time.sleep(1.0)
        else:
            raise IndexError(f"❌ 搜索结果索引 {index} 超出范围")

    # 点击日期选项
    def click_date_option(self) -> None:
        """点击‘日期’快速分类搜索"""
        logger.info(f"{LogIcon.ACTION} 准备点击‘日期’筛选分类...")
        self.click(ChatSearchLocator.OPTION_DATE)
        logger.info(f"{LogIcon.ACTION} 点击‘日期’筛选分类完成")

    # 点击图片选项
    def click_image_option(self) -> None:
        """点击‘图片’快速分类搜索"""
        logger.info(f"{LogIcon.ACTION} 准备点击‘图片’筛选分类...")
        self.click(ChatSearchLocator.OPTION_IMAGE)
        logger.info(f"{LogIcon.ACTION} 点击‘图片’筛选分类完成")

    # 点击视频选项
    def click_video_option(self) -> None:
        """点击‘视频’快速分类搜索"""
        logger.info(f"{LogIcon.ACTION} 准备点击‘视频’筛选分类...")
        self.click(ChatSearchLocator.OPTION_VIDEO)
        logger.info(f"{LogIcon.ACTION} 点击‘视频’筛选分类完成")
    
    def _wait_for_category_page_load(self, list_locator: Any, page_name: str, timeout: int = 5) -> bool:
        """等待分类检索子页加载完成（同时兼容有数据列表容器与无数据空态提示，避免鸿蒙空态未挂载 Grid/List 时误判失败）"""
        logger.info(f"{LogIcon.WAIT} 等待{page_name}加载...")
        deadline = time.monotonic() + max(timeout, 1)
        while True:
            try:
                if self.find_elements(list_locator, timeout=0.5, raise_exception=False, expect_missing=True):
                    logger.info(f"{LogIcon.SUCCESS} {page_name}加载完成（已渲染列表容器）")
                    return True
                if self.find_elements(
                    ChatSearchLocator.EMPTY_STATE_TEXT,
                    timeout=0.5,
                    raise_exception=False,
                    expect_missing=True,
                ):
                    logger.info(f"{LogIcon.SUCCESS} {page_name}加载完成（当前无数据空态）")
                    return True
            except FATAL_DRIVER_EXCEPTIONS:
                raise
            except Exception:
                pass
            if time.monotonic() >= deadline:
                break
            time.sleep(0.2)
        logger.error(f"{LogIcon.FAIL} {page_name}加载超时或失败")
        return False

    # 等待聊天记录中媒体分类页面加载
    def wait_for_media_page_load(self, timeout: int = 2) -> bool:
        """等待聊天记录中媒体分类页面完全加载完成（兼容有数据与无数据空态）"""
        return self._wait_for_category_page_load(ChatSearchLocator.PICTURE_RV, "媒体分类页面", timeout=timeout)

    # 点击文件选项
    def click_file_option(self) -> None:
        """点击‘文件’快速分类搜索"""
        logger.info(f"{LogIcon.ACTION} 准备点击‘文件’筛选分类...")
        self.click(ChatSearchLocator.OPTION_FILE)
        logger.info(f"{LogIcon.ACTION} 点击‘文件’筛选分类完成")

    # 点击群成员选项
    def click_group_member_option(self) -> None:
        """点击‘群成员’快速分类搜索"""
        logger.info(f"{LogIcon.ACTION} 准备点击‘群成员’筛选分类...")
        self.click(ChatSearchLocator.OPTION_GROUP_MEMBER)
        logger.info(f"{LogIcon.ACTION} 点击‘群成员’筛选分类完成")

    # 等待聊天记录中文件分类页面加载
    def wait_for_file_page_load(self, timeout: int = 10) -> bool:
        """等待聊天记录中文件分类页面完全加载完成（兼容有数据与无数据空态）"""
        return self._wait_for_category_page_load(ChatSearchLocator.BY_FILE_RV, "文件分类页面", timeout=timeout)

    # 获取日期容器
    def get_date_container(self) -> list[WebElement]:
        """获取日期容器"""
        logger.info(f"{LogIcon.FIND} 获取日期容器...")
        day_grid = self.find_elements(ChatSearchLocator.DAY_GRID, timeout=2)
        if not day_grid:
            logger.error(f"{LogIcon.FAIL} 未找到日期容器 - 可能没有与该会话的聊天内容")
            raise Exception("未找到日期容器 - 可能没有与该会话的聊天内容")
        logger.info(f"{LogIcon.SUCCESS} 获取到日期容器, 共 {len(day_grid)} 个")
        return day_grid
    
    # 获取指定年月的标题元素
    def get_month_title_element(self, year_month: str) -> Optional[WebElement]:
        """获取指定年月的标题元素"""
        logger.info(f"{LogIcon.FIND} 获取指定年月的标题元素: {year_month}...")
        locator = ChatSearchLocator.get_month_title_locator(year_month)
        title_element = self.find_element(locator, timeout=2, raise_exception=False)
        if not title_element:
            logger.info(f"{LogIcon.FIND} ℹ️ [Action-Search] 当前页面未显示月份标题: {year_month}")
            return None
        logger.info(f"{LogIcon.SUCCESS} 获取到月份标题元素: {year_month}")
        return title_element

    # 获取指定某天的元素
    def get_calendar_day_element(self, year_month: str, day: str) -> Optional[WebElement]:
        """获取指定某天的元素"""
        logger.info(f"{LogIcon.FIND} 获取指定日期元素: {year_month} - {day}日...")
        locator = ChatSearchLocator.get_calendar_day_locator(year_month, int(day))
        day_element = self.find_element(locator, timeout=1, raise_exception=False)
        if not day_element:
            return None
        logger.info(f"{LogIcon.SUCCESS} 获取到日期元素: {year_month} - {day}日")
        return day_element

    # 判断日历中某天是否为灰色（即无消息状态）
    def is_day_gray(self, element: Optional[WebElement] = None) -> bool:
        """
        判断日历中某天是否呈现为灰色（代表当天无消息记录）
        """
        logger.info(f"{LogIcon.FIND} 检查日历日期是否为灰色...")
        from business_helpers.verify_color import FigmaColorToken
        if not element:
            logger.warning(f"{LogIcon.WARN} 未找到日期元素，无法判断是否为灰色")
            return False
        is_gray = FigmaColorToken.verify_calendar_day_is_gray_figma(element)
        logger.info(f"{LogIcon.FIND} 日期是否为灰色(无消息): {is_gray}")
        return is_gray

    # 点击日历中的指定日期以查看当天聊天消息
    def click_calendar_day(self, element: Optional[WebElement] = None) -> None:
        """点击日历中的指定日期以查看当天聊天消息"""
        if not element:
            logger.warning(f"{LogIcon.WARN} 未找到日期元素，无法点击")
            return
        logger.info(f"{LogIcon.ACTION} 准备点击日历上的日期...")
        self.click_element(element)
        logger.info(f"{LogIcon.ACTION} 点击日历上的日期完成")

    # 获取媒体网格图片或视频的数量
    def get_media_items_count(self) -> int:
        """获取媒体网格图片或视频的数量"""
        logger.info(f"{LogIcon.FIND} 统计分类下媒体/文件项数量")
        try:
            items = self.find_elements(ChatSearchLocator.IV_PIC, timeout=3, raise_exception=False)
            if not items:
                logger.warning(f"{LogIcon.WARN} 未找到任何媒体/文件项")
                return 0
            logger.info(f"{LogIcon.SUCCESS} 找到 {len(items)} 个媒体/文件项")
            return len(items)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            logger.warning(f"{LogIcon.WARN} 统计媒体/文件项数量失败")
            return 0

    # 获取文件网格的数量
    def get_file_items_count(self) -> int:
        """获取文件网格的数量"""
        logger.info(f"{LogIcon.FIND} 统计分类下文件项数量")
        try:
            items = self.find_elements(ChatSearchLocator.FILE_NAME, timeout=3, raise_exception=False)
            if not items:
                logger.warning(f"{LogIcon.WARN} 未找到任何文件项")
                return 0
            logger.info(f"{LogIcon.SUCCESS} 找到 {len(items)} 个文件项")
            return len(items)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            logger.warning(f"{LogIcon.WARN} 统计文件项数量失败")
            return 0

    # 点击分类列表中的媒体项
    def click_media_item(self, index: int = 0) -> Optional[str]:
        """点击分类列表中的媒体项"""
        logger.info(f"{LogIcon.ACTION} 点击第 {index + 1} 个媒体缩略图项...")
        items = self.find_elements(ChatSearchLocator.IV_PIC, timeout=3)
        if not items:
            logger.error(f"{LogIcon.FAIL} 未找到任何媒体项")
            return None
        image_hash = ScreenshotUtils.dhash_auto(element=items[index])
        logger.info(f"{LogIcon.FIND} 🖼️ [Action-Search] 第 {index + 1} 个媒体缩略图的 hash 值: {image_hash}")
        self.click_element(items[index])
        return image_hash

    # 点击分类列表中的文件项
    def click_file_item(self, index: int = 0) -> Optional[str]:
        """点击分类列表中的文件项"""
        logger.info(f"{LogIcon.ACTION} 点击第 {index + 1} 个文件项...")
        items = self.find_elements(ChatSearchLocator.FILE_NAME, timeout=3)
        if not items:
            logger.error(f"{LogIcon.FAIL} 未找到任何文件项")
            return None
        file_name = self.read_element_attr(items[index], 'text')
        logger.info(f"{LogIcon.FIND} 📁 [Action-Search] 第 {index + 1} 个文件项的文件名: {file_name}")
        self.click_element(items[index])
        return file_name

    # 点击图片预览页的“定位到聊天位置”
    def click_locate_to_chat(self) -> None:
        """点击图片预览页的“定位到聊天位置”"""
        logger.info(f"{LogIcon.ACTION} 准备点击预览界面中的“定位到聊天位置”按钮...")
        self.click(ChatSearchLocator.PREVIEW_LOCATE_BTN)
        logger.info(f"{LogIcon.ACTION} 点击“定位到聊天位置”按钮完成")
        time.sleep(1.0)  # 等待界面跳转与滚动定位

    # 按群成员
    # 获取群成员分类列表中的群成员数量
    def get_group_members_count(self) -> int:
        """获取群成员分类列表中的群成员数量"""
        logger.info(f"{LogIcon.FIND} 统计群成员分类下群成员数量")
        try:
            items = self.find_elements(ChatSearchLocator.FILE_BY_NAME, timeout=3)
            if not items:
                logger.warning(f"{LogIcon.WARN} 未找到任何群成员")
                return 0
            logger.info(f"{LogIcon.SUCCESS} 找到 {len(items)} 个群成员")
            return len(items)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception:
            logger.warning(f"{LogIcon.WARN} 统计群成员数量失败")
            return 0
    
    # 点击消息列表中的第一条消息
    def click_message_item(self, index: int = 0) -> None:
        """点击消息列表中的第 index 条消息"""
        logger.info(f"{LogIcon.ACTION} 准备点击第 {index + 1} 条消息...")
        items = self.find_elements(ChatSearchLocator.FILE_BY_NAME, timeout=3)
        if len(items) > index:
            self.click_element(items[index])
            time.sleep(1.0)
        else:
            raise IndexError(f"❌ 消息列表索引 {index} 超出范围")

    # ======================================================================
    # 逻辑功能相关
    # ======================================================================
    # 日期转换映射
    def get_year_month_from_date(self, date_str: str) -> str:
        """转换日期格式  x年y月"""
        logger.info(f"{LogIcon.ACTION} 转换日期格式: {date_str}...")
        date_list = date_str.split("-")
        year = date_list[0] + "年"
        month = date_list[1].lstrip("0") + "月"
        return year + month

    # 根据条件滚动日期面板查询指定日期（带点击操作）
    def scroll_date_panel(self, target_ym: str, day: str, max_scroll: int = 20) -> Optional[bool]:
        """
        根据年月和天，滚动日期面板查询指定日期（默认从最底部往上滚动查找）。
        如果找到该日期，并且该日期是非灰色（有消息状态），则执行点击并返回 True；
        如果该日期 is_gray 是灰色（无消息），打印日志并不做点击操作返回 False；
        如果在最大滚动次数内未找到该日期或无法点击，返回 False。
        """
        logger.info(f"{LogIcon.FIND} 🧭 [Action-Search] 开始往上滚动搜索目标月份: {target_ym}, 日期: {day}")

        scroll_count = 0
        last_page_source = None
        while scroll_count < max_scroll:
            day_element = self.get_calendar_day_element(target_ym, day)
            if day_element:
                is_gray = self.is_day_gray(day_element)
                if is_gray:
                    logger.warning(f"{LogIcon.WARN} 目标日期 '{target_ym} {day}日' 在日历中为灰色(无消息)，不可点击")
                    return False
                else:
                    logger.info(f"{LogIcon.SUCCESS} 找到目标日期 '{target_ym} {day}日' 且为激活状态，执行点击跳转")
                    self.click_calendar_day(day_element)
                    time.sleep(1)
                    return True

            is_changed, last_page_source = self.is_page_source_changed(last_page_source)
            if not is_changed:
                logger.warning(f"{LogIcon.WARN} 已滚动至日历最顶部，无法继续向上滚动，未找到目标日期: {target_ym} {day}日")
                return None

            logger.info(f"{LogIcon.ACTION} 当前屏未找到目标日期，向上滚动 (第 {scroll_count + 1}/{max_scroll} 次滑动)")
            self.swipe_page(slid_type="down", duration=800)
            scroll_count += 1
            time.sleep(0.5)
        logger.error(f"{LogIcon.FAIL} 滚动 {max_scroll} 次后仍未找到或无法点击目标日期: {target_ym} {day}日")
        return None

    # 通过 ocr 进行识别获取消息定位后的日期
    def get_date_from_ocr(self) -> list[str]:
        """通过OCR识别消息定位后的日期"""
        logger.info(f"{LogIcon.FIND} 通过OCR识别消息定位后的日期...")
        from utils.cv_recognition.ocr_utils import OcrUtils
        ocr_utils = OcrUtils(self.driver)
        texts = ocr_utils.get_all_text(image_name="search_date_locate.png")
        logger.info(f"{LogIcon.SUCCESS} 识别到的日期: {texts}")
        return texts
