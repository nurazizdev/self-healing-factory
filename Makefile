.PHONY: install lab scrape validate repair mutate restore serve demo status approve port clean

# venv python, cross-platform (Windows Scripts/ vs POSIX bin/), fallback to PATH
PY := $(shell test -x .venv/Scripts/python.exe && echo .venv/Scripts/python.exe \
	|| (test -x .venv/bin/python && echo .venv/bin/python || echo python))

install:
	$(PY) -m pip install -r requirements.txt

lab:            ## start the controlled break target (run in its own terminal)
	$(PY) lab/server.py

scrape:         ## fetch + validate + auto-heal + store
	$(PY) -m pipeline.run scrape --source $(or $(SOURCE),lab)

validate:
	$(PY) -m pipeline.run validate --source $(or $(SOURCE),lab)

repair:
	$(PY) -m pipeline.run repair --source $(or $(SOURCE),lab) --engine $(or $(ENGINE),heuristic)

mutate:         ## break the target page on purpose (structure v1 -> v2)
	$(PY) lab/server.py v2

restore:        ## put the page back to v1
	$(PY) lab/server.py v1

serve:          ## the app
	$(PY) -m uvicorn app.main:app --port 8000 --reload

status:
	$(PY) -m pipeline.run status

approve:        ## human gate: accept the repair, release it, tell Port + SigNoz
	$(PY) scripts/approve.py --source $(or $(SOURCE),lab)

port:           ## bootstrap the Port workspace (blueprints, action, catalog)
	$(PY) scripts/port_bootstrap.py

demo:           ## the whole story, end to end, unattended
	bash scripts/demo.sh

clean:
	rm -f data/watch.db data/raw/*.json lab/templates/_serving.html
	rm -rf .rules_backup && git checkout rules/ 2>/dev/null || true
