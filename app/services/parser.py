"""Resume document text extraction (PyMuPDF & python-docx) and structured parsing."""

from __future__ import annotations

import io
import re
from typing import Optional

import fitz  # PyMuPDF
from docx import Document

from app.models.schemas import ResumeContact, SkillCategory, StructuredResume
from app.services.llm_client import GeminiConfigError, generate_structured

RESUME_PARSE_SYSTEM = """
You are an expert ATS Resume Parser. Convert the raw resume text into a clean, lossless StructuredResume JSON object.
Rules:
1. Preserve ALL original companies, job titles, dates, projects, education, and bullet points accurately.
2. Never invent, embellish, or drop technical skills or metrics.
3. Group skills into clean logical categories (e.g., 'Programming & ML', 'Data & Cloud', 'Tools & Frameworks').
4. Clean up PDF line-wrap artifacts so every bullet is a complete, readable sentence.
""".strip()


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract clean reading-order text from a PDF using PyMuPDF."""
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    pages: list[str] = []
    try:
        for page in doc:
            text = page.get_text("text")
            if text:
                pages.append(text.strip())
    finally:
        doc.close()
    raw = "\n\n".join(pages)
    return _normalize_whitespace(raw)


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract text from paragraphs and tables of a DOCX file."""
    doc = Document(io.BytesIO(file_bytes))
    chunks: list[str] = []

    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            chunks.append(t)

    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                chunks.append(row_text)

    return _normalize_whitespace("\n".join(chunks))


def extract_resume_text(file_bytes: bytes, file_name: str) -> str:
    """Dispatch extraction by file extension (.pdf or .docx)."""
    lower = file_name.lower().strip()
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    if lower.endswith(".docx"):
        return extract_text_from_docx(file_bytes)
    if lower.endswith(".txt"):
        return _normalize_whitespace(file_bytes.decode("utf-8", errors="replace"))
    raise ValueError(f"Unsupported resume file type '{file_name}'. Upload a PDF or DOCX file.")


def parse_resume_to_structured(raw_text: str) -> StructuredResume:
    """Parse raw resume text into StructuredResume using Gemini 2.5 Flash (with heuristic fallback)."""
    try:
        return generate_structured(
            prompt=f"Parse the following resume text into StructuredResume JSON:\n\n{raw_text[:18000]}",
            response_schema=StructuredResume,
            system_instruction=RESUME_PARSE_SYSTEM,
            temperature=0.1,
        )
    except GeminiConfigError:
        return heuristic_parse_resume(raw_text)
    except Exception:
        return heuristic_parse_resume(raw_text)


def heuristic_parse_resume(raw_text: str) -> StructuredResume:
    """Deterministic fallback parser when Gemini API key is not yet configured."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    full_name = lines[0] if lines else "Candidate Name"
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", raw_text)
    phone_match = re.search(r"(?:\+?\d[\d\s-]{8,15}\d)", raw_text)
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+", raw_text, re.I)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+", raw_text, re.I)

    contact = ResumeContact(
        full_name=full_name[:80],
        email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0).strip() if phone_match else None,
        linkedin=linkedin_match.group(0) if linkedin_match else None,
        github=github_match.group(0) if github_match else None,
    )

    # Extract simple skills line if present
    skills: list[SkillCategory] = []
    for idx, line in enumerate(lines):
        if re.match(r"^(technical\s+)?skills\b", line, re.I) and idx + 1 < len(lines):
            raw_skills = re.split(r"[,|•;/]+", lines[idx + 1])
            cleaned = [s.strip() for s in raw_skills if s.strip()]
            if cleaned:
                skills.append(SkillCategory(category="Core Skills", skills=cleaned))
            break

    return StructuredResume(
        contact=contact,
        summary=" ".join(lines[1:4])[:400] if len(lines) > 1 else "",
        skills=skills,
    )


def structured_resume_to_text(resume: StructuredResume) -> str:
    """Flatten StructuredResume back to clean plain text for ATS scoring and diffing."""
    parts: list[str] = []
    c = resume.contact
    contact_line = " | ".join(
        val for val in [c.full_name, c.location, c.email, c.phone, c.linkedin, c.github, c.portfolio] if val
    )
    if contact_line:
        parts.append(contact_line)

    if resume.summary:
        parts.append(f"\nSUMMARY\n{resume.summary}")

    if resume.skills:
        parts.append("\nSKILLS")
        for grp in resume.skills:
            parts.append(f"{grp.category}: {', '.join(grp.skills)}")

    if resume.experience:
        parts.append("\nEXPERIENCE")
        for exp in resume.experience:
            loc = f" | {exp.location}" if exp.location else ""
            parts.append(f"{exp.role} - {exp.company}{loc} ({exp.duration})")
            for b in exp.bullets:
                parts.append(f"- {b}")

    if resume.projects:
        parts.append("\nPROJECTS")
        for proj in resume.projects:
            stack = f" [{', '.join(proj.tech_stack)}]" if proj.tech_stack else ""
            parts.append(f"{proj.name}{stack}")
            for b in proj.bullets:
                parts.append(f"- {b}")

    if resume.education:
        parts.append("\nEDUCATION")
        for edu in resume.education:
            notes = f" | {edu.gpa_or_notes}" if edu.gpa_or_notes else ""
            parts.append(f"{edu.degree} - {edu.institution} ({edu.year}){notes}")

    if resume.certifications:
        parts.append("\nCERTIFICATIONS")
        for cert in resume.certifications:
            parts.append(f"- {cert}")

    if resume.achievements:
        parts.append("\nACHIEVEMENTS")
        for ach in resume.achievements:
            parts.append(f"- {ach}")

    return "\n".join(parts).strip()


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
