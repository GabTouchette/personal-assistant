"""Company-first digest pipeline.

run_digest():
  load profile → seed companies → discover new fitting companies → for a bounded
  set of companies, detect openings:
    - companies WITH new openings → score, keep top N, tailor CV + find people +
      application outreach  (full package)
    - companies WITH no openings (first time seen) → watch entry: why-fit + people
      + speculative outreach  (no CV)
  → send one two-section digest → mark openings/companies processed.

Fully synchronous; safe to call from the CLI or a background task.
"""

import logging

from personal_assistant.analyzer.relevance import score_jobs
from personal_assistant.companies.discovery import discover_companies
from personal_assistant.companies.openings import find_openings
from personal_assistant.config import settings
from personal_assistant.cv.tailoring import detect_job_language, tailor_and_generate
from personal_assistant.db.models import Job
from personal_assistant.db.queries import (
    all_company_names,
    companies_to_check,
    existing_external_ids,
    mark_company_checked,
    mark_company_surfaced,
    mark_jobs_processed,
    upsert_company,
    upsert_job,
)
from personal_assistant.notifier.digest import send_digest
from personal_assistant.people.outreach import draft_outreach
from personal_assistant.people.research import find_key_people
from personal_assistant.profile import load_profile

logger = logging.getLogger(__name__)


def _opening_external_id(company_name: str, op) -> str:
    return op.url or f"{company_name}:{op.title}"


def _people_for(company: str, role_title: str, lang: str, mode: str, why_fit: str = "") -> list[dict]:
    """Research key people and draft outreach (application or speculative) for each."""
    people_data = []
    for person in find_key_people(company, role_title, lang, settings.max_people_per_job):
        note = draft_outreach(role_title, company, person.name, person.title,
                              "linkedin", lang, mode, why_fit)
        email = draft_outreach(role_title, company, person.name, person.title,
                               "email", lang, mode, why_fit)
        people_data.append({
            "name": person.name,
            "title": person.title,
            "why_relevant": person.why_relevant,
            "linkedin_url": person.linkedin_url,
            "connection_note": note["body"] if note else None,
            "cold_email": email["body"] if email else None,
            "cold_email_subject": email["subject"] if email else None,
        })
    return people_data


def run_digest() -> None:
    """Run the full company-first pipeline once."""
    logger.info("=== Starting company-first digest run ===")
    profile = load_profile()

    # ── 1. Seed companies ───────────────────────────────────────────────────────
    for name in profile.seed_companies:
        if name and not profile.is_excluded(name):
            upsert_company(name, source="seed")

    # ── 2. Discover new fitting companies ───────────────────────────────────────
    for hit in discover_companies(profile, all_company_names()):
        if profile.is_excluded(hit.name):
            continue
        upsert_company(
            hit.name, source="discovered", website=hit.website, location=hit.location,
            industry=hit.industry, sub_domain=hit.sub_domain, why_fit=hit.why_fit,
            careers_url=hit.careers_url,
        )

    # ── 3. Check a bounded set of companies for openings ────────────────────────
    opening_candidates = []   # (external_id, company, opening)
    watch_candidates = []     # Company rows with no current openings, never surfaced
    for company in companies_to_check(settings.max_opening_checks_per_run):
        if profile.is_excluded(company.name):
            mark_company_checked(company.id)
            continue
        openings = find_openings(company.name, profile, company.careers_url or "")
        mark_company_checked(company.id)
        if openings:
            for op in openings:
                opening_candidates.append((_opening_external_id(company.name, op), company, op))
        elif company.watch_surfaced_at is None:
            watch_candidates.append(company)

    # ── 4. Dedup openings vs prior runs; score the new ones ──────────────────────
    seen = existing_external_ids([ext for ext, _, _ in opening_candidates])
    new = [(ext, c, op) for (ext, c, op) in opening_candidates if ext not in seen]

    transient: list[Job] = []
    meta: dict[int, tuple] = {}
    for i, (ext, company, op) in enumerate(new):
        j = Job(
            external_id=ext, title=op.title, company=company.name, location=op.location,
            description=op.description, job_url=op.url,
            is_remote="remote" in (op.location or "").lower(),
        )
        j.id = i  # transient key for the scoring batch
        transient.append(j)
        meta[i] = (ext, company, op)

    top = score_jobs(transient)[: settings.top_n]
    logger.info("Openings: %d new, %d above threshold, packaging top %d",
                len(new), len(top), min(len(top), settings.top_n))

    # ── 5. Full package per top opening (persist, tailor CV, people, outreach) ──
    opening_items = []
    processed_job_ids = []
    for tj in top:
        ext, company, op = meta[tj.id]
        job, _is_new = upsert_job(
            ext, source="careers", company_id=company.id, title=op.title, company=company.name,
            location=op.location, description=op.description, job_url=op.url,
            is_remote=tj.is_remote, relevance_score=tj.relevance_score,
            summary=tj.summary, tech_stack=tj.tech_stack,
        )
        lang = detect_job_language(job)
        pdf_path, cover_email, _note = tailor_and_generate(job)
        people = _people_for(job.company, job.title, lang, "application")
        opening_items.append({
            "job": job, "pdf_path": pdf_path, "cover_email": cover_email, "people": people,
            "company_website": company.website, "careers_url": company.careers_url,
        })
        processed_job_ids.append(job.id)

    # ── 6. Watch entries (no CV; speculative outreach), capped ──────────────────
    watch_items = []
    watch_company_ids = []
    for company in watch_candidates[: settings.max_watch_per_run]:
        role = profile.representative_role()
        loc = (company.location or "").lower()
        lang = "fr" if ("québec" in loc or "quebec" in loc) else "en"
        people = _people_for(company.name, role, lang, "speculative", company.why_fit or "")
        watch_items.append({"company": company, "why_fit": company.why_fit, "people": people})
        watch_company_ids.append(company.id)

    # ── 7. Send + mark processed (only on success, so nothing is silently dropped) ─
    if not opening_items and not watch_items:
        logger.info("Nothing new to surface this run — no digest sent.")
        return
    sent = send_digest(opening_items, watch_items)
    if sent:
        mark_jobs_processed(processed_job_ids)
        for cid in watch_company_ids:
            mark_company_surfaced(cid)
    logger.info("=== Digest run complete (openings=%d, watch=%d, sent=%s) ===",
                len(opening_items), len(watch_items), sent)
