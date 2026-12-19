PYTHON ?= python
setup:
	$(PYTHON) -m pip install -r backend/requirements.txt
	cd frontend && npm ci
data:
	$(PYTHON) -m ml.download
	$(PYTHON) -m ml.prepare_dataset
	$(PYTHON) -m ml.release prepare
train:
	$(PYTHON) -m ml.release train
evaluate:
	$(PYTHON) -m ml.release evaluate
	$(PYTHON) -m ml.release acceptance
prompts:
	$(PYTHON) -m ml.release prompts
verify:
	$(PYTHON) -m ml.release verify
test:
	$(PYTHON) -m pytest backend
	ruff check backend ml
	cd frontend && npm run lint && npm test && npm run build
api:
	$(PYTHON) -m uvicorn backend.app.main:app --host 127.0.0.1 --no-access-log
web:
	cd frontend && npm run dev
