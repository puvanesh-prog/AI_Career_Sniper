"""ATS-compliant single-column black-and-white PDF (WeasyPrint) & DOCX (python-docx) exporter."""

from __future__ import annotations

import html
import io
import logging
from typing import Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.models.schemas import StructuredResume

logger = logging.getLogger(__name__)


def build_ats_html(resume: StructuredResume) -> str:
    """Render a clean, single-column, black-and-white, ATS-safe HTML document."""
    esc = html.escape
    c = resume.contact
    contact_parts = [
        esc(val)
        for val in (c.location, c.email, c.phone, c.linkedin, c.github, c.portfolio)
        if val and val.strip()
    ]
    contact_line = " &nbsp;|&nbsp; ".join(contact_parts)

    sections: list[str] = []

    if resume.summary.strip():
        sections.append(
            f"""
            <section>
              <h2>PROFESSIONAL SUMMARY</h2>
              <p class="summary">{esc(resume.summary.strip())}</p>
            </section>
            """
        )

    if resume.skills:
        skill_rows = "".join(
            f"<p class='skill-line'><strong>{esc(grp.category)}:</strong> {esc(', '.join(grp.skills))}</p>"
            for grp in resume.skills
            if grp.skills
        )
        if skill_rows:
            sections.append(f"<section><h2>TECHNICAL SKILLS</h2>{skill_rows}</section>")

    if resume.experience:
        exp_blocks: list[str] = []
        for exp in resume.experience:
            loc = f" — {esc(exp.location)}" if exp.location else ""
            bullets = "".join(f"<li>{esc(b)}</li>" for b in exp.bullets if b.strip())
            exp_blocks.append(
                f"""
                <div class="item">
                  <div class="item-header">
                    <span class="item-title">{esc(exp.role)} | {esc(exp.company)}{loc}</span>
                    <span class="item-date">{esc(exp.duration)}</span>
                  </div>
                  <ul>{bullets}</ul>
                </div>
                """
            )
        sections.append(f"<section><h2>EXPERIENCE</h2>{''.join(exp_blocks)}</section>")

    if resume.projects:
        proj_blocks: list[str] = []
        for proj in resume.projects:
            stack = f" ({esc(', '.join(proj.tech_stack))})" if proj.tech_stack else ""
            link = f" — {esc(proj.link)}" if proj.link else ""
            bullets = "".join(f"<li>{esc(b)}</li>" for b in proj.bullets if b.strip())
            proj_blocks.append(
                f"""
                <div class="item">
                  <div class="item-header">
                    <span class="item-title">{esc(proj.name)}{stack}{link}</span>
                  </div>
                  <ul>{bullets}</ul>
                </div>
                """
            )
        sections.append(f"<section><h2>PROJECTS</h2>{''.join(proj_blocks)}</section>")

    if resume.education:
        edu_blocks = "".join(
            f"""
            <div class="item">
              <div class="item-header">
                <span class="item-title">{esc(edu.degree)} — {esc(edu.institution)}</span>
                <span class="item-date">{esc(edu.year)}</span>
              </div>
              {f'<p class="subnote">{esc(edu.gpa_or_notes)}</p>' if edu.gpa_or_notes else ''}
            </div>
            """
            for edu in resume.education
        )
        sections.append(f"<section><h2>EDUCATION</h2>{edu_blocks}</section>")

    if resume.certifications:
        cert_items = "".join(f"<li>{esc(cert)}</li>" for cert in resume.certifications if cert.strip())
        sections.append(f"<section><h2>CERTIFICATIONS</h2><ul>{cert_items}</ul></section>")

    if resume.achievements:
        ach_items = "".join(f"<li>{esc(ach)}</li>" for ach in resume.achievements if ach.strip())
        sections.append(f"<section><h2>ACHIEVEMENTS</h2><ul>{ach_items}</ul></section>")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  @page {{
    size: letter;
    margin: 0.5in 0.55in;
  }}
  body {{
    font-family: Arial, Helvetica, "Liberation Sans", sans-serif;
    font-size: 10pt;
    line-height: 1.35;
    color: #000000;
    background: #ffffff;
    margin: 0;
    padding: 0;
  }}
  header {{
    text-align: center;
    margin-bottom: 10px;
    border-bottom: 1.5px solid #000000;
    padding-bottom: 6px;
  }}
  h1 {{
    font-size: 16pt;
    margin: 0 0 3px 0;
    letter-spacing: 0.4px;
    text-transform: uppercase;
  }}
  .contact {{
    font-size: 9pt;
    margin: 0;
  }}
  section {{
    margin-top: 9px;
  }}
  h2 {{
    font-size: 10.5pt;
    margin: 0 0 4px 0;
    border-bottom: 1px solid #000000;
    padding-bottom: 2px;
    letter-spacing: 0.5px;
  }}
  p.summary, p.skill-line, p.subnote {{
    margin: 2px 0 4px 0;
  }}
  .item {{
    margin-bottom: 6px;
  }}
  .item-header {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    font-weight: bold;
  }}
  .item-date {{
    font-weight: normal;
    font-size: 9.5pt;
  }}
  ul {{
    margin: 2px 0 4px 18px;
    padding: 0;
  }}
  li {{
    margin-bottom: 2px;
  }}
</style>
</head>
<body>
  <header>
    <h1>{esc(c.full_name)}</h1>
    <p class="contact">{contact_line}</p>
  </header>
  {''.join(sections)}
</body>
</html>
"""


def generate_pdf_bytes(resume: StructuredResume) -> bytes:
    """
    Generate an ATS-compliant single-column black-and-white PDF using WeasyPrint.
    Falls back to PyMuPDF fitz.Story only if local OS lacks Pango/Cairo libraries.
    """
    html_str = build_ats_html(resume)
    try:
        from weasyprint import HTML

        return HTML(string=html_str).write_pdf()
    except Exception as exc:
        logger.warning("WeasyPrint unavailable (%s); using PyMuPDF Story PDF fallback.", exc)
        import fitz

        buf = io.BytesIO()
        mediabox = fitz.paper_rect("letter")
        where = mediabox + (36, 36, -36, -36)
        story = fitz.Story(html=html_str)
        writer = fitz.DocumentWriter(buf)
        more = True
        while more:
            device = writer.begin_page(mediabox)
            more, _ = story.place(where)
            story.draw(device, None)
            writer.end_page()
        writer.close()
        return buf.getvalue()


def _add_bottom_border(paragraph) -> None:
    """Add a crisp black bottom border to section heading paragraphs in DOCX."""
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "6")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "000000")
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def _add_section_heading(doc: Document, title: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run(title.upper())
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(10.5)
    run.font.color.rgb = RGBColor(0, 0, 0)
    _add_bottom_border(p)


def generate_docx_bytes(resume: StructuredResume) -> bytes:
    """Generate a single-column, black-and-white, ATS-compliant DOCX file."""
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.5)
        section.bottom_margin = Inches(0.5)
        section.left_margin = Inches(0.55)
        section.right_margin = Inches(0.55)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Arial"
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)

    c = resume.contact
    header_p = doc.add_paragraph()
    header_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    header_p.paragraph_format.space_after = Pt(2)
    name_run = header_p.add_run(c.full_name.upper())
    name_run.bold = True
    name_run.font.size = Pt(15)
    name_run.font.name = "Arial"

    contact_parts = [v for v in (c.location, c.email, c.phone, c.linkedin, c.github, c.portfolio) if v and v.strip()]
    if contact_parts:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.space_after = Pt(6)
        crun = cp.add_run(" | ".join(contact_parts))
        crun.font.size = Pt(9)

    if resume.summary.strip():
        _add_section_heading(doc, "Professional Summary")
        sp = doc.add_paragraph(resume.summary.strip())
        sp.paragraph_format.space_after = Pt(4)

    if resume.skills:
        _add_section_heading(doc, "Technical Skills")
        for grp in resume.skills:
            if not grp.skills:
                continue
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            r1 = p.add_run(f"{grp.category}: ")
            r1.bold = True
            p.add_run(", ".join(grp.skills))

    if resume.experience:
        _add_section_heading(doc, "Experience")
        for exp in resume.experience:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(1)
            loc = f" - {exp.location}" if exp.location else ""
            r = p.add_run(f"{exp.role} | {exp.company}{loc}")
            r.bold = True
            if exp.duration:
                p.add_run(f"   ({exp.duration})")
            for b in exp.bullets:
                if b.strip():
                    bp = doc.add_paragraph(b.strip(), style="List Bullet")
                    bp.paragraph_format.space_after = Pt(1)

    if resume.projects:
        _add_section_heading(doc, "Projects")
        for proj in resume.projects:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(1)
            stack = f" ({', '.join(proj.tech_stack)})" if proj.tech_stack else ""
            link = f" - {proj.link}" if proj.link else ""
            r = p.add_run(f"{proj.name}{stack}{link}")
            r.bold = True
            for b in proj.bullets:
                if b.strip():
                    bp = doc.add_paragraph(b.strip(), style="List Bullet")
                    bp.paragraph_format.space_after = Pt(1)

    if resume.education:
        _add_section_heading(doc, "Education")
        for edu in resume.education:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            r = p.add_run(f"{edu.degree} - {edu.institution}")
            r.bold = True
            if edu.year:
                p.add_run(f" ({edu.year})")
            if edu.gpa_or_notes:
                np = doc.add_paragraph(edu.gpa_or_notes)
                np.paragraph_format.space_after = Pt(2)

    if resume.certifications:
        _add_section_heading(doc, "Certifications")
        for cert in resume.certifications:
            if cert.strip():
                doc.add_paragraph(cert.strip(), style="List Bullet")

    if resume.achievements:
        _add_section_heading(doc, "Achievements")
        for ach in resume.achievements:
            if ach.strip():
                doc.add_paragraph(ach.strip(), style="List Bullet")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
