# Demo video — recording guide

Two ways to make the final video. Either works for submission.

**Option A (fastest): voice-over the ready-made visuals.**
There's a silent video track (`defex-watch-visuals.mp4`, ~3:33) built from the
real demo run, the real rules diff, real run data and the live Port catalog.
Open it in Clipchamp (built into Windows 11) or CapCut, hit record on the
voiceover tool, and talk over it using the lines below. Each scene is also
provided as a separate clip so you can stretch or trim scenes to match your
pace.

**Option B: screen-record it live.** Record your own terminal + browser
following the same beats. More authentic, takes ~30 min with one rehearsal.
Have three tabs ready: SigNoz (dashboard + trace), Port (Factory Control
Room), and localhost:8000. Run `make lab` in a spare terminal first.

Don't read the lines word for word — say it how you'd explain it to a friend.
If you stumble, keep going; nobody cuts a hackathon video for one stumble.

---

## Scene guide (timestamps match the silent track)

**0:00–0:22 · Title card**
> Everyone can build a scraper. The problem is the web changes, and scrapers
> die quietly. So we built one that notices, fixes itself, and asks a human
> before shipping the fix. This is Defex Watch.

**0:22–0:49 · Architecture diagram**
> Three layers. Bright Data feeds it live web data, from the terminal only.
> The pipeline validates every row against a schema and heals itself when a
> site changes. SigNoz sees every trace and metric, and Port is the control
> room where a human approves every repair.

**0:49–2:01 · Terminal: `make demo` (the core — narrate along with the steps)**
> One command, the whole story. Healthy run first — five rows, schema clean.
> Now the site redesigns its page. Same data, completely different HTML,
> every selector is wrong. And there it is — scraper broken, that's a real
> telemetry event, not a log line. Now watch it heal: it re-derives the
> selectors from the new page and recovers all five rows. But check the exit
> code — three. The data is quarantined. The machine proposed a fix, it does
> NOT get to ship it. A human approves... and the release run goes green on
> the healed selectors.

**2:01–2:14 · The git diff**
> The repair isn't a runtime hack, it's a file change. Every heal is a git
> diff you can review, revert, or ship.

**2:14–2:37 · Bright Data**
> Real sources go through Bright Data. This collector was built by Scraper
> Studio's AI from one English sentence, it returns clean JSON, and it's
> pinned in our project rules file — so any coding assistant picks it up
> automatically. Heal and approve are part of the same loop.

**2:37–2:58 · SigNoz (charts)**
> Every run streams to SigNoz. The dashboard tracks rows, latency, breakages
> and self-heals — and the moment a scraper fails, an alert fires.

**2:58–3:18 · Port (catalog table)**
> In Port, every run and incident is an entity. A repair waits as a pending
> approval. The machine proposes, a person decides, Port records who decided.

**3:18–3:33 · Close**
> Exit code zero, twice in a row, unrehearsed. That's the factory. Everything
> is on GitHub — nurazizdev, self-healing-factory.

---

Extra shot worth adding if you record live (judges love it): open a brand-new
Claude Code session in the repo and type only `refresh the competitor data` —
it reads CLAUDE.md and runs the pinned Bright Data collector with no other
instructions. That's a named judging bullet for the Bright Data track.
