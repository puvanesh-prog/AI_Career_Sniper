"""Live Job Description scraper using Playwright (Headless Chromium) + BeautifulSoup4."""

from __future__ import annotations

import logging
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

import requests
from bs4 import BeautifulSoup

from app.config import get_settings

logger = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


@dataclass
class ScrapeResult:
    url: str
    title: str
    text: str
    method: str
    success: bool
    error: str | None = None


def _clean_html_to_text(html: str) -> tuple[str, str]:
    """Strip nav/scripts/footers with BeautifulSoup and return (page_title, clean_jd_text)."""
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""

    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav", "aside", "iframe"]):
        tag.decompose()

    # Prefer semantic main/article/job-description containers when substantial
    main_candidates = soup.select(
        "main, article, [role='main'], .job-description, #job-description, "
        "[data-automation-id='jobPostingDescription'], .posting-page, .content"
    )
    chosen_node = None
    best_len = 0
    for node in main_candidates:
        txt = node.get_text(separator="\n", strip=True)
        if len(txt) > best_len:
            best_len = len(txt)
            chosen_node = node

    target = chosen_node if (chosen_node is not None and best_len >= 300) else (soup.body or soup)
    lines = [line.strip() for line in target.get_text(separator="\n").splitlines()]
    non_empty = [ln for ln in lines if ln]
    cleaned = "\n".join(non_empty)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return title, cleaned.strip()


@lru_cache(maxsize=1)
def _ensure_playwright_chromium() -> bool:
    """Install Chromium once at runtime on Docker-free hosts (e.g., Streamlit Community Cloud)."""
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            exe = p.chromium.executable_path
            if exe and __import__("pathlib").Path(exe).exists():
                return True
    except Exception:
        pass

    try:
        logger.info("Chromium binary not cached; installing Playwright Chromium once...")
        subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=180,
        )
        return True
    except Exception as exc:
        logger.warning("Auto-install of Playwright Chromium skipped/failed: %s", exc)
        return False


def _scrape_with_playwright_sync(url: str, timeout_ms: int) -> tuple[str, str]:
    """Run headless Chromium in an isolated worker thread to avoid asyncio loop clashes."""
    _ensure_playwright_chromium()
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        try:
            context = browser.new_context(
                user_agent=_USER_AGENT,
                viewport={"width": 1280, "height": 900},
            )
            page = context.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            # Wait briefly for JS-rendered ATS frameworks (Workday, Ashby, Greenhouse, React)
            try:
                page.wait_for_load_state("networkidle", timeout=min(timeout_ms, 8000))
            except Exception:
                page.wait_for_timeout(2000)

            html = page.content()
            return _clean_html_to_text(html)
        finally:
            browser.close()


def _scrape_with_requests(url: str, timeout_s: int = 15) -> tuple[str, str]:
    """Lightweight HTTP fallback when Playwright binary is missing or times out."""
    resp = requests.get(
        url,
        headers={"User-Agent": _USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
        timeout=timeout_s,
    )
    resp.raise_for_status()
    return _clean_html_to_text(resp.text)


def scrape_job_description(url: str, raw_fallback_text: str = "") -> ScrapeResult:
    """
    Scrape a live career portal URL via Playwright + BS4.
    Falls back cleanly to requests+BS4, and finally to raw_fallback_text if provided.
    """
    settings = get_settings()
    if not url or not url.strip().startswith("http"):
        if raw_fallback_text.strip():
            return ScrapeResult(
                url=url,
                title="Pasted Job Description",
                text=raw_fallback_text.strip(),
                method="manual_fallback",
                success=True,
            )
        return ScrapeResult(
            url=url,
            title="",
            text="",
            method="none",
            success=False,
            error="Invalid URL and no fallback JD text provided.",
        )

    # Execute Playwright inside a fresh thread so Streamlit/FastAPI event loops never conflict
    pw_error: str | None = None
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_scrape_with_playwright_sync, url.strip(), settings.playwright_timeout_ms)
            title, text = future.result(timeout=(settings.playwright_timeout_ms / 1000.0) + 12)
        if len(text) >= 180:
            return ScrapeResult(url=url, title=title, text=text, method="playwright", success=True)
        pw_error = "Playwright extracted insufficient text (<180 chars)."
    except Exception as exc:
        pw_error = str(exc)
        logger.warning("Playwright scrape failed for %s: %s", url, exc)

    # HTTP + BS4 fallback
    try:
        title, text = _scrape_with_requests(url.strip())
        if len(text) >= 180:
            return ScrapeResult(url=url, title=title, text=text, method="requests_bs4", success=True)
    except Exception as req_exc:
        logger.warning("Requests fallback failed for %s: %s", url, req_exc)
        pw_error = f"{pw_error} | HTTP fallback: {req_exc}"

    if raw_fallback_text.strip():
        return ScrapeResult(
            url=url,
            title="Pasted Job Description",
            text=raw_fallback_text.strip(),
            method="manual_fallback",
            success=True,
            error=pw_error,
        )

    return ScrapeResult(
        url=url,
        title="",
        text="",
        method="failed",
        success=False,
        error=pw_error or "Could not extract job description from URL.",
    )
