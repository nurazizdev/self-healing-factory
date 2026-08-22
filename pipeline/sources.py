"""Source registry. A 'source' = a URL + the rules for extracting Listings from it.

Rules live in rules/<source>.json so they are version controlled and diffable.
Self-healing = rewriting that JSON, committing it, and re-running. That is the
whole point: the repair is an artifact, not a vibe.
"""
from __future__ import annotations
import json, pathlib, shutil, datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES_DIR = ROOT / "rules"
BACKUP_DIR = ROOT / ".rules_backup"


def list_sources() -> list[str]:
    return sorted(p.stem for p in RULES_DIR.glob("*.json"))


def load(source: str) -> dict:
    p = RULES_DIR / f"{source}.json"
    if not p.exists():
        raise SystemExit(f"no rules for source '{source}'. have: {list_sources()}")
    return json.loads(p.read_text())


def save(source: str, rules: dict) -> pathlib.Path:
    """Persist updated rules, keeping a timestamped backup of the old version."""
    p = RULES_DIR / f"{source}.json"
    BACKUP_DIR.mkdir(exist_ok=True)
    if p.exists():
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy(p, BACKUP_DIR / f"{source}.{ts}.json")
    rules["version"] = int(rules.get("version", 1)) + 1
    p.write_text(json.dumps(rules, indent=2) + "\n")
    return p
