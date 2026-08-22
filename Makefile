.PHONY: install lab scrape validate repair mutate restore serve demo status clean

install:
	pip install -r requirements.txt

lab:            ## start the controlled break target (run in its own terminal)
	python lab/server.py

scrape:         ## fetch + validate + auto-heal + store
	python -m pipeline.run scrape --source $(or $(SOURCE),lab)

validate:
	python -m pipeline.run validate --source $(or $(SOURCE),lab)

repair:
	python -m pipeline.run repair --source $(or $(SOURCE),lab) --engine $(or $(ENGINE),heuristic)

mutate:         ## break the target page on purpose (structure v1 -> v2)
	python lab/server.py v2

restore:        ## put the page back to v1
	python lab/server.py v1

serve:          ## the app
	uvicorn app.main:app --port 8000 --reload

status:
	python -m pipeline.run status

demo:           ## the whole story, end to end, unattended
	bash scripts/demo.sh

clean:
	rm -f data/watch.db data/raw/*.json lab/templates/_serving.html
	rm -rf .rules_backup && git checkout rules/ 2>/dev/null || true
