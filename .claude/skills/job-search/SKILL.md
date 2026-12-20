---
name: job-search
description: Live job-search co-pilot for Gabriel. Finds target companies (open listings + fresh funding/hiring signals), the key people to contact, and records everything in tracker.json + a standalone dashboard. Runs on the Claude Code subscription (no API credits). Invoke when Gabriel wants to do a job-search run or review/update his pipeline.
---

# Job Search Co-pilot

A **live, interactive** job search run — not a batch job. Runs here in Claude Code on
Gabriel's subscription (no API credits). You surface candidates, he reacts, you converge,
and you record the state so each run gets smarter.

## Files (all in repo root)

- `profile.yaml` — targeting profile (industries, roles, strengths, locations, seniority).
- `tracker.json` — **source of truth**. Every company ever surfaced, with status, source,
  openings, people, and notes (incl. Gabriel's own `user_notes`). Read it first; update it at
  the end of every run — and read each kept listing's `user_notes` before round 2.
- `dashboard.html` — standalone Kanban board view of `tracker.json` (double-click, no server).
- `build_dashboard.py` — injects `tracker.json` into `dashboard.html`. Run after editing the tracker.

## How to run a session

1. **Load state.** Read `profile.yaml` and `tracker.json`. Know what's already tracked so you
   don't re-surface the same companies (dedupe by name, case-insensitive).

2. **Find — two strategies only** (the "knowledge-first" list from memory was dropped — Gabriel
   found it low-value):
   - **Listing-first:** search job boards / ATS pages for live roles matching `role_types` +
     `locations`. Work back to company + role.
   - **Signal-first:** search recent (last ~6–12 mo) funding rounds, hiring news, new offices,
     launches in the `target_industries`. "Just raised → hiring" is a strong signal.
   Use the built-in `WebSearch` / `WebFetch` tools (subscription, not API).

3. **Verify every link before showing it.** Aggregator links (expertini, jooble, jobgether,
   lever/indeed reposts) frequently 404. `WebFetch` the careers page and prefer the company's
   **official ATS** (lever.co, smartrecruiters.com, recruitee.com, ashbyhq.com, greenhouse.io)
   or the company's own site. Never present a link you haven't confirmed resolves.

4. **Calibrate seniority.** Gabriel graduated (B.Eng, Polytechnique) in 2025 — low total YOE.
   Don't lead with senior roles that want 5+ years. Weight **intermediate / mid-level**; include
   select senior roles where the fit is strong, but flag the YOE stretch. Never use "Engineer"
   (Quebec OIQ) — use "Developer".

5. **Present a batch** grouped by source, each with: why-fit (1 line), verified website / careers
   link, any live opening. Then **ask him to react**. He triages on the board with **Keep / Discard**
   (no scoring). Only research key people for companies he keeps (efficient).

6. **Round 2 — deep-dive the Kept listings:** this is where CV tailoring, people research, and
   application prep happen. **First read each listing's `user_notes`** — Gabriel leaves comments
   there (CV angle, who to contact, prep). Confirm site/LinkedIn/careers, list live openings, find
   up to ~2–3 key people (recruiter, hiring/eng manager, eng lead) via web search — real,
   corroborated names only, each with a LinkedIn link. Don't invent people.

7. **Update the tracker** (see schema below): add new companies (status `""` = Inbox), fill
   `openings` / `people`, update `last_touched` and top-level `updated_at`. Preserve Gabriel's
   `status` and `user_notes`. Then run `python3 build_dashboard.py` and tell him to open
   `dashboard.html`.

## tracker.json schema

```jsonc
{
  "updated_at": "YYYY-MM-DD",
  "companies": [{
    "id": "kebab-name",          // stable, unique
    "name": "...",
    "status": "" | "kept" | "applied" | "interviewing" | "offer" | "discarded",  // "" = Inbox
    "source": "listing|signal",
    "description": "a few lines on the company",
    "why_fit": "one line",
    "website": "...", "linkedin": "...", "careers_url": "...",
    "location": "...", "domain": "...",
    "openings": [{"title":"...","url":"...","description":"role summary","note":"caveat","found_at":"YYYY-MM-DD"}],
    "people":   [{"name":"...","title":"...","linkedin":"...","why":"..."}],
    "notes": "your context/caveats (read-only in the dashboard)",
    "user_notes": "",            // Gabriel's own comments — editable in the dashboard; read for round 2
    "first_seen": "YYYY-MM-DD", "last_touched": "YYYY-MM-DD"
  }]
}
```

**Empty by default.** New companies you add start with `status: ""` (Inbox) and
`user_notes: ""` — blank is how Gabriel sees what he hasn't triaged yet. Do NOT pre-fill status
or his notes. Put your own assessment in `why_fit`, `notes`, and each opening's `note`.

### Status / board model (Kanban)
Columns: **Inbox** (`""`) → **Kept** (`kept`) → **Applied** (`applied`) →
**Interviewing** (`interviewing`) → **Offer** (`offer`), plus **Discarded** (`discarded`).
Triage is **Keep / Discard**, not scoring: Gabriel keeps a listing to advance it or discards it
to clear the backlog. There are no rating inputs — his feedback lives in **`user_notes`** (free
text he edits per listing, which you read before round 2). When he exports his dashboard edits,
preserve `status` and `user_notes` on merge.

## Guardrails
- Never fabricate companies, people, funding figures, or URLs. Mark unverified leads clearly
  (name suffixed `(unverified)`, note why, no asserted URL) rather than asserting them.
- Exclude anything in `profile.exclude_companies` (currently LightX Innovations — his employer).
- Dates: today's date is injected in context; convert "last year" etc. to absolute.
