"""Slim FastAPI service for the Mac mini (Coolify + Cloudflare tunnel).

Endpoints:
  GET  /health → liveness probe (Coolify / Cloudflare healthcheck)
  POST /run    → trigger a digest run in the background (requires X-Run-Token)

A daily APScheduler job also triggers the digest at SCHEDULE_HOUR (set to -1 to
disable the schedule and rely on manual /run triggers only).
"""

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException

from personal_assistant.config import settings
from personal_assistant.db.models import init_db
from personal_assistant.pipeline import run_digest

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    init_db()
    if settings.schedule_hour is not None and settings.schedule_hour >= 0:
        _scheduler = BackgroundScheduler()
        _scheduler.add_job(run_digest, "cron", hour=settings.schedule_hour, minute=0, id="daily_digest")
        _scheduler.start()
        logger.info("Scheduler started — daily digest at %02d:00", settings.schedule_hour)
    else:
        logger.info("Scheduler disabled (SCHEDULE_HOUR < 0) — manual /run only")
    yield
    if _scheduler:
        _scheduler.shutdown(wait=False)


app = FastAPI(title="Job Digest Agent", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/run")
def run(background_tasks: BackgroundTasks, x_run_token: str = Header(default="")) -> dict:
    if not settings.run_token or x_run_token != settings.run_token:
        raise HTTPException(status_code=401, detail="invalid or missing X-Run-Token")
    background_tasks.add_task(run_digest)
    return {"status": "started"}
