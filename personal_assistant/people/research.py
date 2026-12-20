"""Find the key people to connect with at a company, via Claude web search.

Uses the server-side ``web_search`` tool (no browser, no scraping) to name a few
relevant people — recruiter, hiring/engineering manager, engineering lead — and
returns each with a LinkedIn people-search URL for one-click verification.
"""

import logging
from dataclasses import dataclass
from urllib.parse import quote_plus

from personal_assistant.config import settings
from personal_assistant.websearch import WEB_SEARCH_TOOL, run_search_json

logger = logging.getLogger(__name__)

_PROMPT_EN = """\
Find up to {n} real people worth reaching out to at "{company}" for a candidate \
interested in the role "{title}". Prioritize, in order: a technical recruiter or \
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
candidat intéressé par le poste « {title} ». Priorise, dans l'ordre : un recruteur \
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


def find_key_people(company: str, title: str, lang: str = "en", max_people: int | None = None) -> list[Person]:
    """Research up to ``max_people`` key people at ``company``. Returns [] on failure."""
    if not company:
        return []
    max_people = max_people or settings.max_people_per_job
    prompt = (_PROMPT_FR if lang == "fr" else _PROMPT_EN).format(
        n=max_people, company=company, title=title
    )

    rows = run_search_json(prompt, tools=[WEB_SEARCH_TOOL], model=settings.research_model)
    results = [
        Person(
            name=r["name"],
            title=r.get("title", ""),
            why_relevant=r.get("why_relevant", ""),
            linkedin_url=_linkedin_people_search_url(company, r["name"]),
        )
        for r in rows if r.get("name")
    ][:max_people]
    logger.info("[research] Found %d people at %s", len(results), company)
    return results
