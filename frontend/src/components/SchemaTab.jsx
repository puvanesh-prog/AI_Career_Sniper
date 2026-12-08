import { useEffect, useState } from "react";
import { Database, Loader2, ShieldCheck } from "lucide-react";
import { api } from "../api/client";
import CopyButton from "./CopyButton";

const FALLBACK_TOML = `GEMINI_API_KEY = "AIzaSy..."
SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "eyJh..."
TELEGRAM_BOT_TOKEN = "123456:ABC..."
TELEGRAM_CHAT_ID = "987654321"`;

export default function SchemaTab() {
  const [schemaInfo, setSchemaInfo] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .getSchemaInfo()
      .then(setSchemaInfo)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const tomlText = schemaInfo?.env_toml_template || FALLBACK_TOML;
  const sqlText = schemaInfo?.supabase_sql || "";

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <h2 className="flex items-center gap-2 text-lg font-bold text-white">
          <ShieldCheck className="h-5 w-5 text-emerald-400" />
          Database Schema &amp; Deployment Notes
        </h2>

        <div className="mt-3 rounded-lg border border-sky-500/30 bg-sky-500/10 p-3.5 text-sm text-sky-200">
          Environment secrets and API credentials are managed strictly server-side via host
          Secrets / <code>.env</code> and are intentionally never exposed or editable in the
          public UI.
        </div>

        <div className="mt-5">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-medium text-gray-400">
              Required server-side Secrets / <code>.env</code> template (static placeholder example)
            </span>
            <CopyButton text={tomlText} label="Copy TOML" />
          </div>
          <pre className="overflow-x-auto rounded-lg border border-[#243044] bg-[#0B0F17] p-4 font-mono text-xs leading-relaxed text-emerald-300">
            {tomlText}
          </pre>
        </div>
      </div>

      <div className="rounded-xl border border-[#243044] bg-[#131B29] p-5">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="flex items-center gap-2 text-base font-semibold text-white">
              <Database className="h-4 w-4 text-emerald-400" />
              Supabase Free-Tier SQL Schema
            </h3>
            <p className="mt-0.5 text-xs text-gray-400">
              Copy and run this SQL once in your Supabase SQL Editor to create the cloud tables.
            </p>
          </div>
          {sqlText && <CopyButton text={sqlText} label="Copy SQL" />}
        </div>

        {loading ? (
          <div className="flex items-center gap-2 py-4 text-sm text-gray-400">
            <Loader2 className="h-4 w-4 animate-spin" /> Loading schema...
          </div>
        ) : (
          <pre className="overflow-x-auto rounded-lg border border-[#243044] bg-[#0B0F17] p-4 font-mono text-xs leading-relaxed text-gray-200">
            {sqlText}
          </pre>
        )}
      </div>
    </div>
  );
}
