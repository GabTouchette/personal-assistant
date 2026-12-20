# Job Digest Agent (company-first)

An autonomous, **passive** job agent built for quality over quantity. Instead of
chasing job-board listings, it targets the *companies* where your experience shines —
even ones with no current opening — and emails you a curated digest.

On each run it:

1. **Discovers target companies** that fit your `profile.yaml` (seed list + Claude
   web search expands it), capped per run.
2. **Checks each company for openings** via Claude web search / fetch of their
   careers page (no job-board API).
3. For a company **with a new opening** → tailors a CV (PDF), finds the key people,
   and drafts application outreach.
4. For a company **with no opening** (first time seen) → a lightweight *watch* entry:
   why it fits + key people + a **speculative** outreach draft (CV generated later,
   on-demand, when a real opening appears).
5. **Emails one two-section digest** — open roles (CVs attached) + companies to watch.
   Quiet by design: nothing new → no email.

CVs stay honest (no invented experience; "Developer", never "Engineer", per Quebec OIQ).

## Architecture

```
profile.yaml ─▶ discover companies (web search) ─▶ per company: detect openings
                                                      ├─ opening  → score → tailor CV + people + application outreach
                                                      └─ none     → watch entry: why-fit + people + speculative outreach
                              ─▶ one two-section digest  ─▶ mark processed (dedup across runs)
```

```
personal_assistant/
├── cli.py              # pa run | serve | init-db
├── config.py           # settings via pydantic-settings + .env
├── profile.py          # loads profile.yaml (targeting profile)
├── pipeline.py         # run_digest() — company-first orchestration
├── websearch.py        # shared Claude web_search/web_fetch helper
├── companies/
│   ├── discovery.py    # discover_companies() — fitting companies via web search
│   └── openings.py     # find_openings() — per-company careers search
├── analyzer/           # keyword_scorer.py + relevance.py (light opening filter)
├── cv/                 # base_cv*.yaml, tailoring.py (Claude), generator.py (PDF)
├── people/
│   ├── research.py     # find_key_people() via web search
│   └── outreach.py     # application + speculative notes/emails (text)
├── notifier/digest.py  # two-section digest email
├── db/                 # models.py (Company + Job) + queries.py
└── server/app.py       # FastAPI: /health + POST /run + daily scheduler
```

## The profile (`profile.yaml`)

The single human-edited file that drives discovery, opening-matching, and outreach
tone: target industries/sub-domains (e.g. *ocular medtech*), role types, your
standout strengths, locations, company size, **seed companies**, and exclusions
(e.g. your current employer). Copy `profile.example.yaml` to start, or edit the
shipped `profile.yaml`. Leave `seed_companies: []` to discover from scratch.

## Quick start

```bash
uv sync
cp .env.example .env      # fill in keys (below)
# edit profile.yaml (seed companies, tweak industries/strengths)
uv run pa init-db
uv run pa run             # one digest run → check your inbox
```

### Required env vars

- `ANTHROPIC_API_KEY`
- `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` — Gmail app password (not your login password)
- `RUN_TOKEN` — secret for the `POST /run` trigger

Scoring of openings also reads `output/user_preferences.json` (skills, domains,
deal-breakers) as a light filter; `profile.yaml` is the primary targeting source.

## Running the server

```bash
uv run pa serve          # http://localhost:8080
```

- `GET /health` → `{"status":"ok"}`
- `POST /run` with header `X-Run-Token: <RUN_TOKEN>` → triggers a run in the background
- Daily schedule at `SCHEDULE_HOUR` (set `SCHEDULE_HOUR=-1` to disable)

```bash
curl -X POST http://localhost:8080/run -H "X-Run-Token: $RUN_TOKEN"
```

## Deploying on the Mac mini (Coolify + Cloudflare, like IDontCook)

- Coolify builds this repo's branch from the `Dockerfile`; each push redeploys.
- Public reachability via the Cloudflare tunnel; healthcheck on `/health`.
- Set the env vars above in Coolify. Mount a volume so `jobs.db` (companies +
  openings dedup state) and `output/` (generated CVs) survive redeploys.
- The daily digest runs in-process via APScheduler; trigger manually with `POST /run`.
```
