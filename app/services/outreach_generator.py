"""AI Cold Email & LinkedIn HR Outreach Generator powered by Gemini 2.5 Flash."""

from __future__ import annotations

import logging
import re

from app.models.schemas import OutreachAssets
from app.services.llm_client import GeminiConfigError, generate_structured

logger = logging.getLogger(__name__)

MAX_CONNECTION_NOTE_HARD = 295
TARGET_CONNECTION_NOTE = 280
MAX_FOLLOWUP_DM = 500

OUTREACH_SYSTEM = """
You are an Executive Tech Recruiter & Career Outreach Copywriter.
Generate high-conversion, zero-fluff outreach messages tailored to the candidate's real resume and the target Job Description.

STRICT OUTPUT RULES:
1. email_subject_lines: Provide EXACTLY 2 crisp, value-driven subject lines (no clickbait, no ALL CAPS, no emojis).
2. cold_email_body: Write a 150-180 word plain-text email body:
   - Address the recruiter/hiring manager by name (or "Hiring Team" if none given).
   - Connect the candidate's top 2-3 real, quantified projects/skills directly to the JD's core needs.
   - Never fabricate employers, numbers, or skills absent from the resume.
   - End with a low-friction Call-to-Action (e.g., a quick 10-minute chat) and explicitly mention attaching the tailored resume PDF.
   - Output clean plain text ONLY (no markdown bold **, no bullet asterisks, no placeholders like [Insert Metric]).
3. linkedin_connection_note: STRICTLY <= 275 characters total! Personalized, referencing the exact job title/company and 1 standout skill or metric. Plain text only.
4. linkedin_followup_dm: Concise follow-up message (<= 480 characters) to send after the connection request is accepted. Plain text only.
""".strip()


def _strip_markdown_artifacts(text: str) -> str:
    """Remove accidental markdown bold/italics/code backticks for clean copy-paste plain text."""
    cleaned = text.replace("\r\n", "\n").strip()
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.*?)__", r"\1", cleaned)
    cleaned = cleaned.replace("`", "")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _trim_to_char_limit(text: str, max_chars: int) -> str:
    """Trim text cleanly at a sentence or word boundary so it never exceeds max_chars."""
    clean = " ".join(text.split()).strip()
    if len(clean) <= max_chars:
        return clean

    # Try cutting at the last sentence boundary within limit
    candidate = clean[:max_chars]
    last_period = max(candidate.rfind(". "), candidate.rfind("! "), candidate.rfind("? "))
    if last_period >= int(max_chars * 0.6):
        return candidate[: last_period + 1].strip()

    # Otherwise cut at last word boundary and finish cleanly
    cut = clean[: max_chars - 1].rsplit(" ", 1)[0].rstrip(",;:- ")
    return f"{cut}." if cut else clean[:max_chars]


def _normalize_outreach_assets(
    assets: OutreachAssets,
    company_name: str,
    job_title: str,
    recipient: str,
) -> OutreachAssets:
    """Validate and enforce hard character/format guards on generated outreach assets."""
    subjects = [_strip_markdown_artifacts(s) for s in assets.email_subject_lines if s and s.strip()]
    fallback_subjects = [
        f"{job_title} Application — Relevant Python/ML & Delivery Impact",
        f"Re: {job_title} at {company_name} — Quantified Fit & Tailored Resume",
    ]
    while len(subjects) < 2:
        subjects.append(fallback_subjects[len(subjects) % len(fallback_subjects)])
    subjects = subjects[:2]

    email_body = _strip_markdown_artifacts(assets.cold_email_body)
    if not email_body:
        email_body = _fallback_outreach(company_name, job_title, recipient).cold_email_body

    conn_note = _strip_markdown_artifacts(assets.linkedin_connection_note)
    if len(conn_note) > TARGET_CONNECTION_NOTE:
        conn_note = _trim_to_char_limit(conn_note, TARGET_CONNECTION_NOTE)
    # Absolute hard safety cap (< 300 LinkedIn limit)
    if len(conn_note) > MAX_CONNECTION_NOTE_HARD:
        conn_note = _trim_to_char_limit(conn_note, MAX_CONNECTION_NOTE_HARD)

    followup_dm = _strip_markdown_artifacts(assets.linkedin_followup_dm)
    if len(followup_dm) > MAX_FOLLOWUP_DM:
        followup_dm = _trim_to_char_limit(followup_dm, MAX_FOLLOWUP_DM)

    return OutreachAssets(
        email_subject_lines=subjects,
        cold_email_body=email_body,
        linkedin_connection_note=conn_note,
        linkedin_followup_dm=followup_dm,
    )


def _fallback_outreach(company_name: str, job_title: str, recipient: str) -> OutreachAssets:
    """Deterministic plain-text fallback when GEMINI_API_KEY is not configured."""
    comp = company_name.strip() or "your team"
    role = job_title.strip() or "the open role"
    greeting = f"Hi {recipient}," if recipient and recipient != "Hiring Team" else "Hello Hiring Team,"
    first_name = recipient.split()[0] if recipient and recipient != "Hiring Team" else "there"

    email_body = (
        f"{greeting}\n\n"
        f"I recently applied for the {role} opening at {comp} and wanted to share a brief note directly. "
        f"My background aligns closely with the technical requirements in your job description, particularly "
        f"building production data and machine learning pipelines, translating complex datasets into measurable "
        f"outcomes, and shipping reliable end-to-end solutions.\n\n"
        f"Across my recent projects and experience, I focused on measurable model performance, clean engineering "
        f"practices, and fast execution with cross-functional teams. I have attached my tailored resume PDF "
        f"highlighting the exact skills and project outcomes relevant to {comp}'s roadmap.\n\n"
        f"If helpful, I would welcome a quick 10-minute chat this week to discuss how I can contribute to your "
        f"team immediately. Thank you for your time and consideration.\n\n"
        f"Best regards,\n"
        f"Candidate"
    )

    conn_note = _trim_to_char_limit(
        f"Hi {first_name}, I applied for the {role} role at {comp}. With hands-on ML, Python, and SQL delivery experience, I'd love to connect and share my tailored resume.",
        TARGET_CONNECTION_NOTE,
    )
    followup_dm = _trim_to_char_limit(
        f"Thanks for connecting, {first_name}! I applied for the {role} position at {comp} and aligned my resume to your team's core stack. Happy to share my tailored PDF or jump on a brief 10-minute call if you're open to a quick intro.",
        MAX_FOLLOWUP_DM,
    )

    return OutreachAssets(
        email_subject_lines=[
            f"{role} at {comp} — Tailored Application & Impact Summary",
            f"Quick note on {role} opening at {comp}",
        ],
        cold_email_body=email_body,
        linkedin_connection_note=conn_note,
        linkedin_followup_dm=followup_dm,
    )


def generate_outreach_assets(
    resume_text: str,
    jd_text: str,
    company_name: str,
    job_title: str,
    recruiter_name: str = "",
) -> OutreachAssets:
    """
    Generate tailored Cold Email (2 subject lines + 150-180 word body) and
    LinkedIn outreach (<=280 char connection note + <=500 char follow-up DM) via Gemini 2.5 Flash.
    """
    clean_recruiter = recruiter_name.strip() or "Hiring Team"
    clean_company = company_name.strip() or "Target Company"
    clean_role = job_title.strip() or "Target Role"

    prompt = (
        f"TARGET COMPANY: {clean_company}\n"
        f"TARGET ROLE: {clean_role}\n"
        f"RECRUITER / HIRING MANAGER NAME: {clean_recruiter}\n\n"
        f"CANDIDATE TAILORED RESUME:\n{resume_text[:10000]}\n\n"
        f"JOB DESCRIPTION:\n{jd_text[:8000]}\n\n"
        "Generate the OutreachAssets JSON. Remember: linkedin_connection_note MUST be <= 275 characters, "
        "cold_email_body MUST be 150-180 words in clean plain text mentioning attaching the tailored ATS PDF resume, "
        "and email_subject_lines MUST contain exactly 2 options."
    )

    try:
        raw_assets = generate_structured(
            prompt=prompt,
            response_schema=OutreachAssets,
            system_instruction=OUTREACH_SYSTEM,
            temperature=0.3,
            max_retries=3,
        )
        # If Gemini still exceeded 295 chars on the connection note, request one short tighten pass
        if len(raw_assets.linkedin_connection_note.strip()) > MAX_CONNECTION_NOTE_HARD:
            try:
                tighten_prompt = (
                    f"Shorten this LinkedIn connection note to STRICTLY under 270 characters while keeping "
                    f"the greeting ({clean_recruiter}), role ({clean_role}), company ({clean_company}), and 1 metric/skill:\n\n"
                    f"{raw_assets.linkedin_connection_note}"
                )
                tightened = generate_structured(
                    prompt=tighten_prompt,
                    response_schema=OutreachAssets,
                    system_instruction=OUTREACH_SYSTEM,
                    temperature=0.1,
                    max_retries=2,
                )
                if tightened.linkedin_connection_note.strip():
                    raw_assets.linkedin_connection_note = tightened.linkedin_connection_note
            except Exception:
                pass

        return _normalize_outreach_assets(raw_assets, clean_company, clean_role, clean_recruiter)
    except GeminiConfigError:
        return _fallback_outreach(clean_company, clean_role, clean_recruiter)
    except Exception as exc:
        logger.warning("Outreach generation failed (%s); using clean plain-text fallback.", exc)
        return _fallback_outreach(clean_company, clean_role, clean_recruiter)
