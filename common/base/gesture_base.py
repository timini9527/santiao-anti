import time
from typing import Any, Optional

import allure
from selenium.webdriver import ActionChains
from selenium.webdriver.common.actions import interaction
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.pointer_input import PointerInput
from selenium.webdriver.remote.webelement import WebElement

from common.base.element_base import ElementBase
from common.base.page_core import FATAL_DRIVER_EXCEPTIONS
from core.logger_utils import LogIcon, logger
from locators.common.common_locator import CommonLocator


class GestureBase(ElementBase):
    """触摸、手势、滑动、滚动查找、DOM 变化检测与网格布局计算基类。"""

    @allure.step("获取网格/列表布局指标")
    def get_grid_layout_metrics(self, container_locator: Any, item_locator: Any) -> dict[str, Any]:
        """
        计算容器与网格元素的布局指标。
        :param container_locator: 容器定位符
        :param item_locator: 列表/网格内单个元素的定位符
        :return: 包含布局元数据的字典
        """
        logger.info(f"{LogIcon.FIND} 正在计算布局指标: 容器={container_locator}, 元素={item_locator}")
        try:
            container = self.find_element(container_locator, "visibility", timeout=2)
            item = self.find_element(item_locator, "visibility", timeout=2)

            if not container or not item:
                logger.warning(f"{LogIcon.WARN} 未能获取到足够的元素进行布局计算")
                return {}

            c_rect = self.get_element_rect(container)
            i_rect = self.get_element_rect(item)

            # 核心几何计算
            pkg_per_row = c_rect["width"] // i_rect["width"]
            pkg_per_col = c_rect["height"] // i_rect["height"]
            stride_y = int(i_rect["height"] * 1.05)  # 默认 5% 的步进冗余

            metrics = {
                "container_rect": c_rect,                    # 容器整体的尺寸和屏幕坐标 (x, y, width, height)
                "item_rect": i_rect,                         # 单个子元素的尺寸和屏幕坐标 (x, y, width, height)
                "item_height": i_rect["height"],             # 单个子元素的高度（像素）
                "item_width": i_rect["width"],               # 单个子元素的宽度（像素）
                "pkg_per_row": pkg_per_row,                  # 网格中每一行能容纳的元素个数
                "pkg_per_col": pkg_per_col,                  # 网格中每一列能容纳的元素个数（即一屏显示多少行）
                "max_per_screen": pkg_per_row * pkg_per_col, # 满屏状态下最多能显示的元素总数
                "stride_y": stride_y,                        # 滑动一行的基准距离（已包含 5% 的行间距冗余）
                "container_top_y": c_rect["y"],              # 容器的顶部 Y 坐标（用于判断第一排元素是否被顶部遮挡/裁切）
            }
            logger.info(f"{LogIcon.SUCCESS} 布局指标计算完成: {metrics}")
            return metrics
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 布局指标计算失败: {e}")
            return {}

    @allure.step("获取元素中心点坐标")
    def get_element_center(self, element: WebElement) -> tuple[int, int]:
        """
        获取元素的中心点坐标。
        :param element: 目标元素
        :return: (x, y) 坐标元组
        """
        rect = self.get_element_rect(element)
        if not rect or float(rect.get("width", 0) or 0) <= 0 or float(rect.get("height", 0) or 0) <= 0:
            raise ValueError(f"元素矩形区域无效，无法计算中心坐标: {rect}")
        return int(rect["x"] + rect["width"] / 2), int(rect["y"] + rect["height"] / 2)

    @allure.step("通过坐标进行点击: {x}, {y}")
    def click_by_coordinate(self, x: int | float, y: int | float) -> None:
        """跨平台点击固定坐标（统一复用 tap_point，避免废弃 driver.tap 在 iOS/鸿蒙下失效）。"""
        self.tap_point(x=x, y=y, duration=80)
        logger.info(f"{LogIcon.ACTION} [{self._platform_name}] 通过坐标进行点击，点击坐标: ({x}, {y})")

    @allure.step("长按元素，获取弹窗")
    def long_press_action(self, found_ele: WebElement, hold_time: int = 1000) -> None:
        """
        三端统一长按元素（Android longClickGesture / iOS touchAndHold / HarmonyOS 坐标 longClickGesture），
        异常时自动回退至 W3C Action 中心点长按。
        """
        try:
            if self._platform_name == "ios":
                x, y = self.get_element_center(found_ele)
                self.driver.execute_script(
                    "mobile: touchAndHold",
                    {"x": int(x), "y": int(y), "duration": max(0.5, hold_time / 1000.0)},
                )
                logger.info(f"{LogIcon.SUCCESS} [ios] 使用 XCUITest mobile: touchAndHold 坐标长按成功: ({x}, {y})")
            elif self._platform_name == "harmonyos":
                x, y = self.get_element_center(found_ele)
                self.driver.execute_script(
                    "mobile: longClickGesture",
                    {"x": int(x), "y": int(y), "duration": int(hold_time)},
                )
                logger.info(f"{LogIcon.SUCCESS} [harmonyos] 使用鸿蒙原生 mobile: longClickGesture 长按成功: ({x}, {y})")
            else:
                self.driver.execute_script(
                    "mobile: longClickGesture",
                    {"elementId": found_ele.id, "duration": int(hold_time)},
                )
                logger.info(f"{LogIcon.SUCCESS} [android] 使用 Appium 原生 longClickGesture 长按元素成功")
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} [{self._platform_name}] 原生长按失败: {e}，尝试 W3C Action 坐标长按")
            try:
                x, y = self.get_element_center(found_ele)
                actions, _ = self.init_w3c_actions()
                actions.w3c_actions.pointer_action.move_to_location(x, y)
                actions.w3c_actions.pointer_action.pointer_down()
                actions.w3c_actions.pointer_action.pause(hold_time / 1000.0)
                actions.w3c_actions.pointer_action.pointer_up()
                actions.perform()
                logger.info(f"{LogIcon.SUCCESS} [{self._platform_name}] 使用 W3C Action 坐标长按成功")
            except Exception as w3c_err:
                logger.error(f"{LogIcon.FAIL} 长按操作彻底失败: {w3c_err}")
                raise w3c_err
        time.sleep(0.5)

    @allure.step("初始化 W3C 动作链及触控笔输入源")
    def init_w3c_actions(self) -> tuple[ActionChains, PointerInput]:
        """
        初始化 W3C 动作链及触控笔输入源：
        1. 初始化基础动作链对象；
        2. 创建一个触控类型的指针输入源，并命名为 "finger"；
        3. 通过 ActionBuilder 将触控输入源绑定到动作链的 w3c_actions 属性中。
        :return: ActionChains 和 PointerInput 对象
        """
        actions = ActionChains(self.driver)
        touch_input = PointerInput(interaction.POINTER_TOUCH, "finger")
        actions.w3c_actions = ActionBuilder(self.driver, mouse=touch_input)
        return actions, touch_input

    @allure.step("在指定坐标按下并悬停")
    def pointer_down_and_hold(self, actions: ActionChains, x: int, y: int, duration: float = 1.0) -> None:
        """
        在指定坐标按下并悬停。
        :param actions: ActionChains 对象（需已初始化好 w3c_actions）
        :param x: X 坐标
        :param y: Y 坐标
        :param duration: 悬停时间（秒）
        """
        actions.w3c_actions.pointer_action.move_to_location(x, y)
        actions.w3c_actions.pointer_action.pointer_down()
        actions.w3c_actions.pointer_action.pause(duration)
        actions.perform()

    @allure.step("在指定坐标抬起手指")
    def pointer_up_at_location(self, touch_input: PointerInput, x: int, y: int) -> None:
        """
        在指定坐标抬起手指（释放触控）。
        :param touch_input: 初始化时使用的 PointerInput 对象
        :param x: 当前手指所在的 X 坐标
        :param y: 当前手指所在的 Y 坐标
        """
        actions = ActionChains(self.driver)
        actions.w3c_actions = ActionBuilder(self.driver, mouse=touch_input)
        # 必须先移动到当前坐标，防止 InvalidArgumentException
        actions.w3c_actions.pointer_action.move_to_location(x, y)
        actions.w3c_actions.pointer_action.pointer_up()
        actions.perform()

    @allure.step("执行滑动操作，A->B 任意区域")
    def perform_gesture(
        self,
        start_elem: WebElement,
        end_elem: WebElement,
        hold_duration: float = 0.5,
        hover_duration: float = 1.0,
    ) -> None:
        """
        执行滑动操作，从 A->B 任意区域。
        :param start_elem: 起始元素
        :param end_elem: 结束元素
        :param hold_duration: 起点按下停顿时长（秒，默认 0.5s）
        :param hover_duration: 终点悬停停顿时长（秒，默认 1.0s）
        """
        start_x, start_y = self.get_element_center(start_elem)
        end_x, end_y = self.get_element_center(end_elem)

        actions, _ = self.init_w3c_actions()

        # 步骤 A：手指移动到起点并按下停顿
        actions.w3c_actions.pointer_action.move_to_location(start_x, start_y)
        actions.w3c_actions.pointer_action.pointer_down()
        if hold_duration > 0:
            actions.w3c_actions.pointer_action.pause(hold_duration)

        # 步骤 B：手指滑动到终点区域
        actions.w3c_actions.pointer_action.move_to_location(end_x, end_y)

        # 步骤 C：在终点上方悬停停顿后松手
        if hover_duration > 0:
            actions.w3c_actions.pointer_action.pause(hover_duration)

        actions.w3c_actions.pointer_action.pointer_up()
        actions.perform()

    @allure.step("跨平台坐标强点 (模拟人类手指真实触摸)")
    def tap_point(
        self,
        click_elem: Optional[WebElement] = None,
        x: Optional[float] = None,
        y: Optional[float] = None,
        duration: int = 300,
    ) -> None:
        """
        按驱动能力选择鸿蒙原生手势或 W3C Action 模拟坐标触摸。
        :param click_elem: 点击元素（如果传入，将自动计算元素的中心点坐标）
        :param x: 目标点的 X 坐标（在不传入 click_elem 时必须提供）
        :param y: 目标点的 Y 坐标（在不传入 click_elem 时必须提供）
        :param duration: 持续时间，毫秒
        """
        try:
            if click_elem:
                center_x, center_y = self.get_element_center(click_elem)
            elif x is not None and y is not None:
                center_x = x
                center_y = y
            else:
                logger.error(f"{LogIcon.FAIL} 坐标强点失败: 必须提供 click_elem 或者具体的 (x, y) 坐标参数")
                return

            logger.info(f"{LogIcon.ACTION} 模拟手指点击屏幕坐标: ({center_x}, {center_y})")

            if self._platform_name == "harmonyos":
                # appium-harmonyos-driver 将 W3C ActionChains 当作局部 swipe 处理，点击需走原生 mobile 手势绕开 Component.click 5s Idle 等待
                tap_x, tap_y = int(round(center_x)), int(round(center_y))
                if duration >= 500:
                    self.driver.execute_script(
                        "mobile: longClickGesture",
                        {"x": tap_x, "y": tap_y, "duration": int(duration)},
                    )
                else:
                    self.driver.execute_script(
                        "mobile: clickGesture",
                        {"x": tap_x, "y": tap_y},
                    )
                logger.info(f"{LogIcon.SUCCESS} 鸿蒙原生手势坐标点击执行完毕: ({tap_x}, {tap_y})")
                return

            if self._platform_name == "ios" and duration < 500:
                self.driver.execute_script(
                    "mobile: tap",
                    {"x": round(float(center_x), 1), "y": round(float(center_y), 1)},
                )
                logger.info(f"{LogIcon.SUCCESS} [ios] mobile: tap 坐标点击执行完毕: ({center_x:.1f}, {center_y:.1f})")
                return

            # 3. 使用 W3C ActionChains 执行物理点击 (兼容 Appium 2.x)
            actions, _ = self.init_w3c_actions()
            actions.w3c_actions.pointer_action.move_to_location(center_x, center_y)
            actions.w3c_actions.pointer_action.pointer_down()
            actions.w3c_actions.pointer_action.pause(duration / 1000.0)  # 稍微停顿，防止点太快系统没反应
            actions.w3c_actions.pointer_action.pointer_up()
            actions.perform()

            logger.info(f"{LogIcon.SUCCESS} 坐标强点执行完毕")

        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.warning(f"{LogIcon.WARN} 坐标强点失败，尝试退回原生 click() 兜底: {e}")
            if click_elem:
                click_elem.click()

    @allure.step("检查页面 DOM 是否发生变化")
    def is_page_source_changed(self, last_source: str) -> tuple[bool, str]:
        """
        判断页面 DOM 是否有变化 (用于控制滑动翻页结束)。
        :param last_source: 上一次的 page_source
        :return: (是否有变化, 最新的 source)
        """
        current_source = self.driver.page_source
        is_changed = True
        if last_source:
            is_changed = current_source != last_source
            logger.info(f"{LogIcon.FIND} 页面 DOM 是否发生变化: {is_changed}")
            if not is_changed:
                logger.info(f"{LogIcon.SUCCESS} 页面 DOM 已无变化，认定已至边界！")
        return is_changed, current_source

    @allure.step("检查指定区域的 DOM 是否发生变化")
    def is_element_source_changed(self, locator: Any, last_element_source: str) -> tuple[bool, str]:
        """
        判断指定容器区域的内容/布局是否有变化 (用于控制列表滑动触底判定)。
        三端全定位策略无关实现：
        1. 先按实例平台解析并定位容器元素本身（兼容 Android/iOS/鸿蒙全部定位策略，不在 BasePage 硬拆 ID/XPath）；
        2. 通过 find_child_elements 读取容器内直接子节点的文本与 Y 坐标生成轻量签名（自动兼容鸿蒙父边界过滤）；
        3. 若容器不可达或当前驱动不支持相对子查找，自动降级至全页 DOM 源码比对。
        """
        try:
            container = self.find_element(
                locator,
                condition="presence",
                timeout=2,
                raise_exception=False,
                expect_missing=True,
            )
            if container is not None:
                children = self.find_child_elements(container)
                features: list[str] = []
                for el in children:
                    try:
                        text = self.read_element_attr(el, "text")
                        y = self.get_element_rect(el).get("y", 0)
                        features.append(f"{text}_{y}")
                    except FATAL_DRIVER_EXCEPTIONS:
                        raise
                    except Exception:
                        continue
                if features:
                    signature = "|".join(features)
                    is_changed = (signature != last_element_source) if last_element_source else True
                    logger.info(f"{LogIcon.FIND} 区域子元素状态是否变化: {is_changed} (签名长度: {len(signature)})")
                    return is_changed, signature
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as fast_err:
            logger.debug(f"{LogIcon.WARN} 区域子元素特征计算失败，降级至全页 DOM 源码比对: {fast_err}")

        return self.is_page_source_changed(last_element_source)

    @allure.step("执行滑动操作")
    def swipe(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: int = 500,
        toptime: int = 50,
    ) -> None:
        """
        核心滑动执行器：鸿蒙使用原生手势，Android / iOS 使用 W3C Action。
        :param duration: 滑动持续时间，默认 500 毫秒
        :param toptime: 按下起点后的短暂贴合停顿时间(ms)，默认 50 毫秒（严防触发 Android 500ms 长按阈值）
        """
        try:
            if self._platform_name == "harmonyos":
                # appium-harmonyos-driver 的 performActions 仅识别 pointer id='touch'（ActionChains 默认为 'finger' 会静默空跑），
                # 且底层 uidriver.swipe 第 5 参数为滑动速度 speed (px/s)，需由滑动距离与 duration(ms) 换算。
                sx, sy, ex, ey = int(start_x), int(start_y), int(end_x), int(end_y)
                dist = ((ex - sx) ** 2 + (ey - sy) ** 2) ** 0.5
                speed = max(200, min(15000, int(dist / max(duration, 50) * 1000)))
                logger.info(
                    f"{LogIcon.ACTION} 鸿蒙原生滑动: ({sx}, {sy}) -> "
                    f"({ex}, {ey}) | 时长: {duration}ms | 速度: {speed}px/s"
                )
                self.driver.swipe(sx, sy, ex, ey, speed)
                time.sleep(0.1)
                return

            logger.info(
                f"{LogIcon.ACTION} 滑动轨迹: ({start_x}, {start_y}) -> ({end_x}, {end_y}) | 时长: {duration}ms | 贴合: {toptime}ms"
            )
            actions, touch_input = self.init_w3c_actions()

            # 动作序列: 移动至起点 -> 按下 -> 短暂停顿贴合 -> 平滑移动至终点 -> 终点停顿(初速度归零杀死Fling惯性) -> 抬起手指
            touch_input.create_pointer_move(x=start_x, y=start_y, duration=0, origin="viewport")
            touch_input.create_pointer_down(button=0)
            touch_input.create_pause(toptime / 1000)
            touch_input.create_pointer_move(x=end_x, y=end_y, duration=duration, origin="viewport")
            touch_input.create_pause(0.2)  # 强制将抬手瞬间加速度归零，彻底杀死列表抛滑(Fling)惯性
            touch_input.create_pointer_up(button=0)
            actions.perform()
            time.sleep(0.1)
        except FATAL_DRIVER_EXCEPTIONS:
            raise
        except Exception as e:
            logger.error(f"{LogIcon.FAIL} 滑动操作失败: {e}")
            raise RuntimeError(f"执行手指手势操作失败: {e}") from e

    @allure.step("在指定的坐标边界内容固定按预定距离滑动")
    def swipe_to_distance(
        self,
        slid_type: str = "up",
        rect: Optional[dict[str, Any]] = None,
        duration: int = 300,
        times: int = 1,
        x_ratio: float = 0.5,
        y_ratio: float = 0.5,
        toptime: int = 50,
    ) -> None:
        """
        在指定字典区域的边界内计算滑动（预留 20% 安全区防误触）。
        :param slid_type: 'up'(手指上滑) / 'down'(手指下滑) / 'left'(手指左滑) / 'right'(手指右滑)
        :param x_ratio: 纵向滑动时，X 轴位置占区域宽度的比例，默认 0.5
        :param y_ratio: 横向滑动时，Y 轴位置占区域高度的比例，默认 0.5
        :param toptime: 按下贴合停顿时间(ms)，默认 50ms
        """
        if not rect:
            return

        x, y, w, h = rect["x"], rect["y"], rect["width"], rect["height"]

        target_x = int(x + w * x_ratio)
        target_y = int(y + h * y_ratio)

        # 构建防越界安全隔离区(20% ~ 80%)
        top_y = int(y + h * 0.2)
        bottom_y = int(y + h * 0.8)
        left_x = int(x + w * 0.2)
        right_x = int(x + w * 0.8)

        for _ in range(times):
            if slid_type.lower() == "up":      # 手指从下往上滑，页面下降
                start_x, start_y, end_x, end_y = target_x, bottom_y, target_x, top_y
            elif slid_type.lower() == "down":  # 手指从上往下滑，页面上升
                start_x, start_y, end_x, end_y = target_x, top_y, target_x, bottom_y
            elif slid_type.lower() == "left":  # 手指从右向左滑，页面向左移
                start_x, start_y, end_x, end_y = right_x, target_y, left_x, target_y
            elif slid_type.lower() == "right": # 手指从左向右滑，页面向右移
                start_x, start_y, end_x, end_y = left_x, target_y, right_x, target_y
            else:
                raise ValueError(f"不支持的滑动方向: {slid_type}")

            self.swipe(start_x, start_y, end_x, end_y, duration, toptime=toptime)

    @allure.step("屏幕全局滑动")
    def swipe_page(
        self,
        slid_type: str = "up",
        duration: int = 500,
        times: int = 1,
        x_ratio: float = 0.5,
        y_ratio: float = 0.5,
        toptime: int = 50,
    ) -> None:
        """全屏滑动：封装成全屏尺寸后转交 swipe_to_distance 处理。"""
        size = self.get_window_size_cached()
        rect = {"x": 0, "y": 0, "width": size["width"], "height": size["height"]}
        self.swipe_to_distance(
            slid_type=slid_type,
            rect=rect,
            duration=duration,
            times=times,
            x_ratio=x_ratio,
            y_ratio=y_ratio,
            toptime=toptime,
        )

    @allure.step("元素内局域滑动")
    def swipe_on_element(
        self,
        element: Optional[WebElement],
        slid_type: str = "left",
        duration: int = 600,
        toptime: int = 50,
    ) -> None:
        """元素内滑动：提取元素物理 rect 后转交 swipe_to_distance 处理。"""
        if element is None:
            raise ValueError("必须提供有效的元素对象")
        self.swipe_to_distance(
            slid_type=slid_type,
            rect=self.get_element_rect(element),
            duration=duration,
            times=1,
            toptime=toptime,
        )

    @allure.step("以指定固定区域(rect)的偏移中心点为起滑基准，按给定的 X/Y 偏移量进行精确滑动")
    def swipe_by_offset(
        self,
        rect: dict[str, Any],
        start_x_offset: int = 0,
        start_y_offset: int = 0,
        x_offset: int = 0,
        y_offset: int = 0,
        duration: int = 500,
        toptime: int = 50,
    ) -> None:
        """
        以指定固定区域(rect)的中心点（叠加起始偏移）为起滑基准，按给定的 X/Y 偏移量进行精确滑动。
        :param rect: 固定的安全容器边界字典 {'x':., 'y':., 'width':., 'height':.}
        :param start_x_offset: 起点相对于容器中心点的 X 轴偏移量（正数向右，负数向左）
        :param start_y_offset: 起点相对于容器中心点的 Y 轴偏移量（正数向下，负数向上）
        :param x_offset: X 轴手指偏移量（负数=手指左移/页面右偏，正数=手指右移/页面左偏）
        :param y_offset: Y 轴手指偏移量（负数=手指上移/页面下偏，正数=手指下移/页面上偏）
        :param duration: 滑动动作耗时(ms)
        :param toptime: 按下贴合停顿时间(ms)，默认 50ms
        """
        if not rect:
            raise ValueError("必须提供有效的安全区域 rect (如容器元素的 rect)")

        if x_offset == 0 and y_offset == 0:
            logger.warning(f"{LogIcon.WARN} 滑动被忽略：x_offset 和 y_offset 均为 0")
            return

        # 1. 计算滑动起点：取传入容器中心点并累加起始偏移量，防止触发系统手势
        start_x = int(rect["x"] + rect["width"] * 0.5) + start_x_offset
        start_y = int(rect["y"] + rect["height"] * 0.5) + start_y_offset

        # 2. 根据精确偏移量计算终点坐标
        end_x = start_x + x_offset
        end_y = start_y + y_offset

        # 3. 边界防溢出保护
        size = self.get_window_size_cached()
        max_x, max_y = int(size["width"]), int(size["height"])

        # 限制起点和终点坐标均在屏幕内，留 5px 的安全边距
        start_x = max(5, min(start_x, max_x - 5))
        start_y = max(5, min(start_y, max_y - 5))
        end_x = max(5, min(end_x, max_x - 5))
        end_y = max(5, min(end_y, max_y - 5))

        self.swipe(start_x, start_y, end_x, end_y, duration, toptime=toptime)
        time.sleep(0.08)

    @allure.step("极速滑动与状态检测(刷底/刷顶)")
    def swipe_page_quickly(
        self,
        element: Any = None,
        slid_type: str = "down",
        duration: int = 100,
        max_swipes: int = 10,
        item_locator: Any = None,
        toptime: int = 50,
    ) -> None:
        """智能边界嗅探：不停滑动直到 DOM (page_source) 或列表条目停止变化。"""
        if isinstance(element, str):
            slid_type = element
            element = None
        logger.info(f"{LogIcon.ACTION} 极速滑动自动探测边界启动 (Max:{max_swipes}次)")
        previous_source = ""
        previous_items_text: list[str] = []

        for i in range(max_swipes):
            # 1. 优先采用列表条目指纹比对（100% 免疫阻尼回弹坐标抖动）
            if item_locator:
                elems = self.find_elements(item_locator, timeout=1, expect_missing=True)
                # 仅提取首/末可见条目指纹（1~2 次文本读取替代全屏 N 次 RPC），边界判定完全等价
                boundary_elems = [elems[0]] if len(elems) == 1 else ([elems[0], elems[-1]] if elems else [])
                current_items_text = [t for e in boundary_elems if (t := self.read_element_attr(e, "text"))]
                if i > 0 and current_items_text and current_items_text == previous_items_text:
                    logger.info(f"{LogIcon.SUCCESS} 列表条目指纹无变化，确认已触达边界 (滑动次数: {i})")
                    break
                previous_items_text = current_items_text
            else:
                is_changed, previous_source = self.is_page_source_changed(previous_source)
                if not is_changed:
                    break
            if element:
                self.swipe_on_element(element=element, slid_type=slid_type, duration=duration, toptime=toptime)
            else:
                self.swipe_page(slid_type=slid_type, duration=duration, times=1, toptime=toptime)
            time.sleep(0.2)
        else:
            logger.warning(f"{LogIcon.WARN} 滑满上限({max_swipes}次)仍见变化，强制挂起停止")

    @allure.step("智能滚动查找指定元素")
    def scroll_to_element(
        self,
        locator: Any,
        container: Optional[WebElement] = None,
        max_swipes: int = 5,
        slid_type: str = "up",
        duration: int = 400,
        toptime: int = 50,
    ) -> WebElement | None:
        """
        [通用动作] 智能滚动查找元素：先探测当前视口，未找到则沿指定方向平滑滑动查找。
        :param locator: 元素定位符元组或 LazyLocator
        :param container: 可选的局域滑动容器 WebElement 对象（若为 None 则默认全屏滑动）
        :param max_swipes: 最大滑动查找次数，默认 5 次
        :param slid_type: 滑动方向 ('up': 手指上滑/页面下移, 'down': 手指下滑/页面上移)
        :param duration: 每次滑动动作耗时(ms)，默认 400ms
        :param toptime: 按下起点贴合停顿时间(ms)，默认 50ms
        :return: 找到的 WebElement 对象，若未找到返回 None
        """
        element = self.find_element(locator, timeout=1, raise_exception=False, expect_missing=True)
        if element:
            return element

        for i in range(max_swipes):
            if container:
                self.swipe_on_element(container, slid_type=slid_type, duration=duration, toptime=toptime)
            else:
                self.swipe_page(slid_type=slid_type, duration=duration, times=1, toptime=toptime)
            time.sleep(0.3)
            element = self.find_element(locator, timeout=1, raise_exception=False, expect_missing=True)
            if element:
                logger.info(f"{LogIcon.SUCCESS} 滑动第 {i + 1} 次成功找到元素: {locator}")
                return element

        logger.warning(f"{LogIcon.WARN} 滑动 {max_swipes} 次后仍未找到目标元素: {locator}")
        return None

    @allure.step("按文本跨平台滚动查找元素: {text}")
    def scroll_to_text(
        self,
        text: str,
        exact: bool = True,
        container: Optional[WebElement] = None,
        max_swipes: int = 8,
        slid_type: str = "up",
    ) -> Optional[WebElement]:
        """三端统一滚动查找包含指定文本的控件（定位表达式统一由 CommonLocator.get_element_by_text 按平台路由）。"""
        locator = CommonLocator.get_element_by_text(text, exact=exact)
        return self.scroll_to_element(
            locator=locator,
            container=container,
            max_swipes=max_swipes,
            slid_type=slid_type,
        )

