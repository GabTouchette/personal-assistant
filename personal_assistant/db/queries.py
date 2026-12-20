"""Convenience queries for the company-first digest pipeline."""

from datetime import datetime

from sqlalchemy import select

from personal_assistant.db.models import Company, Job, get_session


# ── Jobs (openings) ─────────────────────────────────────────────────────────────

def upsert_job(external_id: str, **fields) -> tuple[Job, bool]:
    """Insert an opening if unseen, else return the existing row.

    Returns (job, is_new). The returned Job is detached from the session.
    """
    session = get_session()
    try:
        existing = session.execute(
            select(Job).where(Job.external_id == external_id)
        ).scalar_one_or_none()
        if existing:
            session.expunge(existing)
            return existing, False

        job = Job(external_id=external_id, **fields)
        session.add(job)
        session.commit()
        session.refresh(job)
        session.expunge(job)
        return job, True
    finally:
        session.close()


def existing_external_ids(external_ids: list[str]) -> set[str]:
    """Return the subset of external_ids already present (openings seen before)."""
    if not external_ids:
        return set()
    session = get_session()
    try:
        rows = session.execute(
            select(Job.external_id).where(Job.external_id.in_(external_ids))
        ).scalars().all()
        return set(rows)
    finally:
        session.close()


def mark_jobs_processed(job_ids: list[int]) -> None:
    """Stamp processed_at on the given openings (after a digest is sent)."""
    if not job_ids:
        return
    session = get_session()
    try:
        now = datetime.utcnow()
        for jid in job_ids:
            job = session.get(Job, jid)
            if job:
                job.processed_at = now
        session.commit()
    finally:
        session.close()


def save_analysis(job_id: int, **fields) -> None:
    """Persist scorer output (relevance_score, summary, tech_stack, ...)."""
    session = get_session()
    try:
        job = session.get(Job, job_id)
        if job:
            for k, v in fields.items():
                setattr(job, k, v)
            session.commit()
    finally:
        session.close()


# ── Companies ───────────────────────────────────────────────────────────────────

def upsert_company(name: str, **fields) -> tuple[Company, bool]:
    """Insert a company if unseen, else update the given fields on the existing row.

    Returns (company, is_new). Dedup is by case-insensitive name. The returned
    Company is detached from the session.
    """
    session = get_session()
    try:
        existing = session.execute(
            select(Company).where(Company.name.ilike(name.strip()))
        ).scalar_one_or_none()
        if existing:
            for k, v in fields.items():
                if v not in (None, ""):
                    setattr(existing, k, v)
            session.commit()
            session.refresh(existing)
            session.expunge(existing)
            return existing, False

        company = Company(name=name.strip(), **fields)
        session.add(company)
        session.commit()
        session.refresh(company)
        session.expunge(company)
        return company, True
    finally:
        session.close()


def all_company_names() -> list[str]:
    """Every known company name (for discovery dedup)."""
    session = get_session()
    try:
        rows = session.execute(select(Company.name)).scalars().all()
        return list(rows)
    finally:
        session.close()


def companies_to_check(limit: int) -> list[Company]:
    """Active companies to check for openings — never-checked first, then stalest."""
    session = get_session()
    try:
        rows = session.execute(
            select(Company)
            .where(Company.active.is_(True))
            .order_by(
                Company.last_checked_at.is_(None).desc(),  # NULLs (never checked) first
                Company.last_checked_at.asc(),
            )
            .limit(limit)
        ).scalars().all()
        session.expunge_all()
        return list(rows)
    finally:
        session.close()


def mark_company_checked(company_id: int) -> None:
    session = get_session()
    try:
        c = session.get(Company, company_id)
        if c:
            c.last_checked_at = datetime.utcnow()
            session.commit()
    finally:
        session.close()


def mark_company_surfaced(company_id: int) -> None:
    """Record that a company was included as a 'watch' entry in a digest."""
    session = get_session()
    try:
        c = session.get(Company, company_id)
        if c:
            c.watch_surfaced_at = datetime.utcnow()
            session.commit()
    finally:
        session.close()
