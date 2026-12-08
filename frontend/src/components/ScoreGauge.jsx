export function ScoreGauge({ label, score, subtitle = "" }) {
  const pct = Math.max(0, Math.min(100, Number(score) || 0));
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (pct / 100) * circumference;

  const strokeColor =
    pct >= 95 ? "#10B981" : pct >= 75 ? "#38BDF8" : pct >= 55 ? "#F59E0B" : "#EF4444";
  const textColor =
    pct >= 95
      ? "text-emerald-400"
      : pct >= 75
        ? "text-sky-400"
        : pct >= 55
          ? "text-amber-400"
          : "text-red-400";

  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-[#243044] bg-[#131B29] p-5 text-center">
      <span className="text-xs font-semibold uppercase tracking-wider text-gray-400">
        {label}
      </span>

      <div className="relative my-3 h-28 w-28">
        <svg className="h-full w-full -rotate-90" viewBox="0 0 100 100">
          <circle
            cx="50"
            cy="50"
            r={radius}
            fill="transparent"
            stroke="#1F2937"
            strokeWidth="9"
          />
          <circle
            cx="50"
            cy="50"
            r={radius}
            fill="transparent"
            stroke={strokeColor}
            strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-all duration-700 ease-out"
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className={`text-2xl font-extrabold ${textColor}`}>
            {pct.toFixed(1)}%
          </span>
        </div>
      </div>

      {subtitle && <p className="text-xs text-gray-400">{subtitle}</p>}
    </div>
  );
}

export function RubricBreakdown({ score, title = "Weighted ATS Breakdown" }) {
  if (!score) return null;

  const metrics = [
    { label: "Hard Skills", weight: "45%", value: score.hard_skill_score, max: 45 },
    { label: "Semantic Fit", weight: "30%", value: score.semantic_alignment_score, max: 30 },
    { label: "Impact & Verbs", weight: "15%", value: score.impact_action_score, max: 15 },
    { label: "ATS Format", weight: "10%", value: score.formatting_compliance_score, max: 10 },
  ];

  return (
    <div className="rounded-xl border border-[#243044] bg-[#131B29] p-4">
      <h4 className="mb-3 text-sm font-semibold text-gray-200">{title}</h4>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {metrics.map((m) => {
          const barPct = Math.min(100, Math.max(0, (m.value / m.max) * 100));
          return (
            <div
              key={m.label}
              className="rounded-lg border border-[#1F2937] bg-[#0B0F17] p-3"
            >
              <div className="flex items-center justify-between text-xs text-gray-400">
                <span>{m.label}</span>
                <span className="rounded bg-[#1E293B] px-1.5 py-0.5 text-[10px] font-medium text-gray-300">
                  {m.weight}
                </span>
              </div>
              <div className="mt-1.5 text-lg font-bold text-gray-100">
                {Number(m.value).toFixed(1)}{" "}
                <span className="text-xs font-normal text-gray-500">/ {m.max}</span>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-gray-800">
                <div
                  className="h-full rounded-full bg-emerald-500 transition-all duration-500"
                  style={{ width: `${barPct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
