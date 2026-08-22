.PHONY: install lab scrape validate repair mutate restore serve test demo status approve port clean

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

serve:          ## the app (no --reload: on Windows it orphans a worker that holds the port)
	OTEL_SERVICE_NAME=defex-watch-api $(PY) -m uvicorn app.main:app --port 8000

test:           ## fast offline tests: heal, schema tripwire, broken threshold
	$(PY) -m pytest -q tests/

status:
	$(PY) -m pipeline.run status

approve:        ## human gate: accept the repair, release it, tell Port + SigNoz
	$(PY) scripts/approve.py --source $(or $(SOURCE),lab)

port:           ## bootstrap the Port workspace (blueprints, action, catalog)
	$(PY) scripts/port_bootstrap.py

demo:           ## the whole story, end to end, unattended
	bash scripts/demo.sh

clean:          ## reset all demo state (portable: works from PowerShell-invoked make too)
	$(PY) -c "import pathlib,shutil; [p.unlink(missing_ok=True) for p in (pathlib.Path('data/watch.db'), pathlib.Path('lab/templates/_serving.html'))]; [p.unlink() for p in pathlib.Path('data/raw').glob('*.json')]; shutil.rmtree('.rules_backup', ignore_errors=True)"
	git checkout -- rules/
