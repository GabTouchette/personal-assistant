from pathlib import Path

from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # ── Anthropic ──────────────────────────────────────────────────────────────
    anthropic_api_key: str = ""
    cv_model: str = "claude-opus-4-8"        # CV tailoring + cover email (quality matters)
    research_model: str = "claude-sonnet-5"  # discovery / openings / people (web search — fast)
    outreach_model: str = "claude-sonnet-5"  # connection notes + cold emails
    scoring_model: str = "claude-haiku-4-5"  # cheap borderline-job classifier

    # ── Email (Gmail SMTP) ─────────────────────────────────────────────────────
    gmail_address: str = ""
    gmail_app_password: str = ""
    recipient_email: str = ""  # where the digest is sent; defaults to gmail_address

    # ── Server ─────────────────────────────────────────────────────────────────
    run_token: str = ""   # required header token for POST /run
    port: int = 8080
    schedule_hour: int = 8  # daily digest run hour (server local time); -1 disables

    # ── Database / logging ─────────────────────────────────────────────────────
    database_url: str = f"sqlite:///{BASE_DIR / 'jobs.db'}"
    log_level: str = "INFO"

    # ── Targeting / scoring criteria ───────────────────────────────────────────
    home_city: str = "Montreal"            # used by the keyword scorer
    min_salary: int = 80_000
    max_experience_years: int = 3
    relevance_threshold: int = 50          # light filter on detected openings

    # Company-first discovery caps (keep the search curated and cheap)
    max_discovered_per_run: int = 8        # new companies Claude may discover per run
    max_opening_checks_per_run: int = 12   # companies checked for openings per run
    # 50/50 digest split: equal ceilings for companies WITH vs WITHOUT a listing.
    top_n: int = 5                         # companies WITH an opening (CV + outreach)
    max_watch_per_run: int = 5             # companies WITHOUT an opening (watch + speculative)
    max_people_per_job: int = 3            # key people researched per job/company

    # ── Paths ──────────────────────────────────────────────────────────────────
    profile_path: str = str(BASE_DIR / "profile.yaml")
    output_dir: str = str(BASE_DIR / "output")
    cv_template_dir: str = str(BASE_DIR / "personal_assistant" / "cv" / "templates")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    @property
    def recipient(self) -> str:
        """Digest recipient — falls back to the sending Gmail address."""
        return self.recipient_email or self.gmail_address


settings = Settings()
