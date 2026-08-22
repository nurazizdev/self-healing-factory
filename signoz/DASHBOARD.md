# SigNoz setup — ALREADY LIVE for this workspace

Workspace: `cuddly-kite.us2.signoz.cloud`. Everything below exists and is
running; this doc is the record of it (and how to rebuild it elsewhere).

## What's live

- **Exporter**: `.env` carries the us2 OTLP endpoint + ingestion key; traces,
  metrics, AND logs ship (grpc, 5s timeout, delta temporality — see note below).
- **Dashboard "Defex Watch Factory"** — 5 panels, all keyed to the FROZEN
  NAMES in `pipeline/telemetry.py`:
  | panel | query |
  |---|---|
  | Rows ingested (per source) | `scraper_rows_ingested`, increase, sum by `source` |
  | Scrape latency p90 (per stage) | `scrape_latency_ms.bucket`, rate, p90 by `stage` |
  | Breakages | `scraper_failures_total`, increase, sum by `source` |
  | Self-heals | `scraper_repairs_total`, increase, sum by `source` |
  | Failure count | `scraper_failures_total`, increase, sum |
  The live spec is exported to [dashboard.json](dashboard.json) (schemaVersion
  v6 — recreate via `POST /api/v2/dashboards` with `{"spec": <file>}`-shaped
  create, or rebuild panels per the table).
- **Alert "Scraper broken — repair loop engaged"**: `scraper_failures_total`
  (increase, sum) ABOVE 0, at least once in the last 5 minutes, severity
  critical, notifying channel `email-team`. This is the alert that fires on
  camera when `make demo` mutates the page.

## Why delta temporality (the gotcha worth telling judges about)

Each pipeline run is a short-lived CLI process, so with default cumulative
temporality every run emits ONE point on a brand-new series — rate/increase
need two points and chart nothing. `pipeline/telemetry.py` therefore sets
`OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=DELTA`, making every
counter point a self-contained delta that charts immediately.

## Where the story lives in traces

Traces → service `defex-watch` → span `scrape.run`. A broken-then-healed run
shows `scrape.fetch` → `scrape.validate` → `scrape.repair` → `scrape.fetch` →
`scrape.validate`, with span events `scraper.broken` and `scraper.repaired`
(reason + rows recovered in attributes). `release.approved` appears on the
approval run from `make approve` / demo step 4.
