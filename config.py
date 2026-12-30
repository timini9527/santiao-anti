# config.py (位于项目根目录)
import sys
from pathlib import Path

# 1. 动态获取项目根目录的绝对路径
# Path(__file__).resolve() 获取当前 config.py 的绝对路径
# .parent 获取它的父目录，也就是项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_writable_root() -> Path:
    """
    解析可写运行产物根目录：
    - 打包安装态（资产收拢于 _internal / macOS .app/Contents/Resources / 只读 DMG）：统一归口至 ~/SantiaoAutoTest；
    - 源码开发态：沿用当前项目根目录。
    """
    if getattr(sys, "frozen", False):
        norm_posix = PROJECT_ROOT.as_posix()
        if (
            PROJECT_ROOT.name == "_internal"
            or ".app/Contents/" in norm_posix
            or norm_posix.startswith("/Volumes/")
        ):
            fallback = Path.home() / "SantiaoAutoTest"
            try:
                fallback.mkdir(parents=True, exist_ok=True)
            except Exception:
                pass
            return fallback
    try:
        if sys.platform == "darwin" and PROJECT_ROOT.as_posix().startswith("/Volumes/"):
            raise PermissionError("macOS DMG 只读卷")
        probe_dir = PROJECT_ROOT / "logs"
        probe_dir.mkdir(parents=True, exist_ok=True)
        probe_file = probe_dir / ".cfg_write_probe"
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink(missing_ok=True)
        return PROJECT_ROOT
    except Exception:
        fallback = Path.home() / "SantiaoAutoTest"
        try:
            fallback.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        return fallback


WRITABLE_ROOT = _resolve_writable_root()

# 2. 定义各个核心资源目录的绝对路径常量
CONFIG_DIR = PROJECT_ROOT / "config"                        # 存放框架配置文件
DATA_DIR = PROJECT_ROOT / "data"                            # 存放业务测试数据
LOG_DIR = WRITABLE_ROOT / "logs"                            # 存放日志文件
REPORT_DIR = WRITABLE_ROOT / "reports"                      # 存放测试报告
SCREENSHOT_DIR = WRITABLE_ROOT / "screenshots"              # 存放异常截图
RESOURCE_DIR = PROJECT_ROOT / "resources"                   # 存放测试资源、匹配图片等




