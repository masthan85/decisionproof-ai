PY=.venv/bin/python
setup:
	python3 -m venv .venv && .venv/bin/pip install -r requirements-local.txt
	npm ci
api:
	cd apps/api && ../../.venv/bin/uvicorn app.api:app --reload --port 8000
web:
	npm run dev
test:
	$(PY) -m pytest -q tests/python
e2e:
	npm run test:e2e
eval:
	$(PY) evaluations/scenarios.py && $(PY) evaluations/run.py --tag manual
demo-docs:
	$(PY) demo/generate.py
security:
	@echo "Runs the design-system secret scan against this repository; see docs/QUALITY_CHECKS.md"
