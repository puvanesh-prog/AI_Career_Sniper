import { useEffect, useState } from "react";
import {
  Crosshair,
  Database,
  Home,
  Link2,
  Lock,
  LogOut,
  Radio,
  Target,
  User,
} from "lucide-react";
import { api, setClientSession } from "./api/client";
import LandingPage from "./components/LandingPage";
import LoginPage from "./components/LoginPage";
import PortalBridgeTab from "./components/PortalBridgeTab";
import SchemaTab from "./components/SchemaTab";
import SniperTab from "./components/SniperTab";
import TrackerTab from "./components/TrackerTab";
import { DEMO_JD_TEXT, DEMO_PORTAL_MATCH, DEMO_RESUME } from "./data/demoSampleData";

const AUTH_STORAGE_KEY = "career_sniper_auth_v1";

const TABS = [
  { id: "sniper", label: "Career Sniper & 95%+ Tailor", icon: Target },
  { id: "bridge", label: "3rd-Party -> Official Portal Bridge", icon: Link2 },
  { id: "tracker", label: "Early Bird Job Tracker", icon: Radio },
  { id: "schema", label: "Settings & Schema", icon: Database },
];

export default function App() {
  const [view, setView] = useState("landing"); // "landing" | "login" | "workspace"
  const [session, setSession] = useState({ mode: "guest", token: "", user: null });

  const [activeTab, setActiveTab] = useState("sniper");
  const [baseResume, setBaseResume] = useState(null);
  const [portalMatch, setPortalMatch] = useState(null);
  const [jdText, setJdText] = useState("");
  const [analysisData, setAnalysisData] = useState(null);
  const [optimizationResult, setOptimizationResult] = useState(null);
  const [outreachAssets, setOutreachAssets] = useState(null);

  // Restore saved normal-user session if still valid
  useEffect(() => {
    try {
      const raw = localStorage.getItem(AUTH_STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (!parsed?.token) return;
      setClientSession({ token: parsed.token, isDemo: false });
      api
        .getMe()
        .then((user) => {
          setSession({ mode: "user", token: parsed.token, user });
          setView("workspace");
          return api.getBaseResume();
        })
        .then((res) => {
          if (res?.resume) setBaseResume(res.resume);
        })
        .catch(() => {
          localStorage.removeItem(AUTH_STORAGE_KEY);
          setClientSession({ token: "", isDemo: false });
        });
    } catch {
      // ignore corrupted storage
    }
  }, []);

  const enterDemoMode = () => {
    localStorage.removeItem(AUTH_STORAGE_KEY);
    setClientSession({ token: "", isDemo: true });
    setSession({
      mode: "demo",
      token: "",
      user: { name: "Demo Visitor", email: "demo@local.sandbox" },
    });
    setBaseResume(DEMO_RESUME);
    setPortalMatch(DEMO_PORTAL_MATCH);
    setJdText(DEMO_JD_TEXT);
    setAnalysisData(null);
    setOptimizationResult(null);
    setOutreachAssets(null);
    setActiveTab("sniper");
    setView("workspace");
  };

  const handleUserAuthenticated = async ({ token, user }) => {
    localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify({ token, user }));
    setClientSession({ token, isDemo: false });
    setSession({ mode: "user", token, user });
    setBaseResume(null);
    setPortalMatch(null);
    setJdText("");
    setAnalysisData(null);
    setOptimizationResult(null);
    setOutreachAssets(null);
    setActiveTab("sniper");
    setView("workspace");

    try {
      const res = await api.getBaseResume();
      if (res?.resume) {
        setBaseResume(res.resume);
      }
    } catch {
      // ignore
    }
  };

  const handleLogout = () => {
    localStorage.removeItem(AUTH_STORAGE_KEY);
    setClientSession({ token: "", isDemo: false });
    setSession({ mode: "guest", token: "", user: null });
    setBaseResume(null);
    setPortalMatch(null);
    setJdText("");
    setAnalysisData(null);
    setOptimizationResult(null);
    setOutreachAssets(null);
    setView("landing");
  };

  const handleAutoLoadFromBridge = ({
    portalMatch: nextMatch,
    jdText: nextJd,
    analysisData: nextAnalysis,
  }) => {
    setPortalMatch(nextMatch);
    setJdText(nextJd);
    setAnalysisData(nextAnalysis);
    setOptimizationResult(null);
    setOutreachAssets(null);
    setActiveTab("sniper");
  };

  if (view === "landing") {
    return (
      <LandingPage
        onGoLogin={() => setView("login")}
        onStartDemo={enterDemoMode}
      />
    );
  }

  if (view === "login") {
    return (
      <LoginPage
        onBackToLanding={() => setView("landing")}
        onUserAuthenticated={handleUserAuthenticated}
        onEnterDemo={enterDemoMode}
      />
    );
  }

  const isDemo = session.mode === "demo";

  return (
    <div className="min-h-screen bg-[#0B0F17] text-gray-100">
      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {/* Demo Privacy Banner */}
        {isDemo && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sky-500/40 bg-sky-500/10 px-4 py-2.5 text-xs text-sky-200">
            <div className="flex items-center gap-2">
              <Lock className="h-4 w-4 shrink-0 text-sky-400" />
              <span>
                <strong>Demo Mode Active:</strong> Sample resume &amp; JD loaded. Nothing you upload
                or edit is written to the database.
              </span>
            </div>
            <button
              type="button"
              onClick={() => setView("login")}
              className="rounded-lg border border-sky-400/50 bg-sky-600/30 px-2.5 py-1 font-semibold text-white transition hover:bg-sky-600"
            >
              Switch to User Login
            </button>
          </div>
        )}

        {/* Workspace Header */}
        <header className="mb-6 rounded-2xl border border-[#1F2937] bg-gradient-to-br from-[#111827] to-[#0F172A] p-5 shadow-lg">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="flex items-center gap-2.5 text-xl font-extrabold tracking-tight text-white sm:text-2xl">
                <Crosshair className="h-6 w-6 text-emerald-400" />
                AI Career Sniper &amp; 95%+ ATS Resume Optimizer
              </h1>
              <p className="mt-1 text-sm text-gray-400">
                Bypass crowded 3rd-party Easy Apply pools &bull; Human-in-the-Loop Ethical Resume
                Tailoring &bull; React + Tailwind + FastAPI
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {isDemo ? (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-500/40 bg-sky-500/15 px-3 py-1 text-xs font-semibold text-sky-300">
                  <Lock className="h-3.5 w-3.5" />
                  Demo &bull; No DB Writes
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
                  <User className="h-3.5 w-3.5" />
                  {session.user?.name || session.user?.email}
                </span>
              )}

              <button
                type="button"
                onClick={() => setView("landing")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-1.5 text-xs font-medium text-gray-300 transition hover:border-emerald-500/50 hover:text-white"
              >
                <Home className="h-3.5 w-3.5" />
                Home
              </button>

              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#243044] bg-[#0B0F17] px-3 py-1.5 text-xs font-medium text-gray-300 transition hover:border-red-500/50 hover:text-red-300"
              >
                <LogOut className="h-3.5 w-3.5" />
                {isDemo ? "Exit Demo" : "Logout"}
              </button>
            </div>
          </div>
        </header>

        {/* Tab Navigation */}
        <nav className="mb-6 flex flex-wrap gap-2 border-b border-[#1F2937] pb-3">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition ${
                  active
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "border border-[#243044] bg-[#131B29] text-gray-300 hover:border-emerald-500/40 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4" />
                {tab.label}
              </button>
            );
          })}
        </nav>

        {/* Active Tab View */}
        <main>
          {activeTab === "sniper" && (
            <SniperTab
              isDemo={isDemo}
              baseResume={baseResume}
              setBaseResume={setBaseResume}
              portalMatch={portalMatch}
              setPortalMatch={setPortalMatch}
              jdText={jdText}
              setJdText={setJdText}
              analysisData={analysisData}
              setAnalysisData={setAnalysisData}
              optimizationResult={optimizationResult}
              setOptimizationResult={setOptimizationResult}
              outreachAssets={outreachAssets}
              setOutreachAssets={setOutreachAssets}
            />
          )}
          {activeTab === "bridge" && (
            <PortalBridgeTab
              baseResume={baseResume}
              onAutoLoadToSniper={handleAutoLoadFromBridge}
            />
          )}
          {activeTab === "tracker" && <TrackerTab isDemo={isDemo} />}
          {activeTab === "schema" && <SchemaTab />}
        </main>
      </div>
    </div>
  );
}
