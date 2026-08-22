# CLAUDE.md

Project rules for Defex Watch. Claude Code reads this automatically every session.
This file existing and being *used* is a named judging criterion for the Bright
Data track ("save your scraper settings inside your project rules file so your
assistant reuses them automatically").

## What this is
A self-healing market/BOM monitor. Scrapes competitor and supplier pages, validates
every row against a schema, detects when a source page's structure changes, repairs
its own extraction rules, and emits the whole story as OpenTelemetry.

## Scraper rules (Bright Data)

Two Bright Data paths, both terminal-only. Zone + key live in `.env`
(`BRIGHTDATA_API_KEY`, `BRIGHTDATA_ZONE=web_unlocker1`).

**Web Unlocker API** (live now): sources with `"adapter": "unlocker"` in
`rules/<source>.json` fetch through `https://api.brightdata.com/request` and
extract with the version-controlled CSS selectors. Refresh the real data with:

```bash
make scrape SOURCE=bookstore
```

**Scraper Studio CLI** (`"adapter": "scraper_studio"`):
auth once, then reuse the collector across sessions. Never open the web dashboard.

```bash
npx -y -p @brightdata/cli brightdata login    # or: npm i -g @brightdata/cli
brightdata scraper create <url> "extract product name, price in USD, and stock status"
brightdata scraper run <collector_id> <url>
brightdata scraper heal <collector_id> "<what changed>"
brightdata scraper approve <collector_id>     # or --reject: the human gate on AI heals
```

Pinned collectors (committed, reuse these — do NOT create new ones):

```
SCRAPER_STUDIO_COLLECTOR_ID=<collector_id>   # webscraper.io e-commerce
COMPETITOR_A_USAGE="brightdata scraper run <collector_id> https://webscraper.io/test-sites/e-commerce/allinone"
```

To refresh the competitor data: `make scrape SOURCE=competitor_a`

Free tier is 5,000 credits/month; Scraper Studio bills 1 credit per page load.
`scraper create` can hit a 429 concurrency cap (max 3 parallel AI generations);
the CLI backs off and retries automatically, so let it sit rather than re-running.

## How to run anything

```bash
make lab        # terminal 1: controlled break target on :8099
make scrape     # fetch -> validate -> auto-heal if broken -> quarantine -> store
make mutate     # break the target page on purpose (structure v1 -> v2)
make restore    # put it back
make approve    # human gate: release the repair, tell Port + SigNoz + Bright Data
make port       # bootstrap the Port workspace (blueprints, action, services, catalog)
make serve      # the app on :8000
make test       # offline tests: heal, schema tripwire, broken threshold
make demo       # the entire narrative, unattended, for the video
make status     # what the factory has recorded
```

## Factory rules (non-negotiable, these are the judging criteria)

1. Every scraped row validates against `schemas/listing.py`. No schema, no ingest.
2. Breakage and repair are **OTel events**, never `print()`. Use
   `telemetry.event(EVENT_BROKEN, ...)` / `EVENT_REPAIRED`. The SigNoz criterion is
   explicitly "first-class signals, not buried log lines".
3. A repair means **rewriting `rules/<source>.json` on disk**, so every heal shows up
   as a reviewable `git diff`. Never patch selectors at runtime in memory.
4. Extraction rules live in `rules/*.json`. Never hardcode a selector in Python.
5. Exit codes are load-bearing: 0 ok, 2 broken, 3 awaiting human approval.
6. Anything that changes released behaviour goes through the Port approval action
   before it is marked released.

## Adding a source
Copy `rules/competitor_a.json`, set `url` and `collector_id`, then
`make scrape SOURCE=<name>`. Do not touch `pipeline/` to add a source.

## Do not
- Do not add a frontend framework. The app is the test run, not the product.
- Do not rename anything in the FROZEN NAMES block of `pipeline/telemetry.py`
  without telling Track B; SigNoz dashboards are keyed to those strings.
- Do not commit `.env`.
