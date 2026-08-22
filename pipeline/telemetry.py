"""OTel wiring. THIS FILE IS THE INTERFACE CONTRACT WITH TRACK B.

Track A (Husan) only ever calls span(), event(), incr().
Track B (teammate) owns exporter config + SigNoz dashboards.

If OTel env vars are absent everything degrades to console output, so the
pipeline still runs and demos standalone. Telemetry can never kill the factory.

Track B integration (done): when OTEL_EXPORTER_OTLP_ENDPOINT is set, this file
bootstraps the SDK providers + OTLP exporters itself and force-flushes at exit,
because the pipeline is a short-lived CLI and batched spans would otherwise be
dropped on process exit.
"""
from __future__ import annotations
import atexit, os, sys, time
from contextlib import contextmanager
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:
    pass

# ---- FROZEN NAMES. Do not rename without telling Track B. -------------------
SPAN_RUN       = "scrape.run"      # root span; broken/repaired events attach here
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
_providers: list = []
_pylogger = None

try:
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from opentelemetry import trace, metrics
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader

        # keep a dead endpoint from stalling every CLI exit on flush retries
        os.environ.setdefault("OTEL_EXPORTER_OTLP_TIMEOUT", "5")
        # short-lived CLI runs emit one cumulative point per process, which
        # rate/increase can't chart; delta temporality makes each point count
        os.environ.setdefault("OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE", "DELTA")
        proto = os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc").lower()
        if proto.startswith("http"):
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
        else:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter

        _res = Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "defex-watch")})
        _tp = TracerProvider(resource=_res)
        _tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        trace.set_tracer_provider(_tp)
        _mp = MeterProvider(resource=_res, metric_readers=[
            PeriodicExportingMetricReader(OTLPMetricExporter(), export_interval_millis=5000)])
        metrics.set_meter_provider(_mp)
        _providers = [_tp, _mp]

        # third pillar: ship the same [otel:*] lines as OTel logs
        try:
            import logging
            from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
            from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
            if proto.startswith("http"):
                from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
            else:
                from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
            _lp = LoggerProvider(resource=_res)
            _lp.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter()))
            _pylogger = logging.getLogger("defex-watch")
            _pylogger.setLevel(logging.INFO)
            _pylogger.addHandler(LoggingHandler(logger_provider=_lp))
            _providers.append(_lp)
        except Exception as _le:
            print(f"[telemetry] logs pillar unavailable ({_le})", file=sys.stderr)

        def _shutdown_all():
            for p in _providers:
                try:
                    p.shutdown()
                except Exception:
                    pass
        atexit.register(_shutdown_all)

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
    line = f"[otel:{kind}] {name} {bits}".rstrip()
    print(line, flush=True)
    if _pylogger is not None:
        try:
            _pylogger.info(line)
        except Exception:
            pass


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
        cur = trace.get_current_span()
        if cur.get_span_context().is_valid:
            cur.add_event(name, {k: str(v) for k, v in attrs.items()})
        else:
            # no active span (event fired outside the run) -> carry it on its own span
            with _tracer.start_as_current_span(name) as s:
                s.add_event(name, {k: str(v) for k, v in attrs.items()})
    _log("event", name, attrs)


def incr(metric: str, value: int = 1, **attrs):
    if _ENABLED and metric in _meters:
        _meters[metric].add(value, {k: str(v) for k, v in attrs.items()})
    _log("metric", f"{metric}+={value}", attrs)


def enabled() -> bool:
    return _ENABLED
