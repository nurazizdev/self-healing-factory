"""Best-effort sync of factory state into Port. Never blocks or breaks the pipeline.

Every run lands as a `run` entity, every breakage/heal flips the source's
`incident` entity, and approvals create a `release`. Bootstrap the blueprints
once with: python scripts/port_bootstrap.py
"""
from __future__ import annotations
import os, sys, time
from pathlib import Path
import requests

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:
    pass

API = os.getenv("PORT_API_URL", "https://api.getport.io")
_token = None


def enabled() -> bool:
    return bool(os.getenv("PORT_CLIENT_ID") and os.getenv("PORT_CLIENT_SECRET")) \
        and os.getenv("PORT_SYNC", "on").lower() != "off"


def _tok() -> str:
    global _token
    if _token:
        return _token
    r = requests.post(f"{API}/v1/auth/access_token", timeout=8, json={
        "clientId": os.getenv("PORT_CLIENT_ID"),
        "clientSecret": os.getenv("PORT_CLIENT_SECRET")})
    r.raise_for_status()
    _token = r.json()["accessToken"]
    return _token


def upsert(blueprint: str, entity: dict) -> dict:
    r = requests.post(
        f"{API}/v1/blueprints/{blueprint}/entities",
        params={"upsert": "true", "merge": "true", "create_missing_related_entities": "true"},
        headers={"Authorization": f"Bearer {_tok()}"}, json=entity, timeout=8)
    r.raise_for_status()
    return r.json()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def report_run(source: str, status: str, rows: int, detail: str = ""):
    """Called from store.record_run so every factory run reaches the catalog."""
    if not enabled():
        return
    try:
        upsert("run", {
            "identifier": f"run-{source}-{int(time.time() * 1000)}",
            "title": f"{source}: {status}",
            "properties": {"status": status, "rows": rows,
                           "detail": detail[:250], "at": _now()},
            "relations": {"data_source": source},
        })
        if status in ("broken", "repaired", "repair_failed", "awaiting_approval"):
            inc_status = "awaiting_approval" if status in ("repaired", "awaiting_approval") else "open"
            upsert("incident", {
                "identifier": f"inc-{source}",
                "title": f"{source} scraper incident",
                "properties": {"status": inc_status, "last_detail": detail[:250], "at": _now()},
                "relations": {"data_source": source},
            })
        elif status == "ok":
            # a clean run closes the source's incident if one is still open
            r = requests.get(f"{API}/v1/blueprints/incident/entities/inc-{source}",
                             headers={"Authorization": f"Bearer {_tok()}"}, timeout=8)
            if r.status_code == 200 and r.json().get("entity", {}) \
                    .get("properties", {}).get("status") in ("open", "approved"):
                upsert("incident", {
                    "identifier": f"inc-{source}",
                    "title": f"{source} scraper incident",
                    "properties": {"status": "resolved", "at": _now()},
                    "relations": {"data_source": source},
                })
    except Exception as e:
        print(f"[port] sync skipped: {e}", file=sys.stderr)
