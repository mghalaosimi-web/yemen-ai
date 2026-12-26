from __future__ import annotations

import csv
import io
import os
from typing import Tuple

import arabic_reshaper
import openpyxl
import qrcode
from bidi.algorithm import get_display
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from pptx import Presentation
from pptx.enum.text import PP_ALIGN
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


def _shape_ar(text: str) -> str:
    try:
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


def _register_arabic_pdf_font() -> Tuple[str | None, str | None]:
    """Register a system-installed Arabic-capable TrueType font for embedded PDF text."""
    candidates = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    )
    for regular_path in candidates:
        if not os.path.isfile(regular_path):
            continue
        bold_path = regular_path.replace("-Regular.ttf", "-Bold.ttf").replace(".ttf", "-Bold.ttf")
        if regular_path.endswith("DejaVuSans.ttf"):
            bold_path = regular_path.replace("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
        regular_name = "YemenAIArabic"
        bold_name = "YemenAIArabicBold"
        try:
            if regular_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(regular_name, regular_path))
            if os.path.isfile(bold_path) and bold_name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(bold_name, bold_path))
            return regular_name, bold_name if bold_name in pdfmetrics.getRegisteredFontNames() else regular_name
        except Exception:
            continue
    return None, None


def _contains_arabic(text: str) -> bool:
    return any(
        "\u0600" <= char <= "\u06ff" or "\ufb50" <= char <= "\ufdff"
        for char in text
    )



def _apply_docx_rtl(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_pr = paragraph._p.get_or_add_pPr()
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    p_pr.append(bidi)
    for run in paragraph.runs:
        r_pr = run._r.get_or_add_rPr()
        rtl = OxmlElement("w:rtl")
        rtl.set(qn("w:val"), "1")
        r_pr.append(rtl)


def _apply_pptx_rtl(text_frame) -> None:
    text_frame._txBody.bodyPr.set("rtlCol", "1")
    for paragraph in text_frame.paragraphs:
        paragraph.alignment = PP_ALIGN.RIGHT
        p_pr = paragraph._p.get_or_add_pPr()
        p_pr.set("rtl", "1")
        for run in paragraph.runs:
            run._r.get_or_add_rPr().set("rtl", "1")


def generate_export_bytes(fmt: str, title: str, content: str) -> Tuple[bytes, str, str]:
    fmt = (fmt or "docx").strip().lower()
    clean_title = (title or "Yemen AI Export").strip()[:120]
    clean_content = (content or "").strip()

    if fmt in {"txt", "text"}:
        text = f"{clean_title}\n\n{clean_content}" if clean_content else clean_title
        return text.encode("utf-8"), "text/plain; charset=utf-8", "yemen-ai-export.txt"

    if fmt in {"md", "markdown"}:
        markdown = f"# {clean_title}\n\n{clean_content}" if clean_content else f"# {clean_title}\n"
        return markdown.encode("utf-8"), "text/markdown; charset=utf-8", "yemen-ai-export.md"

    if fmt == "csv":
        buf = io.StringIO(newline="")
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(["content"])
        for line in clean_content.splitlines():
            writer.writerow([line])
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", "yemen-ai-export.csv"

    if fmt == "docx":
        doc = Document()
        heading = doc.add_heading(clean_title, level=1)
        _apply_docx_rtl(heading)
        for para in clean_content.splitlines():
            if para.strip():
                paragraph = doc.add_paragraph(para.strip())
                _apply_docx_rtl(paragraph)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "yemen-ai-export.docx"

    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Yemen AI"
        ws.append(["العنوان", clean_title])
        ws.append(["السطر", "المحتوى"])
        for idx, line in enumerate(clean_content.splitlines(), start=1):
            if line.strip():
                ws.append([idx, line.strip()])
        ws.sheet_view.rightToLeft = True
        for row in ws.iter_rows():
            for cell in row:
                cell.alignment = openpyxl.styles.Alignment(
                    horizontal="right",
                    vertical="top",
                    wrap_text=True,
                )
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "yemen-ai-export.xlsx"

    if fmt == "pptx":
        prs = Presentation()
        slide_layout = prs.slide_layouts[1]
        lines = [ln.strip() for ln in clean_content.splitlines() if ln.strip()] or ["لا يوجد محتوى"]
        chunk_size = 8
        for i in range(0, len(lines), chunk_size):
            slide = prs.slides.add_slide(slide_layout)
            slide.shapes.title.text = clean_title if i == 0 else f"{clean_title} ({i // chunk_size + 1})"
            _apply_pptx_rtl(slide.shapes.title.text_frame)
            tf = slide.placeholders[1].text_frame
            tf.text = "\n".join(lines[i : i + chunk_size])
            _apply_pptx_rtl(tf)
        buf = io.BytesIO()
        prs.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "yemen-ai-export.pptx"

    if fmt == "pdf":
        regular_font, bold_font = _register_arabic_pdf_font()
        source_text = f"{clean_title}\\n{clean_content}"
        if _contains_arabic(source_text) and not regular_font:
            raise ValueError("Arabic PDF export requires an Arabic-capable system font; install fonts-dejavu-core")
        body_font = regular_font or "Helvetica"
        heading_font = bold_font or "Helvetica-Bold"
        buf = io.BytesIO()
        pdf = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
        width, height = A4
        left_margin = 40
        right_margin = width - 40
        max_width = right_margin - left_margin
        y = height - 48
        page_number = 1

        def draw_wrapped(text: str, font_name: str, font_size: int, leading: int) -> None:
            nonlocal y, page_number
            shaped = _shape_ar(text)
            for segment in simpleSplit(shaped, font_name, font_size, max_width):
                if y < 55:
                    pdf.setFont(body_font, 9)
                    pdf.drawCentredString(width / 2, 25, str(page_number))
                    pdf.showPage()
                    page_number += 1
                    y = height - 48
                pdf.setFont(font_name, font_size)
                pdf.drawRightString(right_margin, y, segment)
                y -= leading

        draw_wrapped(clean_title, heading_font, 15, 24)
        y -= 8
        for line in clean_content.splitlines():
            if not line.strip():
                y -= 9
                continue
            draw_wrapped(line.strip(), body_font, 11, 17)
        pdf.setFont(body_font, 9)
        pdf.drawCentredString(width / 2, 25, str(page_number))
        pdf.save()
        return buf.getvalue(), "application/pdf", "yemen-ai-export.pdf"

    if fmt == "qr":
        qr_text = (clean_content or clean_title)[:1000]
        img = qrcode.make(qr_text)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), "image/png", "yemen-ai-qr.png"

    raise ValueError(f"Unsupported export format: {fmt}")
