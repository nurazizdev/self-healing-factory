"""One-shot, idempotent Port workspace bootstrap. The control room as code.

Creates the seven blueprints (project, service, data_source, scraper, run,
incident, release), the `Approve Repaired Scraper` self-service action (zero
backend: it flips the incident entity via UPSERT_ENTITY), registers every
rules/*.json as a data_source entity, and catalogs the system's services.

    python scripts/port_bootstrap.py
"""
from __future__ import annotations
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pipeline import port_sync, sources

API = port_sync.API
import requests

BLUEPRINTS = [
    {"identifier": "project", "title": "Project", "icon": "Book",
     "schema": {"properties": {
         "goals": {"type": "string", "format": "markdown", "title": "Goals"},
         "technical_choices": {"type": "string", "format": "markdown", "title": "Technical choices"},
         "risk_factors": {"type": "string", "format": "markdown", "title": "Risk factors"}},
         "required": []},
     "relations": {}},
    {"identifier": "service", "title": "Service", "icon": "Microservice",
     "schema": {"properties": {
         "url": {"type": "string", "title": "URL / health endpoint"},
         "kind": {"type": "string", "title": "Kind", "enum": ["api", "worker", "external"]},
         "notes": {"type": "string", "title": "Notes"}},
         "required": []},
     "relations": {"project": {"target": "project", "many": False, "required": False}}},
    {"identifier": "data_source", "title": "Data Source", "icon": "Link",
     "schema": {"properties": {
         "url": {"type": "string", "title": "URL"},
         "adapter": {"type": "string", "title": "Adapter"},
         "version": {"type": "number", "title": "Rules version"}},
         "required": []},
     "relations": {"project": {"target": "project", "many": False, "required": False}}},
    {"identifier": "scraper", "title": "Scraper", "icon": "Terminal",
     "schema": {"properties": {
         "collector_id": {"type": "string", "title": "Bright Data collector"},
         "engine": {"type": "string", "title": "Repair engine"}},
         "required": []},
     "relations": {"data_source": {"target": "data_source", "many": False, "required": False},
                   "project": {"target": "project", "many": False, "required": False}}},
    {"identifier": "run", "title": "Pipeline Run", "icon": "Deployment",
     "schema": {"properties": {
         "status": {"type": "string", "title": "Status",
                    "enum": ["ok", "broken", "repaired", "repair_failed", "awaiting_approval", "released"]},
         "rows": {"type": "number", "title": "Rows"},
         "detail": {"type": "string", "title": "Detail"},
         "at": {"type": "string", "format": "date-time", "title": "At"}},
         "required": []},
     "relations": {"data_source": {"target": "data_source", "many": False, "required": False}}},
    {"identifier": "incident", "title": "Incident", "icon": "Alert",
     "schema": {"properties": {
         "status": {"type": "string", "title": "Status",
                    "enum": ["open", "awaiting_approval", "approved", "resolved"]},
         "last_detail": {"type": "string", "title": "Last detail"},
         "at": {"type": "string", "format": "date-time", "title": "At"}},
         "required": []},
     "relations": {"data_source": {"target": "data_source", "many": False, "required": False}}},
    {"identifier": "release", "title": "Release", "icon": "Rocket",
     "schema": {"properties": {
         "approved_by": {"type": "string", "title": "Approved by"},
         "notes": {"type": "string", "title": "Notes"},
         "at": {"type": "string", "format": "date-time", "title": "At"}},
         "required": []},
     "relations": {"data_source": {"target": "data_source", "many": False, "required": False}}},
]

APPROVE_ACTION = {
    "identifier": "approve_repaired_scraper",
    "title": "Approve Repaired Scraper",
    "icon": "Unlock",
    "description": "Human gate: accept the AI-proposed extraction fix and mark it released.",
    "trigger": {
        "type": "self-service", "operation": "DAY-2",
        "blueprintIdentifier": "incident",
        "userInputs": {"properties": {}, "required": []},
    },
    "invocationMethod": {
        "type": "UPSERT_ENTITY",
        "blueprintIdentifier": "incident",
        "mapping": {
            "identifier": "{{ .entity.identifier }}",
            "properties": {"status": "approved",
                           "last_detail": "approved via Port by {{ .trigger.by.user.email }}"},
        },
    },
}

SERVICES = [
    ("defex-watch-api", "http://localhost:8000/health", "api", "FastAPI app serving the scraped data"),
    ("factory-pipeline", "python -m pipeline.run", "worker", "scrape -> validate -> heal -> store CLI"),
    ("lab-target", "http://127.0.0.1:8099/lab", "api", "controlled break/heal target for demos"),
    ("signoz", "https://cuddly-kite.us2.signoz.cloud", "external", "traces, metrics, logs, dashboard + alert"),
    ("brightdata", "zone web_unlocker1 + collector <collector_id>", "external", "Web Unlocker + Scraper Studio"),
]


def hdr():
    return {"Authorization": f"Bearer {port_sync._tok()}"}


def ensure_blueprint(bp: dict):
    r = requests.get(f"{API}/v1/blueprints/{bp['identifier']}", headers=hdr(), timeout=8)
    if r.status_code == 200:
        r2 = requests.patch(f"{API}/v1/blueprints/{bp['identifier']}", headers=hdr(),
                            json=bp, timeout=8)
        r2.raise_for_status()
        print(f"  blueprint {bp['identifier']}: updated")
    else:
        r2 = requests.post(f"{API}/v1/blueprints", headers=hdr(), json=bp, timeout=8)
        r2.raise_for_status()
        print(f"  blueprint {bp['identifier']}: created")


def ensure_action():
    r = requests.get(f"{API}/v1/actions/{APPROVE_ACTION['identifier']}", headers=hdr(), timeout=8)
    if r.status_code == 200:
        # actions have no PATCH route in Port's API -- update is PUT
        r2 = requests.put(f"{API}/v1/actions/{APPROVE_ACTION['identifier']}", headers=hdr(),
                          json=APPROVE_ACTION, timeout=8)
        r2.raise_for_status()
        print("  action approve_repaired_scraper: updated")
        return
    r2 = requests.post(f"{API}/v1/actions", headers=hdr(), json=APPROVE_ACTION, timeout=8)
    if r2.status_code >= 300:
        print(f"  ! action creation failed ({r2.status_code}): {r2.text[:300]}")
        print("    fallback: create it in the Port UI, or approve via `make approve`")
    else:
        print("  action approve_repaired_scraper: created")


def main():
    if not port_sync.enabled():
        sys.exit("PORT_CLIENT_ID / PORT_CLIENT_SECRET missing in .env")
    print(f"bootstrapping Port workspace at {API} ...")
    for bp in BLUEPRINTS:
        ensure_blueprint(bp)
    ensure_action()
    port_sync.upsert("project", {
        "identifier": "defex-watch", "title": "Defex Watch",
        "properties": {
            "goals": (
                "- Ship a **self-healing web data pipeline**: when a source site changes its "
                "HTML, the factory notices, repairs its own extraction rules, and keeps the data flowing\n"
                "- Keep **humans in control where it matters**: an AI-proposed repair is quarantined "
                "until a person approves the release\n"
                "- Make every run **fully observable**: a judge or operator can reconstruct what "
                "ran, how fast, and what broke from SigNoz + this catalog alone\n"
                "- Be **repeatable, not rehearsed**: `make demo` runs the whole story unattended, twice in a row"),
            "technical_choices": (
                "- **Rules as git artifacts**: extraction selectors live in `rules/*.json`; every "
                "self-heal is a reviewable `git diff`, never a runtime patch\n"
                "- **Heuristic-first repair** (deterministic, offline) with Claude Code agent repair "
                "and Bright Data `scraper heal` as escalation paths\n"
                "- **Exit codes as the API**: 0 released, 2 broken, 3 repaired-awaiting-approval — "
                "Port actions read the process, not logs\n"
                "- **Degradation-first**: no OTel endpoint -> console fallback; no Port creds -> "
                "sync skips. Observability and governance can never kill a run\n"
                "- **Schema as tripwire**: every row validates against a pydantic contract; "
                "validation failure is what makes breakage detectable"),
            "risk_factors": (
                "- **Target sites change without notice** -> mitigated by the self-heal loop and "
                "the controlled lab target for reproducible break/heal demos\n"
                "- **AI repair could be wrong** -> mitigated by quarantine + the human "
                "`Approve Repaired Scraper` gate before any release\n"
                "- **Bright Data heal can land in `pending_answer`** -> surfaced as the approval "
                "step in this catalog rather than hidden\n"
                "- **Telemetry/control-plane outage** -> pipeline degrades gracefully and keeps "
                "recording locally (SQLite audit trail)"),
        }})
    print("  project defex-watch: goals/choices/risks registered")
    for name, url, kind, notes in SERVICES:
        port_sync.upsert("service", {
            "identifier": name, "title": name,
            "properties": {"url": url, "kind": kind, "notes": notes},
            "relations": {"project": "defex-watch"}})
        print(f"  service {name}: cataloged")
    for s in sources.list_sources():
        rules = sources.load(s)
        port_sync.upsert("data_source", {
            "identifier": s, "title": s,
            "properties": {"url": rules.get("url", ""),
                           "adapter": rules.get("adapter", "local"),
                           "version": rules.get("version", 1)},
            "relations": {"project": "defex-watch"}})
        cid = rules.get("collector_id", "")
        port_sync.upsert("scraper", {
            "identifier": f"scraper-{s}", "title": f"{s} scraper",
            "properties": {"collector_id": cid,
                           "engine": rules.get("engine", "heuristic")},
            "relations": {"data_source": s, "project": "defex-watch"}})
        print(f"  data_source {s}: registered")
    print("done. catalog is live.")


if __name__ == "__main__":
    main()
