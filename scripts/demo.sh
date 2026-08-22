#!/usr/bin/env bash
# The full narrative in one command. This is what you run on camera.
set -uo pipefail
cd "$(dirname "$0")/.."
B=$'\033[1m'; G=$'\033[32m'; R=$'\033[31m'; Y=$'\033[33m'; N=$'\033[0m'
step(){ echo; echo "${B}=== $* ===${N}"; sleep 1; }

python lab/server.py v1 >/dev/null
if ! curl -sf http://localhost:8099/lab >/dev/null 2>&1; then
  echo "${Y}starting lab target...${N}"; python lab/server.py & LAB=$!; sleep 1.5
fi

step "1. HEALTHY RUN  (page structure v1)"
python -m pipeline.run scrape --source lab && echo "${G}pipeline green${N}"

step "2. THE WEB CHANGES  (competitor redesigns their page)"
python lab/server.py v2; sleep 1
echo "${R}same data, completely different DOM. every selector is now wrong.${N}"

step "3. DETECT + SELF-HEAL  (watch for scraper.broken then scraper.repaired)"
python -m pipeline.run scrape --source lab --engine "${ENGINE:-heuristic}"
RC=$?

step "4. PROOF IT IS NOT A ONE-OFF  (run the whole thing again, unchanged)"
python -m pipeline.run scrape --source lab && echo "${G}still green on the healed selectors${N}"

step "5. WHAT THE FACTORY RECORDED"
python -m pipeline.run status
echo; git --no-pager diff --stat rules/ 2>/dev/null | tail -3
[ -n "${LAB:-}" ] && kill $LAB 2>/dev/null
exit $RC
