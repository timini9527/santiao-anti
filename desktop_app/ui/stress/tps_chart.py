# -*- coding: utf-8 -*-
"""
原生 PyQt6 实时吞吐趋势图组件 (0 第三方绘图库依赖)：
- 基于 QPainter 抗锯齿绘制实时 TPS / 速率平滑折线与蓝色渐变面积填充；
- 支持运行期逐点增量推送 (push_point) 与历史战报回放 (set_series)；
- 无数据时呈现轻量虚线基线与引导文案，避免空态突兀。
"""
from typing import List, Optional

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
)
from PyQt6.QtWidgets import QWidget


class TpsTrendChart(QWidget):
    """轻量级原生吞吐趋势折线图。"""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._series: List[float] = []
        self._unit: str = "msg/s"
        self._title: str = "吞吐趋势"
        self._max_points: int = 120
        self.setMinimumHeight(96)
        self.setMaximumHeight(124)

    def reset(self, unit: str = "msg/s", title: str = "吞吐趋势") -> None:
        """清空曲线并重置单位与标题。"""
        self._series.clear()
        self._unit = unit
        self._title = title
        self.update()

    def push_point(self, value: float) -> None:
        """运行期追加一个实时吞吐采样点并重绘。"""
        clean = max(0.0, float(value))
        self._series.append(clean)
        if len(self._series) > self._max_points:
            self._series = self._series[-self._max_points:]
        self.update()

    def set_series(self, series: List[float], unit: str = "msg/s", title: str = "吞吐趋势") -> None:
        """回放指定采样序列（用于历史战报或结束定格）。"""
        self._series = [max(0.0, float(v)) for v in (series or []) if isinstance(v, (int, float))]
        if len(self._series) > self._max_points:
            step = max(1, len(self._series) // self._max_points)
            self._series = self._series[::step]
        self._unit = unit
        self._title = title
        self.update()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

        # 圆角卡片底板（与 App 全站纯白轻奢风保持一致）
        bg_path = QPainterPath()
        bg_path.addRoundedRect(rect, 8, 8)
        painter.fillPath(bg_path, QColor("#ffffff"))
        painter.setPen(QPen(QColor("#e2e8f0"), 1.0))
        painter.drawPath(bg_path)

        # 顶部标题与当前/峰值统计角标（继承全局字体并按像素级字号渲染，避免 Windows/macOS 字号漂移）
        header_font = QFont(self.font())
        header_font.setPixelSize(11)
        header_font.setBold(True)
        painter.setFont(header_font)
        painter.setPen(QColor("#475569"))
        painter.drawText(QRectF(12, 6, 180, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._title)

        if self._series:
            cur_v = self._series[-1]
            peak_v = max(self._series)
            avg_v = sum(self._series) / len(self._series)
            stat_text = f"当前 {cur_v:,.1f}  ·  均值 {avg_v:,.1f}  ·  峰值 {peak_v:,.1f} {self._unit}"
            stat_font = QFont()
            stat_font.setFamilies(["JetBrains Mono", "SF Mono", "Menlo", "Consolas", "Monaco"])
            stat_font.setStyleHint(QFont.StyleHint.Monospace)
            stat_font.setFixedPitch(True)
            stat_font.setPixelSize(11)
            painter.setFont(stat_font)
            painter.setPen(QColor("#2563eb"))
            painter.drawText(
                QRectF(140, 6, rect.width() - 152, 18),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                stat_text,
            )

        pad_l, pad_r, pad_t, pad_b = 42.0, 12.0, 28.0, 12.0
        plot_w = max(20.0, rect.width() - pad_l - pad_r)
        plot_h = max(20.0, rect.height() - pad_t - pad_b)

        # 水平参考虚线
        grid_pen = QPen(QColor("#e2e8f0"), 1.0, Qt.PenStyle.DashLine)
        painter.setPen(grid_pen)
        for ratio in (0.0, 0.5, 1.0):
            y = pad_t + plot_h * ratio
            painter.drawLine(QPointF(pad_l, y), QPointF(pad_l + plot_w, y))

        if len(self._series) < 2:
            # 空态 / 单点提示
            hint_font = QFont(self.font())
            hint_font.setPixelSize(11)
            painter.setFont(hint_font)
            painter.setPen(QColor("#94a3b8"))
            hint = (
                f"已采样 1 点 ({self._series[0]:,.1f} {self._unit})，等待更多采样点绘制趋势..."
                if len(self._series) == 1
                else "启动压测或点选历史战报后，将在此实时绘制吞吐走势曲线"
            )
            painter.drawText(
                QRectF(pad_l, pad_t, plot_w, plot_h),
                Qt.AlignmentFlag.AlignCenter,
                hint,
            )
            return

        max_v = max(max(self._series), 1.0)
        # 给顶部留 10% 余量，避免峰值紧贴顶边
        ceiling = max_v * 1.1

        # 左侧 Y 轴刻度标签
        axis_font = QFont()
        axis_font.setFamilies(["JetBrains Mono", "SF Mono", "Menlo", "Consolas", "Monaco"])
        axis_font.setStyleHint(QFont.StyleHint.Monospace)
        axis_font.setFixedPitch(True)
        axis_font.setPixelSize(10)
        painter.setFont(axis_font)
        painter.setPen(QColor("#94a3b8"))
        for val, ratio in ((ceiling, 0.0), (ceiling / 2.0, 0.5), (0.0, 1.0)):
            y = pad_t + plot_h * ratio
            lbl = f"{val:.0f}" if ceiling >= 10 else f"{val:.1f}"
            painter.drawText(
                QRectF(4, y - 7, pad_l - 8, 14),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                lbl,
            )

        # 计算点坐标
        n = len(self._series)
        pts: List[QPointF] = []
        for idx, val in enumerate(self._series):
            x = pad_l + plot_w * idx / max(1, n - 1)
            y = pad_t + plot_h - plot_h * (val / ceiling)
            pts.append(QPointF(x, y))

        # 构造面积与折线路径
        line_path = QPainterPath(pts[0])
        for pt in pts[1:]:
            line_path.lineTo(pt)

        area_path = QPainterPath(line_path)
        area_path.lineTo(QPointF(pts[-1].x(), pad_t + plot_h))
        area_path.lineTo(QPointF(pts[0].x(), pad_t + plot_h))
        area_path.closeSubpath()

        grad = QLinearGradient(0, pad_t, 0, pad_t + plot_h)
        grad.setColorAt(0.0, QColor(37, 99, 235, 58))
        grad.setColorAt(1.0, QColor(37, 99, 235, 4))
        painter.fillPath(area_path, grad)

        line_pen = QPen(QColor("#2563eb"), 2.0)
        line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        line_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(line_pen)
        painter.drawPath(line_path)

        # 末端高亮圆点
        last_pt = pts[-1]
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        painter.setBrush(QColor("#2563eb"))
        painter.drawEllipse(last_pt, 3.5, 3.5)
