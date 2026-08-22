"""The factory floor: fetch -> validate -> (break? -> repair -> re-validate) -> store.

    python -m pipeline.run scrape   [--source lab] [--no-repair]
    python -m pipeline.run validate [--source lab]
    python -m pipeline.run repair   [--source lab] [--engine heuristic|agent|brightdata]
    python -m pipeline.run status

Exit codes: 0 ok, 2 broken and unrepaired, 3 repaired but awaiting approval.
CI-friendly on purpose so Port can trigger it and read the result.
"""
from __future__ import annotations
import argparse, json, pathlib, sys, datetime
from pydantic import ValidationError

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from schemas.listing import Listing, ValidationReport
from pipeline import sources, adapters, store, repair as repair_mod
from pipeline import telemetry as t

RAW = pathlib.Path(__file__).resolve().parent.parent / "data" / "raw"


def fetch(source: str) -> tuple[list[dict], str | None]:
    rules = sources.load(source)
    ad = adapters.get(rules.get("adapter", "local"))
    with t.span(t.SPAN_FETCH, source=source, adapter=ad.name):
        html = ad.fetch_html(rules) if hasattr(ad, "fetch_html") else None
        rows = ad.extract(rules, html)
        RAW.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        (RAW / f"{source}_{ts}.json").write_text(json.dumps(rows, indent=2))
    return rows, html


def validate(source: str, rows: list[dict]) -> tuple[list[Listing], ValidationReport]:
    good, errs = [], []
    with t.span(t.SPAN_VALIDATE, source=source, row_count=len(rows)):
        for r in rows:
            try:
                good.append(Listing(source=source, name=r.get("name"),
                                    price_usd=r.get("price"),
                                    in_stock=r.get("in_stock", True), url=r.get("url")))
            except (ValidationError, TypeError) as e:
                errs.append(str(e).split("\n")[0][:160])
        rep = ValidationReport(source=source, total_rows=len(rows),
                               valid_rows=len(good), errors=errs[:5])
    return good, rep


def cmd_scrape(args) -> int:
    # root span so scraper.broken / scraper.repaired events always have a live
    # span to attach to (events on an ended/no span are silently dropped by OTel)
    with t.span(t.SPAN_RUN, source=args.source):
        return _scrape_inner(args)


def _scrape_inner(args) -> int:
    source = args.source
    rules = sources.load(source)
    # CLI --engine wins; otherwise the rules file may pin one (real Bright Data
    # sources need engine=brightdata because the CLI returns rows, not HTML)
    engine = args.engine if args.engine != "heuristic" else rules.get("engine", "heuristic")
    try:
        rows, html = fetch(source)
    except Exception as e:
        t.event(t.EVENT_BROKEN, source=source, reason=f"fetch failed: {e}")
        t.incr(t.M_FAILURES, source=source)
        store.record_run(source, "broken", 0, str(e)[:300])
        print(f"\n  FETCH FAILED: {e}\n", file=sys.stderr)
        return 2

    good, rep = validate(source, rows)

    if rep.broken:
        t.event(t.EVENT_BROKEN, source=source, reason=rep.reason(),
                rows_found=rep.total_rows, rows_valid=rep.valid_rows)
        t.incr(t.M_FAILURES, source=source)
        store.record_run(source, "broken", rep.valid_rows, rep.reason())
        print(f"\n  *** SCRAPER BROKEN: {source} -- {rep.reason()} ***\n")

        if args.no_repair:
            return 2

        # a bad repair (agent writes invalid JSON, network dies on re-fetch)
        # must still end in a recorded, contracted state -- never a traceback
        try:
            ok, detail = repair_mod.attempt(source, rules, html, engine=engine, reason=rep.reason())
            if not ok:
                if "pending" in detail.lower():
                    # the human gate, not a failure: heal proposed a diff, awaiting approve
                    store.record_run(source, "awaiting_approval", 0, detail[:300])
                    print(f"  awaiting human approval: {detail}")
                    return 3
                store.record_run(source, "repair_failed", 0, detail[:300])
                print(f"  repair did not succeed: {detail}", file=sys.stderr)
                return 2

            rows, html = fetch(source)
            good, rep = validate(source, rows)
        except Exception as e:
            store.record_run(source, "repair_failed", 0, f"repair blew up: {e}"[:300])
            print(f"  repair blew up: {e}", file=sys.stderr)
            return 2
        if rep.broken:
            store.record_run(source, "repair_failed", rep.valid_rows, "still broken after repair")
            return 2
        t.event(t.EVENT_REPAIRED, source=source, detail=detail[:200],
                rows_recovered=rep.valid_rows)
        t.incr(t.M_REPAIRS, source=source)
        store.record_run(source, "repaired", rep.valid_rows, detail[:300])
        print(f"\n  *** SELF-HEALED: {source} recovered {rep.valid_rows} rows ***")
        print("  data quarantined pending human approval: run `make approve`, then re-run scrape\n")
        return 3  # frozen contract: repaired but awaiting approval. No ingest before a human decides.

    # enforce the gate ACROSS processes: a heal that was never released stays
    # quarantined no matter how many times scrape is re-run without approval
    latest = next((r for r in store.recent_runs(50)
                   if r["source"] == source
                   and r["status"] in ("ok", "repaired", "released", "awaiting_approval")), None)
    if latest and latest["status"] in ("repaired", "awaiting_approval"):
        store.record_run(source, "repaired", len(good), "still quarantined - awaiting approval")
        print(f"  {source}: repair not yet approved - data stays quarantined. Run `make approve`.")
        return 3

    n = store.upsert(good)
    t.incr(t.M_ROWS, n, source=source)
    store.record_run(source, "ok", n, "")
    print(f"  {source}: {n} rows ingested, schema clean")
    return 0


def cmd_validate(args) -> int:
    rows, _ = fetch(args.source)
    good, rep = validate(args.source, rows)
    print(json.dumps(rep.model_dump(), indent=2))
    return 2 if rep.broken else 0


def cmd_repair(args) -> int:
    rules = sources.load(args.source)
    ad = adapters.get(rules.get("adapter", "local"))
    engine = args.engine if args.engine != "heuristic" else rules.get("engine", "heuristic")
    with t.span(t.SPAN_RUN, source=args.source, stage="manual-repair"):
        html = ad.fetch_html(rules) if hasattr(ad, "fetch_html") else None
        ok, detail = repair_mod.attempt(args.source, rules, html, engine=engine)
        if ok:
            t.event(t.EVENT_REPAIRED, source=args.source, detail=detail[:200])
            t.incr(t.M_REPAIRS, source=args.source)
            store.record_run(args.source, "repaired", 0, detail[:300])
    print(detail)
    return 0 if ok else (3 if "pending" in detail.lower() else 2)


def cmd_status(args) -> int:
    print(f"sources: {sources.list_sources()}")
    print(f"otel:    {'LIVE -> SigNoz' if t.enabled() else 'console fallback (no OTEL endpoint set)'}")
    print(f"rows:    {len(store.all_listings())}")
    for r in store.recent_runs(8):
        print(f"  {r['at']}  {r['source']:<14} {r['status']:<14} rows={r['rows']}")
    return 0


def main():
    ap = argparse.ArgumentParser(prog="pipeline")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in [("scrape", cmd_scrape), ("validate", cmd_validate), ("repair", cmd_repair)]:
        p = sub.add_parser(name)
        p.add_argument("--source", default="lab")
        p.add_argument("--engine", default="heuristic",
                       choices=["heuristic", "agent", "brightdata"])
        p.add_argument("--no-repair", action="store_true")
        p.set_defaults(fn=fn)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()
