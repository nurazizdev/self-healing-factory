"""SQLite. Deliberately boring."""
from __future__ import annotations
import sqlite3, pathlib
from schemas.listing import Listing

DB = pathlib.Path(__file__).resolve().parent.parent / "data" / "watch.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
  source TEXT NOT NULL, name TEXT NOT NULL, price_usd REAL NOT NULL,
  in_stock INTEGER NOT NULL, url TEXT, scraped_at TEXT NOT NULL,
  PRIMARY KEY (source, name)
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, status TEXT,
  rows INTEGER, detail TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS changes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, name TEXT,
  old_price REAL, new_price REAL, at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


def conn():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c


def upsert(listings: list[Listing]) -> int:
    c = conn()
    n = 0
    for l in listings:
        prev = c.execute("SELECT price_usd FROM listings WHERE source=? AND name=?",
                         (l.source, l.name)).fetchone()
        if prev and abs(prev["price_usd"] - l.price_usd) > 0.001:
            c.execute("INSERT INTO changes(source,name,old_price,new_price) VALUES(?,?,?,?)",
                      (l.source, l.name, prev["price_usd"], l.price_usd))
        c.execute("""INSERT INTO listings(source,name,price_usd,in_stock,url,scraped_at)
                     VALUES(?,?,?,?,?,?)
                     ON CONFLICT(source,name) DO UPDATE SET
                       price_usd=excluded.price_usd, in_stock=excluded.in_stock,
                       url=excluded.url, scraped_at=excluded.scraped_at""",
                  (l.source, l.name, l.price_usd, int(l.in_stock), l.url,
                   l.scraped_at.isoformat()))
        n += 1
    c.commit(); c.close()
    return n


def record_run(source: str, status: str, rows: int, detail: str = ""):
    c = conn()
    c.execute("INSERT INTO runs(source,status,rows,detail) VALUES(?,?,?,?)",
              (source, status, rows, detail))
    c.commit(); c.close()
    try:
        from pipeline import port_sync
        port_sync.report_run(source, status, rows, detail)
    except Exception:
        pass  # Port is the control room, not a dependency; it can never kill a run


def all_listings(source: str | None = None) -> list[dict]:
    c = conn()
    q = "SELECT * FROM listings"
    args = ()
    if source:
        q += " WHERE source=?"; args = (source,)
    rows = [dict(r) for r in c.execute(q + " ORDER BY source, name", args)]
    c.close(); return rows


def recent_runs(limit: int = 20) -> list[dict]:
    c = conn()
    rows = [dict(r) for r in c.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))]
    c.close(); return rows


def recent_changes(limit: int = 50) -> list[dict]:
    c = conn()
    rows = [dict(r) for r in c.execute("SELECT * FROM changes ORDER BY id DESC LIMIT ?", (limit,))]
    c.close(); return rows
