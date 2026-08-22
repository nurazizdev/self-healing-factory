# Track A / Track B interface contract

Freeze these. Everything else on either side can change freely.

## Ownership

| Track A (Husan)                | Track B (teammate)                     |
|--------------------------------|----------------------------------------|
| Bright Data CLI + collectors   | OTel exporter config -> SigNoz         |
| `rules/*.json`, `CLAUDE.md`    | SigNoz dashboards + alert rule          |
| `pipeline/` (fetch/validate/repair/store) | Port workspace, catalog, approval action |
| `lab/` break target            | Port MCP connector wiring               |
| demo script + video            | frontend polish on `app/` if time       |

## The contract

**Telemetry.** Track A only ever calls `span()`, `event()`, `incr()` from
`pipeline/telemetry.py`. Track B owns everything below that line. These names are
frozen and the dashboards key off them:

```
spans    scrape.run (root)   scrape.fetch   scrape.validate   scrape.repair
events   scraper.broken   scraper.repaired   release.approved
metrics  scraper_rows_ingested   scrape_latency_ms
         scraper_failures_total  scraper_repairs_total
span attributes:  source, adapter, row_count, engine, stage
event attributes: reason, rows_found, rows_valid, rows_recovered, detail, by
```

Track B: set `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` from the
SigNoz Cloud onboarding screen and `telemetry.py` lights up automatically. With no
env vars it falls back to console, so Track A can work with zero SigNoz access.

**Data.** `schemas/listing.py` is the row contract. `app/main.py` exposes
`/health`, `/items`, `/changes`, `/runs` as JSON. Restyle the HTML freely; do not
change the JSON shapes.

**Port.** Entities modeled (all created by `make port`): `Project`, `Service`,
`DataSource`, `Scraper`, `Run`, `Incident`, `Release`. The self-service action
`Approve Repaired Scraper` is a DAY-2 UPSERT_ENTITY action on the incident
blueprint that sets `status=approved` and records who approved — zero backend
needed. The same gate runs from the terminal via `make approve`
(scripts/approve.py), which emits `release.approved` to SigNoz, creates the
release entity, records the released run, and accepts any Bright Data heal
parked in `pending_answer` (`brightdata scraper approve`). Exit codes remain
the CLI contract Port can read: `0` clean, `2` broken, `3` repaired-and-
quarantined awaiting approval.

Bright Data's own self-heal can land in `pending_answer` requiring a human to accept
the proposed extraction diff. That is not a bug to hide. That pending state IS the
human approval gate, and Port is where we surface it. Say that out loud to the judges.

## Integration checkpoints — ALL DONE
OTel -> SigNoz confirmed (events land as span events); Port workspace bootstrapped
with the approval action; full demo rehearsed twice back-to-back, exit 0/0.
