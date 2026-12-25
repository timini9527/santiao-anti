import os
import re
import time
from dateutil import parser
from datetime import datetime
from config import DATA_DIR
from locators.mine.collection.collection_locator import CollectionLocator
from selenium.common import StaleElementReferenceException
from selenium.webdriver.remote.webelement import WebElement
from pages.mine.collection.chat_collection_page import ChatCollectionPage
from common.base_page import FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import logger, LogIcon


class CollectionPage(ChatCollectionPage):

    IMG_PRE: str = str(DATA_DIR / "images" / "collection_pre" / "collect_pre_")
    IMG_AFT: str = str(DATA_DIR / "images" / "collection_aft") + os.sep

    # 收藏页面-将字符串转换成时间戳
    def str_to_dtime(self, dt_str: str, index: int = 0) -> datetime:
        """ 将字符串转换成时间戳 """
        dt_coll = parser.parse(dt_str)
        logger.info(f"{LogIcon.SUCCESS} 将字符串转换成时间戳: {dt_coll}")
        return dt_coll

    # 收藏页面-进入我的收藏页面
    def enter_my_collection(self) -> None:
        """ 进入我的收藏页面 """
        logger.info(f"{LogIcon.SETUP} 准备进入我的收藏页面")
        logger.info(f"{LogIcon.SETUP} 点击【我的】入口")
        self.click(CollectionLocator.MENU_MINE)
        logger.info(f"{LogIcon.SETUP} 点击【我的收藏】选项")
        self.click(CollectionLocator.MINE_COLLECTION_ENTRANCE, force_wait=True)

    # 收藏页面-从单个收藏卡片提取来源昵称与收藏时间（兼容分离式 tv_meta+tv_date 与旧版单控件空格拼接）
    def _extract_item_meta_and_time(self, item_elem: WebElement) -> tuple[str, str]:
        """从单条收藏卡片容器中解析 (来源昵称, 收藏日期/时间)。"""
        meta_elems = self.find_child_elements(item_elem, CollectionLocator.ROW_COLL_META)
        time_elems = self.find_child_elements(item_elem, CollectionLocator.ROW_COLL_TIME)
        meta_text = self.read_element_attr(meta_elems[0], "text").strip() if meta_elems else ""
        time_text = self.read_element_attr(time_elems[0], "text").strip() if time_elems else ""
        if time_text:
            return meta_text or "Unknown", time_text
        if meta_text:
            parts = meta_text.split(" ")
            if len(parts) >= 2:
                return parts[0], " ".join(parts[1:])
            return meta_text, ""
        return "", ""

    # 收藏页面-将中文日期/时间字符串归一化为可比较的排序键与精度标识
    @staticmethod
    def _parse_collection_time(time_str: str, ref_dt: datetime | None = None) -> tuple[datetime | None, bool]:
        """
        解析收藏时间文案，返回 (datetime 对象, 是否为仅日期精度)。
        兼容中文短日期（如 '12月22日'、'2025年12月10日'）以及完整时间戳字符串（如 '2026/12/22 18:30:00'）。
        """
        raw = (time_str or "").strip()
        if not raw:
            return None, False
        base_dt = ref_dt or datetime.now()
        cn_match = re.fullmatch(r"(?:(\d{4})年)?(\d{1,2})月(\d{1,2})日(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", raw)
        if cn_match:
            year = int(cn_match.group(1)) if cn_match.group(1) else base_dt.year
            month = int(cn_match.group(2))
            day = int(cn_match.group(3))
            if cn_match.group(4) is not None:
                hour = int(cn_match.group(4))
                minute = int(cn_match.group(5))
                second = int(cn_match.group(6)) if cn_match.group(6) else 0
                return datetime(year, month, day, hour, minute, second), False
            return datetime(year, month, day), True
        try:
            return parser.parse(raw), False
        except Exception:
            return None, False

    # 收藏页面-获取收藏页面最新 collect_details() 数据
    def get_collection_details_data(self, item_type: str = 'text', index: int = 0, max_scrolls: int = 10) -> list[dict] | dict | None:
        """ 获取收藏页面最新 collect_details() 数据 """
        locator_map = {
            'text': CollectionLocator.ROW_COLL_CONTENT_TEXT,
            'image': CollectionLocator.ROW_COLL_CONTENT_IMAGE,
            'all': None,
        }
        if item_type not in locator_map:
            raise ValueError("无效类型")
        search_locator = locator_map[item_type]

        logger.info(f"{LogIcon.FIND} 开始查找 {item_type} 类型的详情 (目标数量: {index+1})...")

        details_results = []
        for i in range(max_scrolls):
            # 重用已有的 get_collection_items() 封装
            swipe_elems = self.get_collection_items()
            logger.info(f"{LogIcon.FIND} 滚动查找第 {i + 1} 页...")
            if not swipe_elems:
                logger.info(f"{LogIcon.WARN} 第 {i+1} 屏未找到任何列表元素")
                return None

            for swipe_elem in swipe_elems:
                matched = True if search_locator is None else bool(self.find_child_elements(swipe_elem, search_locator))
                if matched:
                    try:
                        person, coll_time = self._extract_item_meta_and_time(swipe_elem)
                        if not person and not coll_time:
                            logger.warning(f"{LogIcon.WARN} 未找到收藏详情元数据元素（可能为屏幕底部未完整露出卡片）")
                            continue

                        collected_details = {
                            "collected_person": person or "Unknown",
                            "collected_time": coll_time,
                        }
                        logger.info(f"{LogIcon.SUCCESS} 找到第 {i} 屏数据: {collected_details}")
                        details_results.append(collected_details)

                        if index != -1 and len(details_results) >= max(index, 1):
                            logger.info(f"{LogIcon.SUCCESS} 目标数量 {max(index, 1)} 已达成，停止查找")
                            if index == 0:
                                return details_results[0]
                            return details_results
                    except FATAL_DRIVER_EXCEPTIONS:
                        raise
                    except Exception as e:
                        logger.error(f"{LogIcon.FAIL} 获取详情元素文本失败: {e}")

            logger.info(f"{LogIcon.ACTION} 当前屏未满足条件，上滑查找... ({i + 1}/{max_scrolls})")
            _, source_before = self.is_page_source_changed("")
            self.swipe_page('up', duration=500)
            time.sleep(0.5)
            changed, _ = self.is_page_source_changed(source_before)
            if not changed:
                logger.warning(f"{LogIcon.FAIL} 已滑到底部，未找到指定元素")
                break
        if index == 1 and not details_results:
            logger.info(f"{LogIcon.WARN} 没有找到数据: {details_results}")
            return None
        return details_results

    # 收藏页面-获取当前页面时间及被收藏人重构排序
    def get_sort_time(self, detail_list: list[dict[str, str]]) -> list[str]:
        """ 获取当前页面时间及被收藏人 重构排序（兼容中文短日期与标准时间倒序排序） """
        pastimes = [detail["collected_time"] for detail in detail_list]

        def _sort_key(time_str: str) -> tuple[int, datetime, str]:
            parsed_dt, _ = self._parse_collection_time(time_str)
            if parsed_dt is not None:
                return (1, parsed_dt, time_str)
            return (0, datetime.min, time_str)

        pastimes = sorted(pastimes, key=_sort_key, reverse=True)
        logger.info(f"{LogIcon.ACTION} 获取当前页面时间及被收藏人 重构排序: {pastimes}")
        return pastimes

    # 收藏页面-获取收藏当前页面所有 text 数据
    def get_collection_text_data(self, index: int = 0) -> list[str]:
        """ 获取收藏当前页面所有 text 数据 """
        elems = self.get_collection_texts()
        texts = [self.read_element_attr(elem, "text") for elem in elems]
        if index == 0:
            logger.info(f"{LogIcon.FIND} 获取收藏页面的数据: {texts}")
            return texts
        elif index <= len(texts):
            logger.info(f"{LogIcon.FIND} 获取收藏页面的数据: {texts[0:index:1]}")
            return texts[0:index:1]
        else:
            texts = self.get_all_my_collection_text_data(index)
            logger.info(f"{LogIcon.FIND} 获取收藏页面的数据: {texts[0:index:1]}")
            return texts[0:index:1]

    # 收藏页面-计算两个列表尾部与头部的重叠长度
    @staticmethod
    def calculate_overlap(list_a: list, list_b: list) -> int:
        """
        计算两个列表尾部与头部的重叠长度
        Args:
            list_a: 第一个列表（当前页面数据，列表尾部是最新数据）
            list_b: 第二个列表（上滑后的历史数据，列表头部是最新数据）
        Returns:
            重叠的长度，如果没有重叠返回 0
        """
        max_possible_overlap = min(len(list_a), len(list_b))
        for size in range(max_possible_overlap, 0, -1):
            if list_a[-size:] == list_b[:size]:
                return size
        return 0

    # 收藏页面-获取我的收藏页面所有 text 数据
    def get_all_my_collection_text_data(self, index: int = 0, max_scrolls: int = 10) -> list[str]:
        """ 获取我的收藏页面所有 text 数据 """
        all_data_texts = []
        prev_page_texts = []

        for i in range(max_scrolls):
            # 重用 get_collection_texts() 封装
            elems = self.get_collection_texts()
            curr_page_texts = [self.read_element_attr(elem, "text") for elem in elems]
            logger.info(f"{LogIcon.ACTION} 第 {i + 1} 次扫描，当前屏数据: {curr_page_texts}")

            if i == 0:
                all_data_texts.extend(curr_page_texts)
            else:
                overlap_count = self.calculate_overlap(prev_page_texts, curr_page_texts)
                if overlap_count == len(curr_page_texts):
                    logger.info(f"{LogIcon.FAIL} 数据与上一页完全重叠，判定已到底部")
                    break

                new_data = curr_page_texts[overlap_count:]
                if not new_data:
                    logger.info(f"{LogIcon.FAIL} 未检测到新数据序列，停止滑动")
                    break

                logger.info(f"{LogIcon.FIND} 识别重叠 {overlap_count} 条，新增: {new_data}")
                all_data_texts.extend(new_data)

            prev_page_texts = curr_page_texts
            self.swipe_page('up', 500)
            time.sleep(0.5)

        logger.info(f"{LogIcon.SUCCESS} 最终获取全量数据 ({len(all_data_texts)}条): {all_data_texts}")
        if index == 0:
            return all_data_texts
        elif index <= len(all_data_texts):
            return all_data_texts[:index]
        else:
            return all_data_texts



    # ================================================================
    # 收藏页面相关
    # ================================================================
    # 收藏页面-获取收藏页面时间
    def get_collection_page_time(self) -> str:
        """  获取收藏页面时间  """
        try:
            device_time = self.driver.get_device_time()
            dt = parser.parse(device_time)
            formatted_time = dt.strftime("%Y/%m/%d %H:%M:%S")
            logger.info(f"{LogIcon.WAIT} 获取设备时间：{device_time}，格式化成功：{formatted_time}")
            return formatted_time
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 获取或解析设备时间失败: {e}")
            formatted_time = datetime.now().strftime("%Y/%m/%d %H:%M:%S")
            logger.info(f"{LogIcon.WAIT} 采用本地时间格式化降级: {formatted_time}")
            return formatted_time

    # 收藏页面-获取收藏的用户+时间
    def get_collection_user_time(self, index: int = 0) -> str:
        """  获取收藏的用户+时间（兼容新版分离控件与旧版合并文本）  """
        items = self.get_collection_items()
        if not items or index >= len(items) or index < -len(items):
            logger.warning(f"{LogIcon.WARN} 未找到索引为 {index} 的收藏条目")
            return ""
        user_part, time_part = self._extract_item_meta_and_time(items[index])
        content = f"{user_part} {time_part}".strip()
        logger.info(f"{LogIcon.WAIT} 获取收藏的用户+时间: {content}")
        return content

    # 收藏页面-获取收藏的时间与用户昵称
    def get_collection_time(self, index: int = 0) -> tuple[str, str]:
        """  获取收藏的用户昵称和时间  """
        items = self.get_collection_items()
        if not items or index >= len(items) or index < -len(items):
            logger.warning(f"{LogIcon.WARN} 未找到索引为 {index} 的收藏条目")
            return "", ""
        user_part, time_part = self._extract_item_meta_and_time(items[index])
        if not user_part and not time_part:
            logger.warning(f"{LogIcon.WARN} 收藏的用户与时间内容为空")
            return "", ""
        logger.info(f"{LogIcon.WAIT} 解析出用户昵称: '{user_part}', 时间: '{time_part}'")
        return user_part, time_part

    # 收藏页面-验证收藏的时间
    def verify_collection_time(self, now_time: str, coll_time: str, max_diff_seconds: float = 60.0) -> bool:
        """  验证收藏的时间（兼容中文短日期 '12月22日' 与完整时间戳）  """
        logger.info(f"{LogIcon.WAIT} 正在验证收藏时间，当前设备时间: {now_time}, 收藏显示时间: {coll_time}")
        dt_now = parser.parse(now_time)
        dt_coll, is_date_only = self._parse_collection_time(coll_time, ref_dt=dt_now)
        if dt_coll is None:
            logger.warning(f"{LogIcon.WARN} 无法解析收藏时间文案: '{coll_time}'")
            return False

        if is_date_only:
            matched = (dt_now.year, dt_now.month, dt_now.day) == (dt_coll.year, dt_coll.month, dt_coll.day)
            if not matched:
                logger.warning(f"{LogIcon.WARN} 收藏日期不匹配！当前日期: {dt_now.strftime('%Y-%m-%d')}, 收藏日期: {coll_time}")
            return matched

        diff = abs((dt_now - dt_coll).total_seconds())
        logger.info(f"{LogIcon.WAIT} 时间差值为 {diff} 秒, 允许的最大误差为 {max_diff_seconds} 秒")
        if diff > max_diff_seconds:
            logger.warning(f"{LogIcon.WARN} 收藏时间验证不匹配！当前时间: {now_time}, 收藏时间: {coll_time}, 差值: {diff}s")
            return False
        return True

            
    # 分享收藏-收藏页面的分享文本/图片
    def _get_element_by_type(self, item_type: str, index: int = 0) -> WebElement | None:
        """ 辅助函数：根据类型及索引获取对应的 WebElement """
        if item_type == 'text':
            return self.get_collection_text_element(index)
        elif item_type == 'image':
            return self.get_collection_image_element(index)
        elif item_type == 'all':
            items = self.get_collection_items()
            return items[index] if items and index < len(items) else None
        else:
            raise ValueError(f"不支持的类型: {item_type}")

    # 辅助函数 - 将特定的收藏卡片项向左侧滑
    def _swipe_item_left(self, elem: WebElement) -> bool:
        """ 辅助函数：将特定的收藏卡片项向左侧滑（按屏幕宽度固定比例滑行，兼容极短/极长文本条目） """
        try:
            rect = self.get_element_rect(elem)
            win = self.get_window_size_cached()
            y = int(rect["y"] + rect["height"] * 0.5)
            start_x = int(win["width"] * 0.82)
            end_x = int(win["width"] * 0.20)
            self.swipe(start_x, y, end_x, y, duration=400)
            time.sleep(0.2)
            return True
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 卡片向左侧滑执行失败: {e}")
            return False

    # 分享收藏 - 分享收藏页面指定索引的条目
    def share_collection_item(self, share_type: str = 'text', index: int = 0) -> bool:
        """ 分享收藏页面指定索引的条目 """
        logger.info(f"{LogIcon.SETUP} 准备分享第 {index} 条 {share_type} 收藏")
        elem = self._get_element_by_type(share_type, index)
        if not elem:
            logger.warning(f"{LogIcon.WARN} 未找到第 {index} 条 {share_type} 类型收藏，无法执行分享")
            return False

        try:
            if not self._swipe_item_left(elem):
                return False
            logger.info(f"{LogIcon.SETUP} 点击右滑分享按钮")
            self.click(CollectionLocator.SWIPE_RIGHT_SHARE_ITEM)
            logger.info(f"{LogIcon.SUCCESS} 第 {index} 条 {share_type} 收藏数据分享按钮点击成功")
            return True
        except StaleElementReferenceException as e:
            logger.warning(f"{LogIcon.WARN} 第 {index} 条 {share_type} 收藏元素引用过期，分享失败: {e}")
            return False
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 第 {index} 条 {share_type} 收藏数据分享失败: {e}")
            return False

    # 辅助函数 - iOS/鸿蒙删除收藏二次确认弹窗点击【确定】
    def _confirm_delete_dialog_if_needed(self) -> None:
        """iOS 与鸿蒙点击左滑删除后会弹出“删除该收藏”二次确认框，需点击【确定】完成删除。"""
        if self._platform_name not in ("ios", "harmonyos"):
            return
        logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 点击“删除该收藏”二次确认弹窗【确定】按钮")
        self.click(CollectionLocator.DIALOG_CONFIRM_BTN, timeout=3)

    # 删除收藏-删除指定索引的文本/图片条目
    def del_collection_item(
        self,
        del_type: str = "text",
        index: int = 0,
        target_elem: WebElement | None = None,
    ) -> bool:
        """ 删除收藏页面中指定索引的条目（支持复用外部已定位元素避免重复扫表） """
        logger.info(f"{LogIcon.SETUP} 准备删除第 {index} 条 {del_type} 收藏")
        elem = target_elem if target_elem is not None else self._get_element_by_type(del_type, index)
        if not elem:
            logger.warning(f"{LogIcon.WARN} 未找到第 {index} 条 {del_type} 类型收藏，无法执行删除")
            return False

        try:
            if not self._swipe_item_left(elem):
                return False
            logger.info(f"{LogIcon.SETUP} 点击右滑删除按钮")
            self.click(CollectionLocator.SWIPE_RIGHT_DELETE_ITEM)
            self._confirm_delete_dialog_if_needed()
            logger.info(f"{LogIcon.SUCCESS} 第 {index} 条 {del_type} 收藏删除成功")
            return True
        except StaleElementReferenceException as e:
            logger.warning(f"{LogIcon.WARN} 第 {index} 条 {del_type} 收藏元素引用过期，删除失败: {e}")
            return False
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 第 {index} 条 {del_type} 收藏删除失败: {e}")
            return False

    # 删除收藏-删除所有文本/图片条目
    def del_collection_all_item(self, del_type: str = 'text', max_items: int = 100) -> int:
        ''' 删除收藏页面中所有文本/图片条目 并返回被删除的数量 '''
        logger.info(f"{LogIcon.ACTION} 开始全量清空操作 (类型: {del_type})")
        index = 0
        last_source = None
 
        while max_items > 0:
            if del_type == 'text':
                elems = self.get_collection_texts(expect_missing=True)
            elif del_type == 'image':
                elems = self.get_collection_images(expect_missing=True)
            else:
                elems = self.get_collection_items(expect_missing=True)

            if elems:
                try:
                    if not self._swipe_item_left(elems[0]):
                        logger.warning(f"{LogIcon.WARN} 滑动第一个元素失败，尝试重新扫描...")
                        continue
                    self.click(CollectionLocator.SWIPE_RIGHT_DELETE_ITEM)
                    self._confirm_delete_dialog_if_needed()
                    index += 1
                    max_items -= 1
                    logger.info(f"{LogIcon.SUCCESS} 第 {index} 条数据 删除成功")
                    time.sleep(0.5)
                    continue
                except StaleElementReferenceException as e:
                    logger.warning(f"{LogIcon.WARN} 元素引用过期 (Stale)，DOM 已刷新，重新扫描...")
                    continue
                except Exception as e:
                    logger.error(f"{LogIcon.FAIL} 第 {index} 条数据 删除失败: {e}")
                    raise e
            else:
                try:
                    logger.info(f"{LogIcon.FIND} 当前屏已清空，尝试上滑查找更多...")
                    self.swipe_page_quickly(slid_type='up', duration=600, max_swipes=1)
                    time.sleep(0.8)
                    is_changed, last_source = self.is_page_source_changed(last_source)
                    
                    if is_changed:
                        logger.info(f"{LogIcon.ACTION} 页面已滚动，重新扫描...")
                        continue
                    else:
                        logger.warning(f"{LogIcon.FAIL} 页面已滑到底部 (源码未变)")
                        break
                except Exception as e:
                    logger.warning(f"{LogIcon.WARN} 翻页检测失败: {e}")
                    raise e
        return index


