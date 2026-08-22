# LinkedIn post draft (tag WeMakeDevs + sponsors — there's a prize for best post)

---

Scrapers die quietly. We built one that doesn't. 🏭

This weekend at the Zero Downtime Hackathon by @WeMakeDevs in San Francisco we
built Defex Watch — a price/stock monitor where the app was honestly the easy
part. The interesting part is what happens when a source site ships a redesign:

🔎 the pipeline notices (every row is schema-validated, and "scraper broken"
fires as a real OpenTelemetry event in @SigNoz — an alert goes off)

🔧 it heals itself — the extraction selectors get re-derived from the new
page, and the fix lands as a git diff you can actually review

✋ and here's our favorite part: the fixed data does NOT ship. It sits in
quarantine until a human clicks "Approve Repaired Scraper" in @Port. We made
that gate real — you can't skip it.

The data comes in through @Bright Data (their Scraper Studio AI literally
built our collector from one English sentence, and everything runs from the
terminal — we never opened a dashboard).

Best moment of the day: our first live scrape failed schema validation
because of an encoding bug in price parsing. The factory caught it, flagged
it, and that failure is now part of our demo. That's the whole point.

`make demo` runs the entire story — break, detect, heal, approve, release —
twice in a row, unrehearsed.

Repo: github.com/nurazizdev/self-healing-factory

#ZeroDowntimeHackathon #WeMakeDevs #BrightData #SigNoz #Port #WebScraping #Observability

---

Before posting: attach 2-3 screenshots (SigNoz dashboard, Port control room,
green terminal) or a short clip, and tag Adam and Kewin from Bright Data.
