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
    """Wraps `bdata scraper run <collector_id> <url> --pretty`.

    Real CLI, verified commands:
        npx @brightdata/cli login          (or: npm i -g @brightdata/cli)
        bdata scraper create <url> "<plain english description>"
        bdata scraper run <collector_id> <url> --pretty
        bdata scraper heal <collector_id>
    """
    name = "scraper_studio"

    def _run(self, cmd: str) -> str:
        argv = shlex.split(cmd)
        argv[0] = shutil.which(argv[0]) or argv[0]  # resolves brightdata.cmd on Windows
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=300)
        if proc.returncode != 0:
            raise ExtractionFailure(
                f"CLI exited {proc.returncode}\ncmd: {cmd}\nstderr: {proc.stderr[:800]}")
        return proc.stdout

    def extract(self, rules: dict, html: str | None = None) -> list[dict]:
        cid = rules.get("collector_id", "").strip()
        if not cid:
            raise ExtractionFailure(
                f"rules/{rules['source']}.json has no collector_id. "
                f"Run: bdata scraper create {rules['url']} \"<description>\" and paste the id.")
        cmd = rules["command"].format(collector_id=cid, url=rules["url"])
        raw = self._run(cmd)
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            # CLI may print status lines before the JSON body; take the last JSON blob
            start = raw.find("[") if raw.find("[") != -1 else raw.find("{")
            if start == -1:
                raise ExtractionFailure(f"no JSON in CLI output:\n{raw[:600]}")
            payload = json.loads(raw[start:])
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

    def heal(self, rules: dict) -> tuple[bool, str]:
        """Trigger Bright Data's own AI self-heal on the collector.

        NOTE (verified in Bright Data's own self-healing demo repo): the heal can
        land in `pending_answer`, which requires approving the proposed extraction
        diff. That is not a bug for us. That pending state IS the human approval
        gate we surface in Port.
        """
        cid = rules.get("collector_id", "").strip()
        if not cid:
            return False, "no collector_id"
        try:
            out = self._run(f"bdata scraper heal {cid}")
            return True, out[-800:]
        except ExtractionFailure as e:
            msg = str(e)
            if "pending" in msg.lower():
                return False, "heal proposed a diff and is awaiting approval (pending_answer)"
            return False, msg


def get(name: str):
    return {"local": LocalAdapter(), "unlocker": UnlockerAdapter(),
            "scraper_studio": ScraperStudioAdapter()}[name]
