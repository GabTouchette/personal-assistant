"""Load the human-edited targeting profile (profile.yaml).

The profile drives company discovery, opening detection, and CV/outreach tone.
"""

import dataclasses
import logging
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from personal_assistant.config import settings

logger = logging.getLogger(__name__)


@dataclass
class Profile:
    candidate_name: str = ""
    positioning: str = ""
    target_industries: list[str] = field(default_factory=list)
    role_types: list[str] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    locations: list[str] = field(default_factory=list)
    company_size: str = ""
    seed_companies: list[str] = field(default_factory=list)
    exclude_companies: list[str] = field(default_factory=list)

    # ── Convenience accessors for prompts ───────────────────────────────────────
    def representative_role(self) -> str:
        return self.role_types[0] if self.role_types else "Software Developer"

    def positioning_blurb(self) -> str:
        return " ".join((self.positioning or "").split())

    def industries_str(self) -> str:
        return ", ".join(self.target_industries)

    def role_types_str(self) -> str:
        return ", ".join(self.role_types)

    def strengths_str(self) -> str:
        return ", ".join(self.strengths)

    def locations_str(self) -> str:
        return ", ".join(self.locations)

    def is_excluded(self, company: str) -> bool:
        c = (company or "").strip().lower()
        return any(c == ex.strip().lower() for ex in self.exclude_companies)


def load_profile(path: str | None = None) -> Profile:
    """Load profile.yaml into a Profile. Returns an empty Profile if missing/invalid."""
    p = Path(path or settings.profile_path)
    if not p.exists():
        logger.warning("profile.yaml not found at %s — using empty profile", p)
        return Profile()
    try:
        data = yaml.safe_load(p.read_text()) or {}
    except Exception as e:
        logger.error("Failed to parse profile.yaml: %s", e)
        return Profile()

    known = {f.name for f in dataclasses.fields(Profile)}
    return Profile(**{k: v for k, v in data.items() if k in known})
