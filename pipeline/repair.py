"""Self-healing. Three engines, same contract: (ok, detail).

heuristic  - re-derive CSS selectors from the changed DOM by matching cell
             content shape (price-looking, stock-looking, text-looking).
             Deterministic, offline, always works on the lab target. Your
             safety net for the demo.
agent      - hand the changed HTML to Claude Code headless and let it rewrite
             rules/<source>.json. This is the agentic path judges care about.
brightdata - call Bright Data's own AI self-heal on the collector.

All three END with a rules file rewritten on disk, so the repair is a reviewable
artifact (git diff) rather than a runtime hack.
"""
from __future__ import annotations
import json, re, shlex, shutil, subprocess
from bs4 import BeautifulSoup
from pipeline import sources, adapters
from pipeline import telemetry as t

PRICE_RE = re.compile(r"^\s*\$?\s*\d[\d,]*\.?\d*\s*(usd)?\s*$", re.I)
STOCK_WORDS = {"in stock", "out of stock", "sold out", "available", "unavailable", "yes", "no"}


def _css_path(el) -> str:
    """Minimal selector for an element relative to its row."""
    if el.get("class"):
        return f"{el.name}.{el['class'][0]}"
    parent = el.parent
    idx = len([s for s in parent.find_all(el.name, recursive=False)
               if s is el or list(parent.find_all(el.name, recursive=False)).index(s)
               < list(parent.find_all(el.name, recursive=False)).index(el)])
    return f"{el.name}:nth-of-type({idx})"


def _candidate_rows(soup):
    """Find the repeating container most likely to be the row set."""
    best, best_score = None, 0
    for tag in ["tr", "li", "article", "div"]:
        groups = {}
        for el in soup.find_all(tag):
            key = (el.parent.name, tuple(sorted(el.get("class", []))) if el.get("class") else ())
            groups.setdefault(key, []).append(el)
        for key, els in groups.items():
            if len(els) < 2:
                continue
            score = len(els) * sum(1 for e in els[0].find_all(True) if e.get_text(strip=True))
            if score > best_score:
                best, best_score = els, score
    return best or []


def heuristic_repair(source: str, rules: dict, html: str) -> tuple[bool, str]:
    soup = BeautifulSoup(html, "lxml")
    rows = _candidate_rows(soup)
    if not rows:
        return False, "heuristic: no repeating row structure found"

    sample = rows[0]
    fields = {}
    for child in sample.find_all(True):
        txt = child.get_text(strip=True)
        if not txt or child.find(True):     # skip wrappers, want leaf-ish nodes
            if len(child.find_all(True)) > 0 and not PRICE_RE.match(txt):
                continue
        if "price" not in fields and PRICE_RE.match(txt):
            fields["price"] = _css_path(child)
        elif "stock" not in fields and txt.lower() in STOCK_WORDS:
            fields["stock"] = _css_path(child)
        elif "name" not in fields and len(txt) > 2 and not PRICE_RE.match(txt) \
                and txt.lower() not in STOCK_WORDS:
            fields["name"] = _css_path(child)

    if "name" not in fields or "price" not in fields:
        return False, f"heuristic: could not locate name+price (found {list(fields)})"

    row_sel = sample.name
    if sample.get("class"):
        row_sel = f"{sample.name}.{sample['class'][0]}"
    elif sample.parent.get("class"):
        row_sel = f"{sample.parent.name}.{sample.parent['class'][0]} > {sample.name}"
    elif sample.parent.name in {"tbody", "thead"}:
        row_sel = f"{sample.parent.name} {sample.name}"

    old = dict(rules["selectors"])
    rules["selectors"] = {"row": row_sel, "name": fields["name"],
                          "price": fields["price"], "stock": fields.get("stock", "")}
    sources.save(source, rules)
    return True, (f"heuristic rewrote selectors v{rules['version']-1}->v{rules['version']}: "
                  f"{old} => {rules['selectors']}")


AGENT_PROMPT = """You are repairing a broken web scraper. Do exactly one thing.

The file rules/{source}.json contains CSS selectors that no longer match the page.
Below is the CURRENT HTML of the page. Rewrite ONLY the "selectors" object in
rules/{source}.json so that:
  - "row"   selects each repeating product row
  - "name"  selects the product name inside a row
  - "price" selects the price inside a row
  - "stock" selects the stock status inside a row (empty string if absent)
Keep every other key unchanged. Increment "version" by 1. Write the file. Do not
explain, do not create other files, do not touch any other code.

CURRENT HTML:
{html}
"""


def agent_repair(source: str, rules: dict, html: str) -> tuple[bool, str]:
    """Claude Code headless rewrites the rules file. Requires `claude` on PATH."""
    prompt = AGENT_PROMPT.format(source=source, html=html[:12000])
    claude_bin = shutil.which("claude")  # resolves claude.cmd on Windows too
    if not claude_bin:
        return False, "agent: `claude` CLI not on PATH; use --engine heuristic"
    try:
        # prompt goes via stdin, never argv: .cmd shims re-parse argv through
        # cmd.exe, where page-controlled HTML becomes live metacharacters
        proc = subprocess.run(
            [claude_bin, "-p", "--permission-mode", "acceptEdits"],
            input=prompt, cwd=str(sources.ROOT),
            capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        return False, "agent: `claude` CLI not on PATH; use --engine heuristic"
    except subprocess.TimeoutExpired:
        return False, "agent: timed out after 180s"
    if proc.returncode != 0:
        return False, f"agent: exit {proc.returncode}: {proc.stderr[:400]}"
    after = sources.load(source)
    if after["selectors"] == rules["selectors"]:
        return False, "agent: ran but did not change selectors"
    return True, f"agent rewrote selectors => {after['selectors']}"


def brightdata_repair(source: str, rules: dict, html: str | None, reason: str = "") -> tuple[bool, str]:
    ad = adapters.get("scraper_studio")
    ok, detail = ad.heal(rules, reason=reason)
    return ok, f"bright data self-heal: {detail}"


def attempt(source: str, rules: dict, html: str | None, engine: str = "heuristic", reason: str = ""):
    with t.span(t.SPAN_REPAIR, source=source, engine=engine):
        if engine == "brightdata":
            return brightdata_repair(source, rules, html, reason=reason)
        if html is None:
            return False, f"{engine}: no HTML available for this adapter"
        if engine == "agent":
            ok, detail = agent_repair(source, rules, html)
            if ok:
                return ok, detail
            # agent is best-effort; heuristic is the safety net during a live demo
            ok2, d2 = heuristic_repair(source, sources.load(source), html)
            return ok2, f"{detail} | fell back to {d2}"
        ok, detail = heuristic_repair(source, rules, html)
        if not ok and shutil.which("claude"):
            # two-rung ladder: deterministic heuristic first, agent as escalation
            ok2, d2 = agent_repair(source, sources.load(source), html)
            if ok2:
                return ok2, f"{detail} | escalated to {d2}"
        return ok, detail
