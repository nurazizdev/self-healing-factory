# Defex Watch

A self-healing web data pipeline. It scrapes competitor and supplier pages, validates
every row against a schema, notices when a source page's structure changes underneath
it, repairs its own extraction rules, and emits the entire story as OpenTelemetry so
an operator can see what ran, how fast, and what broke.

Built at the Zero Downtime Hackathon (Bright Data / Port / SigNoz, San Francisco).

> A hardcoded HTML parser is not a data pipeline. This one notices when the web
> changes, repairs itself, and keeps the factory fed.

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
  repair engine rewrites rules/<source>.json   (heuristic | Claude Code | bdata heal)
         |
         v
  re-fetch, re-validate  ->  emit scraper.repaired  ->  Port approval  ->  released
```

The repair is a **file on disk**, not a runtime patch. Every heal is a `git diff` you
can review, revert, and audit. That is what makes it a factory rather than a script.

## Run it in 60 seconds

```bash
pip install -r requirements.txt
python lab/server.py          # terminal 1: the controlled break target
make demo                     # terminal 2: the whole narrative, unattended
```

`make demo` runs a healthy scrape, mutates the target page's DOM completely, shows
the pipeline detect the breakage, self-heal, recover every row, then runs the entire
thing again on the healed selectors to prove it is repeatable rather than rehearsed.

## Commands

| command | what it does |
|---|---|
| `make lab` | serve the controlled break target on :8099 |
| `make scrape` | fetch, validate, auto-heal if broken, store |
| `make mutate` / `make restore` | change / revert the target page structure |
| `make repair ENGINE=agent` | force a repair using Claude Code instead of the heuristic |
| `make serve` | the app on :8000 |
| `make status` | recent runs, row counts, OTel state |
| `make approve` | human gate: release the repair, tell Port + SigNoz |
| `make port` | bootstrap the Port workspace (blueprints, approval action, catalog) |
| `make demo` | the full story, one command |

Exit codes are load-bearing so Port can trigger runs and read results:
`0` clean, `2` broken, `3` repaired but awaiting human approval.

## The three tools

**Bright Data Scraper Studio** is the raw material. Driven entirely from the terminal
via `bdata scraper create|run|heal`, with the collector id and usage pinned in
`CLAUDE.md` so the coding agent reuses the scraper across sessions instead of
rebuilding one every time. Never the web dashboard.

**SigNoz** is the operator panel. `pipeline/telemetry.py` emits four spans, four
metrics, OTel logs, and, critically, `scraper.broken` / `scraper.repaired` as
first-class span events rather than log lines, so a judge can diagnose a failure
from the dashboard alone. With no OTel endpoint configured it degrades to console, so the pipeline never
dies because telemetry is down.

**Port** is the control room. It catalogs the sources, scrapers, runs and incidents,
and owns the `Approve Repaired Scraper` action: the human gate between an AI-proposed
extraction fix and that fix going live. Bright Data's own self-heal can land in a
`pending_answer` state awaiting acceptance of the proposed diff, and rather than
hiding that, we surface it as the approval step. The machine proposes, a person
decides, Port records who decided.

## Repair engines

| engine | how it heals | when to use |
|---|---|---|
| `heuristic` | re-derives CSS selectors from the changed DOM by matching content shape (price-like, stock-like, text-like) | default, deterministic, offline, never fails on camera |
| `agent` | Claude Code headless rewrites `rules/<source>.json` from the new HTML | the agentic path; falls back to heuristic automatically |
| `brightdata` | `brightdata scraper heal <collector_id>` + human `approve`/`--reject` | real Scraper Studio sources |

## Layout

```
schemas/listing.py     the row contract. fails -> scraper is broken
pipeline/telemetry.py  OTel. FROZEN NAMES block is the contract with SigNoz
pipeline/adapters.py   LocalAdapter (lab) + ScraperStudioAdapter (bdata CLI)
pipeline/repair.py     three healing engines
pipeline/run.py        fetch -> validate -> heal -> store
rules/*.json           version-controlled extraction rules. repairs land here
lab/                   the page we break on purpose
app/main.py            thin FastAPI. the app is the test run, not the product
```

`INTERFACE.md` holds the frozen contract between the pipeline and the
observability/control-plane work.
