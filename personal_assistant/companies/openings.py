"""Detect current openings at a target company, via Claude web search + fetch.

Replaces the job-board API: for each target company we search/fetch its careers
page for roles matching the candidate's role types and strengths.
"""

import logging
from dataclasses import dataclass

from personal_assistant.config import settings
from personal_assistant.profile import Profile
from personal_assistant.websearch import (
    WEB_FETCH_TOOL,
    WEB_SEARCH_TOOL,
    parse_json_array,
    run_search,
)

logger = logging.getLogger(__name__)


@dataclass
class Opening:
    title: str
    url: str = ""
    location: str = ""
    description: str = ""


_PROMPT = """\
Find current open roles at "{company}" that fit this candidate. Use web search and, when \
useful, fetch the company's careers page for detail.

Candidate role types: {role_types}
Key strengths: {strengths}
Preferred locations (remote counts): {locations}
{careers_hint}
Rules:
- Only include roles that are actually open right now and that reasonably match the role types \
  and strengths above (software development roles). Skip unrelated roles (sales, clinical, etc.).
- Do NOT invent roles or URLs — only include postings you can corroborate from search/fetch.
- For each role, capture as much of the job description as you can (responsibilities + requirements).

Return ONLY a JSON array (no prose, no markdown fences), each object:
{{"title": "<role title>", "url": "<application/posting url>", "location": "<location or 'Remote'>", \
"description": "<job description text, as detailed as available>"}}

If there are no fitting open roles, return [].
"""


def find_openings(company_name: str, profile: Profile, careers_url: str = "") -> list[Opening]:
    """Find fitting open roles at a company. Returns [] when none / on failure."""
    careers_hint = f"Careers page (if helpful): {careers_url}\n" if careers_url else ""
    prompt = _PROMPT.format(
        company=company_name,
        role_types=profile.role_types_str() or "Software Developer",
        strengths=profile.strengths_str() or "(not provided)",
        locations=profile.locations_str() or "(flexible)",
        careers_hint=careers_hint,
    )

    text = run_search(
        prompt,
        tools=[WEB_SEARCH_TOOL, WEB_FETCH_TOOL],
        model=settings.research_model,
    )
    rows = parse_json_array(text)

    openings: list[Opening] = []
    seen_urls: set[str] = set()
    for r in rows:
        title = (r.get("title") or "").strip()
        if not title:
            continue
        url = (r.get("url") or "").strip()
        key = url or f"{company_name}:{title}".lower()
        if key in seen_urls:
            continue
        seen_urls.add(key)
        openings.append(Opening(
            title=title,
            url=url,
            location=r.get("location", "") or "",
            description=r.get("description", "") or "",
        ))

    logger.info("[openings] %s: %d fitting role(s)", company_name, len(openings))
    return openings
