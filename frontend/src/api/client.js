const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

let authToken = "";
let demoModeActive = false;

export function setClientSession({ token = "", isDemo = false }) {
  authToken = token || "";
  demoModeActive = Boolean(isDemo);
}

function buildAuthHeaders(extra = {}) {
  const headers = { ...extra };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  if (demoModeActive) {
    headers["X-Demo-Mode"] = "true";
  }
  return headers;
}

async function requestJson(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: buildAuthHeaders({
      "Content-Type": "application/json",
      ...(options.headers || {}),
    }),
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || detail;
    } catch {
      // ignore non-JSON error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => requestJson("/api/health"),

  getSchemaInfo: () => requestJson("/api/schema"),

  // Auth
  register: (name, email, password) =>
    requestJson("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    }),

  login: (email, password) =>
    requestJson("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  getMe: () => requestJson("/api/auth/me"),

  // Resume
  getBaseResume: () => requestJson("/api/resume"),

  uploadResumeFile: async (file) => {
    const form = new FormData();
    form.append("file", file);
    const endpoint = demoModeActive ? "/api/resume/preview-upload" : "/api/resume/upload";
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method: "POST",
      headers: buildAuthHeaders(),
      body: form,
    });
    if (!res.ok) {
      let detail = `Upload failed (${res.status})`;
      try {
        const errBody = await res.json();
        detail = errBody.detail || detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    return res.json();
  },

  saveResumeText: (rawText, fileName = "pasted_resume.txt") =>
    requestJson("/api/resume/text", {
      method: "POST",
      body: JSON.stringify({ raw_text: rawText, file_name: fileName }),
    }),

  // Career Sniper & Bridge
  findOfficialPortal: (queryOrUrl, location = "") =>
    requestJson("/api/sniper/find-portal", {
      method: "POST",
      body: JSON.stringify({ query_or_url: queryOrUrl, location }),
    }),

  scrapeJobDescription: (url, rawFallbackText = "") =>
    requestJson("/api/sniper/scrape", {
      method: "POST",
      body: JSON.stringify({ url, raw_fallback_text: rawFallbackText }),
    }),

  bridgeThirdPartyLink: (payload) =>
    requestJson("/api/sniper/bridge", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  analyzeGap: (resume, jdText, companyName = "", jobTitle = "") =>
    requestJson("/api/sniper/analyze", {
      method: "POST",
      body: JSON.stringify({
        resume,
        jd_text: jdText,
        company_name: companyName,
        job_title: jobTitle,
      }),
    }),

  optimizeResume: (resume, parsedJd, gapAnalysis, selection, beforeScore) =>
    requestJson("/api/sniper/optimize", {
      method: "POST",
      body: JSON.stringify({
        resume,
        parsed_jd: parsedJd,
        gap_analysis: gapAnalysis,
        selection,
        before_score: beforeScore,
      }),
    }),

  generateOutreach: (payload) =>
    requestJson("/api/sniper/outreach", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  downloadExport: async (format, resume, fileBase = "Tailored_Resume") => {
    const endpoint = format === "pdf" ? "/api/export/pdf" : "/api/export/docx";
    const res = await fetch(`${API_BASE}${endpoint}`, {
      method: "POST",
      headers: buildAuthHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(resume),
    });
    if (!res.ok) {
      throw new Error(`Export failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${fileBase}.${format}`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  // Tracker
  listTargets: () => requestJson("/api/tracker/targets"),

  addTarget: (companyName, targetRole, location) =>
    requestJson("/api/tracker/targets", {
      method: "POST",
      body: JSON.stringify({
        company_name: companyName,
        target_role: targetRole,
        location,
      }),
    }),

  toggleTarget: (targetId, isActive) =>
    requestJson(`/api/tracker/targets/${targetId}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: isActive }),
    }),

  deleteTarget: (targetId) =>
    requestJson(`/api/tracker/targets/${targetId}`, {
      method: "DELETE",
    }),

  listDiscoveredJobs: (limit = 50) => requestJson(`/api/tracker/jobs?limit=${limit}`),
};
