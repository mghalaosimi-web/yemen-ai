"""Automatic, bounded tool selection for structured data pasted into chat.

Only explicit analysis requests with a recognizable Markdown/CSV table are routed
here. User text is parsed as data; no Python, shell, SQL, or model code is executed.
"""
from __future__ import annotations

import csv
import json
import re
from io import StringIO
from typing import Any

from backend.services import tool_runtime

MAX_INLINE_CHARS = 8 * 1024 * 1024
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
ANALYSIS_INTENT = re.compile(
    r"(?:حلل|حلّل|احسب|أحسب|استخرج\s+(?:لي\s+)?(?:الإحصائيات|احصائيات)|"
    r"لخص\s+(?:لي\s+)?(?:البيانات|الجدول)|(?:احصائيات|إحصائيات)\s+(?:الجدول|البيانات)|"
    r"(?:ما|كم)\s+(?:هو\s+)?(?:متوسط|مجموع)|"
    r"analy[sz]e|calculat\w*|summari[sz]\w*|"
    r"(?:show|give|compute|find)\s+(?:me\s+)?(?:the\s+)?(?:statistics|average|mean|sum)|"
    r"statistics\s+(?:for|of)\s+(?:this|the)\s+(?:table|dataset))",
    re.IGNORECASE,
)
CSV_BLOCK = re.compile(r"```\s*(csv|tsv)\s*\n(.*?)\n\s*```", re.IGNORECASE | re.DOTALL)
NUMBER = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")


def _split_markdown_row(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    return [cell.strip().replace(r"\|", "|") for cell in value.split("|")]


def _unique_headers(headers: list[str]) -> list[str]:
    result: list[str] = []
    seen: dict[str, int] = {}
    for index, raw in enumerate(headers, start=1):
        name = raw.strip() or f"column_{index}"
        seen[name] = seen.get(name, 0) + 1
        result.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    return result


def _coerce_cell(value: str) -> Any:
    cleaned = value.strip().translate(ARABIC_DIGITS)
    if not cleaned:
        return None
    if NUMBER.fullmatch(cleaned):
        try:
            number = float(cleaned)
            return int(number) if number.is_integer() else number
        except ValueError:
            return cleaned
    return cleaned


def _records_from_markdown(message: str) -> list[dict[str, Any]] | None:
    lines = message.splitlines()
    for index in range(len(lines) - 2):
        if "|" not in lines[index] or "|" not in lines[index + 1]:
            continue
        headers = _split_markdown_row(lines[index])
        separator = _split_markdown_row(lines[index + 1])
        if len(headers) < 2 or len(separator) != len(headers):
            continue
        if not all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in separator):
            continue
        rows: list[list[str]] = []
        for line in lines[index + 2:]:
            if "|" not in line:
                break
            cells = _split_markdown_row(line)
            if len(cells) != len(headers):
                return None
            rows.append(cells)
            if len(rows) > tool_runtime.MAX_ROWS:
                return None
        if not rows:
            return None
        names = _unique_headers(headers)
        return [{name: _coerce_cell(value) for name, value in zip(names, row)} for row in rows]
    return None


def _records_from_csv_block(message: str) -> list[dict[str, Any]] | None:
    match = CSV_BLOCK.search(message)
    if not match:
        return None
    block_type, body = match.groups()
    if len(body) > MAX_INLINE_CHARS:
        return None
    delimiter = "\t" if block_type.lower() == "tsv" else None
    try:
        if delimiter is None:
            dialect = csv.Sniffer().sniff(body[:4096], delimiters=",;\t")
            delimiter = dialect.delimiter
        rows = list(csv.reader(StringIO(body), delimiter=delimiter))
    except csv.Error:
        return None
    if len(rows) < 2 or len(rows) - 1 > tool_runtime.MAX_ROWS:
        return None
    headers = _unique_headers([str(cell).strip() for cell in rows[0]])
    if len(headers) < 2 or len(headers) > tool_runtime.MAX_COLUMNS:
        return None
    records: list[dict[str, Any]] = []
    for row in rows[1:]:
        if len(row) != len(headers):
            return None
        records.append({name: _coerce_cell(value) for name, value in zip(headers, row)})
    return records or None


def _format_number(value: Any) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    return str(int(number)) if number.is_integer() else f"{number:.2f}"


class AutomaticToolRouter:
    """Execute only deterministic tools whose intent and input are both explicit."""

    def execute(self, message: str) -> dict[str, Any] | None:
        original = str(message or "")
        if len(original) > MAX_INLINE_CHARS or not ANALYSIS_INTENT.search(original):
            return None

        records = _records_from_csv_block(original) or _records_from_markdown(original)
        if not records or len(records[0]) > tool_runtime.MAX_COLUMNS:
            return None

        try:
            result = tool_runtime.analyze_records(records)
        except (ImportError, ValueError):
            # Keep the ordinary conversation route when the local runtime cannot
            # execute this capability; never pretend that analysis took place.
            return None

        is_arabic = bool(re.search(r"[\u0600-\u06ff]", original))
        numeric = result.get("numeric_statistics") or result.get("numeric_summary") or {}
        missing = {key: value for key, value in result.get("missing_values", {}).items() if value}
        if is_arabic:
            lines = [
                "حللتُ الجدول المرفق محلياً باستخدام أداة تحليل البيانات.",
                f"- عدد الصفوف: {result['rows']}.",
                f"- عدد الأعمدة: {len(result['columns'])}.",
                f"- أسماء الأعمدة: {', '.join(result['columns'])}.",
                f"- الصفوف المكررة: {result.get('duplicate_rows', 0)}.",
            ]
            if numeric:
                lines.append("\n**ملخص الأعمدة الرقمية**")
                for column, stats in numeric.items():
                    lines.append(
                        f"- **{column}:** المتوسط {_format_number(stats.get('mean'))}، "
                        f"الوسيط {_format_number(stats.get('median'))}، "
                        f"الانحراف المعياري {_format_number(stats.get('std'))}، "
                        f"الأدنى {_format_number(stats.get('min'))}، "
                        f"الأعلى {_format_number(stats.get('max'))}، "
                        f"القيم الشاذة {result.get('outlier_summary', {}).get(column, {}).get('count', 0)}."
                    )
            else:
                lines.append("- لم يتضمن الجدول أعمدة رقمية قابلة للتلخيص الإحصائي.")
            if missing:
                lines.append("\n**القيم المفقودة**")
                lines.extend(f"- {column}: {count}." for column, count in missing.items())
            else:
                lines.append("- لا توجد قيم مفقودة في الجدول.")
        else:
            lines = [
                "Analyzed the supplied table locally using the deterministic data-analysis tool.",
                f"- Rows: {result['rows']}.",
                f"- Columns: {len(result['columns'])}.",
                f"- Column names: {', '.join(result['columns'])}.",
                f"- Duplicate rows: {result.get('duplicate_rows', 0)}.",
            ]
            if numeric:
                lines.append("\n**Numeric column summary**")
                for column, stats in numeric.items():
                    lines.append(
                        f"- **{column}:** mean {_format_number(stats.get('mean'))}, "
                        f"median {_format_number(stats.get('median'))}, "
                        f"standard deviation {_format_number(stats.get('std'))}, "
                        f"minimum {_format_number(stats.get('min'))}, "
                        f"maximum {_format_number(stats.get('max'))}, "
                        f"outliers {result.get('outlier_summary', {}).get(column, {}).get('count', 0)}."
                    )
            else:
                lines.append("- No numeric columns were available for statistical summary.")
            if missing:
                lines.append("\n**Missing values**")
                lines.extend(f"- {column}: {count}." for column, count in missing.items())
            else:
                lines.append("- No missing values were found.")

        grouped = result.get("grouped_summary", {})
        trends = result.get("time_trends", {})
        if grouped:
            group_names = ", ".join(grouped.keys())
            lines.append(
                f"- ملخصات التجميع متاحة حسب: {group_names}."
                if is_arabic
                else f"- Grouped summaries are available by: {group_names}."
            )
        if trends:
            trend_text = ", ".join(
                f"{key}: {value.get('direction')}" for key, value in trends.items()
            )
            lines.append(
                f"- اتجاهات البيانات الزمنية: {trend_text}."
                if is_arabic
                else f"- Time-based trends: {trend_text}."
            )

        answer = "\n".join(lines)
        evidence = answer + "\n" + json.dumps(
            {
                "rows": result["rows"],
                "columns": result["columns"],
                "numeric_summary": result.get("numeric_summary", numeric),
                "numeric_statistics": numeric,
                "missing_values": result.get("missing_values", {}),
                "duplicate_rows": result.get("duplicate_rows", 0),
                "outlier_summary": result.get("outlier_summary", {}),
                "categorical_summary": result.get("categorical_summary", {}),
                "correlation": result.get("correlation", {}),
                "grouped_summary": grouped,
                "time_trends": trends,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        return {
            "tool": "tabular_analysis",
            "answer": answer,
            "evidence_text": evidence,
            "rows": result["rows"],
            "columns": result["columns"],
            "numeric_columns": list(numeric),
            "missing_values": missing,
        }
