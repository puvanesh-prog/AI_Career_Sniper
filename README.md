---
title: AI Career Sniper & 95%+ ATS Optimizer
emoji: 🎯
colorFrom: emerald
colorTo: slate
sdk: docker
app_port: 7860
pinned: false
---

# 🎯 AI Career Sniper & 95%+ ATS Resume Optimizer

A **100% Zero-Cost (₹0 / $0)**, cloud-first career portal bypasser, Human-in-the-Loop (HITL) ATS resume optimizer, and automated "Early Bird" job hunter.

## ✨ Core Architecture & Zero-Cost Stack

| Layer | Free-Tier Tooling | Purpose |
| :--- | :--- | :--- |
| **AI Brain** | Google AI Studio (`gemini-2.5-flash` via `google-genai`) | Strict Pydantic JSON outputs for JD parsing, ATS evaluation & ethical rewriting |
| **Portal Finder** | `duckduckgo-search` (`DDGS`) | Zero-API-key ATS dorking (`greenhouse.io`, `lever.co`, `myworkdayjobs.com`, `ashbyhq.com`, `smartrecruiters.com`, `keka.com`, `darwinbox.in`) |
| **Live Scraper** | `playwright` (Chromium) + `beautifulsoup4` | Extracts clean JDs from JS-rendered portals (with pasted JD fallback) |
| **Cloud DB** | Supabase PostgreSQL Free Tier (`supabase-py`) | Persists Base Resume, Watchlist Targets & Discovered Jobs (auto-falls back to SQLite locally) |
| **Web UI & API** | **React.js + Tailwind CSS** (`frontend/`) served by **FastAPI** (`app/api.py`) | Dark-mode SPA + REST API deployed on port `7860` / Render Free Tier (legacy Streamlit UI also preserved in `app/main.py`) |
| **ATS Exporter** | `PyMuPDF`, `WeasyPrint`, `python-docx` | Generates clean, single-column, black-and-white ATS PDF & DOCX resumes |
| **Auto Hunter** | GitHub Actions Cron + Telegram Bot API | Runs twice daily (9:00 AM & 6:00 PM IST) and pushes direct apply links + tailored PDFs |

---

## 🚀 Step-by-Step ₹0 Cloud Setup Guide

### Step 1: Get Free API Keys (2 Minutes)
1. **Google Gemini API Key (Free):**
   - Go to [Google AI Studio](https://aistudio.google.com/app/apikey) → Click **Create API Key**.
2. **Supabase Cloud Database (Free Tier):**
   - Create a free project at [Supabase](https://supabase.com/).
   - Open **SQL Editor → New Query** and run the schema below (also available inside the **Settings** tab in the app):
   ```sql
   create table if not exists public.base_resumes (
       id text primary key,
       file_name text not null default 'resume.pdf',
       raw_text text not null,
       structured_json jsonb not null,
       updated_at timestamptz not null default now()
   );

   create table if not exists public.tracked_targets (
       id uuid primary key default gen_random_uuid(),
       company_name text not null,
       target_role text not null,
       location text not null default 'India / Remote',
       is_active boolean not null default true,
       created_at timestamptz not null default now()
   );

   create table if not exists public.discovered_jobs (
       id uuid primary key default gen_random_uuid(),
       job_hash text unique not null,
       company_name text not null,
       job_title text not null,
       official_url text not null,
       ats_platform text not null default 'Official Site',
       ats_score double precision not null default 0.0,
       telegram_sent boolean not null default false,
       discovered_at timestamptz not null default now()
   );
   ```
   - Copy your **Project URL** (`SUPABASE_URL`) and **anon/service_role key** (`SUPABASE_KEY`) from **Project Settings → API**.
3. **Telegram Bot (Free Instant Alerts):**
   - Message `@BotFather` on Telegram → `/newbot` → copy `TELEGRAM_BOT_TOKEN`.
   - Start a chat with your new bot, then message `@userinfobot` → copy your numeric `TELEGRAM_CHAT_ID`.

---

### Step 2: Deploy Web UI for ₹0 (Pick ANY Free Option)

#### Option A: Streamlit Community Cloud (100% Free, Zero Docker Needed — Easiest!)
1. Push this `ai-career-sniper/` folder to a GitHub repository.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub → Click **Create app**.
3. Select your repository and branch, and set:
   - **Main file path:** `app/main.py`
4. Open **Advanced settings → Secrets** and paste:
   ```toml
   GEMINI_API_KEY = "your_google_ai_studio_key"
   SUPABASE_URL = "your_supabase_url"
   SUPABASE_KEY = "your_supabase_anon_key"
   TELEGRAM_BOT_TOKEN = "your_telegram_bot_token"
   TELEGRAM_CHAT_ID = "your_telegram_chat_id"
   ```
5. Click **Deploy!** (`requirements.txt` + `packages.txt` install everything automatically with zero Docker).

#### Option B: Render Free Tier (100% Free Native Python, Zero Docker)
1. Push to GitHub, go to [dashboard.render.com](https://dashboard.render.com/) → **New → Blueprint** (uses `render.yaml`) or **New → Web Service** (Python runtime).
2. Add your 5 environment variables (`GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) and deploy.

#### Option C: Hugging Face Spaces (`CPU basic` — Free Cloud Docker, No Local Docker Needed)
> Note: On Hugging Face Spaces, selecting **SDK: Docker** with **Hardware: CPU basic (Free)** costs **$0** — Hugging Face builds the container in the cloud so you do NOT need Docker Desktop locally.
1. Create a Space on [huggingface.co/new-space](https://huggingface.co/new-space) → **SDK:** `Docker` → **Hardware:** `CPU basic (Free)`.
2. Push this folder and add your 5 secrets under **Settings → Variables and secrets**.

---

### Step 3: Enable Automated Twice-Daily "Early Bird" Job Hunter (GitHub Actions)
1. In your GitHub repo, go to **Settings → Secrets and variables → Actions → New repository secret** and add:
   - `GEMINI_API_KEY`
   - `SUPABASE_URL`
   - `SUPABASE_KEY`
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
2. Add your dream companies & target roles in the **Early Bird Job Tracker** tab of your Web UI.
3. GitHub Actions (`.github/workflows/job_hunter.yml`) automatically runs at **9:00 AM IST** (`03:30 UTC`) and **6:00 PM IST** (`12:30 UTC`), or you can trigger it manually anytime via **Actions → Early Bird AI Career Sniper → Run workflow**.

---

## 💻 Local Development & Quick Testing

```bash
cd AI_Career_Sniper
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Copy env template (leave SUPABASE_URL blank to auto-use local SQLite fallback)
cp .env.example .env

# Option 1: Run Unified FastAPI + Built React UI (Port 8000)
cd frontend && npm install && npm run build && cd ..
uvicorn app.api:app --host 127.0.0.1 --port 8000

# Option 2: Hot-Reload Dev Mode (FastAPI on 8000 + Vite React Dev Server on 5173)
uvicorn app.api:app --host 127.0.0.1 --port 8000 --reload
cd frontend && npm run dev

# Run unit tests
pytest -q
```

---

## 🛡️ Ethical & Transparent ATS Scoring Rubric
- **Exact Hard Skill & Keyword Coverage (45%)** — Weighted check of required hard skills, domain keywords, and preferred tools.
- **Semantic Context & Role Alignment (30%)** — Evaluates project/experience depth against JD responsibilities.
- **Quantifiable Impact & Action Verbs (15%)** — Checks strong action verb openings and concrete metrics.
- **Single-Column ATS Formatting Compliance (10%)** — Verifies clean black-and-white single-column structure free of tables/sidebars.
- **Human-in-the-Loop Gate:** No skill, terminology swap, or bullet rewrite is applied to your resume without your explicit checkbox approval.
