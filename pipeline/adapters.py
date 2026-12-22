"""Two ways to get raw rows out of a page.

LocalAdapter          - requests + CSS selectors. Used for the controlled lab
                        target so break/heal is demoable with zero API calls.
ScraperStudioAdapter  - shells out to the Bright Data CLI. Used for real sources.
                        Terminal only, never the web dashboard, because the
                        Bright Data track prize wants a pure terminal workflow.
"""
from __future__ import annotations
import json, shlex, shutil, subprocess, sys
import requests
from bs4 import BeautifulSoup


class ExtractionFailure(Exception):
    pass


# ----------------------------------------------------------------- local ----
class LocalAdapter:
    name = "local"

    def fetch_html(self, rules: dict) -> str:
        r = requests.get(rules["url"], timeout=15)
        r.raise_for_status()
        return r.text

    def extract(self, rules: dict, html: str | None = None) -> list[dict]:
        html = html if html is not None else self.fetch_html(rules)
        soup = BeautifulSoup(html, "lxml")
        sel = rules["selectors"]
        rows = soup.select(sel["row"])
        out = []
        for row in rows:
            n = row.select_one(sel["name"])
            p = row.select_one(sel["price"])
            s = row.select_one(sel.get("stock", "")) if sel.get("stock") else None
            if not n or not p:
                continue
            stock_txt = (s.get_text(strip=True).lower() if s else "in stock")
            out.append({
                "name": n.get_text(strip=True),
                "price": p.get_text(strip=True),
                "in_stock": stock_txt not in {"out of stock", "sold out", "no", "0", "false"},
                "url": rules["url"],
            })
        return out


# ------------------------------------------------------------- unlocker ----
class UnlockerAdapter(LocalAdapter):
    """Fetches through Bright Data's Web Unlocker API, extracts with the same
    version-controlled CSS rules as LocalAdapter. Real sites, real proxy
    network, terminal-only workflow -- and the same self-heal loop applies."""
    name = "unlocker"

    def fetch_html(self, rules: dict) -> str:
        import os
        key = os.getenv("BRIGHTDATA_API_KEY", "").strip()
        if not key:
            raise ExtractionFailure("BRIGHTDATA_API_KEY missing in .env")
        r = requests.post(
            "https://api.brightdata.com/request",
            headers={"Authorization": f"Bearer {key}"},
            json={"zone": os.getenv("BRIGHTDATA_ZONE", "web_unlocker1"),
                  "url": rules["url"], "format": "raw"},
            timeout=60)
        if r.status_code != 200:
            raise ExtractionFailure(f"Web Unlocker {r.status_code}: {r.text[:300]}")
        r.encoding = "utf-8"  # unlocker passthrough often lacks a charset header
        return r.text


# --------------------------------------------------------- scraper studio ----
class ScraperStudioAdapter:
    """Wraps the Bright Data CLI (`brightdata`, alias `bdata`).

    Real CLI, verified commands:
        npx -y -p @brightdata/cli brightdata login   (or: npm i -g @brightdata/cli)
        brightdata scraper create <url> "<plain english description>"
        brightdata scraper run <collector_id> <url>
        brightdata scraper heal <collector_id> "<what changed>"
        brightdata scraper approve <collector_id>    (or --reject)
    """
    name = "scraper_studio"

    def _run(self, cmd: str, timeout: int = 300) -> str:
        argv = shlex.split(cmd)
        argv[0] = shutil.which(argv[0]) or argv[0]  # resolves brightdata.cmd on Windows
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        if proc.returncode != 0:
            raise ExtractionFailure(
                f"CLI exited {proc.returncode}\ncmd: {cmd}\nstderr: {proc.stderr[:800]}")
        return proc.stdout

    def extract(self, rules: dict, html: str | None = None) -> list[dict]:
        cid = rules.get("collector_id", "").strip()
        if not cid and rules.get("source") == "competitor_a":
            raise ExtractionFailure("Set SCRAPER_STUDIO_COLLECTOR_ID in your local .env")
        if not cid:
            raise ExtractionFailure(
                f"rules/{rules['source']}.json has no collector_id. "
                f"Run: brightdata scraper create {rules['url']} \"<description>\" and paste the id.")
        cmd = rules["command"].format(collector_id=cid, url=rules["url"])
        raw = self._run(cmd)
        payload = self._last_json(raw)
        if payload is None:
            raise ExtractionFailure(f"no JSON in CLI output:\n{raw[:600]}")
        records = payload if isinstance(payload, list) else payload.get("data", [payload])
        fm = rules.get("field_map", {"name": "name", "price": "price", "stock": "in_stock"})
        out = []
        for rec in records:
            if not isinstance(rec, dict):
                continue
            stock_val = rec.get(fm.get("stock", ""), True)
            if isinstance(stock_val, str):
                stock_val = stock_val.strip().lower() not in {"out of stock", "sold out", "no", "false", "0"}
            price = rec.get(fm.get("price", "price"))
            if isinstance(price, dict):        # Scraper Studio may return {value, currency, symbol}
                price = price.get("value")
            out.append({
                "name": rec.get(fm.get("name", "name")),
                "price": price,
                "in_stock": bool(stock_val),
                "url": rec.get(fm.get("url", "url"), rules["url"]),
            })
        return out

    @staticmethod
    def _last_json(raw: str):
        """CLI prints status lines around the JSON body; parse the LAST valid blob."""
        starts = [i for i, ch in enumerate(raw) if ch in "[{"]
        for i in reversed(starts):
            try:
                return json.loads(raw[i:])
            except json.JSONDecodeError:
                continue
        return None

    def heal(self, rules: dict, reason: str = "") -> tuple[bool, str]:
        """Trigger Bright Data's own AI self-heal on the collector.

        The CLI requires a prompt describing what changed, and its heal can land
        in `awaiting_approval` / `pending_answer` — an exit-0 JSON envelope, not
        an error. That pending state IS the human approval gate we surface in
        Port; `brightdata scraper approve <cid>` (see approve()) releases it.
        """
        cid = rules.get("collector_id", "").strip()
        if not cid:
            return False, "no collector_id"
        prompt = (reason or "page structure changed; name/price/stock extraction "
                            "now fails schema validation - fix the extraction").replace('"', "'")
        try:
            out = self._run(f'brightdata scraper heal {cid} "{prompt}"', timeout=660)
        except subprocess.TimeoutExpired:
            return False, "heal still running on Bright Data's side - check `brightdata scraper approve` later (pending)"
        except ExtractionFailure as e:
            msg = str(e)
            if "pending" in msg.lower() or "await" in msg.lower():
                return False, "heal proposed a diff and is awaiting approval (pending_answer)"
            return False, msg
        env = self._last_json(out)
        status = (env or {}).get("status", "") if isinstance(env, dict) else ""
        if status in ("awaiting_approval", "pending_answer"):
            return False, "heal proposed a diff and is awaiting approval (pending_answer)"
        if status and status != "done":
            return False, f"heal ended in state {status}: {out[-400:]}"
        return True, out[-800:]

    def approve(self, rules: dict) -> tuple[bool, str]:
        """Accept a heal parked in pending_answer -- the human gate, CLI side."""
        cid = rules.get("collector_id", "").strip()
        if not cid:
            return False, "no collector_id"
        try:
            out = self._run(f"brightdata scraper approve {cid}", timeout=120)
            return True, out[-400:]
        except Exception as e:
            return False, str(e)[:400]


def get(name: str):
    return {"local": LocalAdapter(), "unlocker": UnlockerAdapter(),
            "scraper_studio": ScraperStudioAdapter()}[name]
