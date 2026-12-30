# -*- coding: utf-8 -*-
"""
压测与造数统一战报引擎 (纯标准库实现，0 第三方依赖)：
1. 自动归档历史战报 JSON 至可写目录 REPORTS_DIR/stress_history/；
2. 生成自包含单文件 HTML 战报（含内联 SVG 吞吐趋势折线图、验收卡片与明细表）；
3. 导出 Excel 友好 UTF-8-SIG CSV 明细与一键复制 Markdown 汇报摘要；
4. 支持两次历史战报核心数值指标 Diff 对比。
"""
import csv
import html
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def get_stress_history_dir(base_reports_dir: str) -> Path:
    """获取历史战报存储目录并确保存在。"""
    target = Path(base_reports_dir) / "stress_history"
    target.mkdir(parents=True, exist_ok=True)
    return target


def save_stress_record(base_reports_dir: str, summary: Dict[str, Any]) -> Tuple[str, str]:
    """将结构化压测摘要落盘为历史记录 JSON，返回 (record_id, 文件路径)。"""
    hist_dir = get_stress_history_dir(base_reports_dir)
    ts_str = time.strftime("%Y%m%d_%H%M%S")
    tool_id = re.sub(r"[^a-zA-Z0-9_\-]", "_", str(summary.get("tool_id") or "stress"))
    record_id = f"{ts_str}_{tool_id}_{int(time.time() * 1000) % 1000:03d}"

    payload = dict(summary)
    payload["record_id"] = record_id
    payload.setdefault("finished_at", time.strftime("%Y-%m-%d %H:%M:%S"))

    fp = hist_dir / f"{record_id}.json"
    fp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return record_id, str(fp)


def list_stress_records(base_reports_dir: str, limit: int = 60) -> List[Dict[str, Any]]:
    """按时间倒序列出历史战报摘要记录。"""
    hist_dir = get_stress_history_dir(base_reports_dir)
    files = sorted(hist_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    records: List[Dict[str, Any]] = []
    for fp in files[:limit]:
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("record_id", fp.stem)
                data["_file_path"] = str(fp)
                records.append(data)
        except Exception:
            continue
    return records


def delete_stress_record(base_reports_dir: str, record_id: str) -> bool:
    """删除指定 record_id 的历史战报文件。"""
    safe_id = os.path.basename(record_id.strip())
    if not safe_id:
        return False
    fp = get_stress_history_dir(base_reports_dir) / f"{safe_id}.json"
    if fp.is_file():
        try:
            fp.unlink()
            return True
        except Exception:
            return False
    return False


def _render_tps_svg(tps_series: List[float]) -> str:
    """将吞吐采样序列渲染为自包含内联 SVG 折线图（无需外部 JS 图表库）。"""
    clean = [max(0.0, float(v)) for v in (tps_series or []) if isinstance(v, (int, float))]
    if len(clean) < 2:
        return ""
    w, h = 760, 160
    pad_l, pad_r, pad_t, pad_b = 48, 18, 18, 26
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    max_v = max(max(clean), 1.0)
    n = len(clean)

    pts: List[str] = []
    for idx, val in enumerate(clean):
        x = pad_l + (plot_w * idx / max(1, n - 1))
        y = pad_t + plot_h - (plot_h * val / max_v)
        pts.append(f"{x:.1f},{y:.1f}")

    poly_points = " ".join(pts)
    area_points = f"{pad_l},{pad_t + plot_h} {poly_points} {pad_l + plot_w},{pad_t + plot_h}"
    mid_v = max_v / 2.0
    return f"""
    <div class="card">
      <div class="sec-title">吞吐量趋势曲线 (TPS / msg/s)</div>
      <svg viewBox="0 0 {w} {h}" width="100%" height="160" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <linearGradient id="tpsArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#2563eb" stop-opacity="0.22"/>
            <stop offset="100%" stop-color="#2563eb" stop-opacity="0.01"/>
          </linearGradient>
        </defs>
        <line x1="{pad_l}" y1="{pad_t}" x2="{w - pad_r}" y2="{pad_t}" stroke="#e2e8f0" stroke-dasharray="3,3"/>
        <line x1="{pad_l}" y1="{pad_t + plot_h / 2:.1f}" x2="{w - pad_r}" y2="{pad_t + plot_h / 2:.1f}" stroke="#e2e8f0" stroke-dasharray="3,3"/>
        <line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" stroke="#cbd5e1"/>
        <text x="{pad_l - 6}" y="{pad_t + 4}" text-anchor="end" font-size="10" fill="#64748b">{max_v:.0f}</text>
        <text x="{pad_l - 6}" y="{pad_t + plot_h / 2 + 4:.1f}" text-anchor="end" font-size="10" fill="#64748b">{mid_v:.0f}</text>
        <text x="{pad_l - 6}" y="{pad_t + plot_h + 4}" text-anchor="end" font-size="10" fill="#64748b">0</text>
        <polygon points="{area_points}" fill="url(#tpsArea)"/>
        <polyline points="{poly_points}" fill="none" stroke="#2563eb" stroke-width="2.2" stroke-linejoin="round"/>
      </svg>
    </div>
    """


def build_html_report(summary: Dict[str, Any]) -> str:
    """生成单文件独立 HTML 战报，支持浏览器直接打开及邮件/IM 群发。"""
    tool_name = html.escape(str(summary.get("tool_name") or "IM 压测任务"))
    headline = html.escape(str(summary.get("headline") or "任务已完成"))
    status = str(summary.get("status") or "passed").lower()
    finished_at = html.escape(str(summary.get("finished_at") or time.strftime("%Y-%m-%d %H:%M:%S")))
    duration = float(summary.get("duration_seconds") or 0.0)

    badge_map = {
        "passed": ("#059669", "#ecfdf5", "#a7f3d0", "验收通过"),
        "partial": ("#d97706", "#fffbeb", "#fde68a", "部分失败"),
        "failed": ("#dc2626", "#fef2f2", "#fecaca", "执行失败"),
    }
    b_color, b_bg, b_border, b_text = badge_map.get(status, badge_map["passed"])

    metrics_html = ""
    for item in summary.get("metrics") or []:
        lbl = html.escape(str(item.get("label", "")))
        val = html.escape(str(item.get("value", "")))
        metrics_html += (
            f'<div class="kpi"><div class="kpi-lbl">{lbl}</div><div class="kpi-val">{val}</div></div>'
        )

    columns = [str(c) for c in (summary.get("columns") or [])]
    rows = summary.get("rows") or []
    table_html = ""
    if columns:
        ths = "".join(f"<th>{html.escape(c)}</th>" for c in columns)
        trs = ""
        for row in rows:
            tds = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row)
            trs += f"<tr>{tds}</tr>"
        table_html = f"""
        <div class="card">
          <div class="sec-title">执行明细 ({len(rows)} 条)</div>
          <table><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>
        </div>
        """

    svg_html = _render_tps_svg(summary.get("tps_series") or [])
    yaml_snippet = str(summary.get("yaml_snippet") or "").strip()
    yaml_html = ""
    if yaml_snippet:
        yaml_html = f"""
        <div class="card">
          <div class="sec-title">可直接复用的 YAML 拓扑配置</div>
          <pre>{html.escape(yaml_snippet)}</pre>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<title>{tool_name} - 压测战报</title>
<style>
  body {{ margin: 0; padding: 24px; background: #f8fafc; color: #0f172a; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "PingFang SC", "Microsoft YaHei", sans-serif; }}
  .wrap {{ max-width: 980px; margin: 0 auto; }}
  .header {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 12px; padding: 18px 22px; display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }}
  .title {{ font-size: 18px; font-weight: 800; }}
  .sub {{ color: #64748b; font-size: 12px; margin-top: 4px; }}
  .badge {{ color: {b_color}; background: {b_bg}; border: 1px solid {b_border}; font-weight: 700; font-size: 12px; padding: 5px 12px; border-radius: 999px; }}
  .headline {{ background: {b_bg}; border: 1px solid {b_border}; color: {b_color}; border-radius: 10px; padding: 12px 16px; font-weight: 700; font-size: 13px; margin-bottom: 16px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }}
  .kpi {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px; }}
  .kpi-lbl {{ color: #64748b; font-size: 11px; font-weight: 600; }}
  .kpi-val {{ color: #0f172a; font-size: 20px; font-weight: 800; margin-top: 4px; }}
  .card {{ background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
  .sec-title {{ font-size: 13px; font-weight: 800; margin-bottom: 10px; color: #0f172a; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th {{ text-align: left; background: #f8fafc; color: #475569; padding: 8px 10px; border-bottom: 1px solid #e2e8f0; }}
  td {{ padding: 8px 10px; border-bottom: 1px solid #f1f5f9; color: #1e293b; }}
  pre {{ background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 8px; overflow-x: auto; font-family: 'JetBrains Mono', 'SF Mono', 'Menlo', 'Consolas', 'Monaco', monospace; font-size: 12px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <div class="title">{tool_name} · 执行战报</div>
      <div class="sub">完成时间: {finished_at} | 总耗时: {duration:.2f}s</div>
    </div>
    <div class="badge">{b_text}</div>
  </div>
  <div class="headline">{headline}</div>
  <div class="kpis">{metrics_html}</div>
  {svg_html}
  {table_html}
  {yaml_html}
</div>
</body>
</html>
"""


def export_csv_report(summary: Dict[str, Any], filepath: str) -> None:
    """将结构化明细表导出为 Excel 兼容的 UTF-8-SIG CSV 文件。"""
    columns = [str(c) for c in (summary.get("columns") or [])]
    rows = summary.get("rows") or []
    with open(filepath, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        if columns:
            writer.writerow(columns)
        for row in rows:
            writer.writerow([str(cell) for cell in row])


def build_markdown_summary(summary: Dict[str, Any]) -> str:
    """生成适合直接粘贴进群聊/钉钉/飞书的 Markdown 战报摘要。"""
    tool_name = str(summary.get("tool_name") or "IM 压测任务")
    headline = str(summary.get("headline") or "任务已完成")
    finished_at = str(summary.get("finished_at") or time.strftime("%Y-%m-%d %H:%M:%S"))
    duration = float(summary.get("duration_seconds") or 0.0)

    lines = [
        f"### 📊 {tool_name} 战报",
        f"- **结论**: {headline}",
        f"- **完成时间**: {finished_at} | **总耗时**: {duration:.2f}s",
    ]
    for item in summary.get("metrics") or []:
        lines.append(f"- **{item.get('label', '')}**: `{item.get('value', '')}`")

    columns = [str(c) for c in (summary.get("columns") or [])]
    rows = summary.get("rows") or []
    if columns and rows:
        lines.append("")
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
        for row in rows[:20]:
            lines.append("| " + " | ".join(str(cell).replace("|", "\\|") for cell in row) + " |")
        if len(rows) > 20:
            lines.append(f"\n> 仅展示前 20 条明细，总计 {len(rows)} 条（完整数据请导出 HTML / CSV 战报）。")
    return "\n".join(lines)


def _extract_first_float(val: Any) -> Optional[float]:
    m = re.search(r"-?\d+(?:,\d+)*(?:\.\d+)?", str(val or ""))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def compare_records(base_rec: Dict[str, Any], curr_rec: Dict[str, Any]) -> str:
    """对两次历史战报进行关键数值指标基线对比，返回易读中文对比摘要。"""
    base_name = f"{base_rec.get('finished_at', '')} ({base_rec.get('tool_name', '')})"
    curr_name = f"{curr_rec.get('finished_at', '')} ({curr_rec.get('tool_name', '')})"
    lines = [
        f"基线记录: {base_name}",
        f"对比记录: {curr_name}",
        "-" * 48,
    ]
    base_map = {str(m.get("label", "")): m.get("value", "") for m in (base_rec.get("metrics") or [])}
    curr_map = {str(m.get("label", "")): m.get("value", "") for m in (curr_rec.get("metrics") or [])}
    all_labels = list(dict.fromkeys(list(base_map.keys()) + list(curr_map.keys())))

    for lbl in all_labels:
        bv = base_map.get(lbl, "-")
        cv = curr_map.get(lbl, "-")
        bf = _extract_first_float(bv)
        cf = _extract_first_float(cv)
        diff_note = ""
        if bf is not None and cf is not None:
            delta = cf - bf
            if abs(delta) < 1e-6:
                diff_note = " (持平)"
            elif bf != 0:
                pct = delta / abs(bf) * 100.0
                arrow = "↑" if delta > 0 else "↓"
                diff_note = f" ({delta:+.2f} / {pct:+.1f}% {arrow})"
            else:
                arrow = "↑" if delta > 0 else "↓"
                diff_note = f" ({delta:+.2f} {arrow})"
        lines.append(f"• {lbl}: {bv}  →  {cv}{diff_note}")
    return "\n".join(lines)
