#!/usr/bin/env bash
# The full narrative in one command. This is what you run on camera.
set -uo pipefail
cd "$(dirname "$0")/.."
B=$'\033[1m'; G=$'\033[32m'; R=$'\033[31m'; Y=$'\033[33m'; N=$'\033[0m'
step(){ echo; echo "${B}=== $* ===${N}"; sleep 1; }

if [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe
elif [ -x .venv/bin/python ]; then PY=.venv/bin/python
else PY=python; fi

# clean slate: pristine rules AND pristine page, so run N looks like run 1
git checkout -- rules/lab.json 2>/dev/null || true
"$PY" lab/server.py v1 >/dev/null
if ! curl -sf http://127.0.0.1:8099/lab >/dev/null 2>&1; then
  echo "${Y}starting lab target...${N}"; "$PY" lab/server.py & LAB=$!
  trap '[ -n "${LAB:-}" ] && kill $LAB 2>/dev/null' EXIT
  sleep 1.5
fi

step "1. HEALTHY RUN  (page structure v1)"
"$PY" -m pipeline.run scrape --source lab && echo "${G}pipeline green${N}"

step "2. THE WEB CHANGES  (competitor redesigns their page)"
"$PY" lab/server.py v2; sleep 1
echo "${R}same data, completely different DOM. every selector is now wrong.${N}"

step "3. DETECT + SELF-HEAL  (watch for scraper.broken then scraper.repaired)"
"$PY" -m pipeline.run scrape --source lab --engine "${ENGINE:-heuristic}"
RC=$?
if [ $RC -eq 3 ]; then
  echo "${Y}exit 3: repaired, data quarantined until a human approves (the contract Port reads)${N}"
fi

step "4. HUMAN APPROVAL  (the machine proposed, a person decides, Port records it)"
if [ $RC -eq 3 ]; then
  "$PY" scripts/approve.py --source lab
else
  echo "${R}skipping approval: repair did not land (exit $RC)${N}"
fi

step "5. RELEASE RUN  (healed selectors, approved, and proof it is repeatable)"
"$PY" -m pipeline.run scrape --source lab && echo "${G}green on the healed selectors${N}"
FINAL=$?

step "6. WHAT THE FACTORY RECORDED"
"$PY" -m pipeline.run status
echo; git --no-pager diff --stat rules/ 2>/dev/null | tail -3
exit $FINAL
