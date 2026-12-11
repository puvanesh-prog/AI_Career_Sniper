import { useState } from "react";
import {
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  Mail,
  Search,
  Sparkles,
  Upload,
} from "lucide-react";
import { api } from "../api/client";
import CopyButton from "./CopyButton";
import { RubricBreakdown, ScoreGauge } from "./ScoreGauge";

function ensureHttp(url) {
  if (!url) return "";
  return url.startsWith("http") ? url : `https://${url}`;
}

export default function SniperTab({
  isDemo = false,
  baseResume,
  setBaseResume,
  portalMatch,
  setPortalMatch,
  jdText,
  setJdText,
  analysisData,
  setAnalysisData,
  optimizationResult,
  setOptimizationResult,
  outreachAssets,
  setOutreachAssets,
}) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [showResumePreview, setShowResumePreview] = useState(false);

  const [jobQuery, setJobQuery] = useState("");
  const [locationInput, setLocationInput] = useState("");
  const [directUrlOnly, setDirectUrlOnly] = useState(false);
  const [findingPortal, setFindingPortal] = useState(false);

  const [analyzing, setAnalyzing] = useState(false);
  const [optimizing, setOptimizing] = useState(false);
  const [exporting, setExporting] = useState("");
  const [generatingOutreach, setGeneratingOutreach] = useState(false);
  const [recruiterName, setRecruiterName] = useState("");

  // HITL checklist state
  const [approvedKwIds, setApprovedKwIds] = useState([]);
  const [approvedMapIds, setApprovedMapIds] = useState([]);
  const [approvedBulletIds, setApprovedBulletIds] = useState([]);
  const [approveSummary, setApproveSummary] = useState(true);
  const [customKeywordsRaw, setCustomKeywordsRaw] = useState("");
  const [hitlSubTab, setHitlSubTab] = useState("keywords");
  const [outreachSubTab, setOutreachSubTab] = useState("email");

  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const handleUploadResume = async () => {
    if (!selectedFile) {
      setError("Please select a PDF or DOCX resume file first.");
      return;
    }
    setUploading(true);
    setError("");
    setNotice("");
    try {
      const saved = await api.uploadResumeFile(selectedFile);
      setBaseResume(saved);
      setNotice(
        isDemo
          ? `Resume '${saved.file_name}' parsed in browser memory (Demo Mode — zero database writes).`
          : `Base resume '${saved.file_name}' parsed and saved successfully!`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleFindAndScrape = async () => {
    if (!jobQuery.trim()) {
      setError("Please enter a Job Link or 'Company - Role'.");
      return;
    }
    setFindingPortal(true);
    setError("");
    setNotice("");
    try {
      const cleaned = jobQuery.trim();
      let matchObj;
      if (directUrlOnly && cleaned.startsWith("http")) {
        matchObj = {
          official_url: cleaned,
          ats_platform: "Direct URL",
          company_name: "Target Company",
          job_title: "Target Role",
          confidence_score: 1.0,
          is_direct_official_portal: true,
          reasoning: "User supplied direct official career portal URL.",
        };
      } else {
        matchObj = await api.findOfficialPortal(cleaned, locationInput.trim());
      }
      setPortalMatch(matchObj);

      const scraped = await api.scrapeJobDescription(matchObj.official_url, jdText);
      if (scraped.success) {
        setJdText(scraped.text);
        setNotice(`Official portal verified (${matchObj.ats_platform}) & live JD scraped via ${scraped.method}.`);
      } else {
        setNotice(`Official portal found (${matchObj.ats_platform}), but live scrape was blocked. Paste the JD below.`);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setFindingPortal(false);
    }
  };

  const handleRunGapAnalysis = async () => {
    if (!baseResume?.structured_resume) {
      setError("Please upload and save your Base Resume in Step 1 first.");
      return;
    }
    if (jdText.trim().length < 40) {
      setError("Please scrape or paste a valid Job Description (at least 40 characters).");
      return;
    }
    setAnalyzing(true);
    setError("");
    setNotice("");
    try {
      const res = await api.analyzeGap(
        baseResume.structured_resume,
        jdText.trim(),
        portalMatch?.company_name || "",
        portalMatch?.job_title || ""
      );
      setAnalysisData(res);
      setOptimizationResult(null);
      setOutreachAssets(null);
      setApprovedKwIds([]);
      setApprovedMapIds([]);
      setApprovedBulletIds([]);
      setApproveSummary(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setAnalyzing(false);
    }
  };

  const gap = analysisData?.gap_analysis;
  const parsedJd = analysisData?.parsed_jd;
  const initScore = analysisData?.initial_score;

  const allSelected =
    Boolean(gap) &&
    approvedKwIds.length === (gap?.missing_keywords?.length || 0) &&
    approvedMapIds.length === (gap?.terminology_mappings?.length || 0) &&
    approvedBulletIds.length === (gap?.bullet_rewrites?.length || 0);

  const handleToggleSelectAll = () => {
    if (!gap) return;
    if (allSelected) {
      setApprovedKwIds([]);
      setApprovedMapIds([]);
      setApprovedBulletIds([]);
    } else {
      setApprovedKwIds(gap.missing_keywords.map((k) => k.id));
      setApprovedMapIds(gap.terminology_mappings.map((m) => m.id));
      setApprovedBulletIds(gap.bullet_rewrites.map((b) => b.id));
      setApproveSummary(true);
    }
  };

  const toggleItem = (list, setList, id) => {
    setList(list.includes(id) ? list.filter((x) => x !== id) : [...list, id]);
  };

  const handleOptimize = async () => {
    if (!baseResume || !analysisData) return;
    setOptimizing(true);
    setError("");
    try {
      const customUserKeywords = customKeywordsRaw
        .split(",")
        .map((k) => k.trim())
        .filter(Boolean);

      const res = await api.optimizeResume(
        baseResume.structured_resume,
        analysisData.parsed_jd,
        analysisData.gap_analysis,
        {
          approved_keyword_ids: approvedKwIds,
          approved_mapping_ids: approvedMapIds,
          approved_bullet_ids: approvedBulletIds,
          approve_summary: approveSummary,
          custom_user_keywords: customUserKeywords,
        },
        analysisData.initial_score
      );
      setOptimizationResult(res);
      setOutreachAssets(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setOptimizing(false);
    }
  };

  const handleExport = async (format) => {
    if (!optimizationResult?.tailored_resume) return;
    setExporting(format);
    setError("");
    try {
      const compSlug = (parsedJd?.company_name || "Target").replace(/\s+/g, "_");
      const roleSlug = (parsedJd?.job_title || "Role").replace(/\s+/g, "_");
      await api.downloadExport(
        format,
        optimizationResult.tailored_resume,
        `${compSlug}_${roleSlug}_ATS`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setExporting("");
    }
  };

  const handleGenerateOutreach = async () => {
    if (!optimizationResult?.tailored_text) return;
    setGeneratingOutreach(true);
    setError("");
    try {
      const res = await api.generateOutreach({
        resume_text: optimizationResult.tailored_text,
        jd_text: jdText.trim(),
        company_name: parsedJd?.company_name || portalMatch?.company_name || "Target Company",
        job_title: parsedJd?.job_title || portalMatch?.job_title || "Target Role",
        recruiter_name: recruiterName.trim(),
      });
      setOutreachAssets(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setGeneratingOutreach(false);
    }
  };

  const skillCount =
    baseResume?.structured_resume?.skills?.reduce((acc, g) => acc + g.skills.length, 0) || 0;

  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-300">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          {notice}
        </div>
      )}

      {/* STEP 1: Base Resume Vault */}
      <section className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold text-white">
            1. Base Resume Vault ({isDemo ? "Demo In-Memory Sandbox" : "Uploaded Once"})
          </h2>
          {isDemo && (
            <span className="rounded-full border border-sky-500/40 bg-sky-500/10 px-2.5 py-0.5 text-[11px] font-semibold text-sky-300">
              Zero DB Writes
            </span>
          )}
        </div>
        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="space-y-3 lg:col-span-2">
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[#2A3950] bg-[#0B0F17] p-5 text-center transition hover:border-emerald-500/50">
              <Upload className="mb-2 h-6 w-6 text-emerald-400" />
              <span className="text-sm font-medium text-gray-200">
                {selectedFile ? selectedFile.name : "Choose a PDF or DOCX Resume"}
              </span>
              <span className="mt-1 text-xs text-gray-500">
                {isDemo
                  ? "Parsed in memory for this Demo session only — never stored in the database"
                  : "Parsed once with PyMuPDF / python-docx + Gemini and persisted to your database"}
              </span>
              <input
                type="file"
                accept=".pdf,.docx"
                className="hidden"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              />
            </label>
            <button
              type="button"
              disabled={uploading || !selectedFile}
              onClick={handleUploadResume}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
            >
              {uploading ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileText className="h-4 w-4" />}
              Parse &amp; Save Base Resume
            </button>
          </div>

          <div className="rounded-xl border border-[#1F2937] bg-[#0B0F17] p-4">
            {baseResume ? (
              <div className="space-y-2">
                <div className="flex items-center gap-2 text-sm font-semibold text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>Active: {baseResume.file_name}</span>
                </div>
                <p className="text-xs text-gray-400">
                  Candidate:{" "}
                  <span className="text-gray-200">
                    {baseResume.structured_resume?.contact?.full_name}
                  </span>
                </p>
                <p className="text-xs text-gray-400">
                  Skills: {skillCount} &bull; Experiences:{" "}
                  {baseResume.structured_resume?.experience?.length || 0} &bull; Projects:{" "}
                  {baseResume.structured_resume?.projects?.length || 0}
                </p>
                <button
                  type="button"
                  onClick={() => setShowResumePreview((s) => !s)}
                  className="mt-1 text-xs font-medium text-sky-400 hover:underline"
                >
                  {showResumePreview ? "Hide Parsed Text" : "Preview Parsed Resume Text"}
                </button>
                {showResumePreview && (
                  <pre className="mt-2 max-h-40 overflow-auto rounded border border-[#1F2937] bg-[#131B29] p-2 text-[11px] text-gray-300">
                    {baseResume.plain_text}
                  </pre>
                )}
              </div>
            ) : (
              <p className="text-sm text-amber-300">
                No Base Resume saved yet. Upload a PDF or DOCX to begin.
              </p>
            )}
          </div>
        </div>
      </section>

      {/* STEP 2: Official Career Portal Bypass & Live JD Scraper */}
      <section className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <h2 className="text-base font-bold text-white">
          2. Official Career Portal Bypass &amp; Live JD Scraper
        </h2>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-4">
          <input
            type="text"
            value={jobQuery}
            onChange={(e) => setJobQuery(e.target.value)}
            placeholder="Paste LinkedIn/Naukri URL OR 'Razorpay - Data Scientist'"
            className="rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none md:col-span-3"
          />
          <input
            type="text"
            value={locationInput}
            onChange={(e) => setLocationInput(e.target.value)}
            placeholder="Location (Optional)"
            className="rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
          />
        </div>

        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            disabled={findingPortal}
            onClick={handleFindAndScrape}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
          >
            {findingPortal ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            Find Official Portal &amp; Scrape JD
          </button>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-gray-300">
            <input
              type="checkbox"
              checked={directUrlOnly}
              onChange={(e) => setDirectUrlOnly(e.target.checked)}
              className="h-4 w-4 rounded border-gray-600 bg-[#0B0F17] text-emerald-500 focus:ring-emerald-500"
            />
            Input is already a direct official career URL (skip DuckDuckGo bypass)
          </label>
        </div>

        {portalMatch && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sky-500/30 bg-sky-500/10 p-4">
            <div className="space-y-1">
              <div className="text-sm font-semibold text-sky-200">
                Verified Direct Official Portal ({portalMatch.ats_platform}) &mdash; Confidence:{" "}
                {(Number(portalMatch.confidence_score) * 100).toFixed(0)}%
              </div>
              <p className="text-xs text-sky-100/80">{portalMatch.reasoning}</p>
            </div>
            <a
              href={ensureHttp(portalMatch.official_url)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-sky-500"
            >
              Apply on Official Portal <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        )}

        <div className="mt-4">
          <label className="mb-1.5 block text-xs font-medium text-gray-300">
            Job Description Text (Auto-scraped or Paste Fallback)
          </label>
          <textarea
            rows={6}
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="Paste full Job Description here if portal scraping is blocked or you want to test offline..."
            className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
          />
        </div>

        <button
          type="button"
          disabled={analyzing}
          onClick={handleRunGapAnalysis}
          className="mt-3 inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
        >
          {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          Run Deep ATS Gap Analysis
        </button>
      </section>

      {/* STEP 3: Initial ATS Diagnostic & HITL Approval Gate */}
      {parsedJd && initScore && gap && (
        <section className="space-y-5 rounded-xl border border-[#243044] bg-[#131B29] p-5">
          <h2 className="text-base font-bold text-white">
            3. Initial ATS Diagnostic &amp; Human-in-the-Loop Approval Gate
          </h2>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <ScoreGauge
              label="Initial ATS Score"
              score={initScore.total_score}
              subtitle={`Target: 95.0%+ for ${parsedJd.job_title}`}
            />
            <div className="space-y-3 lg:col-span-2">
              <RubricBreakdown score={initScore} title="Transparent Weighted ATS Breakdown" />

              <div className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3 text-xs">
                <div className="mb-1.5 font-semibold text-emerald-400">
                  Matched Keywords ({initScore.matched_keywords.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {initScore.matched_keywords.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-emerald-300"
                    >
                      {kw}
                    </span>
                  ))}
                </div>

                {initScore.missing_keywords.length > 0 && (
                  <>
                    <div className="mb-1.5 mt-3 font-semibold text-amber-400">
                      Missing Keywords ({initScore.missing_keywords.length})
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {initScore.missing_keywords.map((kw) => (
                        <span
                          key={kw}
                          className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-amber-300"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* HITL Checklist */}
          <div className="space-y-4 border-t border-[#1F2937] pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-white">
                Review &amp; Approval Checklist (Nothing changes without your explicit approval)
              </h3>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-1.5 text-xs font-medium text-gray-200">
                <input
                  type="checkbox"
                  checked={allSelected}
                  onChange={handleToggleSelectAll}
                  className="h-4 w-4 rounded border-gray-600 bg-[#0B0F17] text-emerald-500"
                />
                Select All Recommended Changes
              </label>
            </div>

            <div className="flex flex-wrap gap-2 border-b border-[#1F2937] pb-2">
              {[
                { id: "keywords", label: `Missing Keywords (${gap.missing_keywords.length})` },
                { id: "mappings", label: `Terminology Mapping (${gap.terminology_mappings.length})` },
                { id: "bullets", label: `Bullet Rewrites (${gap.bullet_rewrites.length})` },
                { id: "summary", label: "Tailored Summary" },
              ].map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setHitlSubTab(t.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    hitlSubTab === t.id
                      ? "bg-emerald-600 text-white"
                      : "bg-[#0B0F17] text-gray-400 hover:text-gray-200"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {hitlSubTab === "keywords" && (
              <div className="space-y-2.5">
                <p className="text-xs text-gray-400">
                  Check ONLY the skills/tools you genuinely possess and want included.
                </p>
                {gap.missing_keywords.map((item) => (
                  <label
                    key={item.id}
                    className="flex cursor-pointer items-start gap-3 rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3 hover:border-emerald-500/40"
                  >
                    <input
                      type="checkbox"
                      checked={approvedKwIds.includes(item.id)}
                      onChange={() => toggleItem(approvedKwIds, setApprovedKwIds, item.id)}
                      className="mt-0.5 h-4 w-4 rounded border-gray-600 bg-[#131B29] text-emerald-500"
                    />
                    <div className="text-xs">
                      <span className="font-bold text-white">{item.keyword}</span>{" "}
                      <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-300">
                        {item.importance}
                      </span>{" "}
                      <span className="text-gray-400">&rarr; {item.recommended_section}</span>
                      <p className="mt-1 text-gray-400">{item.evidence_basis}</p>
                    </div>
                  </label>
                ))}
                <input
                  type="text"
                  value={customKeywordsRaw}
                  onChange={(e) => setCustomKeywordsRaw(e.target.value)}
                  placeholder="Add additional verified skills you possess (comma-separated, e.g. PySpark, Airflow, Docker)"
                  className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-2 text-xs text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>
            )}

            {hitlSubTab === "mappings" && (
              <div className="space-y-2.5">
                {gap.terminology_mappings.length === 0 ? (
                  <p className="text-xs text-gray-400">No terminology mismatches detected.</p>
                ) : (
                  gap.terminology_mappings.map((m) => (
                    <label
                      key={m.id}
                      className="flex cursor-pointer items-start gap-3 rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3 hover:border-emerald-500/40"
                    >
                      <input
                        type="checkbox"
                        checked={approvedMapIds.includes(m.id)}
                        onChange={() => toggleItem(approvedMapIds, setApprovedMapIds, m.id)}
                        className="mt-0.5 h-4 w-4 rounded border-gray-600 bg-[#131B29] text-emerald-500"
                      />
                      <div className="text-xs">
                        <code className="rounded bg-red-500/15 px-1.5 py-0.5 text-red-300">
                          {m.resume_term}
                        </code>{" "}
                        &rarr;{" "}
                        <code className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-semibold text-emerald-300">
                          {m.jd_term}
                        </code>
                        <p className="mt-1 text-gray-400">{m.rationale}</p>
                      </div>
                    </label>
                  ))
                )}
              </div>
            )}

            {hitlSubTab === "bullets" && (
              <div className="space-y-3">
                {gap.bullet_rewrites.length === 0 ? (
                  <p className="text-xs text-gray-400">No bullet rewrites suggested.</p>
                ) : (
                  gap.bullet_rewrites.map((b) => (
                    <div
                      key={b.id}
                      className="space-y-2 rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3.5"
                    >
                      <div className="text-xs font-semibold text-gray-200">
                        {b.section.toUpperCase()} &mdash; {b.entry_title}
                      </div>
                      <div className="grid grid-cols-1 gap-2.5 md:grid-cols-2">
                        <div className="rounded-lg border-l-4 border-red-500 bg-red-500/10 p-2.5 text-xs text-gray-200">
                          <div className="mb-1 font-semibold text-red-300">Original</div>
                          {b.original_bullet}
                        </div>
                        <div className="rounded-lg border-l-4 border-emerald-500 bg-emerald-500/10 p-2.5 text-xs text-gray-200">
                          <div className="mb-1 font-semibold text-emerald-300">Suggested</div>
                          {b.suggested_bullet}
                        </div>
                      </div>
                      <label className="flex cursor-pointer items-center gap-2 text-xs text-gray-300">
                        <input
                          type="checkbox"
                          checked={approvedBulletIds.includes(b.id)}
                          onChange={() => toggleItem(approvedBulletIds, setApprovedBulletIds, b.id)}
                          className="h-4 w-4 rounded border-gray-600 bg-[#131B29] text-emerald-500"
                        />
                        <span>Approve rewrite &mdash; Ethics check: {b.ethics_check}</span>
                      </label>
                    </div>
                  ))
                )}
              </div>
            )}

            {hitlSubTab === "summary" && (
              <div className="space-y-2.5">
                <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-gray-200">
                  <input
                    type="checkbox"
                    checked={approveSummary}
                    onChange={(e) => setApproveSummary(e.target.checked)}
                    className="h-4 w-4 rounded border-gray-600 bg-[#0B0F17] text-emerald-500"
                  />
                  Use tailored JD-aligned Professional Summary
                </label>
                {gap.summary_suggestion && (
                  <div className="rounded-lg border border-sky-500/30 bg-sky-500/10 p-3 text-xs leading-relaxed text-sky-100">
                    {gap.summary_suggestion}
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              disabled={optimizing}
              onClick={handleOptimize}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
            >
              {optimizing ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Applying Approved Edits &amp; Running 95%+ Validation Loop...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Approve &amp; Optimize to 95%+ ATS
                </>
              )}
            </button>
          </div>
        </section>
      )}

      {/* STEP 4: Before vs. After Optimization, Export & Outreach */}
      {optimizationResult && (
        <section className="space-y-5 rounded-xl border border-[#243044] bg-[#131B29] p-5">
          <h2 className="text-base font-bold text-white">
            4. Before vs. After ATS Optimization &amp; Clean Export
          </h2>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <ScoreGauge
              label="Before Optimization"
              score={optimizationResult.before_score.total_score}
              subtitle="Original Base Resume"
            />
            <ScoreGauge
              label="After Approved Edits"
              score={optimizationResult.after_score.total_score}
              subtitle={`Improvement: +${(
                optimizationResult.after_score.total_score -
                optimizationResult.before_score.total_score
              ).toFixed(1)}% | Loops: ${optimizationResult.iterations_run}`}
            />
          </div>

          <RubricBreakdown
            score={optimizationResult.after_score}
            title="Post-Optimization ATS Breakdown"
          />

          {optimizationResult.reached_target_95 ? (
            <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-sm text-emerald-300">
              Target achieved! Final ATS Score is{" "}
              <strong>{optimizationResult.after_score.total_score.toFixed(1)}%</strong> (&ge; 95%).
            </div>
          ) : (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-4 py-2.5 text-sm text-amber-200">
              Current Score is{" "}
              <strong>{optimizationResult.after_score.total_score.toFixed(1)}%</strong>. To cross
              95%+ ethically, review these remaining unapproved JD keywords in Step 3:{" "}
              <code className="text-amber-300">
                {optimizationResult.remaining_missing_keywords.join(", ")}
              </code>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <button
              type="button"
              disabled={exporting === "pdf"}
              onClick={() => handleExport("pdf")}
              className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
            >
              {exporting === "pdf" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Download ATS PDF
            </button>
            <button
              type="button"
              disabled={exporting === "docx"}
              onClick={() => handleExport("docx")}
              className="inline-flex items-center justify-center gap-2 rounded-lg border border-[#243044] bg-[#0B0F17] px-4 py-2.5 text-sm font-semibold text-gray-200 transition hover:border-emerald-500/50 disabled:opacity-60"
            >
              {exporting === "docx" ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Download ATS DOCX
            </button>
            {portalMatch && (
              <a
                href={ensureHttp(portalMatch.official_url)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center justify-center gap-2 rounded-lg border border-sky-500/40 bg-sky-500/10 px-4 py-2.5 text-sm font-semibold text-sky-300 transition hover:bg-sky-500/20"
              >
                Apply on Official Portal <ExternalLink className="h-4 w-4" />
              </a>
            )}
          </div>

          {/* Cold Email & LinkedIn HR Outreach */}
          <div className="space-y-4 rounded-xl border border-[#243044] bg-[#0B0F17] p-4">
            <div>
              <h3 className="flex items-center gap-2 text-sm font-bold text-white">
                <Mail className="h-4 w-4 text-emerald-400" />
                Cold Email &amp; LinkedIn HR Outreach
              </h3>
              <p className="mt-0.5 text-xs text-gray-400">
                Generate a tailored recruiter cold email (150&ndash;180 words) and LinkedIn
                connection note (strictly &le; 300 chars) aligned to your newly optimized resume.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <input
                type="text"
                value={recruiterName}
                onChange={(e) => setRecruiterName(e.target.value)}
                placeholder="Recruiter / HR Name (defaults to Hiring Team)"
                className="rounded-lg border border-[#243044] bg-[#131B29] px-3 py-2 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none sm:col-span-2"
              />
              <button
                type="button"
                disabled={generatingOutreach}
                onClick={handleGenerateOutreach}
                className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
              >
                {generatingOutreach ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Sparkles className="h-4 w-4" />
                )}
                Generate Outreach Kit
              </button>
            </div>

            {outreachAssets && (
              <div className="space-y-4 pt-2">
                <div className="flex gap-2 border-b border-[#1F2937] pb-2">
                  <button
                    type="button"
                    onClick={() => setOutreachSubTab("email")}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                      outreachSubTab === "email"
                        ? "bg-emerald-600 text-white"
                        : "bg-[#131B29] text-gray-400 hover:text-gray-200"
                    }`}
                  >
                    Recruiter Cold Email
                  </button>
                  <button
                    type="button"
                    onClick={() => setOutreachSubTab("linkedin")}
                    className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                      outreachSubTab === "linkedin"
                        ? "bg-emerald-600 text-white"
                        : "bg-[#131B29] text-gray-400 hover:text-gray-200"
                    }`}
                  >
                    LinkedIn Connection &amp; DM
                  </button>
                </div>

                {outreachSubTab === "email" && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {outreachAssets.email_subject_lines.map((subj, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-[#1F2937] bg-[#131B29] p-3"
                        >
                          <div className="mb-1.5 flex items-center justify-between text-xs text-gray-400">
                            <span>Subject Option {idx + 1}</span>
                            <CopyButton text={subj} />
                          </div>
                          <p className="text-xs font-medium text-gray-100">{subj}</p>
                        </div>
                      ))}
                    </div>

                    <div className="rounded-lg border border-[#1F2937] bg-[#131B29] p-3">
                      <div className="mb-2 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-gray-200">
                            Cold Email Body
                          </span>
                          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                            {outreachAssets.cold_email_body.trim().split(/\s+/).length} words
                          </span>
                        </div>
                        <CopyButton text={outreachAssets.cold_email_body} />
                      </div>
                      <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-gray-200">
                        {outreachAssets.cold_email_body}
                      </pre>
                    </div>
                    <p className="text-xs text-sky-300">
                      Reminder: Attach your newly downloaded 95%+ ATS PDF resume before sending.
                    </p>
                  </div>
                )}

                {outreachSubTab === "linkedin" && (
                  <div className="space-y-3">
                    <div className="rounded-lg border border-[#1F2937] bg-[#131B29] p-3">
                      <div className="mb-2 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-gray-200">
                            LinkedIn Connection Request Note
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                              outreachAssets.linkedin_connection_note.length <= 280
                                ? "bg-emerald-500/15 text-emerald-300"
                                : "bg-amber-500/15 text-amber-300"
                            }`}
                          >
                            {outreachAssets.linkedin_connection_note.length} / 300 chars
                          </span>
                        </div>
                        <CopyButton text={outreachAssets.linkedin_connection_note} />
                      </div>
                      <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-gray-200">
                        {outreachAssets.linkedin_connection_note}
                      </pre>
                    </div>

                    <div className="rounded-lg border border-[#1F2937] bg-[#131B29] p-3">
                      <div className="mb-2 flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-gray-200">
                            LinkedIn Follow-up InMail / DM
                          </span>
                          <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[11px] font-semibold text-emerald-300">
                            {outreachAssets.linkedin_followup_dm.length} / 500 chars
                          </span>
                        </div>
                        <CopyButton text={outreachAssets.linkedin_followup_dm} />
                      </div>
                      <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-gray-200">
                        {outreachAssets.linkedin_followup_dm}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
