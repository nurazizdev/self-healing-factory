"""The human approval gate, CLI side.

    python scripts/approve.py [--source lab] [--by name]

Marks the source's incident approved in Port, creates a release entity, emits
release.approved to SigNoz, and records the run. The same approval can be done
by a human clicking `Approve Repaired Scraper` on the incident in Port; this
CLI exists so the gate also works before Port credentials are wired.
"""
from __future__ import annotations
import argparse, getpass, pathlib, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pipeline import telemetry as t, port_sync, store


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="lab")
    ap.add_argument("--by", default=getpass.getuser())
    args = ap.parse_args()

    with t.span(t.SPAN_RUN, source=args.source, stage="release"):
        t.event(t.EVENT_APPROVED, source=args.source, by=args.by)

    # if the source is a Bright Data collector, approval must also release the
    # heal parked in pending_answer on Bright Data's side
    try:
        from pipeline import sources, adapters
        rules = sources.load(args.source)
        if rules.get("adapter") == "scraper_studio" and rules.get("collector_id"):
            ok, detail = adapters.get("scraper_studio").approve(rules)
            print(f"  Bright Data: scraper approve -> {'ok' if ok else detail}")
    except Exception as e:
        print(f"  Bright Data approve skipped: {e}", file=sys.stderr)

    if port_sync.enabled():
        try:
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            port_sync.upsert("incident", {
                "identifier": f"inc-{args.source}",
                "title": f"{args.source} scraper incident",
                "properties": {"status": "approved", "at": now},
                "relations": {"data_source": args.source}})
            port_sync.upsert("release", {
                "identifier": f"rel-{args.source}-{int(time.time())}",
                "title": f"{args.source} repair released",
                "properties": {"approved_by": args.by, "at": now,
                               "notes": "AI-proposed extraction fix accepted by human"},
                "relations": {"data_source": args.source}})
            print(f"  Port: incident inc-{args.source} -> approved, release recorded")
        except Exception as e:
            print(f"  Port update failed: {e}", file=sys.stderr)

    store.record_run(args.source, "released", 0, f"approved by {args.by}")
    print(f"  RELEASED: {args.source} repair approved by {args.by}")


if __name__ == "__main__":
    main()
