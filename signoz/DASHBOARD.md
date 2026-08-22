# SigNoz setup — 10 minutes, keyed to the FROZEN NAMES in pipeline/telemetry.py

## 1. Wire the exporter (2 min)

From the SigNoz Cloud onboarding screen (or Settings → Ingestion Settings),
paste into `.env`:

```
OTEL_EXPORTER_OTLP_ENDPOINT=https://ingest.<region>.signoz.cloud:443
OTEL_EXPORTER_OTLP_HEADERS=signoz-ingestion-key=<YOUR_KEY>
```

Run `make scrape` — `make status` should now say `otel: LIVE -> SigNoz`.
Traces land under service **defex-watch**.

## 2. Dashboard "Defex Watch Factory" (5 min)

New Dashboard → add these panels (all metrics exist once one demo has run):

| panel | type | query |
|---|---|---|
| Rows ingested | Time series | `scraper_rows_ingested` (Sum), group by `source` |
| Scrape latency | Time series | `scrape_latency_ms` (p90), group by `stage` |
| Breakages | Time series (bar) | `scraper_failures_total` (Sum) |
| Self-heals | Time series (bar) | `scraper_repairs_total` (Sum) |
| Run health | Value | `scraper_failures_total` (Sum, last 30m) |

## 3. Alert: "Scraper broken" (3 min)

Alerts → New Alert → Metrics-based:
- query: `scraper_failures_total`, Sum, evaluated every 1 min
- condition: **above 0** in the last 5 min
- name it `Scraper broken — repair loop engaged`

This is the alert that fires on camera in the demo when the page mutates.

## 4. Where the story lives in traces

Traces → service `defex-watch` → span `scrape.run`. A broken-then-healed run
shows child spans `scrape.fetch` → `scrape.validate` → `scrape.repair` →
`scrape.fetch` → `scrape.validate`, with span events `scraper.broken` and
`scraper.repaired` (attributes carry the reason and rows recovered).
`release.approved` appears on the approval run from `make approve` / demo step 4.
