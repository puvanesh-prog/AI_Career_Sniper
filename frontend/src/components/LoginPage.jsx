import { useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Crosshair,
  Loader2,
  Lock,
  ShieldCheck,
  User,
} from "lucide-react";
import { api } from "../api/client";

export default function LoginPage({ onBackToLanding, onUserAuthenticated, onEnterDemo }) {
  const [authMode, setAuthMode] = useState("login"); // "login" | "register"
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res =
        authMode === "register"
          ? await api.register(name.trim(), email.trim(), password)
          : await api.login(email.trim(), password);
      onUserAuthenticated(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#0B0F17] px-4 py-8 text-gray-100 sm:px-6">
      <div className="mx-auto max-w-5xl">
        {/* Top bar */}
        <div className="mb-8 flex items-center justify-between">
          <button
            type="button"
            onClick={onBackToLanding}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#243044] bg-[#131B29] px-3 py-1.5 text-xs font-medium text-gray-300 transition hover:border-emerald-500/50 hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Landing Page
          </button>

          <div className="flex items-center gap-2 text-sm font-bold text-white">
            <Crosshair className="h-4 w-4 text-emerald-400" />
            AI Career Sniper
          </div>
        </div>

        <div className="mb-8 text-center">
          <h1 className="text-2xl font-extrabold text-white sm:text-3xl">
            Choose How You Want to Continue
          </h1>
          <p className="mt-2 text-sm text-gray-400">
            Sign in as a normal user to save your resume &amp; watchlist, or launch Demo Mode with
            zero database writes.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Card 1: Normal User Login / Registration */}
          <div className="rounded-2xl border border-[#243044] bg-[#131B29] p-6 shadow-xl">
            <div className="mb-5 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-400">
                  <User className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-white">User Login</h2>
                  <p className="text-xs text-gray-400">Normal users &bull; Persisted to Database</p>
                </div>
              </div>

              <div className="inline-flex rounded-lg border border-[#243044] bg-[#0B0F17] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("login");
                    setError("");
                  }}
                  className={`rounded-md px-3 py-1 font-semibold transition ${
                    authMode === "login" ? "bg-emerald-600 text-white" : "text-gray-400"
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setAuthMode("register");
                    setError("");
                  }}
                  className={`rounded-md px-3 py-1 font-semibold transition ${
                    authMode === "register" ? "bg-emerald-600 text-white" : "text-gray-400"
                  }`}
                >
                  Sign Up
                </button>
              </div>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {authMode === "register" && (
                <div>
                  <label className="mb-1 block text-xs font-medium text-gray-300">Full Name</label>
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g., Puvaneshvaran K"
                    className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="mb-1 block text-xs font-medium text-gray-300">Email Address</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-gray-300">Password</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="w-full rounded-lg border border-[#243044] bg-[#0B0F17] px-3.5 py-2.5 text-sm text-gray-100 placeholder-gray-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>

              {error && (
                <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <ArrowRight className="h-4 w-4" />
                )}
                {authMode === "register" ? "Create Account & Continue" : "Sign In to Workspace"}
              </button>
            </form>
          </div>

          {/* Card 2: Privacy-First Demo Mode (No DB Storage) */}
          <div className="flex flex-col justify-between rounded-2xl border border-sky-500/30 bg-gradient-to-b from-[#131B29] to-[#0F172A] p-6 shadow-xl">
            <div>
              <div className="mb-4 flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-500/15 text-sky-400">
                  <Lock className="h-5 w-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-white">Demo Mode (Guest Sandbox)</h2>
                  <p className="text-xs text-sky-300">
                    For visitors who prefer NOT to store data in our database
                  </p>
                </div>
              </div>

              <p className="text-xs leading-relaxed text-gray-300">
                Explore the full ATS Resume Optimizer, 3rd-Party Career Portal Bridge, and Cold
                Email / LinkedIn Outreach Generator immediately without creating an account or writing
                anything to Supabase/SQLite.
              </p>

              <ul className="mt-4 space-y-2.5 text-xs text-gray-200">
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    Pre-loaded with a realistic sample Data Scientist resume &amp; Razorpay JD
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    Optional file uploads are parsed strictly <strong>in memory</strong> &mdash;
                    zero rows written to the database
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    Watchlist &amp; edits stay inside your browser session only and vanish when you
                    exit
                  </span>
                </li>
              </ul>
            </div>

            <div className="mt-6 space-y-3">
              <div className="flex items-center gap-2 rounded-lg border border-sky-500/30 bg-sky-500/10 px-3 py-2 text-[11px] text-sky-200">
                <ShieldCheck className="h-4 w-4 shrink-0 text-sky-400" />
                <span>Backend enforces read-only database protection whenever Demo Mode is active.</span>
              </div>

              <button
                type="button"
                onClick={onEnterDemo}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-sky-500/50 bg-sky-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-sky-500"
              >
                Launch Demo Mode (Zero DB Writes)
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
