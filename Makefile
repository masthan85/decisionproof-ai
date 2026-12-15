PY=.venv/bin/python
setup:
	python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt -r backend/requirements-dev.txt
	cd frontend && npm ci
api:
	cd backend && ../.venv/bin/uvicorn app.api:app --reload --port 8000
web:
	cd frontend && npm run dev
test:
	cd backend && ../$(PY) -m pytest -q tests
e2e:
	cd frontend && npx playwright test
eval:
	$(PY) eval/scenarios.py && $(PY) eval/run.py --tag manual
demo-docs:
	cd backend && ../$(PY) -c "from app.demo.generate import write_all; from pathlib import Path; write_all(Path('../demo-data/suppliers'))"
