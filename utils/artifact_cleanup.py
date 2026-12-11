"""测试运行产物（日志 / 截屏 / 报告）按天自动过期清理工具。"""

import os
import time
from collections.abc import Iterable
from pathlib import Path

from config import LOG_DIR, REPORT_DIR, SCREENSHOT_DIR

# 默认保留天数：3 天（超过 3 天的历史日志、截屏与报告自动清理）
DEFAULT_RETENTION_DAYS: int = 3


def cleanup_expired_dir(
    target_dir: str | Path,
    retention_days: int = DEFAULT_RETENTION_DAYS,
    protected_dirs: Iterable[str | Path] = (),
) -> int:
    """
    清理指定目录下修改时间超过 retention_days 天的历史文件，并移除随之变空的非受保护子目录。
    说明：
    - 绝不删除 target_dir 根目录及 protected_dirs 指定的活跃目录（如 allure-results）；
    - 遇到被当前进程占用的文件或权限受限时安全跳过，不影响主流程稳定运行。
    :param target_dir: 待清理目录路径
    :param retention_days: 保留天数（默认 3 天；<= 0 时不执行清理）
    :param protected_dirs: 禁止删除目录本身的受保护路径集合
    :return: 本次实际删除的文件数量
    """
    if retention_days <= 0:
        return 0

    root = Path(target_dir).resolve()
    if not root.is_dir():
        return 0

    protected_resolved = {Path(p).resolve() for p in protected_dirs if p}
    cutoff_ts = time.time() - retention_days * 86400
    removed_files = 0

    # 自底向上遍历，删除过期文件后顺带清理变空的非受保护子目录
    for current_root, _dirs, files in os.walk(root, topdown=False):
        current_path = Path(current_root).resolve()
        for filename in files:
            file_path = current_path / filename
            try:
                if file_path.stat().st_mtime < cutoff_ts:
                    file_path.unlink()
                    removed_files += 1
            except OSError:
                continue

        if current_path != root and current_path not in protected_resolved:
            try:
                if not any(current_path.iterdir()):
                    current_path.rmdir()
            except OSError:
                continue

    return removed_files


def cleanup_expired_artifacts(
    retention_days: int = DEFAULT_RETENTION_DAYS,
    protected_dirs: Iterable[str | Path] = (),
) -> dict[str, int]:
    """
    统一清理 logs / screenshots / reports 三个目录下超过 retention_days 天的历史运行产物。
    默认保护 reports/allure-results 目录不被空目录清理逻辑误删，避免阻断 Allure 结果落盘。
    :param retention_days: 保留天数（默认 3 天）
    :param protected_dirs: 额外需要保护不被移除的活跃目录
    :return: 各目录删除的文件计数映射
    """
    report_protected = [Path(REPORT_DIR) / "allure-results", *protected_dirs]
    return {
        "logs": cleanup_expired_dir(LOG_DIR, retention_days=retention_days),
        "screenshots": cleanup_expired_dir(SCREENSHOT_DIR, retention_days=retention_days),
        "reports": cleanup_expired_dir(
            REPORT_DIR,
            retention_days=retention_days,
            protected_dirs=report_protected,
        ),
    }
