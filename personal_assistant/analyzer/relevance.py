"""Two-stage job scoring: local keyword scorer (free) → LLM for borderline jobs.

Stage 1 — keyword_scorer.score_job():
  Instant, deterministic, free. Produces a raw score + tier:
    high (≥70)        → accept, skip LLM
    borderline (25–69) → send to the scoring model for nuanced scoring
    low / auto_reject  → skip

Stage 2 — one batched call to the (cheap) scoring model for borderline jobs only.

``score_jobs`` mutates the passed Job objects in place (relevance_score, summary,
tech_stack, is_remote) and returns the subset at/above the relevance threshold,
sorted best-first. No database writes — persistence is the caller's choice.
"""

import json
import logging

import anthropic

from personal_assistant.analyzer.keyword_scorer import score_job
from personal_assistant.config import settings
from personal_assistant.db.models import Job

logger = logging.getLogger(__name__)

DESCRIPTION_LIMIT = 2000

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

_PREFS_PATH = __import__("pathlib").Path(settings.output_dir) / "user_preferences.json"


def _build_system_prompt() -> str:
    """Build the LLM scoring system prompt dynamically from user preferences."""
    prefs = {}
    if _PREFS_PATH.exists():
        try:
            prefs = json.loads(_PREFS_PATH.read_text())
        except Exception:
            pass

    techs = prefs.get("technologies", [])
    domains = prefs.get("domains", [])
    titles = prefs.get("desired_titles", [])
    deal_breakers = prefs.get("deal_breakers", [])
    home_city = prefs.get("home_city", settings.home_city)
    work_mode = prefs.get("work_mode", "any")
    max_exp = prefs.get("max_experience_years", settings.max_experience_years)
    yoe = prefs.get("years_experience", 3)
    salary = prefs.get("salary", settings.min_salary)
    extra = prefs.get("extra_comments", "")
    radar = prefs.get("weights", {})

    profile_parts = []
    if techs:
        profile_parts.append(f"- Key skills/technologies: {', '.join(techs)}")
    if titles:
        profile_parts.append(f"- Looking for roles such as: {', '.join(titles)}")
    if domains:
        profile_parts.append(f"- Preferred industries: {', '.join(domains)}")
    profile_parts.append(f"- Experience: ~{yoe} year(s) of professional experience")
    profile_parts.append(
        f"- Location: {home_city} — "
        + ("remote preferred" if work_mode == "remote"
           else "open to " + work_mode if work_mode != "any" else "flexible on work mode")
    )
    if salary:
        profile_parts.append(f"- Minimum salary: ${salary:,} CAD")
    if extra:
        profile_parts.append(f"- Additional context: {extra}")
    profile_block = "\n".join(profile_parts)

    constraints = []
    if int(max_exp) <= 5:
        constraints.append(f"- Jobs requiring more than {max_exp} years experience: cap at 40.")
    constraints.append(
        f"- Jobs titled Senior/Staff/Principal if candidate has ~{yoe} years: "
        "cap at 35 unless description shows it's flexible."
    )
    if work_mode == "remote":
        constraints.append(f"- Non-remote jobs outside {home_city}: cap at 20.")
    elif work_mode != "any":
        constraints.append(
            f"- Jobs in cities other than {home_city} that don't match '{work_mode}' mode: cap at 20."
        )
    else:
        constraints.append(f"- Non-remote jobs outside {home_city}: penalize but don't cap below 40.")
    if deal_breakers:
        constraints.append(
            f"- Deal-breaker keywords (auto-reject if central to the role): {', '.join(deal_breakers)}"
        )
    constraints_block = "\n".join(constraints)

    skills_w = radar.get("skills_match", 50)
    industry_w = radar.get("industry_match", 50)
    location_w = radar.get("location_fit", 65)

    return f"""\
You are a job relevance scorer for a candidate searching for jobs.

Candidate profile (be strict — score high only on genuine fit):
{profile_block}

CONSTRAINTS — apply strictly:
{constraints_block}

Scoring priorities (from the candidate's preferences):
- Skills/tech match importance: {skills_w}/100
- Industry/domain match importance: {industry_w}/100
- Location match importance: {location_w}/100

Score 80-100: strong match on skills + preferred industry + location fits + seniority appropriate.
Score 60-79: decent overlap on most dimensions, minor concerns.
Score 40-59: partial match but notable gaps (seniority, location, or skill mismatch).
Score 0-39: poor fit (wrong field, too senior, wrong location, or deal-breaker present).
"""


BATCH_USER_PROMPT = """\
Analyze the following {n} jobs. Return a JSON array with exactly {n} objects in the same order.

Each object must have:
{{
  "id": <job_id int>,
  "relevance_score": <0-100>,
  "summary": "<1-2 sentences: role + why fit or not>",
  "tech_stack": ["relevant", "techs"],
  "is_remote": <bool>
}}

Return ONLY the JSON array, no extra text.

Jobs:
{jobs_json}
"""


def _parse_batch(text: str) -> dict[int, dict]:
    """Parse the model's batch response into {job_id: analysis}."""
    import re

    text = text.strip()
    if "```" in text:
        start = text.find("[")
        end = text.rfind("]") + 1
        text = text[start:end]
    text = re.sub(r",\s*([}\]])", r"\1", text)  # strip trailing commas
    try:
        results = json.loads(text)
        if not isinstance(results, list):
            raise ValueError("Expected JSON array")
        return {item["id"]: item for item in results if "id" in item}
    except Exception as e:
        logger.error("Failed to parse batch analysis: %s | raw: %s", e, text[:400])
        return {}


def _llm_analyze_batch(jobs: list[Job]) -> dict[int, dict]:
    """Send borderline jobs to the scoring model. Returns {job_id: analysis}."""
    if not jobs:
        return {}

    payload = [
        {
            "id": j.id,
            "title": j.title,
            "company": j.company,
            "location": j.location or "",
            "salary": j.salary_text or "",
            "description": (j.description or "")[:DESCRIPTION_LIMIT],
        }
        for j in jobs
    ]
    prompt = BATCH_USER_PROMPT.format(n=len(payload), jobs_json=json.dumps(payload, ensure_ascii=False))

    try:
        response = client.messages.create(
            model=settings.scoring_model,
            max_tokens=150 * len(jobs),
            system=_build_system_prompt(),
            messages=[{"role": "user", "content": prompt}],
        )
        logger.info(
            "Scoring batch used %d input + %d output tokens for %d borderline jobs",
            response.usage.input_tokens, response.usage.output_tokens, len(jobs),
        )
        text = next((b.text for b in response.content if b.type == "text"), "")
        return _parse_batch(text)
    except Exception as e:
        logger.error("Batch scoring failed: %s", e)
        return {}


def score_jobs(jobs: list[Job]) -> list[Job]:
    """Score jobs, mutate them in place, return the above-threshold subset best-first."""
    if not jobs:
        return []

    high: list[Job] = []
    borderline: list[Job] = []
    rejected = 0

    for job in jobs:
        result = score_job(job)
        job._keyword_result = result  # transient
        tier = result["tier"]
        if tier == "high":
            high.append(job)
        elif tier == "borderline":
            borderline.append(job)
        else:
            rejected += 1

    logger.info(
        "Stage 1: %d high, %d borderline, %d rejected", len(high), len(borderline), rejected
    )

    llm_results = _llm_analyze_batch(borderline)

    accepted: list[Job] = []

    for job in high:
        result = job._keyword_result
        top = sorted(result["breakdown"].items(), key=lambda x: x[1], reverse=True)[:5]
        job.relevance_score = result["score"]
        job.summary = (
            f"Strong keyword match ({result['score']}/100). "
            f"Top signals: {', '.join(f'{k} (+{v})' for k, v in top if v > 0)}."
        )
        job.tech_stack = json.dumps(
            [k for k, v in result["breakdown"].items() if v > 0 and not k.startswith("learned:")]
        )
        if job.relevance_score >= settings.relevance_threshold:
            accepted.append(job)

    for job in borderline:
        kw = job._keyword_result
        analysis = llm_results.get(job.id)
        if analysis is None:
            job.relevance_score = kw["score"]
            job.summary = f"Keyword score {kw['score']}/100 (LLM unavailable)."
            job.tech_stack = "[]"
        else:
            llm_score = analysis.get("relevance_score", 0)
            job.relevance_score = (kw["score"] + llm_score) // 2
            job.summary = analysis.get("summary", "")
            job.tech_stack = json.dumps(analysis.get("tech_stack", []))
            if analysis.get("is_remote"):
                job.is_remote = True
        if job.relevance_score >= settings.relevance_threshold:
            accepted.append(job)

    accepted.sort(key=lambda j: j.relevance_score or 0, reverse=True)
    logger.info("Scoring complete: %d jobs at/above threshold %d", len(accepted), settings.relevance_threshold)
    return accepted
