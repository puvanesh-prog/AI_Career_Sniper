"""3rd-Party Job Link (LinkedIn/Naukri/Indeed) to Official Career Portal Bridge."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import unquote, urlparse

import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from app.models.schemas import (
    ExtractedJobIdentity,
    OfficialPortalCandidate,
    OfficialPortalMatch,
)
from app.services.career_finder import (
    AGGREGATOR_DOMAINS,
    ATS_DOMAINS,
    _get_ddgs_client,
    detect_ats_platform,
)
from app.services.llm_client import GeminiConfigError, generate_structured
from app.services.scraper import scrape_job_description

logger = logging.getLogger(__name__)

_BRIDGE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

BRIDGE_EXCLUDED_AGGREGATORS: tuple[str, ...] = tuple(
    set(AGGREGATOR_DOMAINS)
    | {
        "jooble.org",
        "wellfound.com",
        "angel.co",
        "timesjobs.com",
        "freshersworld.com",
        "hirist.tech",
        "cutshort.io",
        "glassdoor.co.uk",
        "indeed.co.in",
    }
)

_AUTH_WALL_MARKERS = (
    "authwall",
    "sign in to linkedin",
    "join linkedin",
    "security check",
    "verify you are human",
    "captcha",
    "session_redirect",
)


@dataclass
class PublicMetadataResult:
    url: str
    status_code: int
    auth_walled: bool
    title: str
    og_title: str
    og_description: str
    json_ld_text: str
    body_snippet: str
    slug_company: str
    slug_role: str
    slug_job_id: str


class _PortalRankSchema(BaseModel):
    best_official_url: str = Field(..., description="Exact best official job application URL from candidates")
    fallback_careers_url: Optional[str] = Field(
        default=None,
        description="Official company careers search page fallback URL",
    )
    platform_badge: str = Field(
        default="Official Career Site",
        description="Badge such as Official Career Site, Workday ATS, Greenhouse ATS, Lever ATS, Ashby ATS",
    )
    confidence_score: float = Field(..., ge=0.0, le=100.0, description="Ranking confidence percentage 0-100")
    reasoning: str = Field(..., description="Short explanation why this is the best official portal match")


def is_bridge_aggregator(url: str) -> bool:
    """Return True if URL belongs to any known 3rd-party job board or aggregator."""
    host = urlparse(url).netloc.lower()
    return any(agg in host for agg in BRIDGE_EXCLUDED_AGGREGATORS)


def format_platform_badge(url: str) -> str:
    """Map an official URL to a clean UI badge label."""
    ats = detect_ats_platform(url)
    if ats == "Official Career Site":
        return ats
    return f"{ats} ATS"


def parse_third_party_url_slug(url: str) -> tuple[str, str, str]:
    """
    Deterministically extract (company_name, job_title, job_id) from 3rd-party URL slugs.
    Crucial when LinkedIn returns HTTP 999 or an auth wall.
    Example:
      https://www.linkedin.com/jobs/view/junior-data-scientist-at-google-4123456789
      -> ('Google', 'Junior Data Scientist', '')
    """
    if not url or not url.strip().startswith("http"):
        return "", "", ""

    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    path = unquote(parsed.path).strip("/")

    company = ""
    role = ""
    req_id = ""

    # LinkedIn slug: jobs/view/<role-words>-at-<company-words>-<numeric_id>
    if "linkedin.com" in host:
        segments = [s for s in path.split("/") if s]
        slug = ""
        if "view" in segments:
            idx = segments.index("view")
            if idx + 1 < len(segments):
                slug = segments[idx + 1]
        elif segments:
            slug = segments[-1]

        if slug:
            # Strip trailing numeric LinkedIn job ID (keep 6-12 digit code only as slug hint, not company req_id unless needed)
            slug_no_id = re.sub(r"-?\d{6,}$", "", slug).strip("-")
            if "-at-" in slug_no_id:
                role_part, comp_part = slug_no_id.split("-at-", 1)
                role = " ".join(w.capitalize() for w in role_part.split("-") if w)
                company = " ".join(w.capitalize() for w in comp_part.split("-") if w)
            elif slug_no_id:
                role = " ".join(w.capitalize() for w in slug_no_id.split("-") if w)
        return company, role, req_id

    # Naukri slug: job-listings-<role>-<company>-<city>-<exp>-<id>
    if "naukri.com" in host:
        slug = path.split("/")[-1]
        slug = re.sub(r"^job-listings-", "", slug, flags=re.I)
        slug = re.sub(r"-\d+-to-\d+-years.*$", "", slug, flags=re.I)
        slug = re.sub(r"-\d{8,}$", "", slug)
        words = [w for w in slug.split("-") if w]
        if words:
            role = " ".join(w.capitalize() for w in words[:4])
        return company, role, req_id

    # Generic slug fallback
    last_seg = re.sub(r"-\d{5,}$", "", path.split("/")[-1]) if path else ""
    if last_seg and not last_seg.isdigit():
        role = " ".join(w.capitalize() for w in re.split(r"[-_]+", last_seg) if w)[:80]
    return company, role, req_id


def _extract_json_ld_job_posting(soup: BeautifulSoup) -> tuple[str, dict[str, Any]]:
    """Parse schema.org JobPosting JSON-LD if embedded in the public page."""
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = (script.string or script.get_text() or "").strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except Exception:
            continue

        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("@type") == "JobPosting" or "JobPosting" in str(item.get("@type", "")):
                org = item.get("hiringOrganization") or {}
                org_name = org.get("name", "") if isinstance(org, dict) else str(org)
                loc_obj = item.get("jobLocation") or {}
                loc_str = ""
                if isinstance(loc_obj, dict):
                    addr = loc_obj.get("address") or {}
                    if isinstance(addr, dict):
                        loc_str = ", ".join(
                            str(addr.get(k))
                            for k in ("addressLocality", "addressRegion", "addressCountry")
                            if addr.get(k)
                        )
                ident = item.get("identifier") or {}
                job_id = ident.get("value", "") if isinstance(ident, dict) else ""
                desc_html = str(item.get("description", ""))
                desc_clean = BeautifulSoup(desc_html, "html.parser").get_text(" ", strip=True) if desc_html else ""
                summary = (
                    f"JSON-LD JobPosting | Title: {item.get('title', '')} | "
                    f"Company: {org_name} | Location: {loc_str} | JobID: {job_id}\n"
                    f"Description: {desc_clean[:3500]}"
                )
                return summary, {
                    "title": str(item.get("title", "")),
                    "company": str(org_name),
                    "location": loc_str,
                    "job_id": str(job_id),
                    "description": desc_clean,
                }
    return "", {}


def fetch_public_job_metadata(raw_url: str) -> PublicMetadataResult:
    """
    Fetch public HTML metadata (og:title, og:description, JSON-LD JobPosting, visible text)
    with explicit LinkedIn HTTP 999 / auth-wall detection and URL-slug extraction.
    """
    slug_company, slug_role, slug_job_id = parse_third_party_url_slug(raw_url)
    if not raw_url or not raw_url.strip().startswith("http"):
        return PublicMetadataResult(
            url=raw_url,
            status_code=0,
            auth_walled=False,
            title="",
            og_title="",
            og_description="",
            json_ld_text="",
            body_snippet="",
            slug_company=slug_company,
            slug_role=slug_role,
            slug_job_id=slug_job_id,
        )

    url = raw_url.strip()
    status_code = 0
    auth_walled = False
    title = ""
    og_title = ""
    og_description = ""
    json_ld_text = ""
    body_snippet = ""

    try:
        resp = requests.get(url, headers=_BRIDGE_HEADERS, timeout=10, allow_redirects=True)
        status_code = resp.status_code
        final_url = resp.url.lower()
        html_text = resp.text or ""

        if status_code in (999, 401, 403, 429) or any(m in final_url for m in ("authwall", "login", "checkpoint")):
            auth_walled = True

        if html_text:
            soup = BeautifulSoup(html_text, "html.parser")
            title = soup.title.string.strip() if soup.title and soup.title.string else ""
            if any(marker in title.lower() for marker in _AUTH_WALL_MARKERS):
                auth_walled = True

            og_t = soup.find("meta", attrs={"property": "og:title"})
            og_d = soup.find("meta", attrs={"property": "og:description"}) or soup.find(
                "meta", attrs={"name": "description"}
            )
            og_title = str(og_t.get("content", "")).strip() if og_t else ""
            og_description = str(og_d.get("content", "")).strip() if og_d else ""
            json_ld_text, _ = _extract_json_ld_job_posting(soup)

            if not auth_walled:
                for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
                    tag.decompose()
                body_snippet = " ".join(soup.get_text(" ", strip=True).split())[:3500]
                if any(marker in body_snippet.lower()[:600] for marker in _AUTH_WALL_MARKERS) and len(body_snippet) < 1200:
                    auth_walled = True
    except Exception as exc:
        logger.warning("Metadata fetch failed for %s: %s", url, exc)

    # Try Playwright fallback ONLY if not already flagged as a LinkedIn/login auth wall and body is thin
    if not auth_walled and not json_ld_text and len(body_snippet) < 250:
        scraped = scrape_job_description(url)
        if scraped.success:
            if any(marker in scraped.text.lower()[:500] for marker in _AUTH_WALL_MARKERS):
                auth_walled = True
            else:
                title = title or scraped.title
                body_snippet = scraped.text[:3500]

    return PublicMetadataResult(
        url=url,
        status_code=status_code,
        auth_walled=auth_walled,
        title=title,
        og_title=og_title,
        og_description=og_description,
        json_ld_text=json_ld_text,
        body_snippet=body_snippet,
        slug_company=slug_company,
        slug_role=slug_role,
        slug_job_id=slug_job_id,
    )


def extract_3rd_party_metadata(
    raw_input: str,
    pasted_text: str = "",
    manual_company: str = "",
    manual_role: str = "",
    manual_location: str = "",
    manual_job_id: str = "",
) -> tuple[ExtractedJobIdentity, PublicMetadataResult]:
    """
    Step 1: Extract structured Company, Role, Job ID, Location, and Official Domain Guess
    from a 3rd-party job URL and/or pasted job text.
    """
    cleaned = raw_input.strip()
    is_url = cleaned.startswith("http")
    meta = fetch_public_job_metadata(cleaned) if is_url else fetch_public_job_metadata("")

    # Combine all available signals
    combined_text = pasted_text.strip() or ("" if is_url else cleaned)
    prompt_parts = [
        f"Raw Input: {cleaned}",
        f"URL Slug Parsed -> Company: '{meta.slug_company}', Role: '{meta.slug_role}'",
        f"HTTP Status: {meta.status_code} | Auth Walled: {meta.auth_walled}",
    ]
    if meta.title:
        prompt_parts.append(f"HTML Title: {meta.title}")
    if meta.og_title:
        prompt_parts.append(f"OG Title: {meta.og_title}")
    if meta.og_description:
        prompt_parts.append(f"OG Description: {meta.og_description}")
    if meta.json_ld_text:
        prompt_parts.append(meta.json_ld_text[:3500])
    if meta.body_snippet and not meta.auth_walled:
        prompt_parts.append(f"Page Text:\n{meta.body_snippet[:3500]}")
    if combined_text:
        prompt_parts.append(f"User Pasted Job Text:\n{combined_text[:4500]}")
    if manual_company or manual_role or manual_location or manual_job_id:
        prompt_parts.append(
            f"User Provided Overrides -> Company: '{manual_company}', Role: '{manual_role}', "
            f"Location: '{manual_location}', Job ID: '{manual_job_id}'"
        )

    prompt = "\n".join(prompt_parts)
    try:
        identity = generate_structured(
            prompt=prompt,
            response_schema=ExtractedJobIdentity,
            system_instruction=(
                "Extract the exact hiring company_name, normalized job_title, optional requisition job_id "
                "(like JR-10492 or R-12345 if present in JD, NOT a LinkedIn URL numeric ID), location, "
                "and official_career_domain_guess (e.g. 'careers.google.com' or 'boards.greenhouse.io/razorpay'). "
                "NEVER return 'LinkedIn', 'Naukri', or 'Indeed' as company_name."
            ),
            temperature=0.1,
        )
    except (GeminiConfigError, Exception):
        identity = _heuristic_extract_identity(
            cleaned=cleaned,
            meta=meta,
            pasted_text=combined_text,
            manual_company=manual_company,
            manual_role=manual_role,
            manual_location=manual_location,
            manual_job_id=manual_job_id,
        )

    # Respect explicit manual overrides if provided by user
    if manual_company.strip():
        identity.company_name = manual_company.strip()
    if manual_role.strip():
        identity.job_title = manual_role.strip()
    if manual_location.strip():
        identity.location = manual_location.strip()
    if manual_job_id.strip():
        identity.job_id = manual_job_id.strip()

    if meta.auth_walled and (meta.slug_company or meta.slug_role) and not combined_text:
        identity.extraction_source = "linkedin_url_slug"
    elif combined_text:
        identity.extraction_source = "pasted_text"
    elif meta.json_ld_text or meta.og_title:
        identity.extraction_source = "html_metadata"

    return identity, meta


def _heuristic_extract_identity(
    cleaned: str,
    meta: PublicMetadataResult,
    pasted_text: str,
    manual_company: str,
    manual_role: str,
    manual_location: str,
    manual_job_id: str,
) -> ExtractedJobIdentity:
    """Deterministic identity extractor when Gemini API key is unavailable."""
    comp = manual_company.strip() or meta.slug_company
    role = manual_role.strip() or meta.slug_role
    loc = manual_location.strip() or None
    req_id = manual_job_id.strip() or None

    # Check og:title patterns like "Data Scientist - Google | LinkedIn" or "Google hiring Data Scientist in Bengaluru"
    title_src = meta.og_title or meta.title
    if title_src and not any(m in title_src.lower() for m in _AUTH_WALL_MARKERS):
        hiring_match = re.search(r"^(.*?)\s+hiring\s+(.*?)(?:\s+in\s+(.*?))?(?:\s*\||\s*$)", title_src, re.I)
        if hiring_match:
            comp = comp or hiring_match.group(1).strip()
            role = role or hiring_match.group(2).strip()
            if not loc and hiring_match.group(3):
                loc = hiring_match.group(3).strip()

    if not comp and pasted_text:
        for line in pasted_text.splitlines()[:6]:
            if "company:" in line.lower():
                comp = line.split(":", 1)[1].strip()
                break

    if not role and pasted_text:
        first_line = next((ln.strip() for ln in pasted_text.splitlines() if ln.strip()), "")
        role = first_line[:80]

    # Look for requisition IDs like JR-10492, REQ-1234, R-23456
    if not req_id:
        id_match = re.search(r"\b(?:JR|REQ|R|JOB)-?\d{3,8}\b", f"{title_src} {pasted_text}", re.I)
        if id_match:
            req_id = id_match.group(0).upper()

    slug_clean = re.sub(r"[^a-z0-9]", "", (comp or "").lower())
    domain_guess = f"careers.{slug_clean}.com" if slug_clean else None

    return ExtractedJobIdentity(
        company_name=comp or "Target Company",
        job_title=role or "Target Role",
        job_id=req_id,
        location=loc,
        official_career_domain_guess=domain_guess,
        extraction_source="linkedin_url_slug" if meta.auth_walled else "heuristic",
    )


def dork_official_portals(
    identity: ExtractedJobIdentity,
    max_results_per_query: int = 6,
) -> list[OfficialPortalCandidate]:
    """
    Step 2: Multi-query DuckDuckGo dorking targeting direct company career pages,
    official ATS boards, and optional Job Requisition ID matches.
    """
    company = identity.company_name.strip()
    role = identity.job_title.strip()
    location = (identity.location or "").strip()
    loc_token = f'"{location}"' if location and "remote" not in location.lower() else ""

    ats_clause = " OR ".join(f"site:{d}" for d in ATS_DOMAINS)

    queries: list[str] = [
        # Query 1: Direct Official Career Site
        (
            f'"{company}" "{role}" {loc_token} (site:careers.* OR inurl:careers OR inurl:jobs) '
            "-site:linkedin.com -site:naukri.com -site:indeed.com -site:glassdoor.com"
        ).strip(),
        # Query 2: Direct ATS Boards
        f'"{company}" "{role}" ({ats_clause})',
    ]

    # Query 3: Job ID Exact Match (if present)
    if identity.job_id and identity.job_id.strip():
        queries.append(
            f'"{company}" "{identity.job_id.strip()}" -site:linkedin.com -site:naukri.com -site:indeed.com'
        )

    # Optional Domain Guess boost
    if identity.official_career_domain_guess and "." in identity.official_career_domain_guess:
        guess_host = identity.official_career_domain_guess.strip().split("/")[0]
        if not is_bridge_aggregator(f"https://{guess_host}"):
            queries.append(f'site:{guess_host} "{role}"')

    seen_urls: set[str] = set()
    candidates: list[OfficialPortalCandidate] = []

    try:
        ddgs = _get_ddgs_client()
        for q in queries:
            try:
                results = ddgs.text(q, max_results=max_results_per_query)
            except Exception as exc:
                logger.warning("Bridge DDGS query failed (%s): %s", q, exc)
                continue

            for item in results or []:
                href = (item.get("href") or item.get("link") or "").strip()
                if not href or href in seen_urls or is_bridge_aggregator(href):
                    continue
                seen_urls.add(href)
                candidates.append(
                    OfficialPortalCandidate(
                        url=href,
                        title=(item.get("title") or "").strip(),
                        platform=format_platform_badge(href),
                        snippet=(item.get("body") or item.get("snippet") or "").strip(),
                    )
                )
    except Exception as exc:
        logger.warning("Bridge DuckDuckGo client error: %s", exc)

    return candidates


def rank_official_portals(
    identity: ExtractedJobIdentity,
    candidates: list[OfficialPortalCandidate],
) -> OfficialPortalMatch | None:
    """
    Step 3: Use Gemini 2.5 Flash to score & rank the top official career portal candidates,
    returning best exact apply link + fallback careers search URL + confidence %.
    """
    if not candidates:
        return None

    top_candidates = candidates[:8]
    formatted = "\n".join(
        f"[{i + 1}] URL: {c.url} | Platform: {c.platform} | Title: {c.title} | Snippet: {c.snippet[:220]}"
        for i, c in enumerate(top_candidates[:5])
    )
    if len(top_candidates) > 5:
        formatted += "\n" + "\n".join(
            f"[{i + 6}] URL: {c.url} | Platform: {c.platform} | Title: {c.title}"
            for i, c in enumerate(top_candidates[5:])
        )

    prompt = (
        f"Company: {identity.company_name}\n"
        f"Role: {identity.job_title}\n"
        f"Job ID: {identity.job_id or 'N/A'}\n"
        f"Location: {identity.location or 'Any'}\n"
        f"Expected Domain Guess: {identity.official_career_domain_guess or 'Unknown'}\n\n"
        "Rank the candidates below and select:\n"
        "1. best_official_url: The single best direct official job posting / apply URL.\n"
        "2. fallback_careers_url: An official company careers search/list page URL (if present in candidates).\n"
        "3. platform_badge: Exact badge (e.g. 'Official Career Site', 'Workday ATS', 'Greenhouse ATS').\n"
        "4. confidence_score: 0 to 100 percentage.\n"
        "NEVER select any aggregator domain.\n\n"
        f"Candidates:\n{formatted}"
    )

    try:
        ranked = generate_structured(
            prompt=prompt,
            response_schema=_PortalRankSchema,
            system_instruction=(
                "You verify direct official employer career portals. Prefer exact role posting URLs on "
                "official company domains or ATS boards (Greenhouse, Lever, Workday, Ashby, SmartRecruiters, "
                "Keka, Darwinbox) over generic homepages."
            ),
            temperature=0.1,
        )
        best_url = ranked.best_official_url.strip()
        if is_bridge_aggregator(best_url):
            best_url = top_candidates[0].url

        fallback_url = ranked.fallback_careers_url.strip() if ranked.fallback_careers_url else None
        if fallback_url and is_bridge_aggregator(fallback_url):
            fallback_url = None

        return OfficialPortalMatch(
            best_official_url=best_url,
            fallback_careers_url=fallback_url,
            company_name=identity.company_name,
            job_title=identity.job_title,
            job_id=identity.job_id,
            location=identity.location,
            platform_badge=ranked.platform_badge or format_platform_badge(best_url),
            confidence_score=round(float(ranked.confidence_score), 1),
            reasoning=ranked.reasoning,
            is_direct_official_portal=not is_bridge_aggregator(best_url),
            ranked_candidates=top_candidates[:5],
        )
    except (GeminiConfigError, Exception) as exc:
        # Deterministic ranking fallback: prefer ATS/job-specific paths over generic root pages
        sorted_cands = sorted(
            top_candidates,
            key=lambda c: (
                0 if "ATS" in c.platform else 1,
                0 if any(k in c.url.lower() for k in ("/job", "/jobs/", "/posting", "/apply", "requisition")) else 1,
            ),
        )
        best = sorted_cands[0]
        fallback = next((c.url for c in sorted_cands[1:] if "career" in c.url.lower() or "job" in c.url.lower()), None)
        return OfficialPortalMatch(
            best_official_url=best.url,
            fallback_careers_url=fallback,
            company_name=identity.company_name,
            job_title=identity.job_title,
            job_id=identity.job_id,
            location=identity.location,
            platform_badge=best.platform,
            confidence_score=72.0 if "ATS" in best.platform else 62.0,
            reasoning=f"Selected top non-aggregator match via heuristic ranking ({type(exc).__name__}).",
            is_direct_official_portal=not is_bridge_aggregator(best.url),
            ranked_candidates=sorted_cands[:5],
        )


def bridge_to_official_portal(
    raw_input: str,
    pasted_text: str = "",
    manual_company: str = "",
    manual_role: str = "",
    manual_location: str = "",
    manual_job_id: str = "",
) -> tuple[ExtractedJobIdentity, OfficialPortalMatch | None, PublicMetadataResult]:
    """Run the complete 4-step 3rd-Party -> Official Career Portal Bridge pipeline."""
    identity, meta = extract_3rd_party_metadata(
        raw_input=raw_input,
        pasted_text=pasted_text,
        manual_company=manual_company,
        manual_role=manual_role,
        manual_location=manual_location,
        manual_job_id=manual_job_id,
    )
    candidates = dork_official_portals(identity)
    match = rank_official_portals(identity, candidates)
    return identity, match, meta
