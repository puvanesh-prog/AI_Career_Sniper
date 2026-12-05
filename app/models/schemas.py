"""Strict Pydantic v2 schemas for LLM structured outputs, ATS scoring, and persistence."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ResumeContact(BaseModel):
    full_name: str = Field(default="Candidate Name", description="Full name of candidate")
    email: Optional[str] = Field(default=None, description="Email address")
    phone: Optional[str] = Field(default=None, description="Phone number")
    location: Optional[str] = Field(default=None, description="City, State/Country")
    linkedin: Optional[str] = Field(default=None, description="LinkedIn profile URL or handle")
    github: Optional[str] = Field(default=None, description="GitHub profile URL or handle")
    portfolio: Optional[str] = Field(default=None, description="Portfolio or personal site URL")


class SkillCategory(BaseModel):
    category: str = Field(..., description="Skill group label, e.g., 'Languages & ML'")
    skills: list[str] = Field(default_factory=list, description="List of individual skills")


class ExperienceItem(BaseModel):
    role: str = Field(..., description="Job or internship title")
    company: str = Field(..., description="Organization name")
    location: Optional[str] = Field(default=None, description="City/Remote")
    duration: str = Field(default="", description="Date range, e.g., 'May 2025 - Aug 2025'")
    bullets: list[str] = Field(default_factory=list, description="Achievement bullet points")


class ProjectItem(BaseModel):
    name: str = Field(..., description="Project title")
    tech_stack: list[str] = Field(default_factory=list, description="Technologies used")
    link: Optional[str] = Field(default=None, description="Repository or demo link")
    bullets: list[str] = Field(default_factory=list, description="Impactful bullet points")


class EducationItem(BaseModel):
    degree: str = Field(..., description="Degree or program name")
    institution: str = Field(..., description="University or college")
    location: Optional[str] = Field(default=None, description="Location")
    year: str = Field(default="", description="Graduation year or duration")
    gpa_or_notes: Optional[str] = Field(default=None, description="CGPA, honors, or relevant coursework")


class StructuredResume(BaseModel):
    contact: ResumeContact = Field(default_factory=ResumeContact)
    summary: str = Field(default="", description="Concise 2-3 line professional summary")
    skills: list[SkillCategory] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    achievements: list[str] = Field(default_factory=list)


class PortalInputParsed(BaseModel):
    company_name: str = Field(..., description="Extracted company name")
    job_title: str = Field(..., description="Extracted target role/title")
    location: Optional[str] = Field(default=None, description="Extracted city/country if present")


class CareerPortalMatch(BaseModel):
    official_url: str = Field(..., description="Direct official company career portal or ATS board URL")
    ats_platform: str = Field(
        default="Official Career Site",
        description="Detected ATS platform (e.g., Greenhouse, Lever, Workday, Ashby, SmartRecruiters, Keka, Darwinbox, Official Site)",
    )
    company_name: str = Field(..., description="Verified company name")
    job_title: str = Field(..., description="Verified job title")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence 0.0 to 1.0")
    is_direct_official_portal: bool = Field(
        default=True,
        description="True if NOT a 3rd-party aggregator like LinkedIn/Naukri/Indeed",
    )
    reasoning: str = Field(..., description="Short explanation why this URL is the direct official posting")


class ParsedJobDescription(BaseModel):
    company_name: str = Field(default="", description="Hiring company name")
    job_title: str = Field(default="", description="Job role title")
    location: Optional[str] = Field(default=None, description="Job location or remote status")
    required_hard_skills: list[str] = Field(
        default_factory=list,
        description="Must-have technical skills, languages, frameworks, libraries, and tools",
    )
    preferred_skills: list[str] = Field(
        default_factory=list,
        description="Nice-to-have skills and tools",
    )
    key_responsibilities: list[str] = Field(
        default_factory=list,
        description="Core duties and deliverables",
    )
    domain_keywords: list[str] = Field(
        default_factory=list,
        description="Domain concepts, methodologies, KPIs, and ATS phrases",
    )
    experience_level: str = Field(default="", description="Years of experience or seniority level")
    clean_summary: str = Field(default="", description="Concise 3-sentence overview of the role")


class MissingKeywordSuggestion(BaseModel):
    id: str = Field(..., description="Unique short ID e.g. 'kw_1'")
    keyword: str = Field(..., description="Exact missing JD keyword or tool")
    category: Literal["hard_skill", "tool", "domain_keyword"] = Field(default="hard_skill")
    importance: Literal["critical", "high", "medium"] = Field(default="high")
    recommended_section: Literal["skills", "summary", "experience", "projects"] = Field(default="skills")
    evidence_basis: str = Field(
        ...,
        description="Ethical justification or question asking the candidate to confirm actual familiarity",
    )


class TerminologyMapping(BaseModel):
    id: str = Field(..., description="Unique short ID e.g. 'map_1'")
    resume_term: str = Field(..., description="Existing phrase in candidate's resume")
    jd_term: str = Field(..., description="Exact phrasing used in the JD")
    rationale: str = Field(..., description="Why these refer to the same underlying skill/experience")


class BulletRewriteSuggestion(BaseModel):
    id: str = Field(..., description="Unique short ID e.g. 'bul_1'")
    section: Literal["experience", "projects"] = Field(default="experience")
    entry_title: str = Field(..., description="Company/Role or Project Name")
    original_bullet: str = Field(..., description="Original resume bullet verbatim")
    suggested_bullet: str = Field(
        ...,
        description="Rewritten ethical bullet weaving approved JD keywords and strong action verbs without fabricating metrics",
    )
    keywords_integrated: list[str] = Field(default_factory=list)
    ethics_check: str = Field(
        ...,
        description="Confirmation that no fake employers, degrees, or fabricated claims were added",
    )


class GapAnalysisResult(BaseModel):
    missing_keywords: list[MissingKeywordSuggestion] = Field(default_factory=list)
    terminology_mappings: list[TerminologyMapping] = Field(default_factory=list)
    bullet_rewrites: list[BulletRewriteSuggestion] = Field(default_factory=list)
    summary_suggestion: Optional[str] = Field(
        default=None,
        description="Tailored professional summary aligned to JD",
    )
    initial_strengths: list[str] = Field(
        default_factory=list,
        description="Strong existing alignments found in the candidate's base resume",
    )


class SemanticAndImpactEval(BaseModel):
    semantic_alignment_score: float = Field(
        ...,
        ge=0.0,
        le=30.0,
        description="Score out of 30 for semantic context and role alignment",
    )
    impact_action_score: float = Field(
        ...,
        ge=0.0,
        le=15.0,
        description="Score out of 15 for quantifiable impact and strong action verbs",
    )
    weak_action_verbs: list[str] = Field(
        default_factory=list,
        description="Weak or passive phrases found in resume bullets",
    )
    alignment_notes: str = Field(
        default="",
        description="Brief diagnostic note on semantic fit and bullet impact",
    )


class ATSScoreBreakdown(BaseModel):
    hard_skill_score: float = Field(..., ge=0.0, le=45.0, description="45% weight")
    semantic_alignment_score: float = Field(..., ge=0.0, le=30.0, description="30% weight")
    impact_action_score: float = Field(..., ge=0.0, le=15.0, description="15% weight")
    formatting_compliance_score: float = Field(..., ge=0.0, le=10.0, description="10% weight")
    total_score: float = Field(..., ge=0.0, le=100.0, description="Weighted total out of 100")
    matched_keywords: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    weak_action_verbs: list[str] = Field(default_factory=list)
    formatting_notes: list[str] = Field(default_factory=list)


class HumanApprovalSelection(BaseModel):
    approved_keyword_ids: list[str] = Field(default_factory=list)
    approved_mapping_ids: list[str] = Field(default_factory=list)
    approved_bullet_ids: list[str] = Field(default_factory=list)
    approve_summary: bool = Field(default=True)
    custom_user_keywords: list[str] = Field(default_factory=list)


class OptimizationResult(BaseModel):
    tailored_resume: StructuredResume
    tailored_text: str
    before_score: ATSScoreBreakdown
    after_score: ATSScoreBreakdown
    iterations_run: int = 1
    reached_target_95: bool = False
    remaining_missing_keywords: list[str] = Field(default_factory=list)


class TrackedTargetRecord(BaseModel):
    id: Optional[str] = None
    company_name: str
    target_role: str
    location: str = "India / Remote"
    is_active: bool = True
    created_at: Optional[str] = None


class DiscoveredJobRecord(BaseModel):
    id: Optional[str] = None
    job_hash: str
    company_name: str
    job_title: str
    official_url: str
    ats_platform: str = "Official Site"
    ats_score: float = 0.0
    telegram_sent: bool = False
    discovered_at: Optional[str] = None


class OutreachAssets(BaseModel):
    email_subject_lines: list[str] = Field(
        default_factory=list,
        description="Exactly 2 concise, high-open-rate email subject line options (no clickbait)",
    )
    cold_email_body: str = Field(
        default="",
        description="Plain-text 150-180 word cold email connecting top quantified skills/projects to JD pain points",
    )
    linkedin_connection_note: str = Field(
        default="",
        description="Personalized LinkedIn connection request note strictly under 280 characters",
    )
    linkedin_followup_dm: str = Field(
        default="",
        description="Concise LinkedIn follow-up DM under 500 characters sent after connection acceptance",
    )


class ExtractedJobIdentity(BaseModel):
    company_name: str = Field(..., description="Hiring company name (never 'LinkedIn', 'Naukri', or 'Indeed')")
    job_title: str = Field(..., description="Clean normalized job role title")
    job_id: Optional[str] = Field(default=None, description="Optional requisition/job ID e.g. 'JR-10492'")
    location: Optional[str] = Field(default=None, description="City, State, Country, or Remote")
    official_career_domain_guess: Optional[str] = Field(
        default=None,
        description="Likely official career domain or ATS board e.g. 'careers.google.com' or 'boards.greenhouse.io/razorpay'",
    )
    extraction_source: str = Field(
        default="url_and_metadata",
        description="How the identity was extracted (html_metadata, linkedin_url_slug, pasted_text, hybrid)",
    )


class OfficialPortalCandidate(BaseModel):
    url: str
    title: str
    platform: str = "Official Career Site"
    snippet: str = ""


class OfficialPortalMatch(BaseModel):
    best_official_url: str = Field(..., description="Best exact direct official apply page URL")
    fallback_careers_url: Optional[str] = Field(
        default=None,
        description="Official company careers search page fallback if specific posting is behind JS search",
    )
    company_name: str
    job_title: str
    job_id: Optional[str] = None
    location: Optional[str] = None
    platform_badge: str = Field(
        default="Official Career Site",
        description="Platform badge e.g. Official Career Site, Workday ATS, Greenhouse ATS",
    )
    confidence_score: float = Field(default=0.0, ge=0.0, le=100.0, description="Confidence 0 to 100%")
    reasoning: str = ""
    is_direct_official_portal: bool = True
    ranked_candidates: list[OfficialPortalCandidate] = Field(default_factory=list)
