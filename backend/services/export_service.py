from __future__ import annotations

import csv
import io
from typing import Tuple

import arabic_reshaper
import openpyxl
import qrcode
from bidi.algorithm import get_display
from docx import Document
from pptx import Presentation
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def _shape_ar(text: str) -> str:
    try:
        return get_display(arabic_reshaper.reshape(text))
    except Exception:
        return text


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
        doc.add_heading(clean_title, level=1)
        for para in clean_content.splitlines():
            if para.strip():
                doc.add_paragraph(para.strip())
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
            tf = slide.placeholders[1].text_frame
            tf.text = "\n".join(lines[i : i + chunk_size])
        buf = io.BytesIO()
        prs.save(buf)
        return buf.getvalue(), "application/vnd.openxmlformats-officedocument.presentationml.presentation", "yemen-ai-export.pptx"

    if fmt == "pdf":
        buf = io.BytesIO()
        c = canvas.Canvas(buf, pagesize=A4)
        width, height = A4
        y = height - 50
        c.setFont("Helvetica-Bold", 14)
        c.drawRightString(width - 40, y, _shape_ar(clean_title))
        y -= 28
        c.setFont("Helvetica", 11)
        for line in clean_content.splitlines():
            line = line.strip()
            if not line:
                y -= 10
                continue
            for seg_start in range(0, len(line), 85):
                seg = line[seg_start : seg_start + 85]
                if y < 50:
                    c.showPage()
                    y = height - 50
                    c.setFont("Helvetica", 11)
                c.drawRightString(width - 40, y, _shape_ar(seg))
                y -= 18
        c.save()
        return buf.getvalue(), "application/pdf", "yemen-ai-export.pdf"

    if fmt == "qr":
        qr_text = (clean_content or clean_title)[:1000]
        img = qrcode.make(qr_text)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), "image/png", "yemen-ai-qr.png"

    raise ValueError(f"Unsupported export format: {fmt}")
