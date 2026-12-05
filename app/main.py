"""Streamlit Dark-Mode Multi-Tab UI for AI Career Sniper & 95%+ ATS Resume Optimizer."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure repo root is on sys.path when executed via `streamlit run app/main.py`
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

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
)
from app.services.analyzer import (
    analyze_resume_gaps,
    optimize_to_target_ats,
    parse_job_description,
)
from app.services.career_finder import (
    extract_company_and_role_from_input,
    find_official_career_portal,
    is_aggregator_url,
)
from app.services.database import SUPABASE_SCHEMA_SQL, DatabaseService
from app.services.generator import generate_docx_bytes, generate_pdf_bytes
from app.services.notifier import send_telegram_job_alert
from app.services.outreach_generator import generate_outreach_assets
from app.services.parser import (
    extract_resume_text,
    parse_resume_to_structured,
    structured_resume_to_text,
)
from app.services.portal_bridge import bridge_to_official_portal
from app.services.scorer import score_resume
from app.services.scraper import scrape_job_description

st.set_page_config(
    page_title="AI Career Sniper | 95%+ ATS Optimizer",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Custom Dark-Mode Polish CSS
st.markdown(
    """
    <style>
      .stApp { background-color: #0B0F17; color: #F3F4F6; }
      .hero-card {
        background: linear-gradient(135deg, #111827 0%, #0F172A 100%);
        border: 1px solid #1F2937;
        border-radius: 12px;
        padding: 18px 22px;
        margin-bottom: 16px;
      }
      .badge-green {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        background: rgba(16,185,129,0.15); color: #34D399;
        border: 1px solid rgba(16,185,129,0.4); font-size: 12px; font-weight: 600;
      }
      .badge-amber {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        background: rgba(245,158,11,0.15); color: #FBBF24;
        border: 1px solid rgba(245,158,11,0.4); font-size: 12px; font-weight: 600;
      }
      .gauge-box {
        background: #131B29; border: 1px solid #243044; border-radius: 12px;
        padding: 16px; text-align: center;
      }
      .gauge-val { font-size: 34px; font-weight: 800; margin: 4px 0; }
      .diff-old { background: rgba(239,68,68,0.12); border-left: 3px solid #EF4444; padding: 8px 10px; border-radius: 6px; font-size: 13px; }
      .diff-new { background: rgba(16,185,129,0.12); border-left: 3px solid #10B981; padding: 8px 10px; border-radius: 6px; font-size: 13px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def _get_db() -> DatabaseService:
    if "db_service" not in st.session_state:
        st.session_state["db_service"] = DatabaseService()
    return st.session_state["db_service"]


def _init_session_state(db: DatabaseService) -> None:
    if "base_resume_loaded" not in st.session_state:
        saved = db.get_base_resume()
        if saved:
            st.session_state["base_raw_text"] = saved["raw_text"]
            st.session_state["base_structured"] = saved["structured_resume"]
            st.session_state["base_file_name"] = saved["file_name"]
        else:
            st.session_state["base_raw_text"] = ""
            st.session_state["base_structured"] = None
            st.session_state["base_file_name"] = ""
        st.session_state["base_resume_loaded"] = True

    defaults = {
        "portal_match": None,
        "scraped_jd_text": "",
        "parsed_jd": None,
        "initial_score": None,
        "gap_analysis": None,
        "optimization_result": None,
        "outreach_assets": None,
        "bridge_identity": None,
        "bridge_match": None,
        "bridge_meta": None,
        "bridge_pasted_text": "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _render_score_gauge(label: str, score: float, color: str, subtitle: str = "") -> None:
    pct = max(0.0, min(100.0, score))
    st.markdown(
        f"""
        <div class="gauge-box">
          <div style="font-size:12px; color:#9CA3AF; text-transform:uppercase; letter-spacing:0.6px;">{label}</div>
          <div class="gauge-val" style="color:{color};">{pct:.1f}%</div>
          <div style="background:#1F2937; border-radius:999px; height:8px; overflow:hidden; margin:8px 0;">
            <div style="width:{pct}%; background:{color}; height:100%;"></div>
          </div>
          <div style="font-size:12px; color:#9CA3AF;">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_rubric_breakdown(score: ATSScoreBreakdown, title: str) -> None:
    st.markdown(f"**{title}**")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Hard Skills (45%)", f"{score.hard_skill_score:.1f} / 45")
    c2.metric("Semantic Fit (30%)", f"{score.semantic_alignment_score:.1f} / 30")
    c3.metric("Impact & Verbs (15%)", f"{score.impact_action_score:.1f} / 15")
    c4.metric("ATS Format (10%)", f"{score.formatting_compliance_score:.1f} / 10")


def render_header(db: DatabaseService) -> None:
    settings = get_settings()
    st.markdown(
        f"""
        <div class="hero-card">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div>
              <h2 style="margin:0;">🎯 AI Career Sniper & 95%+ ATS Resume Optimizer</h2>
              <p style="margin:4px 0 0 0; color:#9CA3AF; font-size:14px;">
                Bypass crowded 3rd-party Easy Apply pools • Human-in-the-Loop Ethical Resume Tailoring • ₹0 Free-Tier Architecture
              </p>
            </div>
            <div style="display:flex; gap:8px; align-items:center;">
              <span class="badge-green">DB: {db.backend_name}</span>
              <span class="{'badge-green' if settings.has_gemini else 'badge-amber'}">
                LLM: {'Gemini 2.5 Flash Ready' if settings.has_gemini else 'Gemini Key Missing'}
              </span>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sniper_tab(db: DatabaseService) -> None:
    st.subheader("1️⃣ Base Resume Vault (Uploaded Once)")
    col_up, col_status = st.columns([2, 1])

    with col_up:
        uploaded = st.file_uploader(
            "Upload your Base Resume (PDF or DOCX)",
            type=["pdf", "docx"],
            help="Parsed once with PyMuPDF / python-docx + Gemini and persisted to your cloud DB.",
        )
        if uploaded is not None:
            if st.button("📥 Parse & Save Base Resume", type="primary"):
                with st.spinner("Extracting text and building structured ATS resume..."):
                    file_bytes = uploaded.getvalue()
                    raw_text = extract_resume_text(file_bytes, uploaded.name)
                    structured = parse_resume_to_structured(raw_text)
                    db.save_base_resume(raw_text, structured, uploaded.name)
                    st.session_state["base_raw_text"] = raw_text
                    st.session_state["base_structured"] = structured
                    st.session_state["base_file_name"] = uploaded.name
                st.success(f"Base resume '{uploaded.name}' saved to {db.backend_name}!")

    with col_status:
        base_struct: StructuredResume | None = st.session_state.get("base_structured")
        if base_struct:
            st.success(f"Active Resume: **{st.session_state.get('base_file_name', 'Saved Resume')}**")
            st.caption(
                f"Candidate: {base_struct.contact.full_name} | "
                f"Skills: {sum(len(g.skills) for g in base_struct.skills)} | "
                f"Experiences: {len(base_struct.experience)} | Projects: {len(base_struct.projects)}"
            )
            with st.expander("Preview Parsed Resume Text"):
                st.text(structured_resume_to_text(base_struct)[:3000])
        else:
            st.warning("No Base Resume saved yet. Upload a PDF or DOCX to begin.")

    st.divider()
    st.subheader("2️⃣ Official Career Portal Bypass & Live JD Scraper")

    in_c1, in_c2 = st.columns([3, 1])
    with in_c1:
        job_input = st.text_input(
            "Paste a 3rd-party Job Link (LinkedIn / Naukri) OR enter 'Company Name - Target Role'",
            placeholder="e.g., Razorpay - Data Scientist  OR  https://www.linkedin.com/jobs/view/...",
        )
    with in_c2:
        loc_input = st.text_input("Target Location (Optional)", placeholder="e.g., Bengaluru / Remote")

    b_c1, b_c2 = st.columns([1, 1])
    with b_c1:
        find_btn = st.button("🔎 Find Official Portal & Scrape JD", type="primary", use_container_width=True)
    with b_c2:
        direct_scrape_only = st.checkbox(
            "Input is already a direct official career URL (skip DuckDuckGo bypass)",
            value=False,
        )

    if find_btn:
        if not job_input.strip():
            st.error("Please enter a Job Link or 'Company - Role'.")
        else:
            with st.spinner("Bypassing 3rd-party aggregators & locating official ATS portal..."):
                cleaned_in = job_input.strip()
                if direct_scrape_only and cleaned_in.startswith("http"):
                    match = CareerPortalMatch(
                        official_url=cleaned_in,
                        ats_platform="Direct URL",
                        company_name="Target Company",
                        job_title="Target Role",
                        confidence_score=1.0,
                        is_direct_official_portal=not is_aggregator_url(cleaned_in),
                        reasoning="User supplied direct official career portal URL.",
                    )
                else:
                    snippet = ""
                    if cleaned_in.startswith("http"):
                        pre_scrape = scrape_job_description(cleaned_in)
                        if pre_scrape.success:
                            snippet = f"{pre_scrape.title}\n{pre_scrape.text[:2500]}"
                    parsed_in = extract_company_and_role_from_input(cleaned_in, scraped_page_snippet=snippet)
                    match, candidates = find_official_career_portal(
                        company_name=parsed_in.company_name,
                        job_title=parsed_in.job_title,
                        location=loc_input.strip() or (parsed_in.location or ""),
                    )
                    if match is None:
                        st.warning(
                            "Could not auto-locate an official ATS posting via DuckDuckGo. "
                            "Paste the Job Description manually below to run the ATS optimizer."
                        )

                st.session_state["portal_match"] = match
                if match is not None:
                    with st.spinner(f"Scraping live JD from {match.ats_platform} via Playwright..."):
                        scraped = scrape_job_description(match.official_url)
                        if scraped.success:
                            st.session_state["scraped_jd_text"] = scraped.text
                            st.success(f"Scraped live JD using `{scraped.method}`!")
                        else:
                            st.warning(
                                f"Official URL found, but live scrape was blocked/empty ({scraped.error}). "
                                "Paste the JD text in the box below."
                            )

    portal_match: CareerPortalMatch | None = st.session_state.get("portal_match")
    if portal_match is not None:
        p_col1, p_col2 = st.columns([3, 1])
        with p_col1:
            st.info(
                f"**Verified Direct Official Portal ({portal_match.ats_platform})** — "
                f"Confidence: `{portal_match.confidence_score * 100:.0f}%`\n\n"
                f"{portal_match.reasoning}"
            )
        with p_col2:
            safe_url = portal_match.official_url if portal_match.official_url.startswith("http") else f"https://{portal_match.official_url}"
            st.link_button(
                "Apply on Official Portal ↗",
                url=safe_url,
                use_container_width=True,
                type="primary",
            )

    jd_text = st.text_area(
        "Job Description Text (Auto-scraped or Paste Fallback)",
        value=st.session_state.get("scraped_jd_text", ""),
        height=200,
        placeholder="Paste full Job Description here if portal scraping is blocked or you want to test offline...",
    )
    st.session_state["scraped_jd_text"] = jd_text

    if st.button("🧠 Run Deep ATS Gap Analysis", type="primary"):
        if not st.session_state.get("base_structured"):
            st.error("Please upload & save your Base Resume in Step 1 first.")
        elif len(jd_text.strip()) < 40:
            st.error("Please scrape or paste a valid Job Description (at least 40 characters).")
        else:
            with st.spinner("Parsing JD, computing weighted ATS score, and generating ethical gap checklist..."):
                company_hint = portal_match.company_name if portal_match else ""
                title_hint = portal_match.job_title if portal_match else ""
                parsed_jd = parse_job_description(jd_text, company_hint=company_hint, title_hint=title_hint)
                base_res = st.session_state["base_structured"]
                init_score = score_resume(base_res, parsed_jd)
                gap = analyze_resume_gaps(base_res, parsed_jd, init_score)

                st.session_state["parsed_jd"] = parsed_jd
                st.session_state["initial_score"] = init_score
                st.session_state["gap_analysis"] = gap
                st.session_state["optimization_result"] = None
                st.session_state["outreach_assets"] = None

    # ------------------------------------------------------------------
    # Step 3: Human-in-the-Loop Review & Approval Gate
    # ------------------------------------------------------------------
    parsed_jd: ParsedJobDescription | None = st.session_state.get("parsed_jd")
    init_score: ATSScoreBreakdown | None = st.session_state.get("initial_score")
    gap: GapAnalysisResult | None = st.session_state.get("gap_analysis")

    if parsed_jd and init_score and gap:
        st.divider()
        st.subheader("3️⃣ Initial ATS Diagnostic & Human-in-the-Loop Approval Gate")

        g1, g2 = st.columns([1, 2])
        with g1:
            color = "#10B981" if init_score.total_score >= 95 else ("#F59E0B" if init_score.total_score >= 75 else "#EF4444")
            _render_score_gauge(
                "Initial ATS Score",
                init_score.total_score,
                color,
                f"Target: 95.0%+ for {parsed_jd.job_title}",
            )
        with g2:
            _render_rubric_breakdown(init_score, "Transparent Weighted ATS Breakdown")
            st.caption(f"Matched Keywords ({len(init_score.matched_keywords)}): {', '.join(init_score.matched_keywords[:20])}")
            if init_score.missing_keywords:
                st.warning(f"Missing Keywords ({len(init_score.missing_keywords)}): {', '.join(init_score.missing_keywords)}")

        st.markdown("### 🛡️ Review & Approval Checklist (Nothing changes without your explicit approval)")
        select_all = st.checkbox("Select All Recommended Changes", value=False, key="hitl_select_all")

        approved_kw_ids: list[str] = []
        approved_map_ids: list[str] = []
        approved_bul_ids: list[str] = []

        tab_kw, tab_map, tab_bul, tab_sum = st.tabs([
            f"Missing Keywords ({len(gap.missing_keywords)})",
            f"Terminology Mapping ({len(gap.terminology_mappings)})",
            f"Bullet Rewrites ({len(gap.bullet_rewrites)})",
            "Tailored Summary",
        ])

        with tab_kw:
            st.caption("Check ONLY the skills/tools you genuinely possess and want included.")
            for item in gap.missing_keywords:
                checked = st.checkbox(
                    f"**{item.keyword}** `[{item.importance.upper()}]` -> *{item.recommended_section}* — {item.evidence_basis}",
                    value=select_all,
                    key=f"chk_kw_{item.id}",
                )
                if checked:
                    approved_kw_ids.append(item.id)

            custom_kw_raw = st.text_input(
                "Add any additional verified skills you possess (comma-separated)",
                placeholder="e.g., PySpark, Airflow, Docker",
            )
            custom_keywords = [k.strip() for k in custom_kw_raw.split(",") if k.strip()]

        with tab_map:
            st.caption("Align your existing phrasing to exact JD terminology.")
            for m in gap.terminology_mappings:
                checked = st.checkbox(
                    f"`{m.resume_term}`  →  **`{m.jd_term}`**  — {m.rationale}",
                    value=select_all,
                    key=f"chk_map_{m.id}",
                )
                if checked:
                    approved_map_ids.append(m.id)

        with tab_bul:
            st.caption("Review each AI-suggested rewrite side-by-side. No fake experience or metrics are ever invented.")
            for b in gap.bullet_rewrites:
                st.markdown(f"**{b.section.title()} — {b.entry_title}**")
                bc1, bc2 = st.columns(2)
                bc1.markdown(f"<div class='diff-old'><b>Original:</b><br>{b.original_bullet}</div>", unsafe_allow_html=True)
                bc2.markdown(f"<div class='diff-new'><b>Suggested:</b><br>{b.suggested_bullet}</div>", unsafe_allow_html=True)
                checked = st.checkbox(
                    f"Approve rewrite (`{b.id}`) — Ethics check: {b.ethics_check}",
                    value=select_all,
                    key=f"chk_bul_{b.id}",
                )
                if checked:
                    approved_bul_ids.append(b.id)

        with tab_sum:
            approve_summary = st.checkbox("Use tailored JD-aligned Professional Summary", value=True, key="chk_sum")
            if gap.summary_suggestion:
                st.info(gap.summary_suggestion)

        if st.button("🚀 Approve & Optimize to 95%+ ATS", type="primary", use_container_width=True):
            selection = HumanApprovalSelection(
                approved_keyword_ids=approved_kw_ids,
                approved_mapping_ids=approved_map_ids,
                approved_bullet_ids=approved_bul_ids,
                approve_summary=approve_summary,
                custom_user_keywords=custom_keywords,
            )
            with st.spinner("Applying ONLY approved edits and running 95%+ ATS validation loop..."):
                opt_res = optimize_to_target_ats(
                    base_resume=st.session_state["base_structured"],
                    parsed_jd=parsed_jd,
                    gap_analysis=gap,
                    selection=selection,
                    before_score=init_score,
                )
                st.session_state["optimization_result"] = opt_res
                st.session_state["outreach_assets"] = None

    # ------------------------------------------------------------------
    # Step 4: Before vs After Gauge & 1-Click PDF/DOCX Export
    # ------------------------------------------------------------------
    opt_res: OptimizationResult | None = st.session_state.get("optimization_result")
    if opt_res:
        st.divider()
        st.subheader("4️⃣ Before vs. After ATS Optimization & Clean Export")

        gc1, gc2 = st.columns(2)
        with gc1:
            _render_score_gauge(
                "Before Optimization",
                opt_res.before_score.total_score,
                "#F59E0B" if opt_res.before_score.total_score >= 70 else "#EF4444",
                "Original Base Resume",
            )
        with gc2:
            after_val = opt_res.after_score.total_score
            delta = after_val - opt_res.before_score.total_score
            _render_score_gauge(
                "After Approved Edits",
                after_val,
                "#10B981" if after_val >= 95.0 else "#38BDF8",
                f"Improvement: +{delta:.1f}% | Loops: {opt_res.iterations_run}",
            )

        _render_rubric_breakdown(opt_res.after_score, "Post-Optimization ATS Breakdown")

        if opt_res.reached_target_95:
            st.success(f"Target achieved! Final ATS Score is **{opt_res.after_score.total_score:.1f}%** (>= 95%).")
        else:
            st.warning(
                f"Current Score is **{opt_res.after_score.total_score:.1f}%**. "
                "To cross 95%+ ethically, review these remaining unapproved JD keywords in Step 3 and check any you genuinely know: "
                f"`{', '.join(opt_res.remaining_missing_keywords)}`"
            )

        with st.expander("Preview Final ATS Resume Text", expanded=False):
            st.text(opt_res.tailored_text)

        dl1, dl2, dl3 = st.columns(3)
        company_slug = (parsed_jd.company_name if parsed_jd else "Target").replace(" ", "_")
        role_slug = (parsed_jd.job_title if parsed_jd else "Role").replace(" ", "_")

        with dl1:
            pdf_bytes = generate_pdf_bytes(opt_res.tailored_resume)
            st.download_button(
                "📄 Download ATS PDF",
                data=pdf_bytes,
                file_name=f"{company_slug}_{role_slug}_ATS.pdf",
                mime="application/pdf",
                use_container_width=True,
                type="primary",
            )
        with dl2:
            docx_bytes = generate_docx_bytes(opt_res.tailored_resume)
            st.download_button(
                "📝 Download ATS DOCX",
                data=docx_bytes,
                file_name=f"{company_slug}_{role_slug}_ATS.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
        with dl3:
            if portal_match:
                safe_url = portal_match.official_url if portal_match.official_url.startswith("http") else f"https://{portal_match.official_url}"
                st.link_button(
                    "Apply on Official Career Portal ↗",
                    url=safe_url,
                    use_container_width=True,
                )

        st.markdown("---")
        with st.expander("✉️ Cold Email & LinkedIn HR Outreach", expanded=True):
            st.caption(
                "Generate a tailored recruiter cold email (150–180 words) and LinkedIn connection note "
                "(strictly ≤ 300 chars) aligned to your newly optimized resume."
            )
            out_c1, out_c2 = st.columns([2.5, 1.5])
            with out_c1:
                recruiter_name = st.text_input(
                    "Recruiter / HR Name (Optional)",
                    placeholder="e.g., Priya Nair (defaults to Hiring Team if blank)",
                    key="outreach_recruiter_name",
                )
            with out_c2:
                st.write("")
                st.write("")
                gen_outreach_btn = st.button(
                    "✨ Generate Outreach Kit",
                    type="primary",
                    use_container_width=True,
                )

            if gen_outreach_btn:
                with st.spinner("Crafting tailored Cold Email & LinkedIn HR outreach via Gemini..."):
                    comp_name = (
                        (parsed_jd.company_name if parsed_jd and parsed_jd.company_name else "")
                        or (portal_match.company_name if portal_match else "")
                        or "Target Company"
                    )
                    role_name = (
                        (parsed_jd.job_title if parsed_jd and parsed_jd.job_title else "")
                        or (portal_match.job_title if portal_match else "")
                        or "Target Role"
                    )
                    assets = generate_outreach_assets(
                        resume_text=opt_res.tailored_text,
                        jd_text=st.session_state.get("scraped_jd_text", ""),
                        company_name=comp_name,
                        job_title=role_name,
                        recruiter_name=recruiter_name,
                    )
                    st.session_state["outreach_assets"] = assets

            outreach: OutreachAssets | None = st.session_state.get("outreach_assets")
            if outreach:
                tab_email, tab_li = st.tabs([
                    "📧 Recruiter Cold Email",
                    "💼 LinkedIn Connection & DM",
                ])

                with tab_email:
                    st.markdown("**Subject Line Options (Click copy icon on top-right)**")
                    s_col1, s_col2 = st.columns(2)
                    with s_col1:
                        st.caption("Option 1")
                        st.code(outreach.email_subject_lines[0], language=None)
                    with s_col2:
                        st.caption("Option 2")
                        subj_2 = outreach.email_subject_lines[1] if len(outreach.email_subject_lines) > 1 else outreach.email_subject_lines[0]
                        st.code(subj_2, language=None)

                    word_count = len(outreach.cold_email_body.split())
                    st.markdown(f"**Cold Email Body** &nbsp; <span class='badge-green'>{word_count} words</span>", unsafe_allow_html=True)
                    st.code(outreach.cold_email_body, language=None)
                    st.info("📎 Reminder: Attach your newly downloaded **95%+ ATS PDF** resume before sending.")

                with tab_li:
                    note_len = len(outreach.linkedin_connection_note)
                    note_badge_cls = "badge-green" if note_len <= 280 else ("badge-amber" if note_len <= 300 else "diff-old")
                    note_status = "✅" if note_len <= 300 else "⚠️ Over 300"
                    st.markdown(
                        f"**LinkedIn Connection Request Note** &nbsp; "
                        f"<span class='{note_badge_cls}'>{note_len} / 300 chars {note_status}</span>",
                        unsafe_allow_html=True,
                    )
                    st.code(outreach.linkedin_connection_note, language=None)

                    dm_len = len(outreach.linkedin_followup_dm)
                    dm_badge_cls = "badge-green" if dm_len <= 500 else "badge-amber"
                    st.markdown(
                        f"**LinkedIn Follow-up InMail / DM (After Acceptance)** &nbsp; "
                        f"<span class='{dm_badge_cls}'>{dm_len} / 500 chars ✅</span>",
                        unsafe_allow_html=True,
                    )
                    st.code(outreach.linkedin_followup_dm, language=None)


def render_portal_bridge_tab() -> None:
    st.subheader("🔗 LinkedIn / 3rd-Party → Official Career Portal Bypass")
    st.caption(
        "Paste any 3rd-party job link (LinkedIn, Naukri, Indeed, Wellfound, Instahyre) or job details "
        "to locate the exact direct application URL on the company's official career portal / ATS."
    )

    bridge_url = st.text_input(
        "3rd-Party Job URL (LinkedIn / Naukri / Indeed / Wellfound / Instahyre)",
        placeholder="e.g., https://www.linkedin.com/jobs/view/data-scientist-at-google-4123456789",
        key="bridge_url_input",
    )
    bridge_pasted = st.text_area(
        "Optional: Paste Job Title / Description Text (Recommended if LinkedIn shows a login wall)",
        value=st.session_state.get("bridge_pasted_text", ""),
        height=140,
        placeholder="Paste job text or JD snippet here if the 3rd-party site blocks automated access...",
        key="bridge_pasted_input",
    )
    st.session_state["bridge_pasted_text"] = bridge_pasted

    with st.expander("Optional Manual Overrides (Company / Role / Location / Job ID)", expanded=False):
        mc1, mc2, mc3, mc4 = st.columns(4)
        man_comp = mc1.text_input("Company Name", key="bridge_man_comp", placeholder="e.g., Google")
        man_role = mc2.text_input("Job Title", key="bridge_man_role", placeholder="e.g., Data Scientist")
        man_loc = mc3.text_input("Location", key="bridge_man_loc", placeholder="e.g., Bengaluru")
        man_jid = mc4.text_input("Job ID", key="bridge_man_jid", placeholder="e.g., JR-10492")

    if st.button("🔍 Find Official Career Portal Link", type="primary", use_container_width=True):
        if not bridge_url.strip() and not bridge_pasted.strip() and not (man_comp.strip() and man_role.strip()):
            st.error("Please paste a 3rd-party job URL or job details first.")
        else:
            with st.spinner("Extracting job identity, bypassing auth walls, and dorking official ATS portals..."):
                identity, match, meta = bridge_to_official_portal(
                    raw_input=bridge_url.strip() or bridge_pasted.strip(),
                    pasted_text=bridge_pasted.strip(),
                    manual_company=man_comp,
                    manual_role=man_role,
                    manual_location=man_loc,
                    manual_job_id=man_jid,
                )
                st.session_state["bridge_identity"] = identity
                st.session_state["bridge_match"] = match
                st.session_state["bridge_meta"] = meta

    identity: ExtractedJobIdentity | None = st.session_state.get("bridge_identity")
    match: OfficialPortalMatch | None = st.session_state.get("bridge_match")
    meta = st.session_state.get("bridge_meta")

    if identity is not None:
        if meta is not None and meta.auth_walled:
            st.warning(
                f"LinkedIn/3rd-party page returned an auth wall (HTTP {meta.status_code or 'Login Gate'}). "
                "Extracted Role & Company cleanly from the URL slug / pasted fallback."
            )

        st.markdown("### 🏢 Detected Job Identity")
        ic1, ic2, ic3, ic4 = st.columns(4)
        ic1.metric("Company", identity.company_name)
        ic2.metric("Role", identity.job_title)
        ic3.metric("Job ID", identity.job_id or "Not listed")
        ic4.metric("Location", identity.location or "Any / Remote")
        if identity.official_career_domain_guess:
            st.caption(
                f"Extraction Source: `{identity.extraction_source}` • "
                f"Official Career Domain Guess: `{identity.official_career_domain_guess}`"
            )

        if match is not None:
            st.markdown("### 🎯 Verified Official Career Portal")
            st.markdown(
                f"<span class='badge-green'>{match.platform_badge}</span> &nbsp; "
                f"<span class='badge-green'>Confidence: {match.confidence_score:.0f}%</span>",
                unsafe_allow_html=True,
            )
            st.info(f"**Direct URL:** `{match.best_official_url}`\n\n{match.reasoning}")

            cta1, cta2 = st.columns(2)
            with cta1:
                safe_best = (
                    match.best_official_url
                    if match.best_official_url.startswith("http")
                    else f"https://{match.best_official_url}"
                )
                st.link_button(
                    "🚀 Apply Directly on Official Career Page",
                    url=safe_best,
                    use_container_width=True,
                    type="primary",
                )
            with cta2:
                load_btn = st.button(
                    "⚡ Auto-Load JD & Optimize Resume to 95%+ ATS",
                    use_container_width=True,
                    key="bridge_autoload_btn",
                )

            if match.fallback_careers_url:
                safe_fb = (
                    match.fallback_careers_url
                    if match.fallback_careers_url.startswith("http")
                    else f"https://{match.fallback_careers_url}"
                )
                st.link_button(
                    "🔎 Open Official Company Careers Search Page (Fallback) ↗",
                    url=safe_fb,
                )

            if match.ranked_candidates:
                with st.expander("View Top Ranked Official Portal Candidates"):
                    for idx, cand in enumerate(match.ranked_candidates, start=1):
                        st.markdown(f"**{idx}. [{cand.platform}]** [{cand.title or cand.url}]({cand.url})")
                        if cand.snippet:
                            st.caption(cand.snippet[:220])

            if load_btn:
                with st.spinner(f"Scraping official JD from {match.platform_badge} and pre-loading ATS Optimizer..."):
                    fallback_jd = bridge_pasted.strip()
                    if not fallback_jd and meta is not None:
                        fallback_jd = meta.json_ld_text or meta.body_snippet
                    scraped = scrape_job_description(safe_best, raw_fallback_text=fallback_jd)
                    loaded_jd = scraped.text.strip() if scraped.success else fallback_jd

                    st.session_state["portal_match"] = CareerPortalMatch(
                        official_url=safe_best,
                        ats_platform=match.platform_badge,
                        company_name=match.company_name,
                        job_title=match.job_title,
                        confidence_score=min(1.0, match.confidence_score / 100.0),
                        is_direct_official_portal=match.is_direct_official_portal,
                        reasoning=match.reasoning,
                    )
                    st.session_state["scraped_jd_text"] = loaded_jd
                    st.session_state["optimization_result"] = None
                    st.session_state["outreach_assets"] = None

                    base_res = st.session_state.get("base_structured")
                    if base_res is not None and len(loaded_jd) >= 40:
                        parsed_jd = parse_job_description(
                            loaded_jd,
                            company_hint=match.company_name,
                            title_hint=match.job_title,
                        )
                        init_score = score_resume(base_res, parsed_jd)
                        gap = analyze_resume_gaps(base_res, parsed_jd, init_score)
                        st.session_state["parsed_jd"] = parsed_jd
                        st.session_state["initial_score"] = init_score
                        st.session_state["gap_analysis"] = gap
                        st.success(
                            f"Official JD loaded (`{scraped.method}`) & Deep ATS Gap Analysis completed "
                            f"(Initial Score: **{init_score.total_score:.1f}%**)! "
                            "Switch to the **🎯 Career Sniper & 95%+ Tailor** tab to approve edits, "
                            "export your 95%+ PDF/DOCX, and generate Cold Email / LinkedIn outreach."
                        )
                    elif len(loaded_jd) < 40:
                        st.warning(
                            "Official portal link was transferred to Tab 1, but the portal blocked live JD scraping. "
                            "Paste the JD text in Tab 1 (or above) to run the ATS optimizer."
                        )
                    else:
                        st.info(
                            "Official portal URL & JD loaded into Tab 1! Upload & save your Base Resume in "
                            "**🎯 Career Sniper & 95%+ Tailor** to run the 95%+ ATS Optimizer."
                        )
        else:
            st.warning(
                "No direct official career posting matched via DuckDuckGo. "
                "Try refining the Company Name / Role in Manual Overrides above or pasting the JD directly in Tab 1."
            )


def render_tracker_tab(db: DatabaseService) -> None:
    st.subheader("📡 Automated 'Early Bird' Company & Role Tracker")
    st.caption(
        "Targets saved here are automatically scanned twice daily (9:00 AM & 6:00 PM IST) by GitHub Actions. "
        "New matches trigger instant Telegram alerts with your tailored 95%+ ATS PDF attached."
    )

    with st.form("add_target_form", clear_on_submit=True):
        c1, c2, c3 = st.columns([2, 2, 1.5])
        comp = c1.text_input("Target Company", placeholder="e.g., Swiggy, Flipkart, Stripe, Zoho")
        role = c2.text_input("Target Role / Keyword", placeholder="e.g., Data Scientist, ML Engineer")
        loc = c3.text_input("Location", value="India / Remote")
        submitted = st.form_submit_button("➕ Add Target to Watchlist", type="primary")
        if submitted:
            if not comp.strip() or not role.strip():
                st.error("Both Company Name and Target Role are required.")
            else:
                db.add_tracked_target(comp, role, loc)
                st.success(f"Added **{comp} — {role}** to watchlist!")
                st.rerun()

    targets = db.list_tracked_targets()
    if targets:
        st.markdown("### Active Watchlist")
        for t in targets:
            row_c1, row_c2, row_c3, row_c4 = st.columns([2.5, 2.5, 1.2, 1])
            row_c1.markdown(f"**{t.company_name}** — {t.target_role}")
            row_c2.caption(f"📍 {t.location}")
            is_on = row_c3.toggle("Active", value=t.is_active, key=f"tog_{t.id}")
            if is_on != t.is_active and t.id:
                db.toggle_tracked_target(t.id, is_on)
                st.rerun()
            if row_c4.button("🗑️", key=f"del_{t.id}", help="Remove target"):
                if t.id:
                    db.delete_tracked_target(t.id)
                    st.rerun()
    else:
        st.info("No target companies tracked yet. Add your dream companies above!")

    st.divider()
    st.markdown("### 🕒 Discovered Jobs & Telegram Alert History")
    jobs = db.list_discovered_jobs(limit=50)
    if jobs:
        for job in jobs:
            jc1, jc2, jc3, jc4 = st.columns([3, 1.2, 1.2, 1.4])
            jc1.markdown(f"**{job.company_name}** — {job.job_title} (`{job.ats_platform}`)")
            jc2.markdown(f"ATS: **{job.ats_score:.1f}%**")
            jc3.markdown("✅ Sent" if job.telegram_sent else "⏳ Logged")
            jc4.link_button("Apply ↗", url=job.official_url, use_container_width=True)
    else:
        st.caption("No background job discoveries logged yet.")


def render_settings_tab(db: DatabaseService) -> None:
    st.subheader("⚙️ Zero-Cost Cloud Stack Status & Credentials")
    settings = get_settings()

    s1, s2, s3 = st.columns(3)
    s1.metric("Database Backend", db.backend_name)
    s2.metric("Gemini 2.5 Flash", "Configured" if settings.has_gemini else "Missing Key")
    s3.metric("Telegram Bot Alerts", "Configured" if settings.has_telegram else "Not Set")

    st.markdown("### Runtime Key Override (Current Session Only)")
    st.caption("For persistent cloud deployment, set these in Hugging Face Space Secrets & GitHub Actions Secrets.")
    with st.form("runtime_env_form"):
        gem_key = st.text_input("GEMINI_API_KEY", value=settings.gemini_api_key, type="password")
        tg_tok = st.text_input("TELEGRAM_BOT_TOKEN", value=settings.telegram_bot_token, type="password")
        tg_cid = st.text_input("TELEGRAM_CHAT_ID", value=settings.telegram_chat_id)
        if st.form_submit_button("Apply Session Keys"):
            os.environ["GEMINI_API_KEY"] = gem_key.strip()
            os.environ["TELEGRAM_BOT_TOKEN"] = tg_tok.strip()
            os.environ["TELEGRAM_CHAT_ID"] = tg_cid.strip()
            get_settings.cache_clear()
            st.success("Session environment keys updated!")
            st.rerun()

    if st.button("📨 Send Test Telegram Alert"):
        ok, detail = send_telegram_job_alert(
            company_name="AI Career Sniper",
            job_title="Telegram Alert Connectivity Test",
            official_url="https://github.com",
            ats_platform="Test",
            ats_score=98.5,
        )
        if ok:
            st.success(detail)
        else:
            st.error(detail)

    st.divider()
    st.markdown("### 🗄️ Supabase Free-Tier SQL Schema")
    st.caption("Copy and run this SQL once in your Supabase SQL Editor to create the cloud tables:")
    st.code(SUPABASE_SCHEMA_SQL, language="sql")


def main() -> None:
    db = _get_db()
    _init_session_state(db)
    render_header(db)

    tab_sniper, tab_bridge, tab_tracker, tab_settings = st.tabs([
        "🎯 Career Sniper & 95%+ Tailor",
        "🔗 LinkedIn / 3rd-Party → Official Portal Bridge",
        "📡 Early Bird Job Tracker",
        "⚙️ Cloud Settings & Schema",
    ])

    with tab_sniper:
        render_sniper_tab(db)
    with tab_bridge:
        render_portal_bridge_tab()
    with tab_tracker:
        render_tracker_tab(db)
    with tab_settings:
        render_settings_tab(db)


if __name__ == "__main__":
    main()
