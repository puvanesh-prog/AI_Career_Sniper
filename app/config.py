"""Centralized configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

# Load .env if present (no-op in cloud containers where env vars are injected)
load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Application settings sourced strictly from environment variables."""

    gemini_api_key: str
    gemini_model: str
    supabase_url: str
    supabase_key: str
    sqlite_db_path: str
    telegram_bot_token: str
    telegram_chat_id: str
    api_host: str
    api_port: int
    streamlit_port: int
    playwright_timeout_ms: int
    target_ats_score: float

    @property
    def has_supabase(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_key.strip())

    @property
    def has_gemini(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def has_telegram(self) -> bool:
        return bool(self.telegram_bot_token.strip() and self.telegram_chat_id.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings."""
    default_sqlite = str(Path("/tmp") / "career_sniper.db") if os.name != "nt" else str(
        Path(os.environ.get("TEMP", ".")) / "career_sniper.db"
    )
    return Settings(
        gemini_api_key=os.environ.get("GEMINI_API_KEY", "").strip(),
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        supabase_url=os.environ.get("SUPABASE_URL", "").strip(),
        supabase_key=os.environ.get("SUPABASE_KEY", "").strip(),
        sqlite_db_path=os.environ.get("SQLITE_DB_PATH", default_sqlite).strip(),
        telegram_bot_token=os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_id=os.environ.get("TELEGRAM_CHAT_ID", "").strip(),
        api_host=os.environ.get("API_HOST", "127.0.0.1").strip(),
        api_port=int(os.environ.get("API_PORT", "8000")),
        streamlit_port=int(os.environ.get("PORT", os.environ.get("STREAMLIT_PORT", "7860"))),
        playwright_timeout_ms=int(os.environ.get("PLAYWRIGHT_TIMEOUT_MS", "25000")),
        target_ats_score=float(os.environ.get("TARGET_ATS_SCORE", "95.0")),
    )
