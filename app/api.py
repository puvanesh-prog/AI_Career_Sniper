"""FastAPI REST backend serving the React + Tailwind UI and AI Career Sniper APIs."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.models.schemas import (
    ATSScoreBreakdown,
    CareerPortalMatch,
    DiscoveredJobRecord,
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
from app.services.database import SUPABASE_SCHEMA_SQL, DatabaseService
from app.services.generator import generate_docx_bytes, generate_pdf_bytes
from app.services.outreach_generator import generate_outreach_assets
from app.services.parser import (
    extract_resume_text,
    parse_resume_to_structured,
    structured_resume_to_text,
)
from app.services.portal_bridge import bridge_to_official_portal
from app.services.scorer import score_resume
from app.services.scraper import scrape_job_description

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

app = FastAPI(
    title="AI Career Sniper API",
    version="2.0.0",
    description="Zero-Cost AI Career Sniper & 95%+ ATS Resume Optimizer Backend",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PortalSearchRequest(BaseModel):
    query_or_url: str = Field(..., min_length=2)
    location: str = ""


class ScrapeRequest(BaseModel):
    url: str = ""
    raw_fallback_text: str = ""


class ScrapeResponse(BaseModel):
    url: str
    title: str
    text: str
    method: str
    success: bool
    error: Optional[str] = None


class ResumeTextRequest(BaseModel):
    raw_text: str = Field(..., min_length=20)
    file_name: str = "resume.txt"


class ResumeResponse(BaseModel):
    file_name: str
    raw_text: str
    plain_text: str
    structured_resume: StructuredResume
    updated_at: Optional[str] = None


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
    company_name: str = Field(..., min_length=1)
    target_role: str = Field(..., min_length=1)
    location: str = "India / Remote"


class ToggleTargetRequest(BaseModel):
    is_active: bool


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
    extracted_jd_fallback: str = ""


# ------------------------------------------------------------------
# Health & Non-Secret Schema Endpoints
# ------------------------------------------------------------------
@app.get("/health")
@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Public healthcheck returning strictly non-sensitive status."""
    return {"status": "ok", "version": "2.0.0"}


@app.get("/api/schema")
def get_schema_info() -> dict[str, str]:
    """Return public Supabase SQL DDL and static placeholder TOML template (zero secrets)."""
    return {
        "supabase_sql": SUPABASE_SCHEMA_SQL,
        "env_toml_template": (
            'GEMINI_API_KEY = "AIzaSy..."\n'
            'SUPABASE_URL = "https://xxxx.supabase.co"\n'
            'SUPABASE_KEY = "eyJh..."\n'
            'TELEGRAM_BOT_TOKEN = "123456:ABC..."\n'
            'TELEGRAM_CHAT_ID = "987654321"'
        ),
    }


# ------------------------------------------------------------------
# Base Resume Vault Endpoints (Supabase / SQLite)
# ------------------------------------------------------------------
@app.get("/api/resume")
def api_get_base_resume() -> dict[str, Any]:
    db = DatabaseService()
    saved = db.get_base_resume()
    if not saved:
        return {"resume": None}
    struct_res: StructuredResume = saved["structured_resume"]
    return {
        "resume": ResumeResponse(
            file_name=saved["file_name"],
            raw_text=saved["raw_text"],
            plain_text=structured_resume_to_text(struct_res),
            structured_resume=struct_res,
            updated_at=saved.get("updated_at"),
        ).model_dump()
    }


@app.post("/api/resume/upload", response_model=ResumeResponse)
async def api_upload_base_resume(file: UploadFile = File(...)) -> ResumeResponse:
    file_name = file.filename or "resume.pdf"
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        raw_text = extract_resume_text(file_bytes, file_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if len(raw_text.strip()) < 20:
        raise HTTPException(status_code=400, detail="Could not extract readable text from file.")

    structured = parse_resume_to_structured(raw_text)
    db = DatabaseService()
    db.save_base_resume(raw_text, structured, file_name)
    return ResumeResponse(
        file_name=file_name,
        raw_text=raw_text,
        plain_text=structured_resume_to_text(structured),
        structured_resume=structured,
    )


@app.post("/api/resume/text", response_model=ResumeResponse)
def api_save_resume_text(req: ResumeTextRequest) -> ResumeResponse:
    structured = parse_resume_to_structured(req.raw_text.strip())
    db = DatabaseService()
    db.save_base_resume(req.raw_text.strip(), structured, req.file_name)
    return ResumeResponse(
        file_name=req.file_name,
        raw_text=req.raw_text.strip(),
        plain_text=structured_resume_to_text(structured),
        structured_resume=structured,
    )


# ------------------------------------------------------------------
# Career Sniper, Portal Bridge, Scraping & ATS Optimizer
# ------------------------------------------------------------------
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


@app.post("/api/sniper/scrape", response_model=ScrapeResponse)
def api_scrape_jd(req: ScrapeRequest) -> ScrapeResponse:
    res = scrape_job_description(req.url, raw_fallback_text=req.raw_fallback_text)
    return ScrapeResponse(
        url=res.url,
        title=res.title,
        text=res.text,
        method=res.method,
        success=res.success,
        error=res.error,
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
    fallback_jd = req.pasted_text.strip() or meta.json_ld_text or meta.body_snippet
    return BridgeResponse(
        identity=identity,
        match=match,
        auth_walled=meta.auth_walled,
        extracted_jd_fallback=fallback_jd,
    )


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


# ------------------------------------------------------------------
# Early Bird Watchlist & Discovered Jobs (Supabase / SQLite)
# ------------------------------------------------------------------
@app.get("/api/tracker/targets", response_model=list[TrackedTargetRecord])
def api_list_targets() -> list[TrackedTargetRecord]:
    db = DatabaseService()
    return db.list_tracked_targets()


@app.post("/api/tracker/targets", response_model=TrackedTargetRecord)
def api_add_target(req: CreateTargetRequest) -> TrackedTargetRecord:
    db = DatabaseService()
    return db.add_tracked_target(req.company_name, req.target_role, req.location)


@app.patch("/api/tracker/targets/{target_id}")
def api_toggle_target(target_id: str, req: ToggleTargetRequest) -> dict[str, str | bool]:
    db = DatabaseService()
    db.toggle_tracked_target(target_id, req.is_active)
    return {"id": target_id, "is_active": req.is_active}


@app.delete("/api/tracker/targets/{target_id}")
def api_delete_target(target_id: str) -> dict[str, str]:
    db = DatabaseService()
    db.delete_tracked_target(target_id)
    return {"deleted": target_id}


@app.get("/api/tracker/jobs", response_model=list[DiscoveredJobRecord])
def api_list_discovered_jobs(limit: int = 50) -> list[DiscoveredJobRecord]:
    db = DatabaseService()
    return db.list_discovered_jobs(limit=limit)


# ------------------------------------------------------------------
# Serve Compiled React + Tailwind SPA (Production / Docker / Render)
# ------------------------------------------------------------------
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/") or full_path in ("health", "docs", "redoc", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
