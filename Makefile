PYTHON ?= python
setup:
	$(PYTHON) -m pip install -r backend/requirements.txt
	cd frontend && npm ci
data:
	$(PYTHON) -m ml.download
	$(PYTHON) -m ml.prepare_dataset
train:
	$(PYTHON) -m ml.train
evaluate:
	$(PYTHON) -m ml.evaluate
	$(PYTHON) -m ml.acceptance
prompts:
	$(PYTHON) -m ml.evaluate_prompts
test:
	$(PYTHON) -m pytest backend
	ruff check backend ml
	cd frontend && npm run lint && npm test && npm run build
api:
	$(PYTHON) -m uvicorn backend.app.main:app --host 127.0.0.1 --no-access-log
web:
	cd frontend && npm run dev
