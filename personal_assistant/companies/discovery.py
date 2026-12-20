"""Discover companies that fit the candidate's profile, via Claude web search.

Company-first targeting: find real companies where the candidate's experience
shines — even ones with no current listing — anchored by the profile and any
seed companies. Never invents unverifiable companies.
"""

import logging
from dataclasses import dataclass

from personal_assistant.config import settings
from personal_assistant.profile import Profile
from personal_assistant.websearch import WEB_SEARCH_TOOL, run_search_json

logger = logging.getLogger(__name__)


@dataclass
class CompanyHit:
    name: str
    website: str = ""
    location: str = ""
    industry: str = ""
    sub_domain: str = ""
    why_fit: str = ""
    careers_url: str = ""


_PROMPT = """\
You are helping a candidate run a passive, quality-over-quantity job search. Find real \
companies where this candidate's experience would genuinely shine — including companies \
that may not currently have a job posting.

Candidate positioning:
{positioning}

Target industries / sub-domains (most specific first): {industries}
Preferred role types: {role_types}
Key strengths: {strengths}
Preferred locations: {locations}
Company size preference: {company_size}
{seed_block}
Use web search to find up to {n} real companies that strongly fit. Range broadly across \
these areas — favor innovative, high-quality companies where the candidate's background is a \
genuinely strong fit; breadth is welcome (don't restrict to one niche). Favor companies that \
plausibly hire for the candidate's role types and locations (remote-friendly counts).

Rules:
- Only include real companies you can corroborate from search results. Do NOT invent names.
- Do NOT include any of these (already known or excluded): {exclude}
- Prefer companies similar to the seed companies when seeds are provided.

Return ONLY a JSON array (no prose, no markdown fences), each object:
{{"name": "<company>", "website": "<url or empty>", "location": "<hq/region>", \
"industry": "<industry>", "sub_domain": "<specific niche>", \
"why_fit": "<one sentence on why this candidate fits>", "careers_url": "<careers page url or empty>"}}

If you cannot confidently find any, return [].
"""


def discover_companies(profile: Profile, known_names: list[str]) -> list[CompanyHit]:
    """Find up to ``max_discovered_per_run`` new fitting companies. Returns [] on failure."""
    n = settings.max_discovered_per_run
    exclude_all = sorted({*known_names, *profile.exclude_companies})
    seed_block = ""
    if profile.seed_companies:
        seed_block = f"Seed companies the candidate already likes: {', '.join(profile.seed_companies)}\n"

    prompt = _PROMPT.format(
        positioning=profile.positioning_blurb() or "(not provided)",
        industries=profile.industries_str() or "(not provided)",
        role_types=profile.role_types_str() or "Software Developer",
        strengths=profile.strengths_str() or "(not provided)",
        locations=profile.locations_str() or "(flexible)",
        company_size=profile.company_size or "(no preference)",
        seed_block=seed_block,
        n=n,
        exclude=", ".join(exclude_all) if exclude_all else "(none)",
    )

    rows = run_search_json(prompt, tools=[WEB_SEARCH_TOOL], model=settings.research_model)

    known_lower = {x.strip().lower() for x in exclude_all}
    hits: list[CompanyHit] = []
    for r in rows:
        name = (r.get("name") or "").strip()
        if not name or name.lower() in known_lower:
            continue
        known_lower.add(name.lower())  # de-dup within this batch too
        hits.append(CompanyHit(
            name=name,
            website=r.get("website", "") or "",
            location=r.get("location", "") or "",
            industry=r.get("industry", "") or "",
            sub_domain=r.get("sub_domain", "") or "",
            why_fit=r.get("why_fit", "") or "",
            careers_url=r.get("careers_url", "") or "",
        ))
        if len(hits) >= n:
            break

    logger.info("[discovery] %d new companies", len(hits))
    return hits
