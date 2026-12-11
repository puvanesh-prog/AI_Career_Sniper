"""Cloud database persistence via Supabase Free Tier with automatic SQLite fallback."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse, urlunparse

from app.config import get_settings
from app.models.schemas import (
    DiscoveredJobRecord,
    StructuredResume,
    TrackedTargetRecord,
)

logger = logging.getLogger(__name__)

SUPABASE_SCHEMA_SQL = """
-- Run this once in your Supabase SQL Editor (Project -> SQL Editor -> New Query)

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

create table if not exists public.app_users (
    id text primary key,
    name text not null,
    email text unique not null,
    password_hash text not null,
    created_at timestamptz not null default now()
);

create index if not exists idx_discovered_jobs_hash on public.discovered_jobs (job_hash);
create index if not exists idx_discovered_jobs_url on public.discovered_jobs (official_url);
""".strip()


def normalize_url(url: str) -> str:
    """Normalize a career URL by stripping tracking query params and trailing slashes."""
    parsed = urlparse(url.strip())
    clean_path = parsed.path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), clean_path, "", "", ""))


def compute_job_hash(company_name: str, job_title: str, official_url: str) -> str:
    """Create a deterministic SHA-256 hash to prevent duplicate job alerts."""
    norm_url = normalize_url(official_url)
    payload = f"{norm_url}|{company_name.strip().lower()}|{job_title.strip().lower()}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]


class DatabaseService:
    """Unified repository supporting Supabase (PostgreSQL) with automatic SQLite fallback."""

    def __init__(self, force_sqlite: bool = False, sqlite_path: Optional[str] = None) -> None:
        settings = get_settings()
        self._sqlite_path = sqlite_path or settings.sqlite_db_path
        self._supabase = None
        self._sqlite_initialized = False
        self.last_supabase_error: Optional[str] = None
        self.backend_name = "SQLite (Local Fallback)"

        if not force_sqlite and settings.has_supabase:
            try:
                from supabase import create_client

                self._supabase = create_client(settings.supabase_url, settings.supabase_key)
                self.backend_name = "Supabase (PostgreSQL)"
            except Exception as exc:
                # Fall back cleanly to SQLite if Supabase client init fails
                logger.error("Supabase client initialization failed: %s", exc)
                self.last_supabase_error = str(exc)
                self._supabase = None
                self.backend_name = "SQLite (Local Fallback)"

        if self._supabase is None:
            self._init_sqlite()

    def _ensure_sqlite_ready(self) -> None:
        if not self._sqlite_initialized:
            self._init_sqlite()

    def _handle_supabase_error(self, operation: str, exc: Exception) -> None:
        """Log exact PostgREST/Supabase error and initialize SQLite fallback safely."""
        logger.error("Supabase error in %s: %s — falling back to SQLite.", operation, exc)
        self.last_supabase_error = str(exc)
        self.backend_name = "SQLite (Fallback)"
        self._ensure_sqlite_ready()

    def _get_sqlite_conn(self) -> sqlite3.Connection:
        Path(self._sqlite_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._sqlite_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_sqlite(self) -> None:
        with self._get_sqlite_conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS base_resumes (
                    id TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL DEFAULT 'resume.pdf',
                    raw_text TEXT NOT NULL,
                    structured_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tracked_targets (
                    id TEXT PRIMARY KEY,
                    company_name TEXT NOT NULL,
                    target_role TEXT NOT NULL,
                    location TEXT NOT NULL DEFAULT 'India / Remote',
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS discovered_jobs (
                    id TEXT PRIMARY KEY,
                    job_hash TEXT UNIQUE NOT NULL,
                    company_name TEXT NOT NULL,
                    job_title TEXT NOT NULL,
                    official_url TEXT NOT NULL,
                    ats_platform TEXT NOT NULL DEFAULT 'Official Site',
                    ats_score REAL NOT NULL DEFAULT 0.0,
                    telegram_sent INTEGER NOT NULL DEFAULT 0,
                    discovered_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_users (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
        self._sqlite_initialized = True

    # ------------------------------------------------------------------
    # User Authentication Operations (Normal Users)
    # ------------------------------------------------------------------
    def create_user(self, name: str, email: str, password_hash: str) -> dict[str, str]:
        user_id = str(uuid.uuid4())
        now = self._now_iso()
        clean_name = name.strip() or "User"
        clean_email = email.strip().lower()

        if self._supabase is not None:
            try:
                self._supabase.table("app_users").insert(
                    {
                        "id": user_id,
                        "name": clean_name,
                        "email": clean_email,
                        "password_hash": password_hash,
                        "created_at": now,
                    }
                ).execute()
                return {
                    "id": user_id,
                    "name": clean_name,
                    "email": clean_email,
                    "created_at": now,
                }
            except Exception as e:
                if "duplicate" in str(e).lower() or "23505" in str(e):
                    raise ValueError("An account with this email already exists.") from e
                self._handle_supabase_error("create_user", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            try:
                conn.execute(
                    """
                    INSERT INTO app_users (id, name, email, password_hash, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (user_id, clean_name, clean_email, password_hash, now),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("An account with this email already exists.") from exc
        return {
            "id": user_id,
            "name": clean_name,
            "email": clean_email,
            "created_at": now,
        }

    def get_user_by_email(self, email: str) -> Optional[dict[str, str]]:
        clean_email = email.strip().lower()
        if self._supabase is not None:
            try:
                resp = (
                    self._supabase.table("app_users")
                    .select("*")
                    .eq("email", clean_email)
                    .limit(1)
                    .execute()
                )
                rows = resp.data or []
                if rows:
                    r = rows[0]
                    return {
                        "id": str(r["id"]),
                        "name": r["name"],
                        "email": r["email"],
                        "password_hash": r["password_hash"],
                        "created_at": str(r.get("created_at", "")),
                    }
                return None
            except Exception as e:
                self._handle_supabase_error("get_user_by_email", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            row = conn.execute(
                "SELECT * FROM app_users WHERE email = ? LIMIT 1",
                (clean_email,),
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "name": row["name"],
                "email": row["email"],
                "password_hash": row["password_hash"],
                "created_at": row["created_at"],
            }

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    # ------------------------------------------------------------------
    # Base Resume Operations
    # ------------------------------------------------------------------
    def save_base_resume(
        self,
        raw_text: str,
        structured_resume: StructuredResume,
        file_name: str = "resume.pdf",
        resume_id: str = "primary",
    ) -> None:
        payload_json = structured_resume.model_dump()
        now = self._now_iso()

        if self._supabase is not None:
            try:
                self._supabase.table("base_resumes").upsert(
                    {
                        "id": resume_id,
                        "file_name": file_name,
                        "raw_text": raw_text,
                        "structured_json": payload_json,
                        "updated_at": now,
                    }
                ).execute()
                return
            except Exception as e:
                self._handle_supabase_error("save_base_resume", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            conn.execute(
                """
                INSERT INTO base_resumes (id, file_name, raw_text, structured_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    file_name = excluded.file_name,
                    raw_text = excluded.raw_text,
                    structured_json = excluded.structured_json,
                    updated_at = excluded.updated_at
                """,
                (resume_id, file_name, raw_text, json.dumps(payload_json), now),
            )

    def get_base_resume(self, resume_id: str = "primary") -> Optional[dict[str, Any]]:
        """Return dict with keys: raw_text, structured_resume, file_name, updated_at."""
        if self._supabase is not None:
            try:
                resp = (
                    self._supabase.table("base_resumes")
                    .select("*")
                    .eq("id", resume_id)
                    .limit(1)
                    .execute()
                )
                rows = resp.data or []
                if not rows:
                    return None
                row = rows[0]
                s_data = row["structured_json"]
                if isinstance(s_data, str):
                    s_data = json.loads(s_data)
                return {
                    "file_name": row.get("file_name", "resume.pdf"),
                    "raw_text": row.get("raw_text", ""),
                    "structured_resume": StructuredResume.model_validate(s_data),
                    "updated_at": row.get("updated_at"),
                }
            except Exception as e:
                self._handle_supabase_error("get_base_resume", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            cur = conn.execute("SELECT * FROM base_resumes WHERE id = ?", (resume_id,))
            row = cur.fetchone()
            if not row:
                return None
            return {
                "file_name": row["file_name"],
                "raw_text": row["raw_text"],
                "structured_resume": StructuredResume.model_validate_json(row["structured_json"]),
                "updated_at": row["updated_at"],
            }

    # ------------------------------------------------------------------
    # Tracked Companies & Target Roles
    # ------------------------------------------------------------------
    def add_tracked_target(
        self,
        company_name: str,
        target_role: str,
        location: str = "India / Remote",
    ) -> TrackedTargetRecord:
        now = self._now_iso()
        record_id = str(uuid.uuid4())
        company_clean = company_name.strip()
        role_clean = target_role.strip()
        loc_clean = location.strip() or "India / Remote"

        if self._supabase is not None:
            try:
                resp = (
                    self._supabase.table("tracked_targets")
                    .insert(
                        {
                            "id": record_id,
                            "company_name": company_clean,
                            "target_role": role_clean,
                            "location": loc_clean,
                            "is_active": True,
                            "created_at": now,
                        }
                    )
                    .execute()
                )
                data = (resp.data or [{}])[0]
                return TrackedTargetRecord(
                    id=str(data.get("id", record_id)),
                    company_name=company_clean,
                    target_role=role_clean,
                    location=loc_clean,
                    is_active=True,
                    created_at=data.get("created_at", now),
                )
            except Exception as e:
                self._handle_supabase_error("add_tracked_target", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            conn.execute(
                """
                INSERT INTO tracked_targets (id, company_name, target_role, location, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (record_id, company_clean, role_clean, loc_clean, now),
            )
        return TrackedTargetRecord(
            id=record_id,
            company_name=company_clean,
            target_role=role_clean,
            location=loc_clean,
            is_active=True,
            created_at=now,
        )

    def list_tracked_targets(self, active_only: bool = False) -> list[TrackedTargetRecord]:
        if self._supabase is not None:
            try:
                query = self._supabase.table("tracked_targets").select("*").order("created_at", desc=True)
                if active_only:
                    query = query.eq("is_active", True)
                resp = query.execute()
                return [
                    TrackedTargetRecord(
                        id=str(r["id"]),
                        company_name=r["company_name"],
                        target_role=r["target_role"],
                        location=r.get("location", "India / Remote"),
                        is_active=bool(r.get("is_active", True)),
                        created_at=r.get("created_at"),
                    )
                    for r in (resp.data or [])
                ]
            except Exception as e:
                self._handle_supabase_error("list_tracked_targets", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            sql = "SELECT * FROM tracked_targets"
            if active_only:
                sql += " WHERE is_active = 1"
            sql += " ORDER BY created_at DESC"
            rows = conn.execute(sql).fetchall()
            return [
                TrackedTargetRecord(
                    id=r["id"],
                    company_name=r["company_name"],
                    target_role=r["target_role"],
                    location=r["location"],
                    is_active=bool(r["is_active"]),
                    created_at=r["created_at"],
                )
                for r in rows
            ]

    def toggle_tracked_target(self, target_id: str, is_active: bool) -> None:
        if self._supabase is not None:
            try:
                self._supabase.table("tracked_targets").update({"is_active": is_active}).eq("id", target_id).execute()
                return
            except Exception as e:
                self._handle_supabase_error("toggle_tracked_target", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            conn.execute(
                "UPDATE tracked_targets SET is_active = ? WHERE id = ?",
                (1 if is_active else 0, target_id),
            )

    def delete_tracked_target(self, target_id: str) -> None:
        if self._supabase is not None:
            try:
                self._supabase.table("tracked_targets").delete().eq("id", target_id).execute()
                return
            except Exception as e:
                self._handle_supabase_error("delete_tracked_target", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            conn.execute("DELETE FROM tracked_targets WHERE id = ?", (target_id,))

    # ------------------------------------------------------------------
    # Discovered Jobs & Alert Deduplication
    # ------------------------------------------------------------------
    def is_job_discovered(self, job_hash: str, official_url: Optional[str] = None) -> bool:
        norm_url = normalize_url(official_url) if official_url else None
        if self._supabase is not None:
            try:
                resp = (
                    self._supabase.table("discovered_jobs")
                    .select("id")
                    .eq("job_hash", job_hash)
                    .limit(1)
                    .execute()
                )
                if resp.data:
                    return True
                if norm_url:
                    resp_u = (
                        self._supabase.table("discovered_jobs")
                        .select("official_url")
                        .ilike("official_url", f"{norm_url}%")
                        .limit(1)
                        .execute()
                    )
                    return bool(resp_u.data)
                return False
            except Exception as e:
                self._handle_supabase_error("is_job_discovered", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            row = conn.execute(
                "SELECT id FROM discovered_jobs WHERE job_hash = ? LIMIT 1",
                (job_hash,),
            ).fetchone()
            if row is not None:
                return True
            if norm_url:
                rows = conn.execute("SELECT official_url FROM discovered_jobs").fetchall()
                return any(normalize_url(r["official_url"]) == norm_url for r in rows)
            return False

    def record_discovered_job(self, record: DiscoveredJobRecord) -> DiscoveredJobRecord:
        now = record.discovered_at or self._now_iso()
        record_id = record.id or str(uuid.uuid4())
        clean_url = normalize_url(record.official_url)

        if self._supabase is not None:
            try:
                self._supabase.table("discovered_jobs").upsert(
                    {
                        "id": record_id,
                        "job_hash": record.job_hash,
                        "company_name": record.company_name,
                        "job_title": record.job_title,
                        "official_url": clean_url,
                        "ats_platform": record.ats_platform,
                        "ats_score": float(record.ats_score),
                        "telegram_sent": bool(record.telegram_sent),
                        "discovered_at": now,
                    },
                    on_conflict="job_hash",
                ).execute()
                return record.model_copy(update={"id": record_id, "official_url": clean_url, "discovered_at": now})
            except Exception as e:
                self._handle_supabase_error("record_discovered_job", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            conn.execute(
                """
                INSERT INTO discovered_jobs (
                    id, job_hash, company_name, job_title, official_url,
                    ats_platform, ats_score, telegram_sent, discovered_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(job_hash) DO UPDATE SET
                    ats_score = excluded.ats_score,
                    telegram_sent = excluded.telegram_sent
                """,
                (
                    record_id,
                    record.job_hash,
                    record.company_name,
                    record.job_title,
                    clean_url,
                    record.ats_platform,
                    float(record.ats_score),
                    1 if record.telegram_sent else 0,
                    now,
                ),
            )
        return record.model_copy(update={"id": record_id, "official_url": clean_url, "discovered_at": now})

    def list_discovered_jobs(self, limit: int = 50) -> list[DiscoveredJobRecord]:
        if self._supabase is not None:
            try:
                resp = (
                    self._supabase.table("discovered_jobs")
                    .select("*")
                    .order("discovered_at", desc=True)
                    .limit(limit)
                    .execute()
                )
                return [
                    DiscoveredJobRecord(
                        id=str(r["id"]),
                        job_hash=r["job_hash"],
                        company_name=r["company_name"],
                        job_title=r["job_title"],
                        official_url=r["official_url"],
                        ats_platform=r.get("ats_platform", "Official Site"),
                        ats_score=float(r.get("ats_score", 0.0)),
                        telegram_sent=bool(r.get("telegram_sent", False)),
                        discovered_at=r.get("discovered_at"),
                    )
                    for r in (resp.data or [])
                ]
            except Exception as e:
                self._handle_supabase_error("list_discovered_jobs", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM discovered_jobs ORDER BY discovered_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [
                DiscoveredJobRecord(
                    id=r["id"],
                    job_hash=r["job_hash"],
                    company_name=r["company_name"],
                    job_title=r["job_title"],
                    official_url=r["official_url"],
                    ats_platform=r["ats_platform"],
                    ats_score=float(r["ats_score"]),
                    telegram_sent=bool(r["telegram_sent"]),
                    discovered_at=r["discovered_at"],
                )
                for r in rows
            ]

    def mark_telegram_sent(self, job_hash: str) -> None:
        if self._supabase is not None:
            try:
                self._supabase.table("discovered_jobs").update({"telegram_sent": True}).eq("job_hash", job_hash).execute()
                return
            except Exception as e:
                self._handle_supabase_error("mark_telegram_sent", e)

        self._ensure_sqlite_ready()
        with self._get_sqlite_conn() as conn:
            conn.execute(
                "UPDATE discovered_jobs SET telegram_sent = 1 WHERE job_hash = ?",
                (job_hash,),
            )
