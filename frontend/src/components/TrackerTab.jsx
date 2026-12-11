import { useEffect, useState } from "react";
import { ExternalLink, Loader2, Lock, Plus, Radio, Trash2 } from "lucide-react";
import { api } from "../api/client";
import { DEMO_DISCOVERED_JOBS, DEMO_WATCHLIST } from "../data/demoSampleData";

export default function TrackerTab({ isDemo = false }) {
  const [targets, setTargets] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [companyName, setCompanyName] = useState("");
  const [targetRole, setTargetRole] = useState("");
  const [location, setLocation] = useState("India / Remote");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadData = async () => {
    setError("");
    if (isDemo) {
      setTargets(DEMO_WATCHLIST);
      setJobs(DEMO_DISCOVERED_JOBS);
      setLoading(false);
      return;
    }

    setLoading(true);
    try {
      const [tList, jList] = await Promise.all([
        api.listTargets(),
        api.listDiscoveredJobs(50),
      ]);
      setTargets(tList);
      setJobs(jList);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [isDemo]);

  const handleAddTarget = async (e) => {
    e.preventDefault();
    if (!companyName.trim() || !targetRole.trim()) {
      setError("Both Company Name and Target Role are required.");
      return;
    }
    setSubmitting(true);
    setError("");
    setNotice("");

    if (isDemo) {
      const localItem = {
        id: `demo-${Date.now()}`,
        company_name: companyName.trim(),
        target_role: targetRole.trim(),
        location: location.trim() || "India / Remote",
        is_active: true,
      };
      setTargets((prev) => [localItem, ...prev]);
      setNotice(
        `Added ${localItem.company_name} — ${localItem.target_role} to local Demo sandbox (not saved to database).`
      );
      setCompanyName("");
      setTargetRole("");
      setSubmitting(false);
      return;
    }

    try {
      const created = await api.addTarget(
        companyName.trim(),
        targetRole.trim(),
        location.trim() || "India / Remote"
      );
      setTargets((prev) => [created, ...prev]);
      setNotice(`Added ${created.company_name} — ${created.target_role} to watchlist.`);
      setCompanyName("");
      setTargetRole("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggle = async (target) => {
    const next = !target.is_active;
    if (isDemo) {
      setTargets((prev) =>
        prev.map((t) => (t.id === target.id ? { ...t, is_active: next } : t))
      );
      return;
    }
    try {
      await api.toggleTarget(target.id, next);
      setTargets((prev) =>
        prev.map((t) => (t.id === target.id ? { ...t, is_active: next } : t))
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDelete = async (targetId) => {
    if (isDemo) {
      setTargets((prev) => prev.filter((t) => t.id !== targetId));
      return;
    }
    try {
      await api.deleteTarget(targetId);
      setTargets((prev) => prev.filter((t) => t.id !== targetId));
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      {isDemo && (
        <div className="flex items-center gap-2.5 rounded-xl border border-sky-500/40 bg-sky-500/10 px-4 py-3 text-sm text-sky-200">
          <Lock className="h-4 w-4 shrink-0 text-sky-400" />
          <span>
            <strong>Demo Sandbox Active:</strong> Targets and discoveries below run strictly in
            your browser memory and are never written to the database.
          </span>
        </div>
      )}

      <div className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-bold text-white">
              <Radio className="h-5 w-5 text-emerald-400" />
              Automated &ldquo;Early Bird&rdquo; Company &amp; Role Tracker
            </h2>
            <p className="mt-1 text-sm text-gray-400">
              Targets saved here are scanned twice daily (9:00 AM &amp; 6:00 PM IST) by GitHub Actions.
              New matches trigger instant Telegram alerts with your tailored 95%+ ATS PDF attached.
            </p>
          </div>
          <button
            type="button"
            onClick={loadData}
            className="rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-1.5 text-xs font-medium text-gray-300 hover:border-emerald-500/50 hover:text-emerald-300"
          >
            {isDemo ? "Reset Demo" : "Refresh"}
          </button>
        </div>

        <form onSubmit={handleAddTarget} className="grid grid-cols-1 gap-3 md:grid-cols-4">
          <input
            type="text"
            value={companyName}
            onChange={(e) => setCompanyName(e.target.value)}
            placeholder="Target Company (e.g., Razorpay, Stripe)"
            className="rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-2 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
          />
          <input
            type="text"
            value={targetRole}
            onChange={(e) => setTargetRole(e.target.value)}
            placeholder="Target Role (e.g., Data Scientist)"
            className="rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-2 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
          />
          <input
            type="text"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="Location"
            className="rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-2 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
            Add Target
          </button>
        </form>

        {error && (
          <div className="mt-3 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
            {error}
          </div>
        )}
        {notice && (
          <div className="mt-3 rounded-lg border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
            {notice}
          </div>
        )}
      </div>

      {/* Active Watchlist */}
      <div className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <h3 className="mb-3 text-base font-semibold text-white">Active Watchlist</h3>
        {loading ? (
          <div className="flex items-center gap-2 py-4 text-sm text-gray-400">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading tracked targets...
          </div>
        ) : targets.length === 0 ? (
          <p className="text-sm text-gray-400">
            No target companies tracked yet. Add your target companies above.
          </p>
        ) : (
          <div className="divide-y divide-[#1F2937]">
            {targets.map((t) => (
              <div
                key={t.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div>
                  <div className="font-medium text-gray-100">
                    {t.company_name}{" "}
                    <span className="text-emerald-400">&mdash; {t.target_role}</span>
                  </div>
                  <div className="text-xs text-gray-400">{t.location}</div>
                </div>

                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={() => handleToggle(t)}
                    className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                      t.is_active
                        ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                        : "border-gray-600 bg-gray-800 text-gray-400"
                    }`}
                  >
                    {t.is_active ? "Active" : "Paused"}
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(t.id)}
                    className="rounded-lg border border-[#243044] bg-[#0B0F17] p-1.5 text-gray-400 transition hover:border-red-500/50 hover:text-red-400"
                    title="Delete target"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Discovered Jobs History */}
      <div className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <h3 className="mb-3 text-base font-semibold text-white">
          Discovered Jobs &amp; Telegram Alert History
        </h3>
        {jobs.length === 0 ? (
          <p className="text-sm text-gray-400">No background job discoveries logged yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#243044] text-xs uppercase text-gray-400">
                  <th className="py-2 pr-4">Company &amp; Role</th>
                  <th className="py-2 pr-4">Platform</th>
                  <th className="py-2 pr-4">ATS Score</th>
                  <th className="py-2 pr-4">Telegram</th>
                  <th className="py-2 text-right">Official Link</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]">
                {jobs.map((job) => (
                  <tr key={job.job_hash}>
                    <td className="py-2.5 pr-4 font-medium text-gray-100">
                      {job.company_name} &mdash; {job.job_title}
                    </td>
                    <td className="py-2.5 pr-4">
                      <span className="rounded bg-[#1E293B] px-2 py-0.5 text-xs text-gray-300">
                        {job.ats_platform}
                      </span>
                    </td>
                    <td className="py-2.5 pr-4 font-semibold text-emerald-400">
                      {Number(job.ats_score).toFixed(1)}%
                    </td>
                    <td className="py-2.5 pr-4 text-xs">
                      {job.telegram_sent ? (
                        <span className="text-emerald-400">Sent</span>
                      ) : (
                        <span className="text-gray-400">Logged</span>
                      )}
                    </td>
                    <td className="py-2.5 text-right">
                      <a
                        href={job.official_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-[#243044] bg-[#0B0F17] px-2.5 py-1 text-xs font-medium text-emerald-300 hover:border-emerald-500/50"
                      >
                        Apply <ExternalLink className="h-3 w-3" />
                      </a>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
