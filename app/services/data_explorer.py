"""Zero-cost CSV & JSON Data Explorer with automatic SVG Bar Chart generation."""

from __future__ import annotations

import csv
import html
import io
import json
from typing import Any


def analyze_dataset(raw_text: str, title: str = "تحليل البيانات") -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Dataset text cannot be empty.")

    rows: list[dict[str, Any]] = []
    fmt = "csv"
    if text.startswith(("[", "{")):
        fmt = "json"
        parsed = json.loads(text)
        if isinstance(parsed, list):
            rows = [r for r in parsed if isinstance(r, dict)]
        elif isinstance(parsed, dict):
            rows = [parsed]
    else:
        reader = csv.DictReader(io.StringIO(text))
        rows = [dict(r) for r in reader]

    if not rows:
        raise ValueError("No tabular records found in dataset.")

    columns = list(rows[0].keys())
    numeric_stats: dict[str, dict[str, float]] = {}
    chart_bars: list[tuple[str, float]] = []

    for col in columns:
        vals = []
        for r in rows:
            try:
                vals.append(float(str(r.get(col, "")).strip()))
            except ValueError:
                continue
        if vals:
            numeric_stats[col] = {
                "count": float(len(vals)),
                "min": round(min(vals), 2),
                "max": round(max(vals), 2),
                "avg": round(sum(vals) / len(vals), 2),
            }
            if not chart_bars:
                label_col = columns[0] if columns[0] != col else None
                for idx, r in enumerate(rows[:8]):
                    try:
                        v = float(str(r.get(col, 0)).strip())
                        lbl = str(r.get(label_col) if label_col else f"#{idx + 1}")[:14]
                        chart_bars.append((lbl, v))
                    except ValueError:
                        continue

    svg_chart = _build_bar_svg(title, chart_bars) if chart_bars else ""
    return {
        "format": fmt,
        "rows_count": len(rows),
        "columns": columns,
        "numeric_stats": numeric_stats,
        "svg_chart": svg_chart,
    }


def _build_bar_svg(title: str, bars: list[tuple[str, float]]) -> str:
    w = 720
    h = 260
    max_v = max([abs(v) for _, v in bars] or [1.0]) or 1.0
    bw = max(36, min(72, int(560 / max(1, len(bars))) - 14))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" style="max-width:100%;height:auto;border-radius:12px;background:#070d1a;">',
        f'<text x="{w // 2}" y="34" text-anchor="middle" fill="#22d3ee" font-size="16" font-weight="700" font-family="sans-serif">{html.escape(title[:50])}</text>',
    ]
    for idx, (lbl, val) in enumerate(bars):
        x = 60 + idx * (bw + 16)
        bh = max(8, int((abs(val) / max_v) * 145))
        y = 205 - bh
        parts.append(f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" rx="6" fill="#22d3ee"/>')
        parts.append(f'<text x="{x + bw // 2}" y="{y - 6}" text-anchor="middle" fill="#e6eefb" font-size="11" font-family="sans-serif">{val:g}</text>')
        parts.append(f'<text x="{x + bw // 2}" y="226" text-anchor="middle" fill="#93a7c6" font-size="11" font-family="sans-serif">{html.escape(lbl)}</text>')
    parts.append("</svg>")
    return "".join(parts)
