"""Gemini 2.5 Flash JD parser, HITL gap analyzer, ethical rewriter, and 95%+ optimization loop."""

from __future__ import annotations

import copy
import re
from typing import Optional

from app.config import get_settings
from app.models.schemas import (
    ATSScoreBreakdown,
    GapAnalysisResult,
    HumanApprovalSelection,
    OptimizationResult,
    ParsedJobDescription,
    SkillCategory,
    StructuredResume,
)
from app.services.llm_client import GeminiConfigError, generate_structured
from app.services.parser import structured_resume_to_text
from app.services.scorer import score_resume

JD_PARSE_SYSTEM = """
You are an ATS Job Description Extractor. Extract structured hard skills, tools, preferred skills,
domain keywords, responsibilities, and role metadata accurately from the job posting text.
Include exact ATS phrases (e.g., 'PyTorch', 'Scikit-Learn', 'SQL', 'A/B Testing', 'CI/CD', 'FastAPI').
Keep skill items concise (1-4 words each) so ATS matching is exact.
""".strip()

GAP_ANALYSIS_SYSTEM = """
You are an Ethical Principal Career Strategist & ATS Optimizer.
Compare the candidate's StructuredResume against the ParsedJobDescription and produce a transparent Human-in-the-Loop (HITL) Review & Approval Checklist.

CRITICAL ETHICS RULES:
1. NEVER fabricate employers, job titles, degrees, certifications, or fake numerical metrics.
2. For missing_keywords: identify critical JD keywords absent from the resume. In evidence_basis, explain where it fits or ask the candidate to confirm real familiarity before checking the box.
3. For terminology_mappings: map existing resume phrases to the exact JD phrasing (e.g. 'Sklearn' -> 'Scikit-Learn', 'Data Pipelines' -> 'ETL Pipelines').
4. For bullet_rewrites: rewrite existing experience/project bullets to lead with strong action verbs and naturally weave JD phrasing while staying 100% faithful to the original work.
5. Keep IDs unique and sequential: kw_1, kw_2..., map_1, map_2..., bul_1, bul_2...
""".strip()

POLISH_SYSTEM = """
You are an Ethical ATS Resume Polisher. Refine the provided StructuredResume so its summary and existing
bullet points use strong action verbs and exact JD phrasing for skills ALREADY present in the resume.
STRICT RULE: Do NOT invent any new employers, degrees, or unapproved technical skills not already listed in the resume.
""".strip()


def parse_job_description(
    raw_jd: str,
    company_hint: str = "",
    title_hint: str = "",
) -> ParsedJobDescription:
    """Parse raw JD text into structured keywords and responsibilities via Gemini 2.5 Flash."""
    prompt = (
        f"Company Hint: {company_hint or 'Unknown'}\n"
        f"Role Hint: {title_hint or 'Unknown'}\n\n"
        f"Raw Job Description:\n{raw_jd[:16000]}"
    )
    try:
        parsed = generate_structured(
            prompt=prompt,
            response_schema=ParsedJobDescription,
            system_instruction=JD_PARSE_SYSTEM,
            temperature=0.1,
        )
        if not parsed.company_name and company_hint:
            parsed.company_name = company_hint
        if not parsed.job_title and title_hint:
            parsed.job_title = title_hint
        return parsed
    except (GeminiConfigError, Exception):
        return _heuristic_parse_jd(raw_jd, company_hint, title_hint)


def _heuristic_parse_jd(raw_jd: str, company_hint: str, title_hint: str) -> ParsedJobDescription:
    """Deterministic fallback JD keyword extractor when Gemini API key is missing."""
    common_tech = [
        "Python", "SQL", "R", "PyTorch", "TensorFlow", "Scikit-Learn", "Pandas", "NumPy",
        "FastAPI", "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Spark", "Airflow",
        "PostgreSQL", "Snowflake", "dbt", "Power BI", "Tableau", "Git", "CI/CD",
        "Machine Learning", "Deep Learning", "NLP", "LLM", "RAG", "LangChain",
        "A/B Testing", "Feature Engineering", "Statistics", "ETL", "REST API",
    ]
    lower = raw_jd.lower()
    found = [t for t in common_tech if re.search(rf"(?<![a-z0-9]){re.escape(t.lower())}(?![a-z0-9])", lower)]
    lines = [ln.strip("-•* \t") for ln in raw_jd.splitlines() if len(ln.strip()) > 25]
    return ParsedJobDescription(
        company_name=company_hint or "Target Company",
        job_title=title_hint or "Target Role",
        required_hard_skills=found[:14],
        preferred_skills=found[14:],
        key_responsibilities=lines[:6],
        domain_keywords=["Data Modeling", "Model Evaluation"] if not found else [],
        clean_summary=" ".join(lines[:3])[:400],
    )


def analyze_resume_gaps(
    resume: StructuredResume,
    parsed_jd: ParsedJobDescription,
    initial_score: ATSScoreBreakdown,
) -> GapAnalysisResult:
    """Generate the HITL Review & Approval Checklist via Gemini 2.5 Flash."""
    resume_text = structured_resume_to_text(resume)
    prompt = (
        f"TARGET ROLE: {parsed_jd.job_title} at {parsed_jd.company_name}\n"
        f"REQUIRED HARD SKILLS: {', '.join(parsed_jd.required_hard_skills)}\n"
        f"PREFERRED SKILLS: {', '.join(parsed_jd.preferred_skills)}\n"
        f"DOMAIN KEYWORDS: {', '.join(parsed_jd.domain_keywords)}\n"
        f"KEY RESPONSIBILITIES:\n- " + "\n- ".join(parsed_jd.key_responsibilities[:8]) + "\n\n"
        f"CURRENT MISSING KEYWORDS DETECTED BY ATS SCORER: {', '.join(initial_score.missing_keywords)}\n"
        f"WEAK ACTION VERBS DETECTED: {', '.join(initial_score.weak_action_verbs)}\n\n"
        f"CANDIDATE STRUCTURED RESUME:\n{resume.model_dump_json(indent=2)[:12000]}\n\n"
        f"CANDIDATE RESUME PLAIN TEXT:\n{resume_text[:6000]}"
    )
    try:
        return generate_structured(
            prompt=prompt,
            response_schema=GapAnalysisResult,
            system_instruction=GAP_ANALYSIS_SYSTEM,
            temperature=0.2,
        )
    except (GeminiConfigError, Exception):
        # Deterministic fallback checklist so UI remains usable even without Gemini key
        from app.models.schemas import MissingKeywordSuggestion

        missing_items = [
            MissingKeywordSuggestion(
                id=f"kw_{i + 1}",
                keyword=kw,
                category="hard_skill",
                importance="critical" if kw in parsed_jd.required_hard_skills else "high",
                recommended_section="skills",
                evidence_basis="Required/mentioned in JD. Check only if you have hands-on experience.",
            )
            for i, kw in enumerate(initial_score.missing_keywords[:12])
        ]
        return GapAnalysisResult(
            missing_keywords=missing_items,
            terminology_mappings=[],
            bullet_rewrites=[],
            summary_suggestion=resume.summary,
            initial_strengths=initial_score.matched_keywords[:6],
        )


def _replace_case_insensitive(text: str, old_term: str, new_term: str) -> str:
    if not old_term.strip():
        return text
    pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(old_term.strip())}(?![A-Za-z0-9])", re.IGNORECASE)
    return pattern.sub(new_term.strip(), text)


def apply_approved_edits(
    base_resume: StructuredResume,
    gap_analysis: GapAnalysisResult,
    selection: HumanApprovalSelection,
    parsed_jd: ParsedJobDescription,
) -> StructuredResume:
    """Apply ONLY explicitly user-approved keywords, terminology mappings, summary, and bullet rewrites."""
    updated = copy.deepcopy(base_resume)

    # 1. Apply approved summary
    if selection.approve_summary and gap_analysis.summary_suggestion:
        updated.summary = gap_analysis.summary_suggestion.strip()

    # 2. Apply approved bullet rewrites
    approved_bullets = {
        b.id: b for b in gap_analysis.bullet_rewrites if b.id in set(selection.approved_bullet_ids)
    }
    for rewrite in approved_bullets.values():
        orig_clean = rewrite.original_bullet.strip().lower()
        replaced = False
        if rewrite.section == "experience":
            for exp in updated.experience:
                for idx, bullet in enumerate(exp.bullets):
                    if bullet.strip().lower() == orig_clean or orig_clean[:45] in bullet.strip().lower():
                        exp.bullets[idx] = rewrite.suggested_bullet.strip()
                        replaced = True
                        break
                if replaced:
                    break
        elif rewrite.section == "projects":
            for proj in updated.projects:
                for idx, bullet in enumerate(proj.bullets):
                    if bullet.strip().lower() == orig_clean or orig_clean[:45] in bullet.strip().lower():
                        proj.bullets[idx] = rewrite.suggested_bullet.strip()
                        replaced = True
                        break
                if replaced:
                    break

    # 3. Apply approved terminology mappings across summary, skills, experience, projects
    approved_maps = [m for m in gap_analysis.terminology_mappings if m.id in set(selection.approved_mapping_ids)]
    for mapping in approved_maps:
        if updated.summary:
            updated.summary = _replace_case_insensitive(updated.summary, mapping.resume_term, mapping.jd_term)
        for grp in updated.skills:
            grp.skills = [_replace_case_insensitive(s, mapping.resume_term, mapping.jd_term) for s in grp.skills]
        for exp in updated.experience:
            exp.bullets = [_replace_case_insensitive(b, mapping.resume_term, mapping.jd_term) for b in exp.bullets]
        for proj in updated.projects:
            proj.bullets = [_replace_case_insensitive(b, mapping.resume_term, mapping.jd_term) for b in proj.bullets]

    # 4. Add approved missing keywords + custom user-confirmed keywords
    kw_map = {k.id: k for k in gap_analysis.missing_keywords}
    approved_kw_strings: list[str] = [
        kw_map[kid].keyword for kid in selection.approved_keyword_ids if kid in kw_map
    ]
    approved_kw_strings.extend([k.strip() for k in selection.custom_user_keywords if k.strip()])

    if approved_kw_strings:
        existing_lower = {s.strip().lower() for grp in updated.skills for s in grp.skills}
        to_add = [k for k in approved_kw_strings if k.lower() not in existing_lower]
        if to_add:
            target_group: Optional[SkillCategory] = None
            for grp in updated.skills:
                if any(tok in grp.category.lower() for tok in ("core", "technical", "skill", "domain", "ml", "data")):
                    target_group = grp
                    break
            if target_group is None:
                target_group = SkillCategory(category="Role-Aligned Technical Skills", skills=[])
                updated.skills.append(target_group)
            for kw in to_add:
                if kw.lower() not in {s.lower() for s in target_group.skills}:
                    target_group.skills.append(kw)

    return updated


def optimize_to_target_ats(
    base_resume: StructuredResume,
    parsed_jd: ParsedJobDescription,
    gap_analysis: GapAnalysisResult,
    selection: HumanApprovalSelection,
    before_score: Optional[ATSScoreBreakdown] = None,
    use_llm: bool = True,
    max_iterations: int = 3,
    allow_auto_polish_bullets: bool = True,
) -> OptimizationResult:
    """
    Apply approved edits and run a validation scoring loop until Final ATS Score >= 95%.
    Never silently injects unapproved missing keywords.
    """
    settings = get_settings()
    target = settings.target_ats_score

    if before_score is None:
        before_score = score_resume(base_resume, parsed_jd, use_llm=use_llm)

    tailored = apply_approved_edits(base_resume, gap_analysis, selection, parsed_jd)
    after_score = score_resume(tailored, parsed_jd, use_llm=use_llm)
    iterations = 1

    # Validation & ethical polish loop (does NOT add unapproved missing keywords)
    while after_score.total_score < target and iterations < max_iterations and allow_auto_polish_bullets:
        # Only polish impact/action verbs and role alignment if hard skills are already largely covered
        # or if LLM polishing can improve semantic/impact dimensions ethically
        try:
            approved_skills_flat = [s for g in tailored.skills for s in g.skills]
            prompt = (
                f"Target Role: {parsed_jd.job_title} at {parsed_jd.company_name}\n"
                f"JD Summary: {parsed_jd.clean_summary}\n"
                f"Current ATS Score: {after_score.total_score}/100 "
                f"(Semantic: {after_score.semantic_alignment_score}/30, Impact: {after_score.impact_action_score}/15)\n"
                f"Weak Action Verbs to strengthen: {', '.join(after_score.weak_action_verbs)}\n"
                f"ONLY use technical skills already present here: {', '.join(approved_skills_flat)}\n\n"
                f"Current StructuredResume JSON:\n{tailored.model_dump_json(indent=2)[:14000]}"
            )
            polished = generate_structured(
                prompt=prompt,
                response_schema=StructuredResume,
                system_instruction=POLISH_SYSTEM,
                temperature=0.15,
            )
            # Preserve immutable factual sections (contact, education, certifications, achievements)
            polished.contact = tailored.contact
            polished.education = tailored.education
            polished.certifications = tailored.certifications
            polished.achievements = tailored.achievements
            polished.skills = tailored.skills
            new_score = score_resume(polished, parsed_jd, use_llm=use_llm)
            iterations += 1
            if new_score.total_score >= after_score.total_score:
                tailored = polished
                after_score = new_score
            else:
                break
        except (GeminiConfigError, Exception):
            break

    return OptimizationResult(
        tailored_resume=tailored,
        tailored_text=structured_resume_to_text(tailored),
        before_score=before_score,
        after_score=after_score,
        iterations_run=iterations,
        reached_target_95=after_score.total_score >= target,
        remaining_missing_keywords=after_score.missing_keywords,
    )
