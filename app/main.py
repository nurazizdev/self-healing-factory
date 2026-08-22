"""Thin FastAPI surface. Deliberately ugly.

The hackathon brief says the app is the test run, not the product, so this exists
only to prove the scraped data is fresh, structured, and actually used. Track B
can swap the frontend; the JSON endpoints are the contract.
"""
from __future__ import annotations
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pipeline import store
from pipeline import telemetry as t  # importing bootstraps OTel + loads .env

app = FastAPI(title="Defex Watch", version="0.1.0")

if t.enabled():
    try:
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        FastAPIInstrumentor.instrument_app(app)
    except Exception as e:  # instrumentation must never take the app down
        print(f"[telemetry] fastapi instrumentation unavailable ({e})")


@app.get("/health")
def health():
    runs = store.recent_runs(1)
    return {"status": "ok", "rows": len(store.all_listings()),
            "last_run": runs[0] if runs else None}


@app.get("/items")
def items(source: str | None = None):
    return {"items": store.all_listings(source)}


@app.get("/changes")
def changes():
    return {"changes": store.recent_changes()}


@app.get("/runs")
def runs():
    return {"runs": store.recent_runs()}


@app.get("/", response_class=HTMLResponse)
def index():
    rows = store.all_listings()
    runs_ = store.recent_runs(6)
    trs = "".join(
        f"<tr><td>{r['source']}</td><td>{r['name']}</td><td>${r['price_usd']:.2f}</td>"
        f"<td>{'yes' if r['in_stock'] else 'no'}</td><td>{r['scraped_at'][:19]}</td></tr>"
        for r in rows) or "<tr><td colspan=5>no data yet, run: make scrape</td></tr>"
    badge = {"ok": "#7fd", "broken": "#f66", "repaired": "#fd7"}
    rl = "".join(
        f"<li><span style='color:{badge.get(r['status'],'#aaa')}'>{r['status']}</span> "
        f"{r['source']} rows={r['rows']} <em>{r['detail'][:70]}</em></li>" for r in runs_)
    return f"""<!doctype html><html><head><meta charset=utf-8><title>Defex Watch</title>
<style>body{{font-family:system-ui;background:#0d0d0d;color:#eee;margin:40px}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #2a2a2a;padding:8px}}
th{{background:#181818;text-align:left}}h1{{font-weight:600}}li{{margin:4px 0}}em{{color:#888}}</style>
</head><body><h1>Defex Watch</h1>
<p>self-healing market monitor &middot; {len(rows)} rows</p>
<h3>recent runs</h3><ul>{rl}</ul>
<h3>data</h3><table><tr><th>source</th><th>name</th><th>price</th><th>in stock</th><th>scraped</th></tr>
{trs}</table></body></html>"""
