import time
import re
from typing import Optional
from core.logger_utils import logger, LogIcon
from common.base_page import BasePage, FATAL_DRIVER_EXCEPTIONS
from appium.webdriver.webelement import WebElement
from locators.groups.setting.general.group_setting_locator import _GroupSettingLocator

class GroupSettingPage(BasePage):
    """新版群聊设置（群信息/群管理）页面操作类"""

    # =========================================================================
    # 1. 页面加载与基础导航
    # =========================================================================
    # 等待群聊设置/群详情页面加载完成
    def wait_for_setting_page_load(self, timeout: int = 10) -> bool:
        """等待群聊设置/群详情页面加载完成（以顶部群二维码及群信息为特征锚点）"""
        logger.info(f"{LogIcon.WAIT} 等待群聊设置页加载完成 (超时: {timeout}s)")
        res = self.is_element_exist(_GroupSettingLocator.TOP_GROUP_CODE, timeout=timeout)
        if not res:
            res = self.is_element_exist(_GroupSettingLocator.GROUP_NAME_ROW, timeout=timeout)
        logger.info(f"{LogIcon.WAIT} 群聊设置页 - 页面加载{'成功' if res else '超时'}")
        return res

    # 顶部栏 - 点击返回
    def click_iv_back_button(self) -> None:
        """通用点击返回按钮"""
        logger.info(f"{LogIcon.ACTION} 通用 Common 点击返回按钮")
        self.click(_GroupSettingLocator.TOP_IV_BACK_BTN)

    # 顶部栏 - 点击顶部返回按钮
    def click_back_button(self) -> None:
        """点击顶部返回按钮"""
        logger.info(f"{LogIcon.ACTION} 点击顶部返回按钮")
        self.click(_GroupSettingLocator.TOP_IV_BACK_BTN)

    # 顶部栏 - 点击顶部群二维码
    def click_group_qr_code(self) -> None:
        """点击顶部群二维码"""
        logger.info(f"{LogIcon.SUCCESS} 点击顶部【群二维码】")
        self.click(_GroupSettingLocator.TOP_GROUP_CODE)

    # 顶部栏 - 点击顶部群分享按钮
    def click_group_share(self) -> None:
        """点击顶部群分享按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击顶部【群分享】")
        self.click(_GroupSettingLocator.TOP_GROUP_SHARE)

    # =========================================================================
    # 2. 成员区域操作
    # =========================================================================
    # 群成员-获取群成员头像元素列表
    def get_friend_headers(self) -> list[WebElement]:
        """获取群成员头像元素列表"""
        logger.info(f"{LogIcon.FIND} 获取群成员头像元素列表")
        elements = self.find_elements(_GroupSettingLocator.FRIEND_HEADER, timeout=2)
        if not elements:
            logger.warning(f"{LogIcon.WARN} 获取群成员头像失败或为空")
            return []
        logger.info(f"{LogIcon.SUCCESS} 获取群成员头像成功，共 {len(elements)} 个")
        return elements

    # 群成员-iOS 成员网格【+】/【-】槽位坐标推算（iOS DOM 未暴露加减图标节点，按 5 列等距网格几何推算）
    def _resolve_ios_member_grid_slot(
        self,
        member_elements: list[WebElement],
        slot_offset: int,
    ) -> Optional[tuple[int, int]]:
        """根据 iOS 群成员网格中可见昵称节点矩形，动态推算紧随末位成员之后的【+】(0) /【-】(1) 图标中心坐标。"""
        rects: list[dict[str, float]] = []
        for element in member_elements:
            rect = self.get_element_rect(element)
            if rect and float(rect.get("width", 0) or 0) > 0 and float(rect.get("height", 0) or 0) > 0:
                rects.append(
                    {
                        "x": float(rect["x"]),
                        "y": float(rect["y"]),
                        "width": float(rect["width"]),
                        "height": float(rect["height"]),
                    }
                )
        if not rects:
            return None

        rects.sort(key=lambda r: (round(r["y"] / 20.0), r["x"]))
        first = rects[0]
        base_x = first["x"] + first["width"] / 2.0
        base_y = first["y"]

        col_step = 71.0
        for item in rects[1:]:
            if abs(item["y"] - base_y) <= 15.0 and item["x"] > first["x"]:
                col_step = (item["x"] + item["width"] / 2.0) - base_x
                break

        row_step = 78.0
        for item in rects[1:]:
            if item["y"] - base_y > 20.0:
                row_step = item["y"] - base_y
                break

        avatar_y_offset = row_step * 0.36
        slot_idx = len(rects) + slot_offset
        if slot_idx >= 10:
            logger.warning(f"{LogIcon.WARN} [ios] 推算群成员网格槽位 {slot_idx} 超出 2 行 10 格上限，拒绝越界点击")
            return None
        target_row, target_col = divmod(slot_idx, 5)
        tap_x = round(base_x + target_col * col_step)
        tap_y = round(base_y + target_row * row_step - avatar_y_offset)
        if tap_x <= 0 or tap_y <= 0:
            return None

        # 校验目标坐标必须严格落在群成员卡片容器内，防止无【-】按钮或单行布局时越界误点下方【群公告】
        member_card = self.find_element(_GroupSettingLocator.MEMBER_LIST, timeout=1, raise_exception=False)
        card_rect = self.get_element_rect(member_card) if member_card is not None else None
        if card_rect and float(card_rect.get("width", 0) or 0) > 0 and float(card_rect.get("height", 0) or 0) > 0:
            left = float(card_rect["x"])
            top = float(card_rect["y"])
            right = left + float(card_rect["width"])
            bottom = top + float(card_rect["height"])
            if not (left < tap_x < right and top < tap_y < bottom):
                logger.warning(
                    f"{LogIcon.WARN} [ios] 推算槽位坐标 ({tap_x}, {tap_y}) 超出群成员卡片边界 "
                    f"[{left:.0f},{top:.0f}][{right:.0f},{bottom:.0f}]，拒绝越界点击"
                )
                return None

        return tap_x, tap_y

    # 群成员-点击群成员头像【+】按钮 (管理员/群主倒数第二个为+号，非管理员倒数第一个为+号)
    def click_add_friend_header(self, is_admin: Optional[bool] = None, fallback_last: bool = True) -> bool:
        """
        点击群成员【+】添加成员按钮
        - 默认或具有群主/管理员权限时：倒数第二个为【+】按钮 (存在【-】移除按钮)
        - 非管理员权限时：倒数第一个为【+】按钮 (无【-】移除按钮)
        - iOS 端 DOM 未暴露【+】/【-】节点，自动基于 5 列成员网格几何推算紧随末位成员的【+】圆心坐标点击
        
        :param is_admin: 是否为群主或管理员权限。若为 None 则优先根据页面【群管理】入口自动识别；未识别到时默认视为 True。
        :param fallback_last: 管理员模式下头像数量不足 2 个时是否容错点击末尾按钮，默认 True。
        :return: 是否成功点击到【+】添加成员按钮。
        """
        logger.info(f"{LogIcon.SETUP} 点击群成员【+】添加成员按钮")
        headers = self.get_friend_headers()
        if not headers:
            logger.warning(f"{LogIcon.WARN} 群成员头像列表为空，未能点击【+】按钮")
            return False

        if self._platform_name == "ios":
            slot = self._resolve_ios_member_grid_slot(headers, slot_offset=0)
            if not slot:
                logger.warning(f"{LogIcon.WARN} [ios] 无法推算群成员【+】按钮坐标")
                return False
            self.click_by_coordinate(slot[0], slot[1])
            logger.info(f"{LogIcon.SUCCESS} [ios] 已按成员网格坐标点击【+】添加成员按钮: {slot}")
            return True

        if is_admin is None:
            is_admin = self.is_group_manager_visible()
            logger.info(f"{LogIcon.SETUP} 未显式指定角色，自动识别管理员权限: {is_admin}")

        target_index = -2 if is_admin else -1
        if abs(target_index) <= len(headers):
            self.click_element(headers[target_index], desc="群成员【+】添加成员按钮")
            role_desc = "群主/管理员(倒数第2个)" if is_admin else "非管理员(倒数第1个)"
            logger.info(f"{LogIcon.SUCCESS} 已按【{role_desc}】点击群成员【+】添加成员按钮")
            return True
        if fallback_last:
            self.click_element(headers[-1], desc="群成员末尾头像按钮")
            logger.info(f"{LogIcon.SUCCESS} 成员头像数量仅 {len(headers)} 个，容错点击末尾头像按钮")
            return True
        logger.warning(f"{LogIcon.WARN} 群成员头像数量不足 ({len(headers)} 个)，未找到添加成员【+】按钮")
        return False

    # 群成员-点击群成员头像【-】移除成员按钮
    def click_remove_friend_header(self) -> None:
        """点击群成员【-】移除成员按钮 (具有群主/管理员权限时倒数第1个按钮；iOS 按成员网格槽位坐标点击)"""
        logger.info(f"{LogIcon.SETUP} 点击群成员【-】移除成员按钮")
        headers = self.get_friend_headers()
        if not headers:
            logger.warning(f"{LogIcon.WARN} 群成员头像列表为空，未能找到【-】按钮")
            return
        if self._platform_name == "ios":
            slot = self._resolve_ios_member_grid_slot(headers, slot_offset=1)
            if not slot:
                logger.warning(f"{LogIcon.WARN} [ios] 无法推算群成员【-】按钮坐标")
                return
            self.click_by_coordinate(slot[0], slot[1])
            logger.info(f"{LogIcon.SUCCESS} [ios] 已按成员网格坐标点击【-】移除成员按钮: {slot}")
            return
        if len(headers) < 2:
            logger.warning(f"{LogIcon.WARN} 群成员头像列表不足，未能找到【-】按钮")
            return
        self.click_element(headers[-1], desc="群成员【-】移除成员按钮")
        logger.info(f"{LogIcon.SUCCESS} 已点击群成员【-】移除成员按钮")

    # 群成员-点击群成员头像（默认为群助手/群主）
    def click_friend_header(self) -> None:
        """点击首个群成员头像（默认为群主/自己）"""
        logger.info(f"{LogIcon.SETUP} 点击【群成员头像】")
        self.click(_GroupSettingLocator.FRIEND_HEADER)

    # 群成员-点击群成员名称（默认为群助手/群主）
    def click_friend_name(self) -> None:
        """点击首个群成员名称"""
        logger.info(f"{LogIcon.SETUP} 点击【群成员名称】")
        self.click(_GroupSettingLocator.FRIEND_NAME)

    # 群成员-获取群聊页面群成员数量
    def get_group_member_number(self) -> int:
        """群成员 - 获取群聊页面群成员数量"""
        logger.info(f"{LogIcon.FIND} 获取群成员数量")
        text = self.get_attribute(_GroupSettingLocator.GROUP_MEMBER_NUMBER, "text")
        if not text:
            logger.warning(f"{LogIcon.WARN} 获取群成员数量失败")
            return 0
        # 提取群成员数量：兼容"群成员(8)"、中文全角括号"群成员（8）"、"8人"及纯数字"8"
        match = re.search(r"\d+", text)
        if not match:
            logger.warning(f"{LogIcon.WARN} 群成员数量未解析到有效数字: '{text}'")
            return 0
        number = int(match.group())
        logger.info(f"{LogIcon.FIND} 成功解析群成员数量: '{text}' -> {number}")
        return number

    # 群成员-获取群聊页面群成员名称列表
    def get_friend_names(self) -> list[str]:
        """获取可见的群成员名称文本列表"""
        logger.info(f"{LogIcon.FIND} 获取群成员名称列表")
        elements = self.find_elements(_GroupSettingLocator.FRIEND_NAME, timeout=2)
        if not elements:
            logger.warning(f"{LogIcon.WARN} 获取群成员名称列表失败")
            return []
        names = [t for element in elements if (t := self.read_element_attr(element, "text"))]
        logger.info(f"{LogIcon.SUCCESS} 获取群成员名称成功: {names}")
        return names

    # 群成员-根据成员名称定位其头像并点击
    def click_member_avatar_by_name(self, name: str) -> None:
        """根据成员名称定位其头像并点击"""
        logger.info(f"{LogIcon.SETUP} 点击成员【{name}】的头像")
        self.click(_GroupSettingLocator.get_member_avatar_by_name(name), timeout=2)

    # 群成员-判断是否存在删除群成员按钮
    def is_delete_member_btn_visible(self, index: int = -1) -> bool:
        """判断是否存在删除群成员【-】按钮"""
        logger.info(f"{LogIcon.FIND} 检查是否存在删除群成员【-】按钮 (索引: {index})")
        from utils.file_reader.data_loader import find_file
        from utils.cv_recognition.screenshot_utils import ScreenshotUtils, ImageComparator

        headers = self.get_friend_headers()
        if not headers or abs(index) > len(headers):
            logger.warning(f"{LogIcon.WARN} 群成员头像列表为空或索引溢出")
            return False

        del_btn = headers[index]
        template_path = find_file(filename="images/delbtn.png")

        if template_path is None or not template_path.exists():
            logger.error(f"{LogIcon.FAIL} 找不到本地模板图片: {template_path}")
            return False

        try:
            element_bytes = ScreenshotUtils.element_png(del_btn)
            with open(template_path, "rb") as f:
                template_bytes = f.read()
            res = ImageComparator.compare_similarity(template_bytes, element_bytes, threshold=30)
            logger.info(f"{LogIcon.SETUP} 对比删除按钮截图结果: {res}")
            return res
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 对比删除按钮截图失败: {e}")
            return False

    # =========================================================================
    # 3. 基础信息设置项 (群头像、群名称、群备注)
    # =========================================================================
    # 基础信息-点击群头像
    def click_group_avatar(self, timeout: int = 5) -> None:
        """点击群头像"""
        logger.info(f"{LogIcon.SUCCESS} 点击【群头像】")
        if self._platform_name == "ios":
            avatar_ele = self.find_element(_GroupSettingLocator.GROUP_HEADER, condition="presence", timeout=timeout)
            self.click_element(avatar_ele, desc="群头像")
            return
        self.click(_GroupSettingLocator.GROUP_HEADER, timeout=timeout)

    # 基础信息-点击群聊名称行
    def click_group_name(self) -> None:
        """点击群聊名称行"""
        logger.info(f"{LogIcon.SUCCESS} 点击【群聊名称】行")
        self.click(_GroupSettingLocator.GROUP_NAME_ROW)

    # 基础信息-获取当前显示的群聊名称
    def get_nva_group_name(self) -> str:
        """获取当前显示的群聊名称"""
        logger.info(f"{LogIcon.FIND} 获取当前显示的群聊名称")
        time.sleep(0.5)
        res = self.get_attribute(_GroupSettingLocator.GROUP_NAME_HEADER, 'text', timeout=2)
        if not res:
            logger.warning(f"{LogIcon.FAIL} 获取群聊名称失败")
            return ""
        logger.info(f"{LogIcon.SUCCESS} 获取当前群聊名称: '{res}'")
        return res

    # 基础信息-点击群备注行
    def click_group_remark(self) -> None:
        """点击群备注行"""
        logger.info(f"{LogIcon.SUCCESS} 点击【群备注】行")
        self.click(_GroupSettingLocator.GROUP_REMARK_ROW)

    # 基础信息-获取当前显示的群备注文本
    def get_group_remark(self) -> str:
        """获取当前显示的群备注文本（自动剥离‘备注：’前缀）"""
        logger.info(f"{LogIcon.FIND} 获取当前【群备注】文本")
        time.sleep(0.5)
        res = self.get_attribute(_GroupSettingLocator.GROUP_REMARK_HEADER, "text", raise_exception=False)
        if res:
            cleaned = res.replace("备注：", "").replace("备注:", "").strip()
            logger.info(f"{LogIcon.FIND} 📖 [Action-groupSettingPage] 获取当前【群备注】文本: '{cleaned}' (原始展示: '{res}')")
            return cleaned
        logger.warning(f"{LogIcon.FAIL} 获取当前【群备注】文本失败")
        return ""

    # =========================================================================
    # 4. 快捷操作区域 (Quick Actions)
    # =========================================================================
    # 快捷操作-点击快捷【查找聊天记录】
    def click_search_chat_record(self) -> None:
        """点击快捷【查找聊天记录】"""
        logger.info(f"{LogIcon.SUCCESS} 点击快捷【查找聊天记录】")
        self.click(_GroupSettingLocator.GROUP_QUICK_SEARCH)

    # 快捷操作-点击快捷【置顶】
    def click_chat_settop(self) -> None:
        """点击快捷【置顶】"""
        logger.info(f"{LogIcon.SUCCESS} 点击快捷【置顶】")
        self.click(_GroupSettingLocator.GROUP_QUICK_PIN)

    # 快捷操作-获取群聊快捷置顶状态
    def get_switch_top_status(self) -> str:
        """获取群聊快捷置顶状态：'取消置顶' 返回 'true'，'置顶聊天' 返回 'false'"""
        logger.info(f"{LogIcon.FIND} 获取群聊快捷置顶状态")
        text = self.get_attribute(_GroupSettingLocator.GROUP_QUICK_PIN_TEXT, 'text', raise_exception=False)
        if text == "取消置顶":
            logger.info(f"{LogIcon.ACTION} 群聊快捷置顶当前为【取消置顶】，状态为: true")
            return 'true'
        elif text == "置顶聊天":
            logger.info(f"{LogIcon.ACTION} 群聊快捷置顶当前为【置顶聊天】，状态为: false")
            return 'false'
        logger.warning(f"{LogIcon.WARN} 未知群聊置顶文本: {text}")
        return text or ""

    # 快捷操作-点击快捷【群管理】
    def click_group_manager(self) -> None:
        """点击快捷【群管理】"""
        logger.info(f"{LogIcon.SUCCESS} 点击快捷【群管理】")
        self.click(_GroupSettingLocator.GROUP_QUICK_MANAGE)

    # 群功能项-群管理是否存在
    def is_group_manager_visible(self, expect_missing=False) -> bool:
        """判断快捷【群管理】是否存在"""
        logger.info(f"{LogIcon.FIND} 检查快捷【群管理】是否存在")
        res = self.is_element_exist(_GroupSettingLocator.GROUP_QUICK_MANAGE, timeout=1, expect_missing=expect_missing)
        if not res:
            logger.warning(f"{LogIcon.FAIL} 快捷【群管理】不存在")
            return False
        logger.info(f"{LogIcon.SUCCESS} 快捷【群管理】是否可见: {res}")
        return res

    # 快捷操作-点击快捷【更多】操作菜单
    def click_quick_more(self) -> None:
        """点击快捷【更多】操作菜单"""
        logger.info(f"{LogIcon.SUCCESS} 点击快捷【更多】按钮")
        self.click(_GroupSettingLocator.GROUP_QUICK_MORE)

    # =========================================================================
    # 5. 更多操作弹出项 (清空聊天记录、删除并退出、举报)
    # =========================================================================
    # 更多操作-点击【清空聊天记录】
    def click_clear_group_chat_message(self) -> None:
        """点击【清空聊天记录】（若未展示可先点击更多菜单）"""
        logger.info(f"{LogIcon.SUCCESS} 点击【清空聊天记录】")
        clear_btn = self.find_element(
            _GroupSettingLocator.GROUP_MORE_CLEAR_CHAT,
            timeout=1,
            raise_exception=False,
            expect_missing=True,
        )
        if clear_btn is None:
            self.click_quick_more()
            self.click(_GroupSettingLocator.GROUP_MORE_CLEAR_CHAT)
        else:
            self.click_element(clear_btn, desc="【清空聊天记录】")

    # 更多操作-点击【删除并退出】
    def click_delete_and_out(self) -> None:
        """点击【删除并退出】（若未展示可先点击更多菜单）"""
        logger.info(f"{LogIcon.SUCCESS} 点击【删除并退出】")
        exit_btn = self.find_element(
            _GroupSettingLocator.GROUP_MORE_DELETE_EXIT,
            timeout=1,
            raise_exception=False,
            expect_missing=True,
        )
        if exit_btn is None:
            self.click_quick_more()
            self.click(_GroupSettingLocator.GROUP_MORE_DELETE_EXIT)
        else:
            self.click_element(exit_btn, desc="【删除并退出】")

    # 更多操作-点击【举报】群聊
    def click_report_group(self) -> None:
        """点击【举报】群聊"""
        logger.info(f"{LogIcon.SUCCESS} 点击【举报】群聊")
        report_btn = self.find_element(
            _GroupSettingLocator.GROUP_MORE_REPORT,
            timeout=1,
            raise_exception=False,
            expect_missing=True,
        )
        if report_btn is None:
            self.click_quick_more()
            self.click(_GroupSettingLocator.GROUP_MORE_REPORT)
        else:
            self.click_element(report_btn, desc="【举报】群聊")
    
    # 群设置 - 点击群成员列表
    def click_to_member_list(self) -> None:
        """点击【群成员】"""
        logger.info(f"{LogIcon.SUCCESS} 点击【群成员】")
        self.click(_GroupSettingLocator.TO_MEMBER_LIST)

    # =========================================================================
    # 6. 公告与活跃度卡片
    # =========================================================================
    # 公告与活跃度-点击【群公告】卡片
    def click_group_notice(self) -> None:
        """点击【群公告】卡片"""
        logger.info(f"{LogIcon.SUCCESS} 点击【群公告】卡片")
        self.click(_GroupSettingLocator.GROUP_ANNOUNCEMENT_CARD)

    # 公告与活跃度-获取群公告卡片展示的标题文本
    def get_group_announcement_title(self) -> str:
        """获取群公告卡片展示的标题文本"""
        logger.info(f"{LogIcon.FIND} 获取群公告标题")
        res = self.get_attribute(_GroupSettingLocator.GROUP_ANNOUNCEMENT_TITLE, 'text')
        logger.info(f"{LogIcon.SUCCESS} 获取群公告标题: '{res}'")
        return res or ""

    # 公告与活跃度-获取群活跃度数值
    def get_group_active_value(self) -> str:
        """获取群活跃度数值"""
        logger.info(f"{LogIcon.FIND} 获取群活跃度数值")
        res = self.get_attribute(_GroupSettingLocator.GROUP_ACTIVE_VALUE, 'text', raise_exception=False)
        logger.info(f"{LogIcon.SUCCESS} 获取群活跃度: '{res}'")
        return res or ""

    # =========================================================================
    # 智能滚动查找辅助方法 (Scroll Helpers)
    # =========================================================================
    # 智能滚动查找元素辅助方法
    def _scroll_find_element(self, locator: tuple, max_swipes: int = 3, slid_type: str = 'up') -> Optional[WebElement]:
        """智能滚动查找元素：复用 BasePage.scroll_to_element 逐屏平滑探测，避免直接刷底跳过中部控件"""
        return self.scroll_to_element(locator, max_swipes=max_swipes, slid_type=slid_type, duration=300)

    # =========================================================================
    # 通用开关操作辅助方法 (Switch Helpers)
    # =========================================================================
    # 通用获取开关状态辅助方法
    def _get_switch_state(self, locator: tuple, name: str = "开关") -> bool:
        """通用获取开关状态（支持智能滚动查找）"""
        logger.info(f"{LogIcon.SETUP} 获取【{name}】开关状态")
        element = self._scroll_find_element(locator)
        if element:
            res = str(self.read_element_attr(element, "checked")).lower() == 'true'
            logger.info(f"{LogIcon.SUCCESS} 获取【{name}】开关状态结果: {res}")
            return res
        logger.warning(f"{LogIcon.FAIL} 未找到【{name}】开关元素")
        return False

    # 通用切换或设置开关状态辅助方法
    def _toggle_or_set_switch(self, locator: tuple, name: str = "开关", target_state: Optional[bool] = None) -> bool:
        """
        通用切换或设置开关状态（单次查找，支持指定目标状态实现幂等操作）
        :param locator: 开关元素定位器
        :param name: 开关名称（日志输出）
        :param target_state: 目标状态。True/False 表示确保达到该状态；None 表示无条件反转点击
        """
        logger.info(f"{LogIcon.SETUP} 准备切换或设置【{name}】开关状态 (目标: {target_state})")
        element = self._scroll_find_element(locator)
        if not element:
            logger.error(f"{LogIcon.FAIL} 未找到【{name}】开关，无法执行点击")
            return False

        current_state = str(self.read_element_attr(element, "checked")).lower() == 'true'
        if target_state is not None:
            if current_state == target_state:
                logger.info(f"{LogIcon.SETUP} 【{name}】已为目标状态 ({target_state})，无需重复点击")
                return True
            logger.info(f"{LogIcon.SETUP} 【{name}】当前为 {current_state}，执行点击切换至 {target_state}")
        else:
            logger.info(f"{LogIcon.SETUP} 【{name}】执行反转点击 (当前: {current_state})")

        self.click_element(element, desc=f"【{name}】开关")
        logger.info(f"{LogIcon.SUCCESS} 成功点击【{name}】开关")
        return True

    # =========================================================================
    # 7. 开关设置项业务方法 (免打扰、聊天密码、显示群昵称)
    # =========================================================================
    # 开关设置项-获取【消息免打扰】开关状态
    def get_dnd_switch_state(self) -> bool:
        """获取【消息免打扰】开关状态"""
        return self._get_switch_state(_GroupSettingLocator.GROUP_DND_SWITCH_BTN, "消息免打扰")

    # 开关设置项-切换【消息免打扰】开关
    def click_chat_dnd(self, target_state: Optional[bool] = None) -> bool:
        """切换【消息免打扰】开关"""
        return self._toggle_or_set_switch(_GroupSettingLocator.GROUP_DND_SWITCH_BTN, "消息免打扰", target_state)

    # 开关设置项-获取【聊天密码】开关状态
    def get_pwd_switch_state(self) -> bool:
        """获取【聊天密码】开关状态"""
        return self._get_switch_state(_GroupSettingLocator.GROUP_PWD_SWITCH_BTN, "聊天密码")

    # 开关设置项-切换【聊天密码】开关
    def click_chat_pwd(self, target_state: Optional[bool] = None) -> bool:
        """切换【聊天密码】开关"""
        return self._toggle_or_set_switch(_GroupSettingLocator.GROUP_PWD_SWITCH_BTN, "聊天密码", target_state)

    # 开关设置项-点击【设置名称(针对自己)】行
    def click_chat_name_forme(self) -> None:
        """点击【设置名称(针对自己)】行（智能滑动查找）"""
        logger.info(f"{LogIcon.SUCCESS} 点击【设置名称(针对自己)】")
        element = self._scroll_find_element(_GroupSettingLocator.GROUP_NAME_FORME_TITLE_TV)
        if element:
            self.click_element(element, desc="设置名称(针对自己)")
            logger.info(f"{LogIcon.SUCCESS} 成功点击【设置名称(针对自己)】")
        else:
            logger.error(f"{LogIcon.FAIL} 未找到【设置名称(针对自己)】行")

    # 开关设置项-获取【显示群成员昵称】开关状态
    def get_show_member_name_switch_state(self) -> bool:
        """获取【显示群成员昵称】开关状态"""
        return self._get_switch_state(_GroupSettingLocator.GROUP_SHOW_MEMBER_NAME_SWITCH_BTN, "显示群成员昵称")

    # 开关设置项-切换【显示群成员昵称】开关状态
    def click_show_member_name_switch(self, target_state: Optional[bool] = None) -> bool:
        """切换【显示群成员昵称】开关状态"""
        return self._toggle_or_set_switch(_GroupSettingLocator.GROUP_SHOW_MEMBER_NAME_SWITCH_BTN, "显示群成员昵称", target_state)

    # =========================================================================
    # 8. 通用确认/取消弹窗
    # =========================================================================
    # 通用弹窗-点击弹窗【确认】按钮
    def click_tv_confirm_button(self) -> None:
        """点击弹窗【确认】按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击弹窗【确认】")
        if self._platform_name == 'ios':
            time.sleep(1.5)
        self.click(_GroupSettingLocator.DIALOG_CONFIRM_BTN)

    # 通用弹窗-点击弹窗【取消】按钮
    def click_tv_cancel_button(self) -> None:
        """点击弹窗【取消】按钮"""
        logger.info(f"{LogIcon.SUCCESS} 点击弹窗【取消】")
        self.click(_GroupSettingLocator.DIALOG_CANCEL_BTN)

    # =========================================================================
    # 9. 群头像弹窗交互
    # =========================================================================
    # 群头像弹窗-点击拍照
    def click_group_avatar_take_photo(self) -> None:
        """群头像弹窗 - 点击拍照"""
        logger.info(f"{LogIcon.SUCCESS} 群头像弹窗 - 点击【拍照】")
        self.click(_GroupSettingLocator.ACTION_TAKE_PHOTO)

    # 群头像-点击从相册选择
    def click_group_avatar_pick_gallery(self) -> None:
        """群头像弹窗 - 点击从相册选择"""
        logger.info(f"{LogIcon.SUCCESS} 群头像弹窗 - 点击【从相册选择】")
        self.click(_GroupSettingLocator.ACTION_PICK_GALLERY)

    # 群头像弹窗-判断相册选择弹窗是否显示
    def is_album_dialog_displayed(self, timeout: int = 2) -> bool:
        """群头像弹窗 - 判断相册选择弹窗是否显示"""
        logger.info(f"{LogIcon.FIND} 检查相册选择弹窗是否显示 (超时: {timeout}s)")
        res = self.is_element_exist(_GroupSettingLocator.ACTION_PICK_GALLERY, timeout=timeout)
        logger.info(f"{LogIcon.SUCCESS} 群头像弹窗是否显示: {res}")
        return res

    # 群头像-点击保存图片
    def click_group_avatar_save_image(self) -> None:
        """群头像弹窗 - 点击保存图片"""
        logger.info(f"{LogIcon.SUCCESS} 群头像弹窗 - 点击【保存图片】")
        self.click(_GroupSettingLocator.ACTION_SAVE_IMAGE)

    # 群头像-点击取消按钮
    def click_group_avatar_cancel(self) -> None:
        """群头像弹窗 - 点击取消"""
        logger.info(f"{LogIcon.SUCCESS} 群头像弹窗 - 点击【取消】")
        self.click(_GroupSettingLocator.DIALOG_CANCEL_BTN)

    # =========================================================================
    # 10. 群公告编辑与提示
    # =========================================================================
    # 群公告-等待群公告编辑页加载完成
    def wait_for_notice_dialog_load(self, timeout: int = 5) -> bool:
        """等待群公告编辑页加载完成"""
        logger.info(f"{LogIcon.WAIT} 等待群公告编辑页加载 (超时: {timeout}s)")
        res = self.get_attribute(_GroupSettingLocator.TOP_TV_TITLE, 'text') == '群公告'
        logger.info(f"{LogIcon.SUCCESS} 群公告页面加载状态: {res}")
        return res

    # 群公告编辑页-检查【@所有人】按钮是否存在
    def is_at_all_displayed(self) -> bool:
        """群公告编辑页 - 检查【@所有人】按钮是否存在"""
        logger.info(f"{LogIcon.FIND} 检查【@所有人】按钮是否存在")
        res = self.is_element_exist(_GroupSettingLocator.LL_AT_ALL, timeout=2)
        logger.info(f"{LogIcon.SUCCESS} @所有人按钮是否存在: {res}")
        return res

    # =========================================================================
    # 11. 群名称修改弹窗与权限提示
    # =========================================================================
    # 群名称修改-获取群名称修改弹窗的说明/权限提示文本
    def get_group_name_dialog_message(self) -> str:
        """获取群名称修改弹窗的说明/权限提示文本"""
        logger.info(f"{LogIcon.FIND} 获取群名称修改弹窗提示文本")
        res = self.get_attribute(_GroupSettingLocator.TV_SECOND, 'text', raise_exception=False)
        if not res:
            res = self.get_attribute(_GroupSettingLocator.TV_MESSAGE, 'text', raise_exception=False)
        logger.info(f"{LogIcon.SUCCESS} 获取群名称修改提示信息: '{res}'")
        return res or ""

    # =========================================================================
    # 12. 群备注修改弹窗
    # =========================================================================
    # 群备注-等待群备注/修改名称输入弹窗加载
    def wait_for_remark_dialog_load(self, nva_text: str = "群备注") -> bool:
        """等待群备注/修改名称输入弹窗加载"""
        logger.info(f"{LogIcon.WAIT} 等待群备注/修改名称输入弹窗加载: '{nva_text}'")
        title = self.get_attribute(_GroupSettingLocator.DIALOG_CONFIRM_TITLE, 'text', timeout=2, raise_exception=False)
        res = (nva_text in title) if title else False
        logger.info(f"{LogIcon.SUCCESS} 弹窗加载状态: {res}, 当前标题: '{title}'")
        return res

    # 群备注-输入群备注/名称文本内容
    def input_remark_content(self, text: str) -> None:
        """输入群备注/名称文本内容"""
        logger.info(f"{LogIcon.ACTION} 输入备注/名称内容: '{text}'")
        self.send_keys(_GroupSettingLocator.REMARK_DIALOG_INPUT, text)

    # =========================================================================
    # 13. 我在本群昵称修改业务流
    # =========================================================================
    # 我在本群昵称-修改我在本群昵称业务流
    def change_my_group_nickname(self, nickname: str, action: str = "confirm") -> None:
        """修改我在本群昵称业务流（支持 confirm 确认或 cancel 取消）"""
        logger.info(f"{LogIcon.SETUP} 准备修改【我在本群昵称】为: '{nickname}', 操作: 【{action}】")
        self.click_chat_name_forme()
        self.wait_for_remark_dialog_load(nva_text="我在本群")
        self.input_remark_content(nickname)
        if action == "confirm":
            self.click_tv_confirm_button()
        else:
            self.click_tv_cancel_button()
        logger.info(f"{LogIcon.SUCCESS} 完成修改【我在本群昵称】为: '{nickname}', 执行【{action}】")

    # 我在本群昵称-获取当前【我在本群昵称】显示的文本
    def get_my_group_nickname(self) -> str:
        """获取当前【我在本群昵称】显示的文本"""
        logger.info(f"{LogIcon.FIND} 获取当前【我在本群昵称】显示的文本")
        time.sleep(0.25)
        element = self._scroll_find_element(_GroupSettingLocator.GROUP_NAME_FORME_NVA_TV)
        if element:
            res = self.read_element_attr(element, "text")
            logger.info(f"{LogIcon.SUCCESS} 获取当前【我在本群昵称】文本: '{res}'")
            return res or ""
        logger.warning(f"{LogIcon.FAIL} 未找到【我在本群昵称】元素")
        return ""




