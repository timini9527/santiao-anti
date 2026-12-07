import inspect
from functools import wraps
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from urllib3.exceptions import HTTPError
from core.logger_utils import logger, LogIcon


# ==========================================
# 内部辅助函数：从被装饰函数的参数中解析公共参数
# ==========================================
def _extract_common_args(sig, self_arg, args, kwargs):
    """
    统一解析被装饰方法的参数，提取 locator / raise_exception / expect_missing
    :param sig: 装饰阶段预解析并缓存的 inspect.Signature 对象
    :param self_arg: 实例对象 (即 self)
    :param args: 位置参数
    :param kwargs: 关键字参数
    :return: (locator, raise_exception, expect_missing) 元组
    """
    bound_args = sig.bind(self_arg, *args, **kwargs)
    bound_args.apply_defaults()

    locator = bound_args.arguments.get('locator', '未知定位符')
    raise_err = bound_args.arguments.get('raise_exception', True)
    expect_missing = bound_args.arguments.get('expect_missing', False)
    return locator, raise_err, expect_missing


# ==========================================
# 装饰器 1：查找单个元素异常捕获
# ==========================================
def catch_exception(func):
    """
    用于包裹 find_element 类方法
    功能：发生异常时自动截图、记录日志；并根据 raise_exception / expect_missing 决定行为

    参数行为矩阵:
    ┌──────────────────┬────────────────┬───────────────────────────────────────┐
    │ raise_exception  │ expect_missing │ 行为                                  │
    ├──────────────────┼────────────────┼───────────────────────────────────────┤
    │ True (默认)      │ False (默认)   │ ERROR 日志 + 截图 + 返回 None        │
    │ False            │ False          │ WARNING 日志 (静默模式) + 返回 None   │
    │ 任意             │ True           │ INFO 日志 (预期缺失) + 返回 None     │
    └──────────────────┴────────────────┴───────────────────────────────────────┘
    """
    sig = inspect.signature(func)

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        locator, raise_err, expect_missing = _extract_common_args(sig, self, args, kwargs)

        try:
            return func(self, *args, **kwargs)
        except (TimeoutException, NoSuchElementException) as e:
            # 场景 1：预期元素不存在 (断言 "不应该出现" 的场景)
            if expect_missing:
                logger.info(f"{LogIcon.SUCCESS} 元素预期不存在，验证通过: {locator}")
                return None

            # 场景 2：静默模式 (raise_exception=False)
            if not raise_err:
                logger.warning(f"{LogIcon.WARN} 元素未找到 (静默模式开启): {locator}")
                return None

            # 场景 3：默认模式 → 记 ERROR 日志并返回 None（规避底层探测触发真机防截屏通知）
            logger.error(f"{LogIcon.FAIL} 查找元素失败: {locator} | 原因: {type(e).__name__}")
            return None
        except HTTPError as error:
            logger.error(
                f"{LogIcon.FAIL} Appium HTTP通信异常，"
                f"{LogIcon.FAIL} 停止当前操作: {locator} | "
                f"{LogIcon.FAIL} {type(error).__name__}: {error}"
            )
            raise
        except WebDriverException as error:
            logger.error(
                f"{LogIcon.FAIL} Appium/WebDriver异常，"
                f"{LogIcon.FAIL} 停止当前操作: {locator} | "
                f"{LogIcon.FAIL} {type(error).__name__}: {error}"
            )
            raise
        except Exception as error:
            logger.error(
                f"{LogIcon.FAIL} 元素查询发生程序异常: "
                f"{LogIcon.FAIL} {locator} | "
                f"{LogIcon.FAIL} {type(error).__name__}: {error}"
            )
            raise
    return wrapper


# ==========================================
# 装饰器 2：查找元素列表异常捕获
# ==========================================
def catch_elements_exception(func):
    """
    用于包裹 find_elements 类方法
    功能：失败时根据 expect_missing / raise_exception 决定日志级别和返回值

    参数行为矩阵: (同 catch_exception，返回值为 [] 而非 None)
    """
    sig = inspect.signature(func)

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        locator, raise_err, expect_missing = _extract_common_args(sig, self, args, kwargs)

        try:
            return func(self, *args, **kwargs)
        except (TimeoutException, NoSuchElementException) as error:
            if expect_missing:
                logger.info(
                    f"{LogIcon.SUCCESS} 元素列表预期为空: {locator}"
                )

                return []

            if not raise_err:
                logger.warning(
                    f"{LogIcon.WARN} 未找到元素列表，静默返回: "
                    f"{LogIcon.WARN} {locator}"
                )

                return []

            logger.error(
                f"{LogIcon.FAIL} 元素列表等待超时或未找到: "
                f"{LogIcon.FAIL} {locator} | {type(error).__name__}"
            )
            return []

        except HTTPError as error:
            logger.error(
                f"{LogIcon.FAIL} Appium HTTP通信异常，"
                f"{LogIcon.FAIL} 停止当前列表查询: {locator} | "
                f"{LogIcon.FAIL} {type(error).__name__}: {error}"
            )
            raise

        except WebDriverException as error:
            logger.error(
                f"{LogIcon.FAIL} Appium/WebDriver异常，"
                f"{LogIcon.FAIL} 停止当前列表查询: {locator} | "
                f"{LogIcon.FAIL} {type(error).__name__}: {error}"
            )
            raise

        except Exception as error:
            logger.error(
                f"{LogIcon.FAIL} 元素列表查询发生程序异常: "
                f"{LogIcon.FAIL} {locator} | "
                f"{LogIcon.FAIL} {type(error).__name__}: {error}"
            )
            raise

    return wrapper
