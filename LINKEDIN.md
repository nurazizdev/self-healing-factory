# LinkedIn post draft (for the best-post prize — tag WeMakeDevs + sponsors)

---

Scrapers die quietly. We built one that doesn't. 🏭

At the Zero Downtime Hackathon by @WeMakeDevs in San Francisco, we shipped
**Defex Watch** — a self-healing web data pipeline where the app is just the
test run, and the factory around it is the real product.

What happens when a source site redesigns its page:

🔎 The pipeline notices — every scraped row is validated against a schema, and
`scraper.broken` fires as a first-class OpenTelemetry event, not a log line

🔧 It heals itself — extraction selectors are re-derived from the new DOM (a
heuristic engine, with Claude Code and @Bright Data's own AI heal as
escalation), and the fix lands as a reviewable git diff

✋ It asks permission — the repaired data is quarantined behind exit code 3
until a human clicks "Approve Repaired Scraper" in @Port

📊 And you can watch all of it — traces, metrics, and logs in @SigNoz, with an
alert that fires the moment a scraper breaks

The best part: `make demo` runs the whole story — break, detect, heal,
approve, release — end to end, twice in a row, unrehearsed.

Stack: Bright Data Scraper Studio + Web Unlocker (terminal-only, config pinned
in CLAUDE.md so any coding agent picks it up) · SigNoz Cloud (dashboard +
alerting) · Port (workspace-as-code: blueprints, approval action, and control
room built by one idempotent script) · Python + Claude Code.

Repo: github.com/nurazizdev/self-healing-factory

#ZeroDowntimeHackathon #WeMakeDevs #BrightData #SigNoz #Port #AI #WebScraping #Observability

---

Tips before posting: attach 2-3 screenshots (SigNoz dashboard, Port control
room, the green terminal end-state) or a 30s clip of the demo; tag the
sponsor company pages and Adam + Kewin from Bright Data.
