"""Unit and integration tests for AI Career Sniper core services (zero external API keys required)."""

from __future__ import annotations

from pathlib import Path

from app.models.schemas import (
    BulletRewriteSuggestion,
    DiscoveredJobRecord,
    EducationItem,
    ExperienceItem,
    GapAnalysisResult,
    HumanApprovalSelection,
    MissingKeywordSuggestion,
    OfficialPortalCandidate,
    OutreachAssets,
    ParsedJobDescription,
    ProjectItem,
    ResumeContact,
    SkillCategory,
    StructuredResume,
    TerminologyMapping,
)
from app.services.analyzer import apply_approved_edits, optimize_to_target_ats
from app.services.career_finder import detect_ats_platform, is_aggregator_url
from app.services.database import DatabaseService, compute_job_hash
from app.services.generator import generate_docx_bytes, generate_pdf_bytes
from app.services.outreach_generator import _normalize_outreach_assets, generate_outreach_assets
from app.services.parser import extract_resume_text, structured_resume_to_text
from app.services.portal_bridge import (
    _heuristic_extract_identity,
    is_bridge_aggregator,
    parse_third_party_url_slug,
    rank_official_portals,
    PublicMetadataResult,
)
from app.services.scorer import score_resume
from app.services.scraper import _clean_html_to_text


def _sample_resume() -> StructuredResume:
    return StructuredResume(
        contact=ResumeContact(
            full_name="Aarav Sharma",
            email="aarav@example.com",
            phone="+91-9876543210",
            location="Bengaluru, India",
            linkedin="linkedin.com/in/aarav",
            github="github.com/aarav",
        ),
        summary="Data Scientist with hands-on experience building ML pipelines and predictive models in Python and SQL.",
        skills=[
            SkillCategory(category="Languages & ML", skills=["Python", "SQL", "Sklearn", "Pandas"]),
        ],
        experience=[
            ExperienceItem(
                role="Data Science Intern",
                company="Acme Analytics",
                location="Bengaluru",
                duration="May 2025 - Aug 2025",
                bullets=[
                    "Built churn prediction models using Sklearn achieving 88% AUC on 200K customer records.",
                    "Engineered automated ETL scripts in Python and SQL reducing reporting latency by 40%.",
                ],
            )
        ],
        projects=[
            ProjectItem(
                name="Credit Risk Scoring Engine",
                tech_stack=["Python", "Pandas", "XGBoost"],
                bullets=[
                    "Trained XGBoost classifier on 150K loan applications improving recall by 18%.",
                ],
            )
        ],
        education=[
            EducationItem(
                degree="B.Tech in Computer Science",
                institution="NIT Trichy",
                year="2025",
                gpa_or_notes="CGPA: 8.9/10",
            )
        ],
    )


def _sample_jd() -> ParsedJobDescription:
    return ParsedJobDescription(
        company_name="Razorpay",
        job_title="Data Scientist",
        required_hard_skills=["Python", "SQL", "Scikit-Learn", "FastAPI", "Docker"],
        preferred_skills=["PyTorch"],
        domain_keywords=["Machine Learning", "Feature Engineering"],
        key_responsibilities=[
            "Build and deploy scalable Machine Learning models in Python.",
            "Design Feature Engineering pipelines using SQL and Scikit-Learn.",
            "Expose model inference via FastAPI microservices packaged in Docker.",
        ],
        clean_summary="Data Scientist role building and deploying ML models via FastAPI and Docker.",
    )


def test_sqlite_database_lifecycle(tmp_path: Path) -> None:
    db_file = str(tmp_path / "test_sniper.db")
    db = DatabaseService(force_sqlite=True, sqlite_path=db_file)
    assert "SQLite" in db.backend_name

    resume = _sample_resume()
    db.save_base_resume("raw resume text", resume, "aarav.pdf")
    loaded = db.get_base_resume()
    assert loaded is not None
    assert loaded["file_name"] == "aarav.pdf"
    assert loaded["structured_resume"].contact.full_name == "Aarav Sharma"

    target = db.add_tracked_target("Razorpay", "Data Scientist", "Bengaluru")
    targets = db.list_tracked_targets(active_only=True)
    assert len(targets) == 1
    assert targets[0].company_name == "Razorpay"

    db.toggle_tracked_target(target.id, False)
    assert len(db.list_tracked_targets(active_only=True)) == 0

    url = "https://boards.greenhouse.io/razorpay/jobs/12345?utm_source=linkedin"
    h = compute_job_hash("Razorpay", "Data Scientist", url)
    assert not db.is_job_discovered(h, url)
    db.record_discovered_job(
        DiscoveredJobRecord(
            job_hash=h,
            company_name="Razorpay",
            job_title="Data Scientist",
            official_url=url,
            ats_platform="Greenhouse",
            ats_score=96.2,
            telegram_sent=True,
        )
    )
    # Tracking query param difference must still deduplicate!
    assert db.is_job_discovered(h, "https://boards.greenhouse.io/razorpay/jobs/12345/")


def test_hitl_approval_gate_never_silently_adds_unapproved_keywords() -> None:
    resume = _sample_resume()
    jd = _sample_jd()
    before = score_resume(resume, jd, use_llm=False)

    gap = GapAnalysisResult(
        missing_keywords=[
            MissingKeywordSuggestion(
                id="kw_1",
                keyword="FastAPI",
                category="tool",
                importance="critical",
                recommended_section="skills",
                evidence_basis="Required in JD",
            ),
            MissingKeywordSuggestion(
                id="kw_2",
                keyword="Docker",
                category="tool",
                importance="critical",
                recommended_section="skills",
                evidence_basis="Required in JD",
            ),
        ],
        terminology_mappings=[
            TerminologyMapping(
                id="map_1",
                resume_term="Sklearn",
                jd_term="Scikit-Learn",
                rationale="Exact JD phrasing",
            )
        ],
        bullet_rewrites=[
            BulletRewriteSuggestion(
                id="bul_1",
                section="experience",
                entry_title="Acme Analytics",
                original_bullet="Built churn prediction models using Sklearn achieving 88% AUC on 200K customer records.",
                suggested_bullet="Architected Machine Learning churn prediction models using Scikit-Learn and Feature Engineering achieving 88% AUC on 200K customer records.",
                keywords_integrated=["Machine Learning", "Scikit-Learn", "Feature Engineering"],
                ethics_check="Verified faithful to original work.",
            )
        ],
        summary_suggestion="Data Scientist experienced in Machine Learning, Python, SQL, Scikit-Learn, Feature Engineering, FastAPI, and Docker.",
    )

    # Approve ONLY map_1 (NOT kw_1 FastAPI or kw_2 Docker)
    partial_sel = HumanApprovalSelection(
        approved_keyword_ids=[],
        approved_mapping_ids=["map_1"],
        approved_bullet_ids=[],
        approve_summary=False,
    )
    updated_partial = apply_approved_edits(resume, gap, partial_sel, jd)
    flat_skills = [s for g in updated_partial.skills for s in g.skills]
    assert "Scikit-Learn" in flat_skills
    assert "FastAPI" not in flat_skills
    assert "Docker" not in flat_skills

    # Now approve everything and verify score climbs significantly
    full_sel = HumanApprovalSelection(
        approved_keyword_ids=["kw_1", "kw_2"],
        approved_mapping_ids=["map_1"],
        approved_bullet_ids=["bul_1"],
        approve_summary=True,
        custom_user_keywords=["PyTorch"],
    )
    opt = optimize_to_target_ats(
        base_resume=resume,
        parsed_jd=jd,
        gap_analysis=gap,
        selection=full_sel,
        before_score=before,
        use_llm=False,
        allow_auto_polish_bullets=False,
    )
    assert opt.after_score.hard_skill_score == 45.0
    assert opt.after_score.formatting_compliance_score == 10.0
    assert opt.after_score.total_score > before.total_score


def test_pdf_and_docx_export_roundtrip() -> None:
    resume = _sample_resume()

    pdf_bytes = generate_pdf_bytes(resume)
    assert pdf_bytes.startswith(b"%PDF")
    extracted_pdf = extract_resume_text(pdf_bytes, "tailored.pdf")
    assert "AARAV SHARMA" in extracted_pdf.upper()
    assert "Acme Analytics" in extracted_pdf

    docx_bytes = generate_docx_bytes(resume)
    assert docx_bytes.startswith(b"PK")
    extracted_docx = extract_resume_text(docx_bytes, "tailored.docx")
    assert "AARAV SHARMA" in extracted_docx.upper()
    assert "Credit Risk Scoring Engine" in extracted_docx


def test_career_finder_and_html_cleaner() -> None:
    assert detect_ats_platform("https://boards.greenhouse.io/stripe/jobs/999") == "Greenhouse"
    assert detect_ats_platform("https://company.darwinbox.in/ms/candidate/careers") == "Darwinbox"
    assert is_aggregator_url("https://www.linkedin.com/jobs/view/12345")
    assert not is_aggregator_url("https://jobs.ashbyhq.com/openai/abc")

    html_sample = """
    <html><head><title>ML Engineer - Stripe</title></head>
    <body>
      <nav>Home | Login | Pricing</nav>
      <main>
        <h1>Machine Learning Engineer</h1>
        <p>We are seeking an ML Engineer proficient in Python, SQL, and PyTorch to build fraud models.</p>
      </main>
      <footer>Copyright 2026</footer>
    </body></html>
    """
    title, text = _clean_html_to_text(html_sample)
    assert title == "ML Engineer - Stripe"
    assert "PyTorch" in text
    assert "Copyright 2026" not in text


def test_outreach_generator_limits_and_formatting() -> None:
    resume = _sample_resume()
    resume_text = structured_resume_to_text(resume)
    jd_text = (
        "Razorpay is hiring a Data Scientist in Bengaluru. Must have Python, SQL, "
        "Scikit-Learn, FastAPI, Docker, and Machine Learning pipeline experience."
    )

    assets = generate_outreach_assets(
        resume_text=resume_text,
        jd_text=jd_text,
        company_name="Razorpay",
        job_title="Data Scientist",
        recruiter_name="Priya Nair",
    )
    assert len(assets.email_subject_lines) == 2
    assert len(assets.cold_email_body) > 100
    assert "**" not in assets.cold_email_body
    assert len(assets.linkedin_connection_note) <= 300
    assert len(assets.linkedin_followup_dm) <= 500

    # Verify strict guard trims oversized LLM outputs & strips markdown
    oversized = OutreachAssets(
        email_subject_lines=["**Only One Subject**"],
        cold_email_body="Hi **Priya**, I built `Python` ML pipelines reducing latency by 40%.",
        linkedin_connection_note=(
            "Hi **Priya**, I just applied for the Data Scientist role at Razorpay and wanted to "
            "connect directly because I have strong experience building churn models with 88% AUC "
            "using Python, SQL, Scikit-Learn, FastAPI, and Docker while reducing ETL latency by 40% "
            "across 200K customer records and training XGBoost credit risk engines on 150K loans."
        ),
        linkedin_followup_dm="Thanks **Priya**! " + ("Looking forward to chatting. " * 25),
    )
    normalized = _normalize_outreach_assets(oversized, "Razorpay", "Data Scientist", "Priya Nair")
    assert len(normalized.email_subject_lines) == 2
    assert "**" not in normalized.email_subject_lines[0]
    assert "`" not in normalized.cold_email_body
    assert len(normalized.linkedin_connection_note) <= 280
    assert len(normalized.linkedin_followup_dm) <= 500


def test_supabase_apierror_falls_back_to_sqlite(tmp_path: Path, caplog) -> None:
    class _FakeAPIError(Exception):
        pass

    class _FailingQuery:
        def __getattr__(self, _name: str):
            return lambda *args, **kwargs: self

        def execute(self):
            raise _FakeAPIError("PGRST205: Could not find the table 'public.base_resumes'")

    class _FailingSupabase:
        def table(self, _name: str):
            return _FailingQuery()

    db = DatabaseService(force_sqlite=True, sqlite_path=str(tmp_path / "fallback.db"))
    db._supabase = _FailingSupabase()
    db._sqlite_initialized = False

    with caplog.at_level("ERROR"):
        assert db.get_base_resume() is None
        assert "PGRST205" in (db.last_supabase_error or "")
        assert "PGRST205" in caplog.text

        db.save_base_resume("raw text", _sample_resume(), "resume.pdf")
        loaded = db.get_base_resume()
        assert loaded is not None
        assert loaded["file_name"] == "resume.pdf"
        assert db.list_tracked_targets() == []
        assert db.list_discovered_jobs() == []
        assert not db.is_job_discovered("abc123", "https://example.com/job/1")


def test_portal_bridge_linkedin_slug_and_ranking() -> None:
    li_url = "https://www.linkedin.com/jobs/view/junior-data-scientist-at-google-4123456789/?refId=abc"
    comp, role, _ = parse_third_party_url_slug(li_url)
    assert comp == "Google"
    assert role == "Junior Data Scientist"

    assert is_bridge_aggregator(li_url)
    assert is_bridge_aggregator("https://www.ambitionbox.com/jobs")
    assert is_bridge_aggregator("https://wellfound.com/jobs/123")
    assert not is_bridge_aggregator("https://careers.google.com/jobs/results/123")
    assert not is_bridge_aggregator("https://boards.greenhouse.io/razorpay/jobs/999")

    # Simulate HTTP 999 LinkedIn auth wall -> heuristic extraction still succeeds from slug
    auth_meta = PublicMetadataResult(
        url=li_url,
        status_code=999,
        auth_walled=True,
        title="Sign In | LinkedIn",
        og_title="",
        og_description="",
        json_ld_text="",
        body_snippet="",
        slug_company=comp,
        slug_role=role,
        slug_job_id="",
    )
    identity = _heuristic_extract_identity(li_url, auth_meta, "", "", "", "", "")
    assert identity.company_name == "Google"
    assert identity.job_title == "Junior Data Scientist"
    assert identity.extraction_source == "linkedin_url_slug"

    candidates = [
        OfficialPortalCandidate(
            url="https://careers.google.com/",
            title="Google Careers Home",
            platform="Official Career Site",
        ),
        OfficialPortalCandidate(
            url="https://boards.greenhouse.io/google/jobs/12345",
            title="Junior Data Scientist - Google",
            platform="Greenhouse ATS",
        ),
    ]
    match = rank_official_portals(identity, candidates)
    assert match is not None
    assert match.best_official_url == "https://boards.greenhouse.io/google/jobs/12345"
    assert match.is_direct_official_portal is True
    assert match.confidence_score > 0


def test_fastapi_routes_and_react_bundle_exist() -> None:
    from app.api import FRONTEND_DIST, app

    route_paths = {route.path for route in app.routes}
    expected_routes = {
        "/api/health",
        "/api/schema",
        "/api/auth/register",
        "/api/auth/login",
        "/api/auth/me",
        "/api/resume",
        "/api/resume/upload",
        "/api/resume/preview-upload",
        "/api/sniper/find-portal",
        "/api/sniper/scrape",
        "/api/sniper/bridge",
        "/api/sniper/analyze",
        "/api/sniper/optimize",
        "/api/sniper/outreach",
        "/api/export/pdf",
        "/api/export/docx",
        "/api/tracker/targets",
        "/api/tracker/jobs",
    }
    assert expected_routes.issubset(route_paths)
    assert (FRONTEND_DIST / "index.html").is_file()


def test_user_auth_and_scoped_resume_isolation(tmp_path: Path) -> None:
    from app.services.auth import (
        create_session_token,
        hash_password,
        verify_password,
        verify_session_token,
    )

    pw_hash = hash_password("SecretPass123")
    assert verify_password("SecretPass123", pw_hash)
    assert not verify_password("WrongPass", pw_hash)

    db = DatabaseService(force_sqlite=True, sqlite_path=str(tmp_path / "auth.db"))
    user = db.create_user("Puvanesh", "puvanesh@example.com", pw_hash)
    assert user["email"] == "puvanesh@example.com"

    fetched = db.get_user_by_email("puvanesh@example.com")
    assert fetched is not None
    assert fetched["id"] == user["id"]

    token = create_session_token(user["id"], user["email"], user["name"])
    verified = verify_session_token(token)
    assert verified is not None
    assert verified["id"] == user["id"]
    assert verify_session_token(token + "tamper") is None

    db.save_base_resume("user raw text", _sample_resume(), "user.pdf", resume_id=f"user:{user['id']}")
    assert db.get_base_resume(resume_id="primary") is None
    loaded = db.get_base_resume(resume_id=f"user:{user['id']}")
    assert loaded is not None
    assert loaded["file_name"] == "user.pdf"
