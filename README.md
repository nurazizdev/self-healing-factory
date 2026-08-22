# Defex Watch

A self-healing web data pipeline. It scrapes competitor and supplier pages, validates
every row against a schema, notices when a source page's structure changes underneath
it, repairs its own extraction rules, **quarantines the repaired data until a human
approves the release**, and emits the entire story as OpenTelemetry so an operator can
see what ran, how fast, and what broke.

Built at the Zero Downtime Hackathon (Bright Data / Port / SigNoz, San Francisco).

> A hardcoded HTML parser is not a data pipeline. This one notices when the web
> changes, repairs itself, asks permission, and keeps the factory fed.

## The loop

```
  brightdata scraper run     ->  raw JSON
         |
         v
  pydantic schema validate   ->  clean?  --yes-->  SQLite  ->  FastAPI  ->  app
         |                                              |
         no                                        scraper_rows_ingested
         |
         v
  emit scraper.broken (OTel event)  ->  SigNoz alert fires
         |
         v
  repair engine rewrites rules/<source>.json   (heuristic | Claude Code | brightdata heal)
         |
         v
  re-validate  ->  scraper.repaired  ->  QUARANTINE (exit 3)  ->  human approves  ->  released
```

The repair is a **file on disk**, not a runtime patch. Every heal is a `git diff` you
can review, revert, and audit. And a heal that was never approved stays quarantined —
re-running the scrape without `make approve` keeps returning exit 3. That is what
makes it a factory rather than a script.

## Run it in 60 seconds

```bash
pip install -r requirements.txt
python lab/server.py          # terminal 1: the controlled break target
make demo                     # terminal 2: the whole narrative, unattended
```

**No accounts or keys needed for the demo** — it runs against the local lab source
with console telemetry and Port sync skipped. To light up the live surfaces,
`cp .env.example .env` and fill in the Bright Data / SigNoz / Port credentials
(every variable is documented in the file).

`make demo` runs a healthy scrape, mutates the target page's DOM completely, shows
the pipeline detect the breakage and self-heal, quarantines the repaired data behind
exit 3 until the human approval gate releases it, then runs clean on the healed
selectors to prove it is repeatable rather than rehearsed.

## Commands

| command | what it does |
|---|---|
| `make lab` | serve the controlled break target on :8099 |
| `make scrape` | fetch, validate, auto-heal if broken, store (default source: lab) |
| `make scrape SOURCE=bookstore` | real site through **Bright Data Web Unlocker** |
| `make scrape SOURCE=competitor_a` | real site through a **Scraper Studio AI collector** |
| `make mutate` / `make restore` | change / revert the target page structure |
| `make repair ENGINE=agent` | force a repair using Claude Code instead of the heuristic |
| `make approve` | human gate: release the repair, tell Port + SigNoz (+ `brightdata scraper approve`) |
| `make port` | bootstrap the Port workspace (blueprints, approval action, services, catalog) |
| `make serve` | the app on :8000 (service `defex-watch-api` in SigNoz) |
| `make test` | fast offline tests: heal, schema tripwire, broken threshold |
| `make status` | recent runs, row counts, OTel state |
| `make demo` | the full story, one command |

Exit codes are load-bearing so Port can trigger runs and read results:
`0` clean, `2` broken, `3` repaired but quarantined awaiting human approval.

## Operator surfaces (live)

- **SigNoz** (`cuddly-kite.us2.signoz.cloud`): dashboard **"Defex Watch Factory"**
  (rows, latency p90 per stage, breakages, self-heals) and alert **"Scraper broken —
  repair loop engaged"** (fires on any failure within 5 min). Panel and alert specs:
  [signoz/DASHBOARD.md](signoz/DASHBOARD.md), exported dashboard:
  [signoz/dashboard.json](signoz/dashboard.json). The API reports as service
  `defex-watch-api`, the pipeline as `defex-watch`.
- **Port**: the **"Factory Control Room"** page (goals, technical choices, risk
  factors + live Runs and Incidents tables), the **Approve Repaired Scraper** action
  on incidents, and a catalog of services, sources, scrapers, runs, incidents and
  releases — all created as code by `make port`.
- **The app**: http://localhost:8000 (`/health`, `/items`, `/changes`, `/runs`).

## The three tools

**Bright Data** is the raw material, two ways, both terminal-only. Sources with
`"adapter": "unlocker"` fetch real sites through the **Web Unlocker API**
(`make scrape SOURCE=bookstore`) and extract with version-controlled CSS rules.
Sources with `"adapter": "scraper_studio"` run an **AI-built collector**
(`brightdata scraper create|run|heal|approve`) — ours is `<collector_id>`,
pinned in `CLAUDE.md` and `rules/competitor_a.json` so any coding assistant reuses
it instead of rebuilding one. Never the web dashboard.

**SigNoz** is the operator panel. `pipeline/telemetry.py` emits four spans, four
metrics, OTel logs, and, critically, `scraper.broken` / `scraper.repaired` as
first-class span events rather than log lines, so a judge can diagnose a failure
from the dashboard alone. Short-lived CLI runs export **delta temporality** so every
run charts. With no OTel endpoint configured it degrades to console, so the pipeline
never dies because telemetry is down.

**Port** is the control room. It catalogs the project, services, sources, scrapers,
runs and incidents, and owns the `Approve Repaired Scraper` action: the human gate
between an AI-proposed extraction fix and that fix going live. The Port action
records the decision (and who made it); `make approve` executes the release —
emitting `release.approved`, creating the release entity, and accepting any Bright
Data heal parked in `pending_answer`. The machine proposes, a person decides, Port
records who decided.

## Repair engines

| engine | how it heals | when to use |
|---|---|---|
| `heuristic` | re-derives CSS selectors from the changed DOM by matching content shape; escalates to the agent if it can't | default, deterministic, offline |
| `agent` | Claude Code headless rewrites `rules/<source>.json` from the new HTML | the agentic path; falls back to heuristic automatically |
| `brightdata` | `brightdata scraper heal <id> "<what changed>"` + human `approve`/`--reject` | real Scraper Studio sources (pinned in `rules/competitor_a.json`) |

## Layout

```
schemas/listing.py       the row contract. fails -> scraper is broken
pipeline/telemetry.py    OTel. FROZEN NAMES block is the contract with SigNoz
pipeline/adapters.py     LocalAdapter (lab) + UnlockerAdapter (Web Unlocker API)
                         + ScraperStudioAdapter (brightdata CLI)
pipeline/repair.py       three healing engines with a two-rung escalation ladder
pipeline/run.py          fetch -> validate -> heal -> quarantine -> store
pipeline/port_sync.py    pushes every run/incident to the Port catalog
scripts/port_bootstrap.py  builds the Port workspace as code (make port)
scripts/approve.py       the human gate (make approve)
scripts/demo.sh          the on-camera narrative (make demo)
rules/*.json             version-controlled extraction rules. repairs land here
signoz/                  exported dashboard spec + alert definition
tests/                   offline tests for heal, schema, thresholds (make test)
lab/                     the page we break on purpose
app/main.py              thin FastAPI, OTel-instrumented. the app is the test run
RUNBOOK.md               operator runbook + troubleshooting
VIDEO.md                 the demo video script
```

`INTERFACE.md` holds the frozen contract between the pipeline and the
observability/control-plane work.
