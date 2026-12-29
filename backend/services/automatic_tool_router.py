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


_JSON_BLOCK = re.compile(r"```\s*json\s*\n(.*?)\n\s*```", re.IGNORECASE | re.DOTALL)
_CONVERT_RE = re.compile(
    r"(?:حول|حوّل|convert)\s+([+-]?(?:\d+(?:\.\d+)?|\.\d+))\s+([^\s]+)\s+(?:إلى|الى|لـ|to|in)\s+([^\s؟?!.]+)",
    re.IGNORECASE,
)
_MATH_INTENT = re.compile(
    r"^(?:احسب|أحسب|ما\s+ناتج|كم\s+يساوي|calculate|compute|eval(?:uate)?)\s+(.+)$",
    re.IGNORECASE,
)
_TEXT_INTENT = re.compile(
    r"(?:احصائيات\s+النص|إحصائيات\s+النص|عدد\s+الكلمات|حلل\s+النص|أزل\s+التشكيل|تشكيل\s+النص|word\s+count|text\s+stats|analyze\s+text)\s*[:：]\s*(.+)$",
    re.IGNORECASE | re.DOTALL,
)


class AutomaticToolRouter:
    """Execute only deterministic tools whose intent and input are both explicit."""

    def _try_unit_conversion(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        normalized = original.translate(ARABIC_DIGITS)
        match = _CONVERT_RE.search(normalized)
        if not match:
            return None
        raw_val, src_unit, dst_unit = match.groups()
        try:
            res = tool_runtime.convert_units(float(raw_val), src_unit, dst_unit)
        except ValueError:
            return None
        answer = (
            f"نتيجة التحويل محلياً: **{res['value']} {res['from_unit']} = {res['result']} {res['to_unit']}** (الفئة: {res['category']})."
            if is_arabic
            else f"Converted locally: **{res['value']} {res['from_unit']} = {res['result']} {res['to_unit']}** (category: {res['category']})."
        )
        return {
            "tool": "unit_converter",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_math(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        match = _MATH_INTENT.match(original.strip())
        if not match:
            return None
        expr = match.group(1).strip().rstrip("؟?!")
        # Avoid intercepting table/JSON requests
        if "|" in expr or "```" in expr or "{" in expr:
            return None
        try:
            res = tool_runtime.evaluate_math(expr)
        except (ValueError, SyntaxError):
            return None
        answer = (
            f"ناتج الحساب محلياً: `{res['expression']}` = **{res['result']}**."
            if is_arabic
            else f"Calculated locally: `{res['expression']}` = **{res['result']}**."
        )
        return {
            "tool": "math_calculator",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_json(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        if not ANALYSIS_INTENT.search(original) and "json" not in original.lower():
            return None
        match = _JSON_BLOCK.search(original)
        if not match:
            return None
        try:
            res = tool_runtime.analyze_json(match.group(1))
        except (ValueError, TypeError):
            return None
        keys_preview = ", ".join(res["top_keys"][:10]) if res["top_keys"] else "—"
        if is_arabic:
            answer = (
                "تم التحقق من صحة بيانات JSON وتحليلها محلياً:\n"
                f"- النوع الجذري: `{res['root_type']}`\n"
                f"- عدد العناصر/المفاتيح: {res['item_count']}\n"
                f"- أقصى عمق: {res['max_depth']}\n"
                f"- المفاتيح الرئيسية: {keys_preview}"
            )
        else:
            answer = (
                "Validated and inspected the JSON payload locally:\n"
                f"- Root type: `{res['root_type']}`\n"
                f"- Items/keys: {res['item_count']}\n"
                f"- Max depth: {res['max_depth']}\n"
                f"- Top-level keys: {keys_preview}"
            )
        return {
            "tool": "json_analyzer",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_text(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        match = _TEXT_INTENT.search(original)
        if not match:
            return None
        target = match.group(1).strip()
        strip_d = "تشكيل" in original
        try:
            res = tool_runtime.analyze_text(target, strip_diacritics=strip_d)
        except ValueError:
            return None
        if is_arabic:
            lines = [
                "تحليل النص محلياً:",
                f"- عدد الكلمات: {res['words']}",
                f"- عدد الأحرف (مع المسافات / بدونها): {res['characters']} / {res['characters_no_spaces']}",
                f"- عدد الجمل: {res['sentences']} | الأسطر: {res['lines']}",
                f"- وقت القراءة التقديري: ~{res['reading_time_seconds']} ثانية",
            ]
            if res.get("cleaned_text"):
                lines.append(f"- النص بدون تشكيل:\n{res['cleaned_text'][:1000]}")
        else:
            lines = [
                "Local text analysis:",
                f"- Words: {res['words']}",
                f"- Characters (with/without spaces): {res['characters']} / {res['characters_no_spaces']}",
                f"- Sentences: {res['sentences']} | Lines: {res['lines']}",
                f"- Estimated reading time: ~{res['reading_time_seconds']}s",
            ]
        answer = "\n".join(lines)
        return {
            "tool": "text_analyzer",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_datetime(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        normalized = original.translate(ARABIC_DIGITS).strip()
        diff_match = re.search(
            r"(?:الفرق\s+بين|difference\s+between|days\s+between)\s+(\d{4}-\d{2}-\d{2})\s+(?:و|and|to)\s+(\d{4}-\d{2}-\d{2})",
            normalized,
            re.IGNORECASE,
        )
        now_match = re.fullmatch(
            r"(?:كم\s+(?:الساعة|الوقت|التاريخ)(?:\s+الآن|\s+اليوم)?|ما\s+(?:هو\s+)?التاريخ\s+اليوم|what\s+time\s+is\s+it|current\s+(?:date|time))[؟?!.]*",
            normalized,
            re.IGNORECASE,
        )
        if not diff_match and not now_match:
            return None
        try:
            if diff_match:
                res = tool_runtime.datetime_info(diff_match.group(1), diff_match.group(2))
                answer = (
                    f"الفرق بين `{res['date_a']}` و `{res['date_b']}` هو **{res['days_difference']} يوم**."
                    if is_arabic
                    else f"Difference between `{res['date_a']}` and `{res['date_b']}` is **{res['days_difference']} days**."
                )
            else:
                res = tool_runtime.datetime_info()
                answer = (
                    f"الوقت والتاريخ الحاليان:\n- توقيت اليمن (صنعاء/عدن): `{res['yemen_time']}`\n- التوقيت العالمي (UTC): `{res['utc']}`"
                    if is_arabic
                    else f"Current date & time:\n- Yemen (Asia/Aden): `{res['yemen_time']}`\n- UTC: `{res['utc']}`"
                )
        except ValueError:
            return None
        return {
            "tool": "datetime_utility",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_encode(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        match = re.match(
            r"^(?:(sha256|md5)|(?:(تشفير|شفر|encode)\s+base64)|(?:(فك\s+تشفير|decode)\s+base64))\s*[:：]\s*(.+)$",
            original.strip(),
            re.IGNORECASE | re.DOTALL,
        )
        if not match:
            return None
        hash_alg, enc_b64, dec_b64, payload = match.groups()
        op = hash_alg.lower() if hash_alg else ("base64_encode" if enc_b64 else "base64_decode")
        try:
            res = tool_runtime.hash_or_encode(payload.strip(), op)
        except ValueError:
            return None
        answer = (
            f"نتيجة `{res['operation']}` محلياً:\n`{res['output']}`"
            if is_arabic
            else f"Local `{res['operation']}` result:\n`{res['output']}`"
        )
        return {
            "tool": "developer_encoder",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_map(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        match = re.match(
            r"^(?:خريطة|موقع|أين\s+تقع|أين\s+يقع|اين\s+تقع|اين\s+يقع|إحداثيات|احداثيات|map\s+of|location\s+of|where\s+is)\s+(.+?)[؟?!.\s]*$",
            original.strip(),
            re.IGNORECASE,
        )
        if not match:
            return None
        query = match.group(1).strip()
        if len(query) > 120 or "|" in query or "```" in query:
            return None
        from backend.services.media_and_maps import lookup_location
        try:
            res = lookup_location(query)
        except Exception:
            return None
        if is_arabic:
            answer = (
                f"**{res['name']}**\n"
                f"- الإحداثيات: `{res['lat']}, {res['lon']}`\n"
                f"- [فتح في خرائط جوجل (Google Maps)]({res['google_maps_url']})\n"
                f"- [فتح في OpenStreetMap]({res['osm_url']})\n"
                f"- خريطة تفاعلية: {res['osm_embed_url']}"
            )
        else:
            answer = (
                f"**{res['name']}**\n"
                f"- Coordinates: `{res['lat']}, {res['lon']}`\n"
                f"- [Open in Google Maps]({res['google_maps_url']})\n"
                f"- [Open in OpenStreetMap]({res['osm_url']})\n"
                f"- Interactive map: {res['osm_embed_url']}"
            )
        return {
            "tool": "map_lookup",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_image(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        text = re.sub(r"[أإآ]", "ا", original.strip())
        match = re.match(
            r"^(?:(?:اعطيني|اعطني|اعرض\s+لي|اعرض|اريد|اشتي|ابغي|ابغى|ابي|بدي|هات\s+لي|هات|ارني|وريني|ورني|جيب\s+لي|جب\s+لي|جبلي|دور\s+لي|ابحث\s+(?:لي\s+)?عن|ارسل\s+لي|ممكن|جلب)\s+)?(?:صوره|صورة|صور)\s+(?:لـ\s*|عن\s+|من\s+|of\s+|ل(?=ال|[^\s]))?(.+?)[؟?!.\s]*$"
            r"|^(?:show\s+(?:me\s+)?(?:an?\s+)?(?:image|photo|picture|pic)s?\s+of|find\s+(?:me\s+)?(?:an?\s+)?(?:image|photo|picture)s?\s+of|search\s+(?:for\s+)?(?:images|photos|pictures)\s+of|image\s+of|photo\s+of|picture\s+of)\s+(.+?)[?!.\s]*$",
            text,
            re.IGNORECASE,
        )
        if not match:
            return None
        query = (match.group(1) or match.group(2) or "").strip()
        # Normalize Arabic attached preposition: "صورة لليمن" -> "اليمن", "صورة لصنعاء" -> "صنعاء"
        orig_trimmed = original.strip()
        if re.search(r"(?:صورة|صوره|صور)\s+للي", orig_trimmed):
            query = "ال" + query if not query.startswith("ال") else query
        elif re.search(r"(?:صورة|صوره|صور)\s+لل", orig_trimmed) and not query.startswith("ال"):
            query = "ال" + query.removeprefix("ل")
        if not query or len(query) > 120 or "|" in query or "```" in query:
            return None
        from backend.services.media_and_maps import search_images
        try:
            res = search_images(query, limit=3)
        except Exception:
            return None
        images = res.get("images") or []
        if not images:
            return None
        lines = [
            f"هذه صور حرة من Wikimedia Commons لـ **{query}**:" if is_arabic else f"Here are free Wikimedia Commons images for **{query}**:"
        ]
        for img in images:
            lines.append(f"\n![{img['title']}]({img['thumb_url']})")
            lines.append(f"- [{img['title']}]({img['source_url']})")
        answer = "\n".join(lines)
        return {
            "tool": "image_search",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_youtube(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        text = re.sub(r"\s+", " ", original.strip())
        if not text or len(text) > 180 or "```" in text:
            return None
        match = re.match(
            r"^(?:(?:ابحث|دور|فتش)\s+(?:لي\s+)?(?:في\s+)?(?:يوتيوب|اليوتيوب|youtube)\s*(?:عن)?|(?:فيديو|فيديوهات|مقطع|مقاطع)\s+(?:في\s+)?(?:يوتيوب|اليوتيوب)\s*(?:عن|لـ?)?|(?:اعطيني|أعطني|اعرض\s+لي|هات|وريني|شغل)\s+(?:فيديو|فيديوهات|مقطع|مقاطع)\s+(?:يوتيوب\s+)?(?:عن|لـ?)?|يوتيوب\s+(?:عن)?)\s+(.+?)[؟?!.\s]*$"
            r"|^(?:search\s+youtube\s+(?:for\s+)?|youtube\s+(?:search|video|videos)\s+(?:for|about|on)?|find\s+(?:me\s+)?youtube\s+videos?\s+(?:for|about|on)?)\s+(.+?)[?!.\s]*$",
            text,
            re.IGNORECASE,
        )
        if not match:
            return None
        query = (match.group(1) or match.group(2) or "").strip()
        if not query or len(query) > 120 or "|" in query:
            return None
        from backend.services.media_and_maps import search_youtube
        try:
            res = search_youtube(query, limit=3)
        except Exception:
            return None
        if not res.get("configured"):
            return None
        videos = res.get("videos") or []
        if not videos:
            msg = (
                f"لم أجد مقاطع يوتيوب مطابقة لـ **{query}** حالياً."
                if is_arabic
                else f"No matching YouTube videos were found for **{query}**."
            )
            return {"tool": "youtube_search", "answer": msg, "evidence_text": msg, "result": res}
        lines = [
            f"نتائج يوتيوب لـ **{query}**:" if is_arabic else f"YouTube results for **{query}**:"
        ]
        for v in videos:
            ch = f" — {v['channel']}" if v.get("channel") else ""
            lines.append(f"\n![{v['title']}]({v['thumb_url']})")
            lines.append(f"- [{v['title']}{ch}]({v['url']})")
        answer = "\n".join(lines)
        return {
            "tool": "youtube_search",
            "answer": answer,
            "evidence_text": answer + "\n" + json.dumps(res, ensure_ascii=False, sort_keys=True),
            "result": res,
        }

    def _try_identity(self, original: str, is_arabic: bool) -> dict[str, Any] | None:
        cleaned = re.sub(r"[؟?!.,،:؛]+", " ", original).strip().lower()
        cleaned = re.sub(r"\s+", " ", cleaned)
        norm = re.sub(r"[أإآ]", "ا", cleaned).replace("ى", "ي").replace("ة", "ه")
        exact_founder = re.fullmatch(
            r"(?:محمد\s+(?:غالب\s+)?العصيمي|mohammed\s+(?:ghaleb\s+)?alaosimi|m[\s.]*gh[\s.]*al|mghalaosimi(?:-web)?)",
            norm,
        )
        identity_re = re.compile(
            r"(?:"
            r"من\s+(?:انت|تكون|صممك|برمجك|طورك|طوّرك|صنعك|انشاك|بناك|اسسك|مطورك|مبرمجك|مصممك|مالكك|صاحبك|مخترعك|وراءك|مسؤولك)"
            r"|(?:انت|نفسك)\s+(?:من|مين)"
            r"|مين\s+(?:انت|صممك|برمجك|طورك|صنعك|عملك|سواك|مطوّرك|مطورك|مبرمجك|مصممك)"
            r"|(?:من|مين)\s+(?:اللي\s+)?(?:صمم|برمج|طور|طوّر|صنع|انشا|عمل|سوي|بني|اسس)\s+(?:هذا\s+)?(?:التطبيق|الموقع|النظام|المنصه|يمن\s*(?:اي|ai))"
            r"|(?:ما|ايش|شو|وش)\s+(?:هو\s+)?(?:يمن\s*(?:اي\s*اي|ai)|اسمك)"
            r"|(?:ماذا|ايش|شو|وش)\s+تعرف\s+عن\s+(?:محمد\s+(?:غالب\s+)?العصيمي|مطور\s+يمن|مؤسس\s+يمن|المطور|المبرمج|المؤسس|نفسك|يمن\s*(?:اي|ai))"
            r"|(?:من\s+هو|منو|عرفني\s+(?:بنفسك|علي\s+نفسك|بـ?\s*محمد\s+(?:غالب\s+)?العصيمي|بالمطور|بالمبرمج|بالمؤسس)|حدثني\s+عن|كلمني\s+عن|نبذه\s+عن|معلومات\s+عن|اخبرني\s+عن)\s*(?:محمد\s+(?:غالب\s+)?العصيمي|المطور|المبرمج|المؤسس|مطورك|مبرمجك|مصممك|نفسك|عنك|يمن\s*(?:اي|ai))?"
            r"|(?:مشاريع|شهادات|انجازات|مسيره|سيره|موقع|روابط|حسابات)\s+(?:محمد\s+(?:غالب\s+)?العصيمي|المطور|المبرمج|المؤسس)"
            r"|من\s+(?:مطور|مبرمج|مصمم|مؤسس)\s+(?:يمن|هذا\s+التطبيق|النظام|المنصه)"
            r"|who\s+(?:are\s+you|made\s+you|built\s+you|created\s+you|designed\s+you|programmed\s+you|developed\s+you|is\s+your\s+(?:creator|developer|founder|programmer|designer|owner)|is\s+mohammed\s+(?:ghaleb\s+)?alaosimi|is\s+behind\s+yemen\s*ai)"
            r"|what\s+(?:is\s+yemen\s*ai|do\s+you\s+know\s+about\s+(?:yourself|yemen\s*ai|mohammed\s+(?:ghaleb\s+)?alaosimi|your\s+(?:creator|developer|founder)))"
            r"|tell\s+me\s+about\s+(?:yourself|yemen\s*ai|your\s+(?:creator|developer|founder)|mohammed\s+(?:ghaleb\s+)?alaosimi)"
            r")",
            re.IGNORECASE,
        )
        # Avoid matching bare "حدثني عن" / "نبذة عن" / "معلومات عن" without an identity target.
        bare_generic = re.fullmatch(
            r"(?:حدثني\s+عن|كلمني\s+عن|نبذه\s+عن|معلومات\s+عن|اخبرني\s+عن)(?:\s+.*)?",
            norm,
        )
        if bare_generic and not re.search(
            r"(?:محمد\s+(?:غالب\s+)?العصيمي|المطور|المبرمج|المؤسس|مطورك|مبرمجك|مصممك|نفسك|عنك|يمن\s*(?:اي|ai)|مشاريعك|شهاداتك|مشاريع\s+محمد|شهادات\s+محمد)",
            norm,
        ):
            return None
        if (not exact_founder and not identity_re.search(norm)) or len(cleaned) > 160:
            return None

        if is_arabic:
            answer = (
                "أنا **Yemen AI** — منصة ذكاء اصطناعي عربية/إنجليزية صُمِّمت وبُرمِجت وطُوِّرت بواسطة **محمد غالب العصيمي (Mohammed Ghaleb Alaosimi — M.GH.AL)**، "
                "مطور برمجيات شامل (Full-Stack Developer) وطالب بكالوريوس تقنية المعلومات في **كلية المنار الجامعية للعلوم والتكنولوجيا، اليمن**.\n\n"
                "### الروابط الرسمية\n"
                "- **GitHub:** [github.com/mghalaosimi-web](https://github.com/mghalaosimi-web)\n"
                "- **LinkedIn:** [mohammed-alaosimi](https://www.linkedin.com/in/mohammed-alaosimi-038155443/)\n"
                "- **الموقع الرسمي:** [mghalaosimi.pages.dev](https://mghalaosimi.pages.dev/)\n"
                "- **السيرة الذاتية:** [صفحة السيرة الذاتية (CV)](https://mghalaosimi.pages.dev/cv) · **الشهادات:** [الاعتمادات والشهادات](https://mghalaosimi.pages.dev/credentials)\n"
                "- **المسيرة والتواصل:** [نبذة عني](https://mghalaosimi.pages.dev/about) · [تواصل](https://mghalaosimi.pages.dev/contact)\n"
                "- **المنظمات:** [Alaosimi Business Systems](https://github.com/M-GH-AL-Business-Systems) · [Alosimi Education & Technology](https://github.com/Alosimi-Education-Technology)\n\n"
                "### أبرز المشاريع\n"
                "- **[Yemen AI](https://github.com/mghalaosimi-web/yemen-ai):** منصة ذكاء اصطناعي وRAG وتحليل مستندات ثنائية اللغة (Python، FastAPI، Ollama).\n"
                "- **[DEBWAN LIVE](https://github.com/mghalaosimi-web/debwan-live):** منصة بث مباشر وفيديو حسب الطلب (Go، PostgreSQL، Redis، Next.js، Kotlin، FFmpeg).\n"
                "- **[WAYNAH | وَيْنَه؟](https://github.com/mghalaosimi-web/waynah):** دليل جغرافي واستكشاف أماكن لليمن (Next.js، TypeScript، PostgreSQL، PostGIS).\n"
                "- **[M.GH.AL Content Studio](https://github.com/mghalaosimi-web/mghal-content-os):** مساحة عربية لصناعة المحتوى بالذكاء الاصطناعي (Next.js، TypeScript، Gemini، Prisma).\n"
                "- **[M.GH.AL WebPilot](https://github.com/mghalaosimi-web/mghal-webpilot):** منصة أتمتة متصفح ذكية وMCP (Playwright، Stagehand).\n"
                "- ومشاريع أخرى: **Humanity System**، **M.GH.AL Digital OS**، **NASR MARKET PRO**، **FixTrack**، **ABDULMALIK ERP**، **FocusFlow**، **AcademicOS**.\n\n"
                "### الشهادات والإنجازات الموثّقة (33 سجلاً)\n"
                "- **OpenJS Foundation / Linux Foundation:** شهادة **OpenJS Node.js Application Developer (JSNAD)** — [سجل Credly الرسمي](https://www.credly.com/badges/b4e7aff3-1117-45bb-afa2-b7913a683efd/public_url).\n"
                "- **Cisco Networking Academy:** **16 شارة رقمية** (منها Ethical Hacker، Introduction to Cybersecurity، Data Science Essentials With Python، Endpoint Security، IT Support Specialist، Cybersecurity Defense Analyst، Networking Basics).\n"
                "- **EMC Shiraa:** **10 شهادات إتمام**.\n"
                "- **Edraak:** **6 سجلات/شهادات مكتملة** (Communications Skills، UX Design، UI Design Principles، Interaction Design Fundamentals، UX Research، UI/UX Design).\n"
                "- **مشروع جماعي:** **AI Compass (بوصلة الذكاء)** — نموذج Shifa AI الأولي (ترتيب 84/267 إجمالاً مع 13/13 تسليماً)."
            )
        else:
            answer = (
                "I am **Yemen AI** — a bilingual Arabic/English AI platform designed, programmed, and developed by **Mohammed Ghaleb Alaosimi (M.GH.AL)**, "
                "a Full-Stack Developer and Information Technology student at **Al-Manar College for Science and Technology, Yemen**.\n\n"
                "### Official Links\n"
                "- **GitHub:** [github.com/mghalaosimi-web](https://github.com/mghalaosimi-web)\n"
                "- **LinkedIn:** [mohammed-alaosimi](https://www.linkedin.com/in/mohammed-alaosimi-038155443/)\n"
                "- **Official Website:** [mghalaosimi.pages.dev](https://mghalaosimi.pages.dev/)\n"
                "- **CV & Credentials:** [Resume / CV](https://mghalaosimi.pages.dev/cv) · [Credentials](https://mghalaosimi.pages.dev/credentials)\n"
                "- **About & Contact:** [About](https://mghalaosimi.pages.dev/about) · [Contact](https://mghalaosimi.pages.dev/contact)\n"
                "- **Organizations:** [Alaosimi Business Systems](https://github.com/M-GH-AL-Business-Systems) · [Alosimi Education & Technology](https://github.com/Alosimi-Education-Technology)\n\n"
                "### Featured Projects\n"
                "- **[Yemen AI](https://github.com/mghalaosimi-web/yemen-ai):** Bilingual AI, RAG & document intelligence platform (Python, FastAPI, Ollama).\n"
                "- **[DEBWAN LIVE](https://github.com/mghalaosimi-web/debwan-live):** Self-hosted live TV & VOD platform (Go, PostgreSQL, Redis, Next.js, Kotlin, FFmpeg).\n"
                "- **[WAYNAH](https://github.com/mghalaosimi-web/waynah):** Yemen geographic discovery directory (Next.js, TypeScript, PostgreSQL, PostGIS).\n"
                "- **[M.GH.AL Content Studio](https://github.com/mghalaosimi-web/mghal-content-os):** Arabic-first AI content workspace (Next.js, TypeScript, Gemini, Prisma).\n"
                "- **[M.GH.AL WebPilot](https://github.com/mghalaosimi-web/mghal-webpilot):** Browser automation & MCP platform (Playwright, Stagehand).\n"
                "- Plus: **Humanity System**, **M.GH.AL Digital OS**, **NASR MARKET PRO**, **FixTrack**, **ABDULMALIK ERP**, **FocusFlow**, **AcademicOS**.\n\n"
                "### Verified Credentials (33 catalogue records)\n"
                "- **OpenJS Foundation / Linux Foundation:** **JSNAD** (Nov 12, 2024) — [Credly record](https://www.credly.com/badges/b4e7aff3-1117-45bb-afa2-b7913a683efd/public_url).\n"
                "- **Cisco Networking Academy:** **16 digital badges** (Ethical Hacker, Intro to Cybersecurity, Data Science Essentials With Python, Endpoint Security, IT Support Specialist, etc.).\n"
                "- **EMC Shiraa:** **10 completion certificates**.\n"
                "- **Edraak:** **6 completed records** (Communications Skills, UX Design, UI Design Principles, Interaction Design Fundamentals, UX Research, UI/UX Design).\n"
                "- **Team Project:** **AI Compass** — Shifa AI prototype (ranked 84/267 overall, 13/13 submissions)."
            )
        return {
            "tool": "founder_identity",
            "answer": answer,
            "evidence_text": answer,
            "result": {"founder": "Mohammed Ghaleb Alaosimi", "github": "https://github.com/mghalaosimi-web"},
        }

    def execute(self, message: str) -> dict[str, Any] | None:
        original = str(message or "")
        if len(original) > MAX_INLINE_CHARS:
            return None
        is_arabic = bool(re.search(r"[\u0600-\u06ff]", original))

        for handler in (
            self._try_identity,
            self._try_youtube,
            self._try_map,
            self._try_image,
            self._try_datetime,
            self._try_encode,
            self._try_unit_conversion,
            self._try_math,
            self._try_json,
            self._try_text,
        ):
            outcome = handler(original, is_arabic)
            if outcome is not None:
                return outcome

        if not ANALYSIS_INTENT.search(original):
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
