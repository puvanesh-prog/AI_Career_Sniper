import { useState } from "react";
import {
  ArrowRight,
  Bell,
  CheckCircle2,
  Crosshair,
  FileCheck2,
  Link2,
  Lock,
  Mail,
  ShieldCheck,
  Sparkles,
  UserCheck,
  XCircle,
} from "lucide-react";

export default function LandingPage({ onGoLogin, onStartDemo }) {
  const [previewAfter, setPreviewAfter] = useState(true);
  const score = previewAfter ? 96.4 : 64.2;

  return (
    <div className="min-h-screen bg-[#0B0F17] text-gray-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-[#1F2937] bg-[#0B0F17]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/40 bg-emerald-500/15">
              <Crosshair className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <span className="text-base font-extrabold tracking-tight text-white">
                AI Career Sniper
              </span>
              <span className="ml-2 hidden rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-300 sm:inline-block">
                95%+ ATS
              </span>
            </div>
          </div>

          <div className="flex items-center gap-4">
            <a
              href="#process"
              className="hidden text-xs font-medium text-gray-400 transition hover:text-white sm:inline-block"
            >
              How It Works
            </a>
            <a
              href="#ethics"
              className="hidden text-xs font-medium text-gray-400 transition hover:text-white sm:inline-block"
            >
              Ethics &amp; Privacy
            </a>
            <button
              type="button"
              onClick={onGoLogin}
              className="rounded-lg border border-[#243044] bg-[#131B29] px-3.5 py-2 text-xs font-semibold text-gray-200 transition hover:border-emerald-500/50 hover:text-white"
            >
              User Login
            </button>
            <button
              type="button"
              onClick={onStartDemo}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-emerald-500"
            >
              Try Demo
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 pb-16 pt-10 sm:px-6">
        {/* Hero Section */}
        <section className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-1 text-xs font-semibold text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              Zero-Cost Stack &bull; Human-in-the-Loop &bull; Direct Portal Bypass
            </div>

            <h1 className="text-3xl font-extrabold leading-tight tracking-tight text-white sm:text-5xl">
              Skip Crowded Easy Apply.{" "}
              <span className="bg-gradient-to-r from-emerald-400 to-sky-400 bg-clip-text text-transparent">
                Hit 95%+ ATS Ethically.
              </span>
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-gray-300">
              Paste any LinkedIn or Naukri job link to uncover the direct official company career
              portal, inspect transparent weighted ATS gaps, approve every resume edit yourself, and
              export an ATS-ready PDF with recruiter cold emails.
            </p>

            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={onGoLogin}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-emerald-900/30 transition hover:bg-emerald-500"
              >
                Login / Create Free Account
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={onStartDemo}
                className="inline-flex items-center gap-2 rounded-xl border border-[#2A3950] bg-[#131B29] px-5 py-3 text-sm font-semibold text-gray-100 transition hover:border-emerald-500/50 hover:text-emerald-300"
              >
                <Lock className="h-4 w-4 text-sky-400" />
                Instant Demo (No Database Writes)
              </button>
            </div>

            <p className="text-xs text-gray-400">
              Prefer not to store your personal resume in our database? Use{" "}
              <button
                type="button"
                onClick={onStartDemo}
                className="font-semibold text-emerald-400 underline-offset-2 hover:underline"
              >
                Instant Demo Mode
              </button>{" "}
              with zero server-side persistence.
            </p>
          </div>

          {/* Interactive Product Preview Card */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-[#243044] bg-[#131B29] p-5 shadow-2xl">
              <div className="flex items-center justify-between border-b border-[#1F2937] pb-3">
                <div className="flex items-center gap-2 text-xs text-gray-400">
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                  Live Process Preview
                </div>
                <div className="inline-flex rounded-lg border border-[#243044] bg-[#0B0F17] p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setPreviewAfter(false)}
                    className={`rounded-md px-2.5 py-1 font-semibold transition ${
                      !previewAfter ? "bg-amber-500/20 text-amber-300" : "text-gray-400"
                    }`}
                  >
                    Before (64.2%)
                  </button>
                  <button
                    type="button"
                    onClick={() => setPreviewAfter(true)}
                    className={`rounded-md px-2.5 py-1 font-semibold transition ${
                      previewAfter ? "bg-emerald-500/20 text-emerald-300" : "text-gray-400"
                    }`}
                  >
                    After (96.4%)
                  </button>
                </div>
              </div>

              {/* Portal Bypass Pill */}
              <div className="mt-4 rounded-xl border border-[#1F2937] bg-[#0B0F17] p-3 text-xs">
                <div className="text-[11px] text-gray-400">3rd-Party Link &rarr; Official ATS</div>
                <div className="mt-1 flex flex-wrap items-center gap-1.5 font-mono text-[11px]">
                  <span className="text-gray-500 line-through">linkedin.com/jobs/view/...</span>
                  <span className="text-emerald-400">&rarr;</span>
                  <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-emerald-300">
                    boards.greenhouse.io/razorpay
                  </span>
                </div>
              </div>

              {/* Score Bar + Metrics */}
              <div className="mt-4 rounded-xl border border-[#1F2937] bg-[#0B0F17] p-4">
                <div className="flex items-baseline justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-gray-400">
                    Weighted ATS Match
                  </span>
                  <span
                    className={`text-2xl font-extrabold tabular-nums ${
                      previewAfter ? "text-emerald-400" : "text-amber-400"
                    }`}
                  >
                    {score.toFixed(1)}%
                  </span>
                </div>
                <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-gray-800">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      previewAfter ? "bg-emerald-500" : "bg-amber-500"
                    }`}
                    style={{ width: `${score}%` }}
                  />
                </div>
                <div className="mt-3 grid grid-cols-4 gap-2 text-center text-[11px]">
                  <div className="rounded bg-[#131B29] p-1.5">
                    <div className="text-gray-400">Skills</div>
                    <div className="font-bold text-white tabular-nums">
                      {previewAfter ? "45/45" : "26/45"}
                    </div>
                  </div>
                  <div className="rounded bg-[#131B29] p-1.5">
                    <div className="text-gray-400">Semantic</div>
                    <div className="font-bold text-white tabular-nums">
                      {previewAfter ? "28/30" : "19/30"}
                    </div>
                  </div>
                  <div className="rounded bg-[#131B29] p-1.5">
                    <div className="text-gray-400">Impact</div>
                    <div className="font-bold text-white tabular-nums">
                      {previewAfter ? "13.4/15" : "9.2/15"}
                    </div>
                  </div>
                  <div className="rounded bg-[#131B29] p-1.5">
                    <div className="text-gray-400">Format</div>
                    <div className="font-bold text-white tabular-nums">10/10</div>
                  </div>
                </div>
              </div>

              {/* HITL Diff Snippet */}
              <div className="mt-4 space-y-2 rounded-xl border border-[#1F2937] bg-[#0B0F17] p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-gray-200">HITL Approved Change</span>
                  <span className="rounded-full bg-emerald-500/15 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
                    User Verified
                  </span>
                </div>
                <div className="text-gray-300">
                  <code className="rounded bg-red-500/15 px-1 text-red-300">Sklearn</code> &rarr;{" "}
                  <code className="rounded bg-emerald-500/15 px-1 text-emerald-300">
                    Scikit-Learn
                  </code>{" "}
                  + LinkedIn Note:{" "}
                  <span className="font-semibold text-sky-300 tabular-nums">242 / 300 chars</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Trust Badges */}
        <section className="mt-12 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { icon: ShieldCheck, title: "Zero Hallucinations", sub: "Explicit checkbox approval" },
            { icon: Link2, title: "Direct ATS Bypass", sub: "Greenhouse · Lever · Workday" },
            { icon: Lock, title: "Privacy-First Demo", sub: "Zero DB writes if desired" },
            { icon: Bell, title: "Early Bird Alerts", sub: "9 AM & 6 PM IST Telegram push" },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="rounded-xl border border-[#1F2937] bg-[#131B29]/80 p-3.5"
              >
                <Icon className="mb-2 h-4 w-4 text-emerald-400" />
                <div className="text-xs font-bold text-white">{item.title}</div>
                <div className="mt-0.5 text-[11px] text-gray-400">{item.sub}</div>
              </div>
            );
          })}
        </section>

        {/* Process-to-UI Visual Stepper */}
        <section id="process" className="mt-16">
          <div className="mb-6">
            <h2 className="text-xl font-bold text-white sm:text-2xl">
              How the 4-Step Pipeline Works
            </h2>
            <p className="mt-1 text-sm text-gray-400">
              Every backend step maps cleanly to one focused decision in the UI.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
            {[
              {
                step: "01",
                title: "Bypass 3rd-Party Pools",
                desc: "Even if LinkedIn shows a login wall, URL slugs + DuckDuckGo dorking locate the official company ATS portal.",
                icon: Link2,
              },
              {
                step: "02",
                title: "Transparent ATS Math",
                desc: "Scores your resume 0-100% across Hard Skills (45%), Semantic Fit (30%), Impact (15%), and Format (10%).",
                icon: Crosshair,
              },
              {
                step: "03",
                title: "Human Approval Gate",
                desc: "Review missing tools, terminology mappings, and side-by-side bullet diffs. Nothing changes unchecked.",
                icon: UserCheck,
              },
              {
                step: "04",
                title: "Export & HR Outreach",
                desc: "Download ATS-safe single-column PDF/DOCX plus a cold email and <=300-char LinkedIn connection note.",
                icon: Mail,
              },
            ].map((card) => {
              const Icon = card.icon;
              return (
                <div
                  key={card.step}
                  className="flex flex-col justify-between rounded-xl border border-[#243044] bg-[#131B29] p-5"
                >
                  <div>
                    <div className="mb-3 flex items-center justify-between">
                      <span className="font-mono text-xs font-bold text-emerald-400">
                        STEP {card.step}
                      </span>
                      <Icon className="h-4 w-4 text-sky-400" />
                    </div>
                    <h3 className="text-sm font-bold text-white">{card.title}</h3>
                    <p className="mt-2 text-xs leading-relaxed text-gray-400">{card.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Ethical Comparison */}
        <section id="ethics" className="mt-16 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-xl border border-red-500/25 bg-red-500/5 p-5">
            <h3 className="flex items-center gap-2 text-sm font-bold text-red-300">
              <XCircle className="h-4 w-4" />
              Typical AI Resume Wrappers
            </h3>
            <ul className="mt-3 space-y-2 text-xs text-gray-300">
              <li>&bull; Silently invent skills and fake metrics you cannot defend in interviews</li>
              <li>&bull; Output multi-column graphics that break standard ATS parsers</li>
              <li>&bull; Force you to pay subscriptions or store personal data just to preview</li>
            </ul>
          </div>

          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-5">
            <h3 className="flex items-center gap-2 text-sm font-bold text-emerald-300">
              <CheckCircle2 className="h-4 w-4" />
              AI Career Sniper
            </h3>
            <ul className="mt-3 space-y-2 text-xs text-gray-200">
              <li>&bull; Strictly Human-in-the-Loop: applies only checkboxes you approve</li>
              <li>&bull; Single-column, black-and-white ATS PDF &amp; DOCX exports</li>
              <li>&bull; Choice of Normal User account (saved in DB) or Instant Demo (zero DB writes)</li>
            </ul>
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="mt-16 rounded-2xl border border-[#243044] bg-gradient-to-r from-[#131B29] to-[#0F172A] p-7 text-center">
          <FileCheck2 className="mx-auto mb-3 h-7 w-7 text-emerald-400" />
          <h2 className="text-xl font-bold text-white">Ready to test your resume against a real JD?</h2>
          <p className="mx-auto mt-1 max-w-lg text-xs text-gray-400">
            Sign in to persist your resume and company watchlist, or launch Demo Mode without saving
            any personal information to the database.
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-3">
            <button
              type="button"
              onClick={onGoLogin}
              className="rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500"
            >
              User Login / Sign Up
            </button>
            <button
              type="button"
              onClick={onStartDemo}
              className="rounded-xl border border-[#2A3950] bg-[#0B0F17] px-5 py-2.5 text-sm font-semibold text-gray-200 transition hover:border-emerald-500/50"
            >
              Launch Demo Mode
            </button>
          </div>
        </section>
      </main>
    </div>
  );
}
