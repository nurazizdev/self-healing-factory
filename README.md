# Defex Watch

A web scraper that fixes itself.

We scrape competitor and supplier pages for prices and stock. The problem with
scrapers is that the web moves: a site ships a redesign and your scraper dies
quietly. Defex Watch notices the breakage, rewrites its own extraction rules,
and then — this is the important part — **waits for a human to approve the fix
before the new data ships**. Everything it does is visible in SigNoz, and every
run, incident and approval is recorded in Port.

Built in a day at the Zero Downtime Hackathon (Bright Data / Port / SigNoz, San Francisco).

## Try it (no accounts or keys needed)

```bash
pip install -r requirements.txt
python lab/server.py      # terminal 1 - the page we break on purpose
make demo                 # terminal 2 - the whole story, unattended
```

The demo does a healthy scrape, then mutates the target page's HTML completely,
watches the pipeline detect the break and heal itself, holds the repaired data
in quarantine (exit code 3) until the approval step, releases it, and runs
clean again to show it wasn't a one-off. Runs fine with zero credentials:
telemetry falls back to console and Port sync just skips.

To light up the live SigNoz/Port/Bright Data surfaces: `cp .env.example .env`
and fill in the keys (each one is explained in the file).

## Why this is a "factory" and not a script

- **Repairs are files, not patches.** A heal rewrites `rules/<source>.json` on
  disk, so every fix is a `git diff` you can review or revert.
- **The gate is enforced, not decorative.** After a self-heal, every scrape
  keeps returning exit 3 and refuses to ingest until someone runs
  `make approve` (or clicks the action in Port). We tested skipping it — you
  can't.
- **Exit codes are the API**: 0 clean, 2 broken, 3 repaired-but-quarantined.
  That's how Port (or any CI) reads a run without parsing logs.
- **It degrades instead of dying.** No SigNoz endpoint? Console telemetry. No
  Port creds? Sync skips. A bad repair? Recorded as `repair_failed`, exit 2.

## Commands

| command | what it does |
|---|---|
| `make lab` | serve the break target on :8099 |
| `make scrape` | fetch → validate → heal if broken → quarantine → store |
| `make scrape SOURCE=bookstore` | real site via Bright Data Web Unlocker |
| `make scrape SOURCE=competitor_a` | real site via a Scraper Studio AI collector |
| `make mutate` / `make restore` | break / un-break the target page |
| `make repair ENGINE=agent` | heal using Claude Code instead of the heuristic |
| `make approve` | the human gate: release a repair (updates Port, SigNoz, Bright Data) |
| `make port` | build the whole Port workspace from code |
| `make serve` | the app on :8000 |
| `make test` | offline tests: heal, schema tripwire, broken threshold |
| `make demo` | everything above in one command |

## The three sponsor tools

**Bright Data** — two integrations, both driven from the terminal only.
`bookstore` fetches a real site through the Web Unlocker API and extracts with
our versioned CSS rules. `competitor_a` runs a Scraper Studio collector that
Bright Data's AI built from one English sentence (`<collector_id>` —
pinned in `CLAUDE.md` and `rules/competitor_a.json` so a coding assistant
reuses it instead of making a new one). When that source breaks, the heal goes
through `brightdata scraper heal`, and its pending-approval state is exactly
the human gate we surface in Port.

**SigNoz** — the pipeline emits spans (`scrape.run` → fetch → validate →
repair), metrics (rows, latency, failures, repairs), and logs. Breakage and
repair are span *events*, not log lines, so you can diagnose a run from the
trace alone. One gotcha we hit: short-lived CLI runs need delta temporality or
counters never chart — see `signoz/DASHBOARD.md` for that story, the dashboard
spec (`signoz/dashboard.json`), and the alert that fires when a scraper breaks.

**Port** — the control room. `make port` builds it all from code: project,
services, data sources, scrapers, runs, incidents, releases, plus the
"Approve Repaired Scraper" action and a Factory Control Room page with our
goals, technical choices and risk factors. Every pipeline run reports itself
into the catalog. The Port action records who approved; `make approve` does
the actual release bookkeeping.

## Where the live stuff is

- SigNoz: workspace `cuddly-kite.us2.signoz.cloud` → dashboard **Defex Watch
  Factory**, alert **"Scraper broken — repair loop engaged"**
- Port: **Factory Control Room** page + the full catalog
- App: http://localhost:8000 (`/health`, `/items`, `/changes`, `/runs`)

## Repo layout

```
schemas/listing.py        the row contract - rows that fail it mean "broken"
pipeline/run.py           fetch -> validate -> heal -> quarantine -> store
pipeline/adapters.py      local (lab) / Web Unlocker / Scraper Studio fetchers
pipeline/repair.py        heal engines: heuristic -> agent -> brightdata
pipeline/telemetry.py     OTel wiring (frozen names = the SigNoz contract)
pipeline/port_sync.py     every run/incident lands in Port
scripts/port_bootstrap.py the Port workspace as code (make port)
scripts/approve.py        the human gate (make approve)
scripts/demo.sh           the demo narrative (make demo)
rules/*.json              versioned extraction rules - heals rewrite these
signoz/                   dashboard spec + alert notes
port/                     control room page spec
tests/                    offline tests (make test)
lab/                      the page we break on purpose
app/main.py               small FastAPI app - the app is the test run
```

More: `RUNBOOK.md` (operating + troubleshooting), `INTERFACE.md` (the frozen
telemetry/Port contract), `VIDEO.md` (demo video script).
