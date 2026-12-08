import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  Link2,
  Loader2,
  Search,
  Zap,
} from "lucide-react";
import { api } from "../api/client";

function ensureHttp(url) {
  if (!url) return "";
  return url.startsWith("http") ? url : `https://${url}`;
}

export default function PortalBridgeTab({ baseResume, onAutoLoadToSniper }) {
  const [bridgeUrl, setBridgeUrl] = useState("");
  const [pastedText, setPastedText] = useState("");
  const [showOverrides, setShowOverrides] = useState(false);
  const [manualCompany, setManualCompany] = useState("");
  const [manualRole, setManualRole] = useState("");
  const [manualLocation, setManualLocation] = useState("");
  const [manualJobId, setManualJobId] = useState("");

  const [searching, setSearching] = useState(false);
  const [autoLoading, setAutoLoading] = useState(false);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [bridgeResult, setBridgeResult] = useState(null);

  const handleFindOfficial = async () => {
    if (
      !bridgeUrl.trim() &&
      !pastedText.trim() &&
      !(manualCompany.trim() && manualRole.trim())
    ) {
      setError("Please paste a 3rd-party job URL or job details first.");
      return;
    }

    setSearching(true);
    setError("");
    setStatusMsg("");
    try {
      const res = await api.bridgeThirdPartyLink({
        raw_input: bridgeUrl.trim() || pastedText.trim(),
        pasted_text: pastedText.trim(),
        manual_company: manualCompany.trim(),
        manual_role: manualRole.trim(),
        manual_location: manualLocation.trim(),
        manual_job_id: manualJobId.trim(),
      });
      setBridgeResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setSearching(false);
    }
  };

  const handleAutoLoad = async () => {
    if (!bridgeResult?.match) return;
    setAutoLoading(true);
    setError("");
    setStatusMsg("");
    try {
      const bestUrl = ensureHttp(bridgeResult.match.best_official_url);
      const fallbackJd =
        pastedText.trim() || bridgeResult.extracted_jd_fallback || "";
      const scraped = await api.scrapeJobDescription(bestUrl, fallbackJd);
      const loadedJd = scraped.success ? scraped.text : fallbackJd;

      const portalMatch = {
        official_url: bestUrl,
        ats_platform: bridgeResult.match.platform_badge,
        company_name: bridgeResult.match.company_name,
        job_title: bridgeResult.match.job_title,
        confidence_score: Math.min(1, (bridgeResult.match.confidence_score || 0) / 100),
        is_direct_official_portal: bridgeResult.match.is_direct_official_portal,
        reasoning: bridgeResult.match.reasoning,
      };

      let analysisData = null;
      if (baseResume && loadedJd && loadedJd.trim().length >= 40) {
        analysisData = await api.analyzeGap(
          baseResume.structured_resume,
          loadedJd,
          bridgeResult.match.company_name,
          bridgeResult.match.job_title
        );
      }

      onAutoLoadToSniper({
        portalMatch,
        jdText: loadedJd,
        analysisData,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setAutoLoading(false);
    }
  };

  const identity = bridgeResult?.identity;
  const match = bridgeResult?.match;

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <h2 className="flex items-center gap-2 text-lg font-bold text-white">
          <Link2 className="h-5 w-5 text-emerald-400" />
          LinkedIn / 3rd-Party &rarr; Official Career Portal Bypass
        </h2>
        <p className="mt-1 text-sm text-gray-400">
          Paste any 3rd-party job link (LinkedIn, Naukri, Indeed, Wellfound, Instahyre) or job
          details to locate the exact direct application URL on the company&rsquo;s official career
          portal / ATS.
        </p>

        <div className="mt-4 space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-gray-300">
              3rd-Party Job URL (LinkedIn / Naukri / Indeed / Wellfound / Instahyre)
            </label>
            <input
              type="text"
              value={bridgeUrl}
              onChange={(e) => setBridgeUrl(e.target.value)}
              placeholder="e.g., https://www.linkedin.com/jobs/view/data-scientist-at-google-4123456789"
              className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-gray-300">
              Optional: Paste Job Title / Description Text (Recommended if LinkedIn shows a login wall)
            </label>
            <textarea
              rows={4}
              value={pastedText}
              onChange={(e) => setPastedText(e.target.value)}
              placeholder="Paste job text or JD snippet here if the 3rd-party site blocks automated access..."
              className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
            />
          </div>

          <div className="rounded-lg border border-[#243044] bg-[#0B0F17]">
            <button
              type="button"
              onClick={() => setShowOverrides((s) => !s)}
              className="flex w-full items-center justify-between px-3.5 py-2.5 text-xs font-semibold text-gray-300 hover:text-white"
            >
              <span>Optional Manual Overrides (Company / Role / Location / Job ID)</span>
              {showOverrides ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </button>
            {showOverrides && (
              <div className="grid grid-cols-1 gap-2.5 border-t border-[#1F2937] p-3.5 sm:grid-cols-4">
                <input
                  type="text"
                  value={manualCompany}
                  onChange={(e) => setManualCompany(e.target.value)}
                  placeholder="Company (e.g., Google)"
                  className="rounded-lg border border-[#243044] bg-[#131B29] px-3 py-2 text-xs text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
                <input
                  type="text"
                  value={manualRole}
                  onChange={(e) => setManualRole(e.target.value)}
                  placeholder="Role (e.g., Data Scientist)"
                  className="rounded-lg border border-[#243044] bg-[#131B29] px-3 py-2 text-xs text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
                <input
                  type="text"
                  value={manualLocation}
                  onChange={(e) => setManualLocation(e.target.value)}
                  placeholder="Location (e.g., Bengaluru)"
                  className="rounded-lg border border-[#243044] bg-[#131B29] px-3 py-2 text-xs text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
                <input
                  type="text"
                  value={manualJobId}
                  onChange={(e) => setManualJobId(e.target.value)}
                  placeholder="Job ID (e.g., JR-10492)"
                  className="rounded-lg border border-[#243044] bg-[#131B29] px-3 py-2 text-xs text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>
            )}
          </div>

          <button
            type="button"
            disabled={searching}
            onClick={handleFindOfficial}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
          >
            {searching ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Extracting Identity &amp; Dorking Official Portals...
              </>
            ) : (
              <>
                <Search className="h-4 w-4" />
                Find Official Career Portal Link
              </>
            )}
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-lg border border-red-500/40 bg-red-500/10 px-3.5 py-2.5 text-sm text-red-300">
            {error}
          </div>
        )}
        {statusMsg && (
          <div className="mt-4 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-2.5 text-sm text-emerald-300">
            {statusMsg}
          </div>
        )}
      </div>

      {identity && (
        <div className="space-y-4 rounded-xl border border-[#243044] bg-[#131B29] p-5">
          {bridgeResult.auth_walled && (
            <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-sm text-amber-200">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <span>
                LinkedIn / 3rd-party page returned an auth wall. Role &amp; Company were extracted
                from the URL slug / pasted fallback.
              </span>
            </div>
          )}

          <div>
            <h3 className="mb-3 text-sm font-semibold uppercase tracking-wider text-gray-400">
              Detected Job Identity
            </h3>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3">
                <div className="text-xs text-gray-400">Company</div>
                <div className="mt-1 font-semibold text-white">{identity.company_name}</div>
              </div>
              <div className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3">
                <div className="text-xs text-gray-400">Role</div>
                <div className="mt-1 font-semibold text-white">{identity.job_title}</div>
              </div>
              <div className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3">
                <div className="text-xs text-gray-400">Job ID</div>
                <div className="mt-1 font-semibold text-gray-200">
                  {identity.job_id || "Not listed"}
                </div>
              </div>
              <div className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3">
                <div className="text-xs text-gray-400">Location</div>
                <div className="mt-1 font-semibold text-gray-200">
                  {identity.location || "Any / Remote"}
                </div>
              </div>
            </div>
            <p className="mt-2 text-xs text-gray-400">
              Source: <code>{identity.extraction_source}</code>
              {identity.official_career_domain_guess && (
                <>
                  {" "}
                  &bull; Domain guess: <code>{identity.official_career_domain_guess}</code>
                </>
              )}
            </p>
          </div>

          {match ? (
            <div className="space-y-4 border-t border-[#1F2937] pt-4">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-0.5 text-xs font-semibold text-emerald-300">
                  {match.platform_badge}
                </span>
                <span className="rounded-full border border-sky-500/40 bg-sky-500/15 px-3 py-0.5 text-xs font-semibold text-sky-300">
                  Confidence: {Number(match.confidence_score).toFixed(0)}%
                </span>
              </div>

              <div className="rounded-lg border border-[#243044] bg-[#0B0F17] p-3.5 text-sm">
                <div className="break-all font-mono text-xs text-emerald-300">
                  {match.best_official_url}
                </div>
                <p className="mt-2 text-xs text-gray-300">{match.reasoning}</p>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <a
                  href={ensureHttp(match.best_official_url)}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500"
                >
                  Apply Directly on Official Career Page
                  <ExternalLink className="h-4 w-4" />
                </a>

                <button
                  type="button"
                  disabled={autoLoading}
                  onClick={handleAutoLoad}
                  className="inline-flex items-center justify-center gap-2 rounded-lg border border-emerald-500/50 bg-emerald-500/10 px-4 py-2.5 text-sm font-semibold text-emerald-300 transition hover:bg-emerald-500/20 disabled:opacity-60"
                >
                  {autoLoading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Loading JD &amp; Running ATS Check...
                    </>
                  ) : (
                    <>
                      <Zap className="h-4 w-4" />
                      Auto-Load JD &amp; Optimize to 95%+ ATS
                      <ArrowRight className="h-4 w-4" />
                    </>
                  )}
                </button>
              </div>

              {match.fallback_careers_url && (
                <a
                  href={ensureHttp(match.fallback_careers_url)}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-sky-300 hover:underline"
                >
                  Open Official Company Careers Search Page (Fallback)
                  <ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}

              {match.ranked_candidates?.length > 0 && (
                <div className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3">
                  <div className="mb-2 text-xs font-semibold text-gray-400">
                    Top Ranked Official Portal Candidates
                  </div>
                  <div className="space-y-2">
                    {match.ranked_candidates.map((cand, i) => (
                      <div key={cand.url} className="text-xs">
                        <span className="font-semibold text-gray-300">
                          {i + 1}. [{cand.platform}]{" "}
                        </span>
                        <a
                          href={ensureHttp(cand.url)}
                          target="_blank"
                          rel="noreferrer"
                          className="text-emerald-300 hover:underline"
                        >
                          {cand.title || cand.url}
                        </a>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3.5 py-2.5 text-sm text-amber-200">
              No direct official career posting matched via DuckDuckGo. Try refining Company / Role
              in Manual Overrides above.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
