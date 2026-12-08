import { useEffect, useState } from "react";
import { Crosshair, Database, Link2, Radio, Target } from "lucide-react";
import { api } from "./api/client";
import PortalBridgeTab from "./components/PortalBridgeTab";
import SchemaTab from "./components/SchemaTab";
import SniperTab from "./components/SniperTab";
import TrackerTab from "./components/TrackerTab";

const TABS = [
  { id: "sniper", label: "Career Sniper & 95%+ Tailor", icon: Target },
  { id: "bridge", label: "3rd-Party -> Official Portal Bridge", icon: Link2 },
  { id: "tracker", label: "Early Bird Job Tracker", icon: Radio },
  { id: "schema", label: "Settings & Schema", icon: Database },
];

export default function App() {
  const [activeTab, setActiveTab] = useState("sniper");
  const [baseResume, setBaseResume] = useState(null);
  const [portalMatch, setPortalMatch] = useState(null);
  const [jdText, setJdText] = useState("");
  const [analysisData, setAnalysisData] = useState(null);
  const [optimizationResult, setOptimizationResult] = useState(null);
  const [outreachAssets, setOutreachAssets] = useState(null);

  useEffect(() => {
    api
      .getBaseResume()
      .then((res) => {
        if (res?.resume) {
          setBaseResume(res.resume);
        }
      })
      .catch(() => {});
  }, []);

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

  return (
    <div className="min-h-screen bg-[#0B0F17] text-gray-100">
      <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {/* Hero Header */}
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
            <span className="rounded-full border border-emerald-500/40 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
              95%+ ATS Engine
            </span>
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
          {activeTab === "tracker" && <TrackerTab />}
          {activeTab === "schema" && <SchemaTab />}
        </main>
      </div>
    </div>
  );
}
