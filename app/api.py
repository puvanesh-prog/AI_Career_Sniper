"""FastAPI REST backend for programmatic access, healthchecks, and unified container hosting."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.config import get_settings
from app.models.schemas import (
    ATSScoreBreakdown,
    CareerPortalMatch,
    ExtractedJobIdentity,
    GapAnalysisResult,
    HumanApprovalSelection,
    OfficialPortalMatch,
    OptimizationResult,
    OutreachAssets,
    ParsedJobDescription,
    StructuredResume,
    TrackedTargetRecord,
)
from app.services.analyzer import (
    analyze_resume_gaps,
    optimize_to_target_ats,
    parse_job_description,
)
from app.services.career_finder import (
    extract_company_and_role_from_input,
    find_official_career_portal,
)
from app.services.database import DatabaseService
from app.services.generator import generate_docx_bytes, generate_pdf_bytes
from app.services.outreach_generator import generate_outreach_assets
from app.services.portal_bridge import bridge_to_official_portal
from app.services.scorer import score_resume
from app.services.scraper import scrape_job_description

app = FastAPI(
    title="AI Career Sniper API",
    version="1.0.0",
    description="Zero-Cost AI Career Sniper & 95%+ ATS Resume Optimizer Backend",
)


class PortalSearchRequest(BaseModel):
    query_or_url: str = Field(..., min_length=2)
    location: str = ""


class AnalyzeRequest(BaseModel):
    resume: StructuredResume
    jd_text: str = Field(..., min_length=20)
    company_name: str = ""
    job_title: str = ""


class AnalyzeResponse(BaseModel):
    parsed_jd: ParsedJobDescription
    initial_score: ATSScoreBreakdown
    gap_analysis: GapAnalysisResult


class OptimizeRequest(BaseModel):
    resume: StructuredResume
    parsed_jd: ParsedJobDescription
    gap_analysis: GapAnalysisResult
    selection: HumanApprovalSelection
    before_score: ATSScoreBreakdown | None = None


class CreateTargetRequest(BaseModel):
    company_name: str
    target_role: str
    location: str = "India / Remote"


class OutreachRequest(BaseModel):
    resume_text: str = Field(..., min_length=20)
    jd_text: str = Field(..., min_length=20)
    company_name: str = ""
    job_title: str = ""
    recruiter_name: str = ""


class BridgeRequest(BaseModel):
    raw_input: str = Field(..., min_length=2)
    pasted_text: str = ""
    manual_company: str = ""
    manual_role: str = ""
    manual_location: str = ""
    manual_job_id: str = ""


class BridgeResponse(BaseModel):
    identity: ExtractedJobIdentity
    match: OfficialPortalMatch | None = None
    auth_walled: bool = False


@app.get("/health")
def health_check() -> dict[str, str | bool]:
    settings = get_settings()
    db = DatabaseService()
    return {
        "status": "ok",
        "database_backend": db.backend_name,
        "gemini_configured": settings.has_gemini,
        "telegram_configured": settings.has_telegram,
    }


@app.post("/api/sniper/find-portal", response_model=CareerPortalMatch)
def api_find_portal(req: PortalSearchRequest) -> CareerPortalMatch:
    snippet = ""
    if req.query_or_url.strip().startswith("http"):
        scraped = scrape_job_description(req.query_or_url.strip())
        if scraped.success:
            snippet = f"{scraped.title}\n{scraped.text[:2500]}"
    parsed = extract_company_and_role_from_input(req.query_or_url, scraped_page_snippet=snippet)
    match, _ = find_official_career_portal(
        company_name=parsed.company_name,
        job_title=parsed.job_title,
        location=req.location or (parsed.location or ""),
    )
    if match is None:
        raise HTTPException(status_code=404, detail="No direct official career portal found.")
    return match


@app.post("/api/sniper/analyze", response_model=AnalyzeResponse)
def api_analyze(req: AnalyzeRequest) -> AnalyzeResponse:
    parsed_jd = parse_job_description(req.jd_text, req.company_name, req.job_title)
    initial_score = score_resume(req.resume, parsed_jd)
    gap = analyze_resume_gaps(req.resume, parsed_jd, initial_score)
    return AnalyzeResponse(parsed_jd=parsed_jd, initial_score=initial_score, gap_analysis=gap)


@app.post("/api/sniper/optimize", response_model=OptimizationResult)
def api_optimize(req: OptimizeRequest) -> OptimizationResult:
    return optimize_to_target_ats(
        base_resume=req.resume,
        parsed_jd=req.parsed_jd,
        gap_analysis=req.gap_analysis,
        selection=req.selection,
        before_score=req.before_score,
    )


@app.post("/api/sniper/outreach", response_model=OutreachAssets)
def api_outreach(req: OutreachRequest) -> OutreachAssets:
    return generate_outreach_assets(
        resume_text=req.resume_text,
        jd_text=req.jd_text,
        company_name=req.company_name,
        job_title=req.job_title,
        recruiter_name=req.recruiter_name,
    )


@app.post("/api/sniper/bridge", response_model=BridgeResponse)
def api_portal_bridge(req: BridgeRequest) -> BridgeResponse:
    identity, match, meta = bridge_to_official_portal(
        raw_input=req.raw_input,
        pasted_text=req.pasted_text,
        manual_company=req.manual_company,
        manual_role=req.manual_role,
        manual_location=req.manual_location,
        manual_job_id=req.manual_job_id,
    )
    return BridgeResponse(identity=identity, match=match, auth_walled=meta.auth_walled)


@app.post("/api/export/pdf")
def api_export_pdf(resume: StructuredResume) -> Response:
    pdf_bytes = generate_pdf_bytes(resume)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=tailored_resume.pdf"},
    )


@app.post("/api/export/docx")
def api_export_docx(resume: StructuredResume) -> Response:
    docx_bytes = generate_docx_bytes(resume)
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": "attachment; filename=tailored_resume.docx"},
    )


@app.get("/api/tracker/targets", response_model=list[TrackedTargetRecord])
def api_list_targets() -> list[TrackedTargetRecord]:
    db = DatabaseService()
    return db.list_tracked_targets()


@app.post("/api/tracker/targets", response_model=TrackedTargetRecord)
def api_add_target(req: CreateTargetRequest) -> TrackedTargetRecord:
    db = DatabaseService()
    return db.add_tracked_target(req.company_name, req.target_role, req.location)
