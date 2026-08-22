"""OTel wiring. THIS FILE IS THE INTERFACE CONTRACT WITH TRACK B.

Track A (Husan) only ever calls span(), event(), incr().
Track B (teammate) owns exporter config + SigNoz dashboards.

If OTel env vars are absent everything degrades to console output, so the
pipeline still runs and demos standalone. Telemetry can never kill the factory.
"""
from __future__ import annotations
import os, sys, time
from contextlib import contextmanager

# ---- FROZEN NAMES. Do not rename without telling Track B. -------------------
SPAN_FETCH     = "scrape.fetch"
SPAN_VALIDATE  = "scrape.validate"
SPAN_REPAIR    = "scrape.repair"
EVENT_BROKEN   = "scraper.broken"
EVENT_REPAIRED = "scraper.repaired"
EVENT_APPROVED = "release.approved"
M_ROWS         = "scraper_rows_ingested"
M_LATENCY      = "scrape_latency_ms"
M_FAILURES     = "scraper_failures_total"
M_REPAIRS      = "scraper_repairs_total"
# -----------------------------------------------------------------------------

_ENABLED = False
_tracer = None
_meters: dict = {}

try:
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry import trace, metrics
        _tracer = trace.get_tracer("defex-watch.pipeline")
        _m = metrics.get_meter("defex-watch.pipeline")
        _meters = {
            M_ROWS:     _m.create_counter(M_ROWS, description="rows ingested"),
            M_FAILURES: _m.create_counter(M_FAILURES, description="scraper breakages"),
            M_REPAIRS:  _m.create_counter(M_REPAIRS, description="successful self-heals"),
            M_LATENCY:  _m.create_histogram(M_LATENCY, unit="ms", description="scrape latency"),
        }
        _ENABLED = True
except Exception as e:
    print(f"[telemetry] OTel unavailable ({e}); console fallback", file=sys.stderr)


def _log(kind, name, attrs=None):
    bits = " ".join(f"{k}={v}" for k, v in (attrs or {}).items())
    print(f"[otel:{kind}] {name} {bits}".rstrip(), flush=True)


def _observe_latency(name, ms, attrs):
    if _ENABLED:
        _meters[M_LATENCY].record(ms, {"stage": name, **{k: str(v) for k, v in attrs.items()}})


@contextmanager
def span(name: str, **attrs):
    t0 = time.time()
    if _ENABLED:
        with _tracer.start_as_current_span(name) as s:
            for k, v in attrs.items():
                s.set_attribute(k, str(v))
            try:
                yield s
            finally:
                _observe_latency(name, (time.time() - t0) * 1000, attrs)
    else:
        _log("span-start", name, attrs)
        try:
            yield None
        finally:
            ms = (time.time() - t0) * 1000
            _observe_latency(name, ms, attrs)
            _log("span-end", name, {**attrs, "duration_ms": round(ms, 1)})


def event(name: str, **attrs):
    """First-class signal. scraper.broken / scraper.repaired MUST go through here,
    never print(), because the SigNoz criterion is explicitly 'failure and
    auto-repair events show up as first-class signals, not buried log lines'."""
    if _ENABLED:
        from opentelemetry import trace
        trace.get_current_span().add_event(name, {k: str(v) for k, v in attrs.items()})
    _log("event", name, attrs)


def incr(metric: str, value: int = 1, **attrs):
    if _ENABLED and metric in _meters:
        _meters[metric].add(value, {k: str(v) for k, v in attrs.items()})
    _log("metric", f"{metric}+={value}", attrs)


def enabled() -> bool:
    return _ENABLED
