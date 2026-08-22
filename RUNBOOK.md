# RUNBOOK — operating the finished factory

Everything below is BUILT and VERIFIED. This is the operator's guide, not a to-do
list. (The original pre-hackathon runbook served its purpose; see git history.)

## Run it

```bash
cd self-healing-factory
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements.txt   # Windows
make lab        # terminal 1, leave running
make demo       # terminal 2: break -> detect -> heal -> quarantine -> approve -> release
make test       # offline tests: heal, schema tripwire, broken threshold
```

Expected demo narrative: healthy run → page mutates → `scraper.broken` →
self-heal recovers 5 rows → **exit 3, data quarantined** → human approval
(`release.approved`) → green release run → status + `git diff rules/`.

## Bright Data (done — reuse, don't recreate)

Collector `<collector_id>` is pinned in `CLAUDE.md` and
`rules/competitor_a.json`. Refresh real data with:

```bash
make scrape SOURCE=competitor_a    # Scraper Studio collector
make scrape SOURCE=bookstore       # Web Unlocker API
```

To add a new source: `brightdata scraper create <url> "<plain english>"`, copy
`rules/competitor_a.json`, paste the collector id, `make scrape SOURCE=<name>`.
Login (once per machine): `npx -y -p @brightdata/cli brightdata login`.

**On camera:** open a FRESH Claude Code session in the repo and type only
`refresh the competitor data` — it reads CLAUDE.md and runs the pinned collector
unprompted. That is a named judging bullet.

## The video

See [VIDEO.md](VIDEO.md) — it is the current script. A generated draft video
already exists; re-record any shot you want with a human face.

## If something breaks

| symptom | fix |
|---|---|
| `Connection refused` on :8099 | the lab server is not running. Terminal 1: `make lab` |
| heal did not fire | check you actually ran `make mutate`; `make status` shows run history |
| exit 3 keeps coming back | that's the quarantine working: run `make approve`, then scrape again |
| rules got mangled while testing | `git checkout -- rules/` and re-run |
| `brightdata` 429 | AI-flow concurrency cap, max 3 parallel. Wait, the CLI retries itself |
| Scraper Studio heal says `pending_answer` | not a bug: the human gate. `make approve` accepts it (or `brightdata scraper approve <id>`) |
| OTel errors | it degrades to console by design. Never let this block you |
| second server on :8000 acting stale | don't use `--reload`; `make serve` is single-process and killable |

Reset to a clean state any time: `make clean`
