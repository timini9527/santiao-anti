# -*- coding: utf-8 -*-
"""
桌面控制台轻量级用户操作日志记录器：
1. log_user_op：业务关键状态变更补点，统一写入 logs/desktop_app.log（前缀 [OP]）；
2. OperationAuditFilter：全局低频离散交互事件过滤器（仅记录按钮点击、勾选项切换、弹窗启闭），
   绝不拦截 MouseMove / Paint / Wheel / KeyPress，零性能损耗且杜绝敏感输入明文落盘。
"""
import logging
from typing import Optional

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtWidgets import QAbstractButton, QApplication, QCheckBox, QDialog, QRadioButton, QWidget

_op_logger = logging.getLogger("DesktopOp")
_AUDIT_FILTER_INSTANCE: Optional["OperationAuditFilter"] = None

_TRACKED_EVENTS = frozenset((
    QEvent.Type.MouseButtonRelease,
    QEvent.Type.Show,
    QEvent.Type.Close,
))


def log_user_op(module: str, action: str, detail: str = "") -> None:
    """记录单条关键用户操作流水到 logs/desktop_app.log。"""
    try:
        if detail:
            _op_logger.info("[OP] [%s] %s | %s", module, action, detail)
        else:
            _op_logger.info("[OP] [%s] %s", module, action)
    except Exception:
        pass


def _resolve_scope_name(widget: QWidget) -> str:
    """解析控件所属的顶层窗口或审查器作用域名称，便于日志快速归属。"""
    try:
        win = widget.window()
        if win is None:
            return "未知窗口"
        cls_name = type(win).__name__
        if cls_name == "HarmonyAppiumInspector":
            return "UI审查器"
        if cls_name == "SearchElementDialog":
            return "元素查找器"
        if cls_name == "MainWindow":
            # 进一步判断控件是否位于内嵌的审查器内
            curr: Optional[QWidget] = widget
            while curr is not None and curr is not win:
                c_name = type(curr).__name__
                if c_name == "HarmonyAppiumInspector":
                    return "UI审查器"
                if c_name == "MobilePage":
                    return "移动端测试"
                if c_name == "DevicesPage":
                    return "设备管理"
                if c_name == "ReportsPage":
                    return "测试报告"
                if c_name == "WebPage":
                    return "Web测试"
                if c_name == "ApiPage":
                    return "接口测试"
                curr = curr.parentWidget()
            return "主控制台"
        title = (win.windowTitle() or "").strip()
        return title[:24] if title else cls_name
    except Exception:
        return "主控制台"


def _extract_button_label(btn: QAbstractButton) -> str:
    """安全提取按钮可读名称，不读取任何输入框文本。"""
    text = (btn.text() or "").replace("\n", " ").strip()
    if text:
        return text[:40]
    tip = (btn.toolTip() or "").replace("\n", " ").strip()
    if tip:
        return tip[:40]
    obj = (btn.objectName() or "").strip()
    if obj:
        return f"#{obj}"
    return type(btn).__name__


class OperationAuditFilter(QObject):
    """全局低频离散交互审计过滤器：零高频事件开销，不记录任何键盘输入内容。"""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        etype = event.type()
        if etype not in _TRACKED_EVENTS:
            return False

        try:
            if etype == QEvent.Type.MouseButtonRelease:
                if not isinstance(watched, QAbstractButton) or not watched.isEnabled():
                    return False
                if getattr(event, "button", None) and event.button() != Qt.MouseButton.LeftButton:
                    return False
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                if not watched.rect().contains(pos):
                    return False

                scope = _resolve_scope_name(watched)
                label = _extract_button_label(watched)
                if isinstance(watched, (QCheckBox, QRadioButton)):
                    next_checked = not watched.isChecked()
                    log_user_op(scope, "切换选项", f"{label} -> {'勾选' if next_checked else '取消'}")
                else:
                    log_user_op(scope, "点击按钮", label)

            elif etype in (QEvent.Type.Show, QEvent.Type.Close):
                if isinstance(watched, QDialog) and not event.spontaneous():
                    title = (watched.windowTitle() or type(watched).__name__).strip()[:40]
                    act = "打开弹窗" if etype == QEvent.Type.Show else "关闭弹窗"
                    log_user_op("弹窗", act, title)
        except Exception:
            pass

        return False


def install_operation_audit(app: QApplication) -> OperationAuditFilter:
    """幂等安装全局操作日志过滤器到 QApplication。"""
    global _AUDIT_FILTER_INSTANCE
    if _AUDIT_FILTER_INSTANCE is None:
        _AUDIT_FILTER_INSTANCE = OperationAuditFilter(app)
        app.installEventFilter(_AUDIT_FILTER_INSTANCE)
    return _AUDIT_FILTER_INSTANCE
