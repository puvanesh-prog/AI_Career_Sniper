"""Telegram Bot API notifier for instant job alerts and tailored ATS resume delivery."""

from __future__ import annotations

import logging
import re
from typing import Optional

import requests

from app.config import get_settings

logger = logging.getLogger(__name__)


def _sanitize_filename(text: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9._-]+", "_", text.strip())
    return clean.strip("_") or "Tailored_Resume"


def send_telegram_job_alert(
    company_name: str,
    job_title: str,
    official_url: str,
    ats_platform: str,
    ats_score: float,
    pdf_bytes: Optional[bytes] = None,
    bot_token: Optional[str] = None,
    chat_id: Optional[str] = None,
) -> tuple[bool, str]:
    """
    Send a Telegram message + optional tailored PDF resume via Bot API.
    Returns (success, status_detail).
    """
    settings = get_settings()
    token = (bot_token or settings.telegram_bot_token).strip()
    cid = (chat_id or settings.telegram_chat_id).strip()

    if not token or not cid:
        return False, "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not configured."

    base_url = f"https://api.telegram.org/bot{token}"
    message_text = (
        f"🎯 *New Official Job Match Detected!*\n\n"
        f"🏢 *Company:* {company_name}\n"
        f"💼 *Role:* {job_title}\n"
        f"🌐 *ATS Platform:* {ats_platform}\n"
        f"📊 *Tailored ATS Score:* {ats_score:.1f}%\n\n"
        f"🔗 *Direct Official Apply Link:*\n{official_url}"
    )

    try:
        msg_resp = requests.post(
            f"{base_url}/sendMessage",
            json={
                "chat_id": cid,
                "text": message_text,
                "parse_mode": "Markdown",
                "disable_web_page_preview": False,
            },
            timeout=20,
        )
        if not msg_resp.ok:
            return False, f"sendMessage failed ({msg_resp.status_code}): {msg_resp.text}"

        if pdf_bytes:
            file_name = f"{_sanitize_filename(company_name)}_{_sanitize_filename(job_title)}_ATS.pdf"
            doc_resp = requests.post(
                f"{base_url}/sendDocument",
                data={
                    "chat_id": cid,
                    "caption": f"📄 Tailored ATS Resume ({ats_score:.1f}%) — {company_name} | {job_title}",
                },
                files={"document": (file_name, pdf_bytes, "application/pdf")},
                timeout=30,
            )
            if not doc_resp.ok:
                return False, f"Message sent, but sendDocument failed ({doc_resp.status_code}): {doc_resp.text}"

        return True, "Telegram alert and tailored PDF sent successfully."
    except Exception as exc:
        logger.error("Telegram notification error: %s", exc)
        return False, str(exc)
