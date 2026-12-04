"""Document Exporter for TenantShield (India-First)

Generates clean downloadable PDF and DOCX buffers from the staged or user-edited
formal demand notice text without writing temporary files or contacting external services.
"""

import io
from docx import Document
from docx.shared import Pt, Inches
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def generate_pdf_bytes(notice_text: str, title: str = "TenantShield Demand Notice") -> bytes:
    """Renders plain-text demand notice cleanly onto A4 PDF pages."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    c.setTitle(title)
    width, height = A4

    left_margin = 50
    top_margin = height - 55
    bottom_margin = 50
    line_height = 13
    max_chars_per_line = 88

    y = top_margin
    c.setFont("Helvetica", 10)

    for raw_line in notice_text.splitlines():
        # Wrap long lines cleanly
        if not raw_line:
            lines_to_draw = [""]
        else:
            lines_to_draw = []
            current = raw_line
            while len(current) > max_chars_per_line:
                split_idx = current.rfind(" ", 0, max_chars_per_line)
                if split_idx <= 0:
                    split_idx = max_chars_per_line
                lines_to_draw.append(current[:split_idx])
                current = current[split_idx:].lstrip()
            lines_to_draw.append(current)

        for line in lines_to_draw:
            if y < bottom_margin:
                c.showPage()
                c.setFont("Helvetica", 10)
                y = top_margin

            # Use bold for main header/section markers
            if line.startswith("====") or line.strip().startswith("FORMAL DEMAND") or (
                len(line) > 3 and line[0].isdigit() and ". " in line[:4] and line.upper() == line
            ):
                c.setFont("Helvetica-Bold", 10)
                c.drawString(left_margin, y, line)
                c.setFont("Helvetica", 10)
            else:
                c.drawString(left_margin, y, line)

            y -= line_height

    c.save()
    buffer.seek(0)
    return buffer.read()


def generate_docx_bytes(notice_text: str, title: str = "Formal Demand for Refund of Security Deposit") -> bytes:
    """Generates a clean Word (.docx) document from the demand notice text."""
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    for raw_line in notice_text.splitlines():
        stripped = raw_line.strip()
        if set(stripped) == {"="} and len(stripped) > 10:
            continue
        if stripped.startswith("FORMAL DEMAND FOR REFUND"):
            heading = doc.add_heading(stripped, level=1)
            heading.alignment = 1  # Center
            continue

        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(3)
        run = p.add_run(raw_line)
        if stripped.startswith(("TO:", "FROM:", "SUBJECT:", "Date:", "1.", "2.", "3.", "4.", "5.")):
            run.bold = True

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.read()
