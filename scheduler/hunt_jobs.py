"""Headless 'Early Bird' Background Job Hunter CLI for GitHub Actions Cron (Workflow 2)."""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.config import get_settings
from app.models.schemas import DiscoveredJobRecord, HumanApprovalSelection
from app.services.analyzer import (
    analyze_resume_gaps,
    optimize_to_target_ats,
    parse_job_description,
)
from app.services.career_finder import find_official_career_portal, is_aggregator_url
from app.services.database import DatabaseService, compute_job_hash
from app.services.generator import generate_pdf_bytes
from app.services.notifier import send_telegram_job_alert
from app.services.scorer import score_resume
from app.services.scraper import scrape_job_description

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("hunt_jobs")


def run_job_hunt(dry_run: bool = False, max_targets: int = 20) -> int:
    """
    Execute the automated job discovery, ATS tailoring, PDF export, DB logging, and Telegram push.
    Returns count of newly discovered & alerted jobs.
    """
    settings = get_settings()
    db = DatabaseService()
    logger.info("Starting Early Bird Job Hunt using database backend: %s", db.backend_name)

    base_data = db.get_base_resume()
    if not base_data:
        logger.warning("No base resume found in %s. Upload your resume in the Web UI first.", db.backend_name)
        return 0

    base_resume = base_data["structured_resume"]
    targets = db.list_tracked_targets(active_only=True)[:max_targets]
    if not targets:
        logger.info("No active tracked targets found. Add companies & roles in the Tracker tab.")
        return 0

    new_alerts_count = 0

    for target in targets:
        logger.info("Searching official ATS portals for %s - %s (%s)", target.company_name, target.target_role, target.location)
        match, candidates = find_official_career_portal(
            company_name=target.company_name,
            job_title=target.target_role,
            location=target.location,
        )

        # Check top verified match + up to 2 runner-up official ATS candidates
        urls_to_check: list[tuple[str, str, str, str]] = []
        if match and not is_aggregator_url(match.official_url):
            urls_to_check.append((match.official_url, match.ats_platform, match.company_name, match.job_title))
        for cand in candidates[:3]:
            u = cand["url"]
            if not is_aggregator_url(u) and all(u != existing[0] for existing in urls_to_check):
                urls_to_check.append((u, cand["ats_hint"], target.company_name, target.target_role))

        for url, ats_platform, comp_name, role_name in urls_to_check[:2]:
            job_hash = compute_job_hash(comp_name, role_name, url)
            if db.is_job_discovered(job_hash, official_url=url):
                logger.info("Skipping already-discovered job: %s", url)
                continue

            scraped = scrape_job_description(url)
            if not scraped.success or len(scraped.text) < 200:
                logger.warning("Skipping unscrapable or thin JD (%s): %s", url, scraped.error)
                continue

            parsed_jd = parse_job_description(scraped.text, company_hint=comp_name, title_hint=role_name)
            initial_score = score_resume(base_resume, parsed_jd, use_llm=settings.has_gemini)
            gap = analyze_resume_gaps(base_resume, parsed_jd, initial_score)

            # In automated background preview mode: apply safe terminology mappings,
            # tailored summary, and ethical bullet rewrites (never fabricating unverified hard skills).
            auto_selection = HumanApprovalSelection(
                approved_keyword_ids=[],
                approved_mapping_ids=[m.id for m in gap.terminology_mappings],
                approved_bullet_ids=[b.id for b in gap.bullet_rewrites],
                approve_summary=True,
                custom_user_keywords=[],
            )
            opt_res = optimize_to_target_ats(
                base_resume=base_resume,
                parsed_jd=parsed_jd,
                gap_analysis=gap,
                selection=auto_selection,
                before_score=initial_score,
                use_llm=settings.has_gemini,
                max_iterations=2,
            )

            pdf_bytes = generate_pdf_bytes(opt_res.tailored_resume)
            sent_ok = False

            if dry_run:
                logger.info("[DRY RUN] Would alert: %s - %s (ATS %.1f%%) -> %s", comp_name, parsed_jd.job_title or role_name, opt_res.after_score.total_score, url)
            else:
                sent_ok, detail = send_telegram_job_alert(
                    company_name=parsed_jd.company_name or comp_name,
                    job_title=parsed_jd.job_title or role_name,
                    official_url=url,
                    ats_platform=ats_platform,
                    ats_score=opt_res.after_score.total_score,
                    pdf_bytes=pdf_bytes,
                )
                logger.info("Telegram status for %s: %s (%s)", url, sent_ok, detail)

                db.record_discovered_job(
                    DiscoveredJobRecord(
                        job_hash=job_hash,
                        company_name=parsed_jd.company_name or comp_name,
                        job_title=parsed_jd.job_title or role_name,
                        official_url=url,
                        ats_platform=ats_platform,
                        ats_score=opt_res.after_score.total_score,
                        telegram_sent=sent_ok,
                    )
                )
            new_alerts_count += 1
            # Polite pause to stay comfortably inside Google AI Studio free-tier RPM limits
            time.sleep(2.5)

    logger.info("Job hunt completed. New matches processed: %d", new_alerts_count)
    return new_alerts_count


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Career Sniper Automated Job Hunter")
    parser.add_argument("--dry-run", action="store_true", help="Discover and tailor without writing DB or sending Telegram")
    parser.add_argument("--max-targets", type=int, default=20, help="Maximum active targets to process per run")
    args = parser.parse_args()
    run_job_hunt(dry_run=args.dry_run, max_targets=args.max_targets)


if __name__ == "__main__":
    main()
