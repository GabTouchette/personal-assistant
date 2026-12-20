"""Find the key people to connect with at a company, via Claude web search.

Uses the server-side ``web_search`` tool (no browser, no scraping) to name 2–3
relevant people — hiring manager, engineering manager/lead, technical recruiter —
and returns each with a LinkedIn people-search URL for one-click verification.
"""

import json
import logging
import re
from dataclasses import dataclass
from urllib.parse import quote_plus

import anthropic

from personal_assistant.config import settings

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

# web_search server tool (dynamic filtering; supported on Opus 4.8). No beta header.
_WEB_SEARCH_TOOL = {"type": "web_search_20260209", "name": "web_search", "max_uses": 5}

_PROMPT_EN = """\
Find up to {n} real people worth reaching out to at "{company}" for a candidate \
applying to the role "{title}". Prioritize, in order: a technical recruiter or \
talent-acquisition person, the hiring manager / engineering manager, and an \
engineering lead (team lead, staff/principal engineer, or CTO at a small company).

Use web search to find actual named people currently at the company. Do NOT invent \
names — only include people you can corroborate from search results.

Return ONLY a JSON array (no prose, no markdown fences), each object:
{{"name": "<full name>", "title": "<their role>", "why_relevant": "<one short sentence>"}}

If you cannot confidently find anyone, return [].
"""

_PROMPT_FR = """\
Trouve jusqu'à {n} personnes réelles à contacter chez « {company} » pour un \
candidat qui postule au poste « {title} ». Priorise, dans l'ordre : un recruteur \
ou une personne en acquisition de talents, le gestionnaire d'embauche / gestionnaire \
d'ingénierie, puis un responsable technique (chef d'équipe, ingénieur principal, ou \
le CTO dans une petite entreprise).

Utilise la recherche web pour trouver de vraies personnes actuellement dans \
l'entreprise. N'invente AUCUN nom — n'inclus que des personnes corroborées par les \
résultats de recherche.

Retourne UNIQUEMENT un tableau JSON (sans texte, sans balises markdown), chaque objet :
{{"name": "<nom complet>", "title": "<leur rôle>", "why_relevant": "<une courte phrase>"}}

Si tu ne trouves personne avec certitude, retourne [].
"""


@dataclass
class Person:
    name: str
    title: str
    why_relevant: str
    linkedin_url: str


def _linkedin_people_search_url(company: str, name: str) -> str:
    """A LinkedIn people-search link scoped to the person + company (one-click verify)."""
    return (
        "https://www.linkedin.com/search/results/people/?keywords="
        + quote_plus(f"{name} {company}")
    )


def _parse_people(text: str) -> list[dict]:
    text = text.strip()
    start = text.find("[")
    end = text.rfind("]") + 1
    if start == -1 or end <= start:
        return []
    chunk = re.sub(r",\s*([}\]])", r"\1", text[start:end])  # strip trailing commas
    try:
        data = json.loads(chunk)
        return [p for p in data if isinstance(p, dict) and p.get("name")]
    except Exception as e:
        logger.warning("[research] Could not parse people JSON: %s | %s", e, chunk[:300])
        return []


def find_key_people(company: str, title: str, lang: str = "en", max_people: int | None = None) -> list[Person]:
    """Research up to ``max_people`` key people at ``company``. Returns [] on failure."""
    if not company:
        return []
    max_people = max_people or settings.max_people_per_job
    prompt = (_PROMPT_FR if lang == "fr" else _PROMPT_EN).format(
        n=max_people, company=company, title=title
    )
    messages = [{"role": "user", "content": prompt}]

    response = None
    try:
        # Server-tool loop: resend on pause_turn until the turn completes.
        for _ in range(6):
            response = client.messages.create(
                model=settings.research_model,
                max_tokens=4096,
                thinking={"type": "adaptive"},
                tools=[_WEB_SEARCH_TOOL],
                messages=messages,
            )
            if response.stop_reason == "pause_turn":
                messages.append({"role": "assistant", "content": response.content})
                continue
            break
    except Exception as e:
        logger.warning("[research] People search failed for %s: %s", company, e)
        return []

    text = "".join(b.text for b in response.content if b.type == "text")
    people = _parse_people(text)[:max_people]

    results = [
        Person(
            name=p["name"],
            title=p.get("title", ""),
            why_relevant=p.get("why_relevant", ""),
            linkedin_url=_linkedin_people_search_url(company, p["name"]),
        )
        for p in people
    ]
    logger.info("[research] Found %d people at %s", len(results), company)
    return results
