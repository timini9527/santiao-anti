"""
跨端定位器动态加载与智能分发中枢 (Cross-Platform Locator Manager)
根据当前设备类型 (Android / HarmonyOS NEXT / iOS) 自动透明路由元素定位器
"""
import inspect
import threading
from contextlib import contextmanager
from typing import Any, Iterator, Optional, Tuple, Type

_thread_local = threading.local()

_HARMONY_PLATFORMS = ("harmonyos", "openharmony", "hos")
_IOS_PLATFORMS = ("ios", "apple", "xcuitest")


class LocatorNotAdaptedError(RuntimeError):
    """跨端定位器未适配异常：当 iOS 或鸿蒙端落入 Android 专属定位策略时立即阻断并指明缺失项。"""


def normalize_platform_name(platform: Optional[str]) -> str:
    """将平台名称归一化为标准小写标识：'android' / 'harmonyos' / 'ios'。"""
    raw = str(platform or "android").strip().lower()
    if raw in _HARMONY_PLATFORMS:
        return "harmonyos"
    if raw in _IOS_PLATFORMS:
        return "ios"
    return "android"


def is_locator_tuple(value: Any) -> bool:
    """判断对象是否为标准 (strategy, value) 二元组元素定位器。"""
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and isinstance(value[0], str)
        and isinstance(value[1], str)
    )


def is_android_exclusive_locator(locator: Any) -> bool:
    """判断定位器是否使用了仅 Android UiAutomator2 有效的专属定位策略。"""
    if not isinstance(locator, (tuple, list)) or len(locator) != 2:
        return False
    by = str(locator[0]).strip().lower()
    val = str(locator[1])
    if by in ("-android uiautomator", "android_uiautomator"):
        return True
    if ":id/" in val or "android.widget." in val or "android.view." in val:
        return True
    return False


def validate_locator_for_platform(
    locator: Any,
    platform: str,
    source: str = "",
) -> Tuple[str, str]:
    """校验定位器是否与目标平台兼容，在 iOS / 鸿蒙上命中 Android 专属定位器时立即显式报错。"""
    norm_plat = normalize_platform_name(platform)
    if norm_plat in ("ios", "harmonyos") and is_android_exclusive_locator(locator):
        src_hint = f" [{source}]" if source else ""
        raise LocatorNotAdaptedError(
            f"跨端定位器未适配 [{norm_plat}] 平台{src_hint}："
            f"当前解析到 Android 专属定位器 {locator!r}，请先补齐对应平台定位器后再运行。"
        )
    if isinstance(locator, list) and len(locator) == 2:
        return (str(locator[0]), str(locator[1]))
    return locator


class LazyLocator:
    """
    平台无关的延迟元素定位器引用：
    1. 在模块 import 期、类属性定义期与实参求值期均不绑定具体平台，彻底消除导入期冻死 Android 与双端切换串台；
    2. 传入 BasePage 方法时由实例固化的 self._platform_name 实时解析目标平台定位器；
    3. 实现完整序列协议（__iter__ / __len__ / __getitem__），无缝兼容历史 *locator 解包写法。
    """

    __slots__ = ("locator_cls", "attr_name", "call_args", "call_kwargs", "_is_call")

    def __init__(
        self,
        locator_cls: Type,
        attr_name: str,
        call_args: tuple = (),
        call_kwargs: Optional[dict[str, Any]] = None,
        is_call: bool = False,
    ) -> None:
        self.locator_cls = locator_cls
        self.attr_name = attr_name
        self.call_args = call_args
        self.call_kwargs = call_kwargs or {}
        self._is_call = is_call

    def resolve(self, platform: Optional[str] = None) -> Tuple[str, str]:
        """按指定平台（或当前上下文平台）实时解析最终 (strategy, value) 定位器元组。"""
        target_platform = normalize_platform_name(
            platform if platform is not None else LocatorPlatformManager.get_current_platform()
        )
        cls_name = getattr(self.locator_cls, "__name__", str(self.locator_cls))
        raw_attr = self.locator_cls._resolve_attr_for_platform(self.attr_name, target_platform)
        result = raw_attr(*self.call_args, **self.call_kwargs) if self._is_call else raw_attr
        return validate_locator_for_platform(
            result,
            target_platform,
            source=f"{cls_name}.{self.attr_name}",
        )

    def __iter__(self) -> Iterator[str]:
        return iter(self.resolve())

    def __len__(self) -> int:
        return len(self.resolve())

    def __getitem__(self, index: Any) -> Any:
        return self.resolve()[index]

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, LazyLocator):
            return (
                self.locator_cls is other.locator_cls
                and self.attr_name == other.attr_name
                and self.call_args == other.call_args
                and self.call_kwargs == other.call_kwargs
                and self._is_call == other._is_call
            )
        if isinstance(other, tuple):
            return self.resolve() == other
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.locator_cls, self.attr_name, self._is_call, self.call_args))

    def __repr__(self) -> str:
        cls_name = getattr(self.locator_cls, "__name__", str(self.locator_cls))
        if self._is_call:
            return f"<LazyLocator {cls_name}.{self.attr_name}(...)>"
        return f"<LazyLocator {cls_name}.{self.attr_name}>"


class LazyLocatorMethod:
    """动态参数化定位器方法延迟代理：调用后生成 LazyLocator，将平台路由推迟至 BasePage 执行期。"""

    __slots__ = ("locator_cls", "attr_name")

    def __init__(self, locator_cls: Type, attr_name: str) -> None:
        self.locator_cls = locator_cls
        self.attr_name = attr_name

    def __call__(self, *args: Any, **kwargs: Any) -> LazyLocator:
        return LazyLocator(
            self.locator_cls,
            self.attr_name,
            call_args=args,
            call_kwargs=kwargs,
            is_call=True,
        )

    def __repr__(self) -> str:
        cls_name = getattr(self.locator_cls, "__name__", str(self.locator_cls))
        return f"<LazyLocatorMethod {cls_name}.{self.attr_name}>"


class LocatorPlatformManager:
    """
    工业级设备平台状态感知中枢 (Driver-Bound 实例级线程隔离架构)：
    核心设计准则：
    1. 彻底废除进程级全局单例状态，严禁跨设备、跨线程污染；
    2. 优先感知当前线程绑定的独立平台 (Thread-Local)，支持多端异构并发；
    3. 调用栈上下文安全嗅探：精确探测正在调用的 Page 实例或 Driver 属性；
    4. 严格安全的基线回退机制：在脱离任何 Driver 或上下文的裸调用场景下，
       默认安全回退到基线平台 'android'，坚决杜绝全局环境变量配置对纯安卓设备的隐式串扰。
    """
    _config_platform_cache: Optional[str] = None

    @classmethod
    def get_thread_platform(cls) -> Optional[str]:
        """获取当前线程绑定的独立平台"""
        return getattr(_thread_local, "platform", None)

    @classmethod
    def set_thread_platform(cls, platform: Optional[str]) -> None:
        """为当前线程独立绑定平台（严格线程隔离，互不干扰）"""
        _thread_local.platform = platform.strip().lower() if platform else None

    @classmethod
    def detect_caller_platform(cls) -> Optional[str]:
        """
        调用栈上下文主动嗅探：
        向上遍历调用帧，探测调用方 Page 实例绑定的 self._platform_name 或 self.driver。
        加入防重入保护，严禁触发 __getattr__ 导致死循环。
        """
        if getattr(_thread_local, "_detecting_active", False):
            return None

        _thread_local._detecting_active = True
        try:
            frame = inspect.currentframe()
            for _ in range(6):
                if frame is None:
                    break
                frame = frame.f_back
                if frame is None:
                    break
                caller_self = frame.f_locals.get("self")
                if caller_self is None:
                    continue

                # 2. 核心防御：若是定位器代理本身，严禁访问其属性，直接跳过！
                if type(caller_self).__name__ == "DynamicLocatorProxy":
                    continue

                # 3. 安全获取 driver：直接查对象的 __dict__，绝不触发任何动态 __getattr__
                caller_dict = getattr(caller_self, "__dict__", None)
                if not isinstance(caller_dict, dict):
                    continue

                # 1. 优先直接获取 BasePage 绑定的平台标识
                p_page = caller_dict.get("_platform_name")
                if p_page:
                    return str(p_page).strip().lower()

                driver = caller_dict.get("driver")
                if driver is None:
                    continue

                # 2. 显式平台标记判断
                p_attr = getattr(driver, "_platform_name", None)
                if p_attr:
                    return str(p_attr).strip().lower()

                # 3. 鸿蒙原生驱动判断
                if "harmony" in type(driver).__name__.lower():
                    return "harmonyos"

                # 4. Appium Capabilities 判断
                caps = getattr(driver, "capabilities", None) or getattr(driver, "caps", None)
                if isinstance(caps, dict):
                    p_cap = (
                        caps.get("platformName")
                        or caps.get("appium:platformName")
                        or caps.get("automationName")
                        or caps.get("appium:automationName")
                    )
                    if p_cap:
                        p_str = str(p_cap).strip().lower()
                        if p_str in ("harmonyos", "openharmony", "hos"):
                            return "harmonyos"
                        elif p_str in ("android", "uiautomator2"):
                            return "android"
                        elif p_str in ("ios", "apple", "xcuitest"):
                            return "ios"
        except Exception:
            pass
        finally:
            _thread_local._detecting_active = False
        return None

    @classmethod
    def get_current_platform(cls) -> str:
        """
        获取当前执行的被测平台标识 (小写：'android' / 'harmonyos' / 'ios')
        优先级：
          1. 当前线程绑定的独立平台 (多设备并发隔离，最高优先级)
          2. 调用栈 Page 上下文 Driver 探测 (多设备单线程交替调用)
          3. 默认安全基线回退 'android' (彻底斩断全局环境变量串扰)
        """
        # 1. 优先读取当前线程独立绑定的平台 (Thread-Local 隔离)
        thread_plat = cls.get_thread_platform()
        if thread_plat:
            return thread_plat

        # 2. 调用栈当前操作的 Page 实例探测
        caller_plat = cls.detect_caller_platform()
        if caller_plat:
            return caller_plat

        # 3. 严格安全的基线回退：坚决杜绝全局环境变量 PLATFORM 对无上下文调用的隐式串扰
        return "android"

    @classmethod
    def set_current_platform(cls, platform: str) -> None:
        """兼容保留接口：仅更新当前线程的绑定，禁止修改全局进程状态"""
        if platform:
            clean_plat = platform.strip().lower()
            cls.set_thread_platform(clean_plat)

    @classmethod
    @contextmanager
    def use_platform(cls, platform: str):
        """上下文管理器：安全临时切换定位器平台，退出后自动还原"""
        old_thread = cls.get_thread_platform()
        cls.set_thread_platform(platform)
        try:
            yield
        finally:
            cls.set_thread_platform(old_thread)

    @classmethod
    def reset(cls) -> None:
        """重置当前线程平台缓存状态"""
        cls.set_thread_platform(None)


class DynamicLocatorMeta(type):
    """
    工业级跨端定位器元类 (Metaclass)：
    1. 彻底消除 `if TYPE_CHECKING:` 与 `else: XxxLocator = DynamicLocatorProxy(...)` 的双分支定义冲突，
       让跨端定位器直接声明为标准 Python 类（如 `class ChatLocator(ChatLocatorIos, _ChatLocatorAndroid, ChatLocatorHos, metaclass=DynamicLocatorMeta):`），
       使 IDE 的 Ctrl + 鼠标左键 100% 原生直达对应平台定位器文件中的变量定义位置；
    2. 运行时在 __new__ 阶段自动将代理类的物理基类重置为 (object,)，杜绝多继承静态属性遮蔽与 MRO 冲突；
    3. 运行时通过元类 __getattr__ 拦截所有定位器属性与方法访问，根据当前设备平台实时透明路由。
    """

    def __new__(mcs, name: str, bases: tuple, namespace: dict, **kwargs):
        if "_android_cls" in namespace:
            return super().__new__(mcs, name, (object,), namespace)

        resolved_bases = tuple(
            b._resolve_target_cls()
            if isinstance(b, DynamicLocatorMeta) and "_android_cls" in b.__dict__
            else b
            for b in bases
        )
        return type(name, resolved_bases, namespace)

    def _resolve_target_cls_for_platform(cls, platform: str) -> Type:
        """按显式指定的平台标识解析对应的物理定位器实现类。"""
        android_cls = type.__getattribute__(cls, "_android_cls")
        harmony_cls = type.__getattribute__(cls, "_harmony_cls")
        ios_cls = type.__getattribute__(cls, "_ios_cls")
        norm_plat = normalize_platform_name(platform)
        if norm_plat == "harmonyos":
            return harmony_cls or android_cls
        if norm_plat == "ios":
            return ios_cls or android_cls
        return android_cls

    def _resolve_target_cls(cls) -> Type:
        return cls._resolve_target_cls_for_platform(LocatorPlatformManager.get_current_platform())

    def _resolve_attr_for_platform(cls, name: str, platform: str) -> Any:
        """按显式指定平台获取目标属性或方法（缺失时优雅回退至 Android 基础类）。"""
        target_cls = cls._resolve_target_cls_for_platform(platform)
        android_cls = type.__getattribute__(cls, "_android_cls")

        if hasattr(target_cls, name):
            return getattr(target_cls, name)

        if hasattr(android_cls, name):
            return getattr(android_cls, name)

        target_name = getattr(target_cls, "__name__", str(target_cls))
        base_name = getattr(android_cls, "__name__", str(android_cls))
        raise AttributeError(
            f"跨端元素定位器代理错误: 平台 '{normalize_platform_name(platform)}' 对应的 "
            f"[{target_name}] 及基础类 [{base_name}] 均未定义属性或方法: '{name}'"
        )

    def _lookup_sample_attr(cls, name: str) -> Any:
        """在不依赖当前运行平台的情况下嗅探属性定义形态（用于区分定位器元组、动态方法与纯字符串常量）。"""
        for attr_key in ("_android_cls", "_harmony_cls", "_ios_cls"):
            candidate_cls = type.__getattribute__(cls, attr_key)
            if candidate_cls is not None and hasattr(candidate_cls, name):
                return getattr(candidate_cls, name)
        android_cls = type.__getattribute__(cls, "_android_cls")
        base_name = getattr(android_cls, "__name__", str(android_cls))
        raise AttributeError(
            f"跨端元素定位器代理错误: [{cls.__name__}] 及其基础类 [{base_name}] 均未定义属性或方法: '{name}'"
        )

    def __getattr__(cls, name: str) -> Any:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)

        sample = cls._lookup_sample_attr(name)

        # 1. 标准定位器二元组：返回平台无关的 LazyLocator，推迟至 BasePage 实例按 self._platform_name 解析
        if is_locator_tuple(sample):
            return LazyLocator(cls, name)

        # 2. 动态参数化定位器方法：返回 LazyLocatorMethod，调用后生成 LazyLocator
        if callable(sample):
            return LazyLocatorMethod(cls, name)

        # 3. 纯字符串/配置常量（如 PACKAGE_ID / AVATAR_ID 等）：直接按当前上下文平台返回具体值
        return cls._resolve_attr_for_platform(name, LocatorPlatformManager.get_current_platform())

    def __dir__(cls):
        target_cls = cls._resolve_target_cls()
        android_cls = type.__getattribute__(cls, "_android_cls")
        attrs = set(dir(target_cls)) | set(dir(android_cls))
        return sorted(attrs)

    def __repr__(cls) -> str:
        try:
            target_cls = cls._resolve_target_cls()
            target_name = getattr(target_cls, "__name__", str(target_cls))
            return f"<DynamicLocatorMeta(active_class='{target_name}')>"
        except Exception:
            return super().__repr__()


class DynamicLocatorProxy:
    """
    工业级通用元素定位器透明代理类：
    1. 动态拦截属性或方法访问，根据当前平台无感路由至对应的平台定位器实现；
    2. 支持静态元组定位器 (By, Value) 与动态参数化定位器方法 (classmethod)；
    3. 支持优雅回退机制：当定制平台定位器尚未覆盖时，自动平滑回退至 Android 通用定位器；
    4. 完整暴露 dir() 与 docstring，全面保障 IDE 智能提示与静态类型检查。
    """
    def __init__(self, android_cls: Type, harmony_cls: Optional[Type] = None, ios_cls: Optional[Type] = None):
        self._android_cls = android_cls
        self._harmony_cls = harmony_cls
        self._ios_cls = ios_cls

    def _resolve_target_cls(self) -> Type:
        plat = LocatorPlatformManager.get_current_platform()
        if plat in ("harmonyos", "openharmony", "hos"):
            return self._harmony_cls or self._android_cls
        elif plat in ("ios", "apple"):
            return self._ios_cls or self._android_cls
        return self._android_cls

    def __mro_entries__(self, bases):
        """
        PEP 560 标准继承协议：
        当子类定位器显式继承 DynamicLocatorProxy 实例（如 class _LoginLocatorAndroid(CommonLocator):）时，
        将其平滑解析为真实的底层物理基类，彻底杜绝 Python 将 DynamicLocatorProxy 误作为元类 (metaclass) 调用的隐患。
        """
        target_cls = self._resolve_target_cls()
        return (target_cls,)

    def __getattr__(self, name: str) -> Any:
        target_cls = self._resolve_target_cls()

        # 1. 优先从当前平台的专属 Locator 中获取属性或方法
        if hasattr(target_cls, name):
            attr = getattr(target_cls, name)
            return attr

        # 2. 优雅回退：若专属 Locator 未特别覆盖，安全回退至 Android 基础定位器
        if hasattr(self._android_cls, name):
            return getattr(self._android_cls, name)

        target_name = getattr(target_cls, "__name__", str(target_cls))
        base_name = getattr(self._android_cls, "__name__", str(self._android_cls))
        raise AttributeError(
            f"跨端元素定位器代理错误: 平台 '{LocatorPlatformManager.get_current_platform()}' 对应的 "
            f"[{target_name}] 及基础类 [{base_name}] 均未定义属性或方法: '{name}'"
        )

    def __dir__(self):
        target_cls = self._resolve_target_cls()
        attrs = set(dir(target_cls)) | set(dir(self._android_cls))
        return sorted(attrs)

    def __repr__(self) -> str:
        try:
            target_cls = self._resolve_target_cls()
            target_name = getattr(target_cls, "__name__", str(target_cls))
            return f"<DynamicLocatorProxy(active_class='{target_name}')>"
        except Exception:
            base_name = getattr(self._android_cls, "__name__", str(self._android_cls))
            return f"<DynamicLocatorProxy(base='{base_name}')>"
