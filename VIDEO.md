# The demo video — natural script, 4 minutes

Don't memorize lines. Each shot has the idea to say in your own words; the exact
commands are what matters. Record the terminal full-screen, browser tabs ready:
SigNoz (dashboard + alerts), Port (catalog), and the app at localhost:8000.

Before recording: open a terminal in the repo, run `make lab` in a second
terminal and leave it. Do ONE rehearsal of `make demo`, then record.

---

**Shot 1 — the hook (0:00, camera or voiceover, ~20s)**

> Everyone can build an app that scrapes the web. The problem is the web
> changes, and scrapers die quietly. So we built the factory around the app:
> a pipeline that notices when a site changes, repairs itself, asks a human
> for permission, and shows you everything it did. Let me just run it.

**Shot 2 — the whole story in one command (0:20, terminal, ~80s)**

```bash
make demo
```

Talk over it as the steps scroll — point at the screen as things happen:

> Healthy run first — five rows, schema clean.
> Now the site redesigns its page. Same data, completely different HTML.
> Every selector is wrong... there it is: `scraper.broken` — that's an
> OpenTelemetry event, not a log line.
> And now it heals itself — it re-derived the selectors from the new page,
> recovered all five rows. But look: exit code 3. The data is quarantined.
> The machine proposed a fix, a human has to accept it. That's the approval,
> and after that — release run, green, on the healed selectors.

**Shot 3 — the repair is a diff, not magic (1:40, terminal, ~15s)**

```bash
git diff rules/
```

> The repair isn't a runtime hack, it's a file change. Every heal is a diff
> you can review, revert, or ship.

**Shot 4 — the operator's view (1:55, browser, ~40s)**

Switch to SigNoz: open the trace of the broken run (Traces → defex-watch →
`scrape.run`), point at the `scraper.broken` event and the `repair` span,
then flip to the dashboard, then Alerts.

> This is the same run from the operator's chair. Fetch, validate, repair —
> and the breakage and the heal are first-class signals. The alert fired the
> moment the scraper failed.

Switch to Port: open the **Factory Control Room** page (goals / technical
choices / risks + live tables), then the Incident (approved), and the
"Approve Repaired Scraper" action on it.

> And this is the control room. Every run, every incident, who approved what.
> The approval you saw in the terminal — a human can also do it right here.

**Shot 5 — real web data through Bright Data (2:35, terminal, ~30s)**

```bash
make scrape SOURCE=competitor_a
```

> The lab page is for breaking things on camera. Real sources go through
> Bright Data — this collector was built by Scraper Studio's AI from a plain
> English sentence, it's pinned in our repo rules, and it runs from the
> terminal only. Never opened the dashboard.

**Shot 6 — the assistant picks up the rules (3:05, fresh terminal, ~25s)**

Open a NEW Claude Code session in the repo and type exactly:

```
refresh the competitor data
```

> Fresh session, zero context. It reads the project rules file and runs the
> right Bright Data command on its own. The scraper config isn't in my head —
> it's version-controlled, and any agent that walks in picks it up.

**Shot 7 — not rehearsed (3:30, terminal, uncut, ~30s)**

```bash
make demo
```

> One more time, end to end, uncut. Break, detect, heal, approve, release.
> It's not a rehearsed take — it's just what the factory does.

Hold on the final green line for two seconds. Done.

---

Tips: audio matters more than editing — use the good mic. If something breaks
mid-take, don't cut: the factory recording a failure IS the product. Narrate it.
