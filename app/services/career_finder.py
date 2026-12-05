"""Official Career Page Finder using DuckDuckGo ATS dorking + Gemini 2.5 Flash verification."""

from __future__ import annotations

import logging
import re
from typing import Any
from urllib.parse import urlparse

from app.models.schemas import CareerPortalMatch, PortalInputParsed
from app.services.llm_client import GeminiConfigError, generate_structured

logger = logging.getLogger(__name__)

# Approved major ATS & Indian enterprise career portals
ATS_DOMAINS: tuple[str, ...] = (
    "greenhouse.io",
    "lever.co",
    "myworkdayjobs.com",
    "ashbyhq.com",
    "smartrecruiters.com",
    "keka.com",
    "darwinbox.in",
)

AGGREGATOR_DOMAINS: tuple[str, ...] = (
    "linkedin.com",
    "naukri.com",
    "indeed.com",
    "glassdoor.com",
    "glassdoor.co.in",
    "foundit.in",
    "monster.com",
    "shine.com",
    "instahyre.com",
    "internshala.com",
    "ziprecruiter.com",
    "simplyhired.com",
    "ambitionbox.com",
)


def _get_ddgs_client():
    try:
        from ddgs import DDGS  # type: ignore
        return DDGS()
    except ImportError:
        from duckduckgo_search import DDGS
        return DDGS()


def detect_ats_platform(url: str) -> str:
    """Identify the ATS provider or official portal label from a URL."""
    host = urlparse(url).netloc.lower()
    mapping = {
        "greenhouse.io": "Greenhouse",
        "lever.co": "Lever",
        "myworkdayjobs.com": "Workday",
        "ashbyhq.com": "Ashby",
        "smartrecruiters.com": "SmartRecruiters",
        "keka.com": "Keka",
        "darwinbox.in": "Darwinbox",
    }
    for domain, label in mapping.items():
        if domain in host:
            return label
    return "Official Career Site"


def is_aggregator_url(url: str) -> bool:
    """Return True if URL belongs to a crowded 3rd-party job aggregator."""
    host = urlparse(url).netloc.lower()
    return any(agg in host for agg in AGGREGATOR_DOMAINS)


def extract_company_and_role_from_input(
    raw_input: str,
    scraped_page_snippet: str = "",
) -> PortalInputParsed:
    """Extract Company Name and Job Title from a 3rd-party job URL or 'Company + Role' text."""
    cleaned = raw_input.strip()

    # Fast regex hints for LinkedIn/Naukri slugs if Gemini is unavailable or as prompt context
    slug_hint = cleaned
    if cleaned.startswith("http"):
        parsed = urlparse(cleaned)
        slug_hint = f"URL Host: {parsed.netloc} | Path: {parsed.path}"

    prompt = (
        "Extract the hiring company_name, job_title, and optional location from this job input.\n"
        f"Input: {cleaned}\n"
        f"URL/Slug Hint: {slug_hint}\n"
    )
    if scraped_page_snippet:
        prompt += f"Page Snippet:\n{scraped_page_snippet[:3500]}\n"

    try:
        return generate_structured(
            prompt=prompt,
            response_schema=PortalInputParsed,
            system_instruction=(
                "Extract the exact hiring company name and job title. "
                "Do not output 'LinkedIn' or 'Naukri' as the company name."
            ),
            temperature=0.1,
        )
    except GeminiConfigError:
        return _heuristic_parse_input(cleaned)
    except Exception:
        return _heuristic_parse_input(cleaned)


def _heuristic_parse_input(raw_input: str) -> PortalInputParsed:
    """Fallback heuristic extractor for 'Company - Role' or URL slugs."""
    if raw_input.startswith("http"):
        path = urlparse(raw_input).path.strip("/").replace("-", " ")
        tokens = [t for t in path.split("/") if t and not t.isdigit()]
        title = tokens[-1][:80] if tokens else "Software / Data Role"
        return PortalInputParsed(company_name="Target Company", job_title=title)

    for sep in (" - ", " | ", " at ", ", "):
        if sep in raw_input:
            parts = [p.strip() for p in raw_input.split(sep, 1)]
            if sep == " at ":
                return PortalInputParsed(company_name=parts[1], job_title=parts[0])
            return PortalInputParsed(company_name=parts[0], job_title=parts[1])

    words = raw_input.split()
    if len(words) >= 2:
        return PortalInputParsed(company_name=words[0], job_title=" ".join(words[1:]))
    return PortalInputParsed(company_name=raw_input, job_title="Data Scientist")


def search_ats_portals(
    company_name: str,
    job_title: str,
    location: str = "",
    max_results_per_query: int = 6,
) -> list[dict[str, str]]:
    """Run targeted DuckDuckGo ATS dorking queries with zero API keys."""
    ats_site_clause = " OR ".join(f"site:{d}" for d in ATS_DOMAINS)
    loc_clause = f' "{location}"' if location and "remote" not in location.lower() else ""

    queries = [
        f'"{company_name}" "{job_title}"{loc_clause} ({ats_site_clause})',
        f'"{company_name}" "{job_title}" careers OR jobs -site:linkedin.com -site:naukri.com -site:indeed.com -site:glassdoor.com',
        f'site:careers.{re.sub(r"[^a-z0-9]", "", company_name.lower())}.com "{job_title}"',
    ]

    seen_urls: set[str] = set()
    candidates: list[dict[str, str]] = []

    try:
        ddgs = _get_ddgs_client()
        for query in queries:
            try:
                results = ddgs.text(query, max_results=max_results_per_query)
            except Exception as exc:
                logger.warning("DDGS query failed (%s): %s", query, exc)
                continue

            for item in results or []:
                href = (item.get("href") or item.get("link") or "").strip()
                if not href or href in seen_urls or is_aggregator_url(href):
                    continue
                seen_urls.add(href)
                candidates.append(
                    {
                        "url": href,
                        "title": (item.get("title") or "").strip(),
                        "snippet": (item.get("body") or item.get("snippet") or "").strip(),
                        "ats_hint": detect_ats_platform(href),
                    }
                )
    except Exception as exc:
        logger.warning("DuckDuckGo search client error: %s", exc)

    return candidates


def find_official_career_portal(
    company_name: str,
    job_title: str,
    location: str = "",
) -> tuple[CareerPortalMatch | None, list[dict[str, str]]]:
    """Find and Gemini-verify the direct official company career portal URL."""
    candidates = search_ats_portals(company_name, job_title, location=location)
    if not candidates:
        return None, []

    formatted_candidates = "\n".join(
        f"[{idx + 1}] URL: {c['url']} | ATS: {c['ats_hint']} | Title: {c['title']} | Snippet: {c['snippet'][:220]}"
        for idx, c in enumerate(candidates[:15])
    )

    prompt = (
        f"Target Company: {company_name}\n"
        f"Target Role: {job_title}\n"
        f"Target Location: {location or 'Any'}\n\n"
        "Select the single BEST direct official company career portal or official ATS posting URL "
        "from the candidates below. NEVER pick a 3rd-party aggregator.\n\n"
        f"Candidates:\n{formatted_candidates}"
    )

    try:
        match = generate_structured(
            prompt=prompt,
            response_schema=CareerPortalMatch,
            system_instruction=(
                "You are a career portal verification engine. Pick the exact direct ATS or official "
                "company career posting matching the company and role. Prefer specific job posting URLs "
                "over generic homepage URLs."
            ),
            temperature=0.1,
        )
        if is_aggregator_url(match.official_url):
            match.is_direct_official_portal = False
        return match, candidates
    except GeminiConfigError:
        # Deterministic fallback when no Gemini key is present
        best = candidates[0]
        return (
            CareerPortalMatch(
                official_url=best["url"],
                ats_platform=best["ats_hint"],
                company_name=company_name,
                job_title=job_title,
                confidence_score=0.65,
                is_direct_official_portal=not is_aggregator_url(best["url"]),
                reasoning="Selected top non-aggregator ATS search result (Gemini verification skipped: no API key).",
            ),
            candidates,
        )
    except Exception as exc:
        logger.warning("Gemini portal verification failed: %s", exc)
        best = candidates[0]
        return (
            CareerPortalMatch(
                official_url=best["url"],
                ats_platform=best["ats_hint"],
                company_name=company_name,
                job_title=job_title,
                confidence_score=0.6,
                is_direct_official_portal=not is_aggregator_url(best["url"]),
                reasoning=f"Fallback selection from ATS search results ({exc}).",
            ),
            candidates,
        )
