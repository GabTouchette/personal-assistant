"""Build and send the digest email.

Two sections:
  1. Open roles at target companies — full packages (tailored CV attached,
     key people, application outreach).
  2. Companies to watch / proactive outreach — fitting companies with no current
     opening: why-fit + key people + speculative outreach (no CV).

Quiet by design: when a run surfaces nothing new, no email is sent.
"""

import logging
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from urllib.parse import quote_plus

from personal_assistant.config import settings

logger = logging.getLogger(__name__)

_SEP = "=" * 64
_DIV = "-" * 64


def _linkedin_company_url(name: str) -> str:
    return "https://www.linkedin.com/search/results/companies/?keywords=" + quote_plus(name or "")


def _salary(job) -> str:
    if job.salary_min and job.salary_max:
        return f"${job.salary_min // 1000}K–${job.salary_max // 1000}K"
    if job.salary_text:
        return job.salary_text
    return "Not listed"


def _format_person(i: int, person: dict) -> str:
    lines = [f"  [{i}] {person['name']} — {person.get('title') or 'N/A'}"]
    if person.get("why_relevant"):
        lines.append(f"      Why: {person['why_relevant']}")
    if person.get("linkedin_url"):
        lines.append(f"      LinkedIn: {person['linkedin_url']}")
    if person.get("connection_note"):
        lines.append("      — Connection note —")
        lines += [f"      {ln}" for ln in person["connection_note"].splitlines()]
    if person.get("cold_email"):
        lines.append("      — Cold email —")
        if person.get("cold_email_subject"):
            lines.append(f"      Subject: {person['cold_email_subject']}")
        lines += [f"      {ln}" for ln in person["cold_email"].splitlines()]
    return "\n".join(lines)


def _format_opening(n: int, item: dict) -> str:
    job = item["job"]
    people = item.get("people", [])
    remote = "Remote" if job.is_remote else "On-site/Hybrid"
    blocks = [
        _SEP,
        f"#{n}  {job.title} @ {job.company}   [{job.relevance_score or 0}/100]",
        _SEP,
        f"Location: {job.location or 'N/A'} ({remote})",
        f"Salary:   {_salary(job)}",
        f"Posting:  {job.job_url or 'N/A'}",
    ]
    if item.get("company_website"):
        blocks.append(f"Website:  {item['company_website']}")
    blocks.append(f"LinkedIn: {_linkedin_company_url(job.company)}")
    if item.get("careers_url"):
        blocks.append(f"Careers:  {item['careers_url']}")
    if job.summary:
        blocks.append(f"Summary:  {job.summary}")
    if item.get("cover_email"):
        blocks += ["", _DIV, "COVER EMAIL (draft)", _DIV, item["cover_email"]]
    blocks += ["", _DIV, "KEY PEOPLE TO CONTACT", _DIV]
    blocks += [_format_person(i, p) for i, p in enumerate(people, 1)] or ["  None found this run."]
    if item.get("pdf_path"):
        blocks += ["", f"Tailored CV attached: {Path(item['pdf_path']).name}"]
    return "\n".join(blocks)


def _format_watch(n: int, item: dict) -> str:
    company = item["company"]
    people = item.get("people", [])
    blocks = [
        _SEP,
        f"#{n}  {company.name}",
        _SEP,
    ]
    meta = " | ".join(x for x in [company.industry, company.sub_domain, company.location] if x)
    if meta:
        blocks.append(meta)
    if company.website:
        blocks.append(f"Website:  {company.website}")
    blocks.append(f"LinkedIn: {_linkedin_company_url(company.name)}")
    if company.careers_url:
        blocks.append(f"Careers:  {company.careers_url}")
    if item.get("why_fit"):
        blocks.append(f"Why fit:  {item['why_fit']}")
    blocks += ["", _DIV, "KEY PEOPLE TO CONTACT (proactive)", _DIV]
    blocks += [_format_person(i, p) for i, p in enumerate(people, 1)] or ["  None found this run."]
    return "\n".join(blocks)


def _build_body(openings: list[dict], watch: list[dict]) -> str:
    parts = ["Hi Gabriel,\n"]
    if openings:
        parts.append(
            f"OPEN ROLES AT TARGET COMPANIES ({len(openings)}) — tailored CVs attached.\n"
            + "\n\n".join(_format_opening(n, it) for n, it in enumerate(openings, 1))
        )
    if watch:
        parts.append(
            f"COMPANIES TO WATCH / PROACTIVE OUTREACH ({len(watch)}) — no posting, strong fit.\n"
            + "\n\n".join(_format_watch(n, it) for n, it in enumerate(watch, 1))
        )
    return "\n\n\n".join(parts)


def _subject(openings: list[dict], watch: list[dict]) -> str:
    bits = []
    if openings:
        bits.append(f"{len(openings)} open role(s)")
    if watch:
        bits.append(f"{len(watch)} company(ies) to watch")
    return "[Job Digest] " + " + ".join(bits)


def send_digest(openings: list[dict], watch: list[dict]) -> bool:
    """Send the two-section digest. Open-role CVs are attached. Returns False if nothing to send."""
    if not openings and not watch:
        logger.info("Nothing to send — skipping digest email")
        return False
    if not settings.gmail_address or not settings.gmail_app_password:
        logger.error("Gmail not configured (GMAIL_ADDRESS / GMAIL_APP_PASSWORD) — cannot send digest")
        return False

    msg = MIMEMultipart()
    msg["From"] = settings.gmail_address
    msg["To"] = settings.recipient
    msg["Subject"] = _subject(openings, watch)
    msg.attach(MIMEText(_build_body(openings, watch), "plain", "utf-8"))

    for item in openings:
        pdf_path = item.get("pdf_path")
        if not pdf_path:
            continue
        path = Path(pdf_path)
        if not path.exists():
            logger.warning("CV PDF missing: %s", pdf_path)
            continue
        with path.open("rb") as f:
            part = MIMEApplication(f.read(), Name=path.name)
        part["Content-Disposition"] = f'attachment; filename="{path.name}"'
        msg.attach(part)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(settings.gmail_address, settings.gmail_app_password)
            server.send_message(msg)
        logger.info("Digest sent to %s (%d openings, %d watch)",
                    settings.recipient, len(openings), len(watch))
        return True
    except Exception as e:
        logger.error("Digest email failed: %s", e)
        return False
