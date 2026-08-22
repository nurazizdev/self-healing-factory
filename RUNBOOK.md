# RUNBOOK - Husan, Track A. Read this top to bottom, do it in order.

Everything here is already built and tested. Your job is to (1) get it running on
your Mac, (2) swap the placeholder source for a real Bright Data one, (3) hand it to
your teammate. Roughly 90 minutes if nothing fights you.

---

## 0. Get it running (10 min)

```bash
cd defex-watch
git init && git add -A && git commit -m "factory floor: pipeline, heal loop, lab target"
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Terminal 1, leave it running all day:
```bash
python lab/server.py
```

Terminal 2:
```bash
make demo
```

You should see: healthy run, page mutates, `scraper.broken`, self-heal, 5 rows
recovered, then a clean second run. If you see that, Track A already works. Commit.

**Checkpoint: you now have a submittable project.** Everything below makes it win.

---

## 1. Bright Data, real source (35 min, the part that scores)

```bash
npx @brightdata/cli login
```

Pick a real target. Good candidates, in order of how little they will fight you:
a competitor's pricing page (Cognex, Keyence, Landing AI, Elementary), a Jetson
reseller listing, or any docs/changelog page. Avoid big retail.

```bash
bdata scraper create "https://REAL-URL" "extract each product's name, price in USD, and stock status"
```

It prints a collector id like `<collector_id>`. That generation runs an AI flow
in the background and can 429 if you have 3 going at once; the CLI backs off on its
own, so let it sit rather than re-running.

```bash
bdata scraper run c_xxxxxxxx "https://REAL-URL" --pretty
```

Look at the JSON. Note the actual field names it returns. Then:

1. `cp rules/competitor_a.json rules/<yourname>.json`
2. Set `url`, paste `collector_id`, and fix `field_map` to the real field names.
3. `make scrape SOURCE=<yourname>`

Then put the collector id into `CLAUDE.md` under "Pinned collectors" and commit.

**Now prove the CLAUDE.md thing on camera.** Open a *fresh* Claude Code session in the
repo and type only: `refresh the competitor data`. It should read CLAUDE.md and run
the right `bdata` command with no further instruction. That is a named judging bullet
("confirm your coding assistant picks them up automatically"). Record it.

Optional, 5 min, worth it: `brightdata add mcp` wires Bright Data's MCP server into
Claude Code so the agent has scraping tools natively. More agentic surface for judges.

---

## 2. Try the agent repair engine (15 min, skip if short on time)

```bash
make mutate
make repair ENGINE=agent
```

This hands the changed HTML to Claude Code headless and asks it to rewrite the rules
file. If `claude` is on your PATH it will work; if it fails it silently falls back to
the heuristic, so this can never break your demo. Being able to say "the agent
rewrote its own extraction rules, here is the diff" is worth the 15 minutes.

```bash
git diff rules/          # show the judges the repair as a reviewable artifact
make restore
```

---

## 3. Hand off to your teammate (5 min)

Push the repo and send him exactly this:

> Track A is done and tested. `make demo` runs the whole break-and-heal loop
> unattended. Read INTERFACE.md, it has the frozen span/event/metric names your
> SigNoz dashboards key off. Set OTEL_EXPORTER_OTLP_ENDPOINT and
> OTEL_EXPORTER_OTLP_HEADERS from the SigNoz onboarding screen and telemetry.py
> lights up with zero code changes from you. Port entities and the approval action
> are spec'd at the bottom of INTERFACE.md. Integration checkpoint 15:00.

---

## 4. The video (record after 17:00)

Run `make demo` once as a rehearsal, then record. Script:

| time | shot |
|---|---|
| 0:00 | You on camera: "I build factory inspection AI. This is the software factory that inspects itself." |
| 0:30 | Terminal: `bdata scraper run` against the real source. JSON lands. App at :8000 shows it. Show CLAUDE.md. |
| 1:15 | Fresh Claude Code session, type "refresh the competitor data", it picks up the rules unprompted. |
| 1:45 | `make mutate`. Show the page is now completely different HTML. `make scrape` -> `scraper.broken`. Cut to SigNoz alert. |
| 2:30 | Self-heal runs. `git diff rules/` shows the rewritten selectors. Port incident + you clicking Approve. |
| 3:15 | Port workspace tour (goals, risks, catalog, audit) and SigNoz dashboard. |
| 4:00 | Run `make demo` end to end again, uncut. "Not rehearsed. Repeatable." |

That last shot answers "whether it can run again, rather than producing one carefully
rehearsed result", which is a listed criterion almost nobody will put on camera.

Use the DJI mic. Audio separates demo videos more than editing does.

---

## If something breaks

| symptom | fix |
|---|---|
| `Connection refused` on :8099 | the lab server is not running. Terminal 1: `python lab/server.py` |
| heal did not fire | check you actually ran `make mutate`; `make status` shows run history |
| rules got mangled while testing | `git checkout rules/` and re-run |
| `bdata` 429 | AI-flow concurrency cap, max 3 parallel. Wait, the CLI retries itself |
| Scraper Studio heal says `pending_answer` | not a bug. That is the human approval gate. Surface it in Port and say so |
| OTel errors | it degrades to console by design. Never let this block you |
| 15 minutes stuck on any tool | stand up, walk to that vendor's booth. They are paid to be there today |

Reset to a clean state any time: `make clean`
