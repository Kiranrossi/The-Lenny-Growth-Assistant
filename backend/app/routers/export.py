"""
Converts an artifact's raw Markdown into a real .docx file the browser
can't produce on its own (Word format requires proper XML structure, not
just renaming an HTML file). Uses a simple line-based parser matching the
Markdown conventions our prompts already produce (# headers, bullets,
**bold**) — not a full CommonMark implementation, but sufficient for the
structured documents this app generates.
"""
import io
import re

from docx import Document
from docx.shared import Pt
from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

router = APIRouter(tags=["export"])


class ExportRequest(BaseModel):
    markdown: str
    filename: str = "lenny-artifact"


def add_bold_runs(paragraph, text: str):
    """Splits **bold** segments out of a line and adds them as bold runs,
    everything else as normal runs, preserving inline formatting."""
    parts = re.split(r"(\*\*.*?\*\*)", text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            paragraph.add_run(part[2:-2]).bold = True
        elif part:
            paragraph.add_run(part)


@router.post("/export/docx")
def export_docx(payload: ExportRequest):
    doc = Document()
    style = doc.styles["Normal"]
    style.font.size = Pt(11)

    for raw_line in payload.markdown.split("\n"):
        line = raw_line.rstrip()
        if not line.strip():
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.strip().startswith(("- ", "* ")):
            p = doc.add_paragraph(style="List Bullet")
            add_bold_runs(p, line.strip()[2:])
        elif re.match(r"^\d+\.\s", line.strip()):
            p = doc.add_paragraph(style="List Number")
            add_bold_runs(p, re.sub(r"^\d+\.\s", "", line.strip()))
        else:
            p = doc.add_paragraph()
            add_bold_runs(p, line)

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{payload.filename}.docx"'},
    )
