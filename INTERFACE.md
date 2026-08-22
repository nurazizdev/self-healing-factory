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
spans    scrape.fetch   scrape.validate   scrape.repair
events   scraper.broken   scraper.repaired   release.approved
metrics  scraper_rows_ingested   scrape_latency_ms
         scraper_failures_total  scraper_repairs_total
span attributes: source, adapter, row_count, engine, reason
```

Track B: set `OTEL_EXPORTER_OTLP_ENDPOINT` and `OTEL_EXPORTER_OTLP_HEADERS` from the
SigNoz Cloud onboarding screen and `telemetry.py` lights up automatically. With no
env vars it falls back to console, so Track A can work with zero SigNoz access.

**Data.** `schemas/listing.py` is the row contract. `app/main.py` exposes
`/health`, `/items`, `/changes`, `/runs` as JSON. Restyle the HTML freely; do not
change the JSON shapes.

**Port.** Entities to model: `DataSource`, `Scraper`, `Run`, `Incident`, `Release`.
Self-service action `Approve Repaired Scraper` should shell out to:

```bash
python -m pipeline.run scrape --source <source>
```

and read the exit code: `0` released, `2` still broken, `3` awaiting approval.
Bright Data's own self-heal can land in `pending_answer` requiring a human to accept
the proposed extraction diff. That is not a bug to hide. That pending state IS the
human approval gate, and Port is where we surface it. Say that out loud to the judges.

## Integration checkpoints
- **15:00** Track B points OTel at SigNoz, we run `make demo` together, confirm
  `scraper.broken` and `scraper.repaired` land as events in SigNoz.
- **15:45** Port action triggers `make scrape` and shows the exit code.
- **16:15** full rehearsal, twice.
- **16:30** freeze. No new features after this, only README and video.
