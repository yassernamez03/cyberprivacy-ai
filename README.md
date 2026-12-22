# CyberPrivacy AI

A local teaching project for reviewing personal information in English and French. Use fictional documents in class. Masking can miss or distort important details. A successful check does not establish anonymity or legal compliance.

## Current release

The application loads the expanded experiment from **artifacts/release** by default. Model B was fully fine-tuned on the RTX 4070 Laptop GPU. Inference uses the CPU and does not require CUDA. On 1,500 fresh synthetic test documents, model B achieved 97.04% exact-span F1. The hybrid produced 94.24% and left 41 of 2,194 annotated spans incompletely masked. The second pass flagged all exposed characters in only seven of those spans. Check the original alongside the preview.

The original CPU and GPU experiments remain under artifacts/models and artifacts/gpu. The current evaluation screen reads only the release metrics. To use a different complete run, export NER_RUN pointing to a directory containing both models and metrics before starting the API. The individual overrides in .env.example are intended for development.

## Start on this Windows machine

Open PowerShell in this directory. Use two terminals. Keep the working directory at the repository root for Python.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

```powershell
Set-Location frontend
npm run dev
```

Open http://127.0.0.1:5173/scan using that exact host. If the services are already running, open the URL directly. Ollama runs on 127.0.0.1:11434. Launch Ollama or run `ollama serve` separately if necessary. The selected local model is `qwen2.5:latest`. Check `ollama list`. Only if missing, use `ollama pull qwen2.5:latest` as an online setup step. Use the installed local weights, disable cloud features and disconnect from the network before the classroom demonstration. The API loads NER weights on first use. Allow time for startup.

Choose a fictional example, paste text or select up to four documents within the total upload limit. Each file has separate approval. Switching files clears the current chat and pending question. Choose Standard or High recall, select Scan document, then inspect every type and boundary. Adjust half-open positions or select missing text in Original and press Add selection. Resolve overlaps by keeping one suggestion and adjusting its boundaries. Accept or reject every pending row. Select Check redactions to save the review and scan for missed values. Examine the masked preview and address any findings. Dismiss only a verified false alarm. Explicitly approve the current version, download sanitized.txt or a new text-only sanitized.pdf, or open chat. Send locally checks your question before sending. If the check changes the wording, review the masked question before sending it. Use Preview request if you want to inspect the payload beforehand. Questions are independent. A blocked answer remains hidden. Revisions revoke approval when saved. Clear session before leaving. PDF export uses a limited font and a page limit. Use TXT when the PDF generator refuses a character or page count.

## Rebuild on another machine

Use Python 3.12, a supported Node LTS matching frontend/package.json and npm. Install curl for initial model acquisition. Python 3.12.13, CPU PyTorch 2.9.1, Node 26.13.0 and npm 11.20.0 were used here. The lock targets Windows x64 CPU. Linux can preinstall the corresponding PyTorch CPU wheel as in backend/Dockerfile. Use a single API worker. No database is required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
```

Alternatively use `uv venv --python 3.12` and `uv pip install -r backend/requirements.txt`. Environment variables in .env.example are optional. Export them in the terminal if overriding defaults. The application does not read .env automatically. If compatible trained weights are supplied, keep the models and metrics directories together. Otherwise reconstruct them below. Model weights, downloaded data, Python environments and npm caches are excluded from Git.

## Reproduce the release

If you have the submission archive, use the included artifacts/release/models and metrics for inference. The source archive contains the metrics only. Rebuild the weights on a fresh extraction of the source archive. The training command refuses to replace existing weights. Keep the old and new directories separate.

Read the [AI4Privacy dataset terms](https://huggingface.co/datasets/ai4privacy/pii-masking-200k/blob/7c22e6816b8fc24b7781e9f4e22016c698842dd0/LICENSE) before downloading. The corpus is used for an academic experiment. Run from the repository root with the CPU environment active. Preparation reproduces the first study's 5,000 IDs to exclude them and their matching templates from the expanded experiment.

```powershell
python -m ml.download
python -m ml.prepare_dataset
python -m ml.release prepare
```

For training on Windows x64 with NVIDIA hardware, create a separate CUDA environment once using uv and CPython 3.12. The 2.86 GB PyTorch wheel has a pinned checksum. Skip the first two commands if this environment already exists.

```powershell
uv venv --python 3.12 .cache/gpu
uv pip install --python .cache/gpu/Scripts/python.exe -r ml/requirements-cu128.txt
.\.cache\gpu\Scripts\python.exe -m ml.gpu --stage check
.\.cache\gpu\Scripts\python.exe -m ml.release train
.\.cache\gpu\Scripts\python.exe -m ml.release evaluate
python -m ml.release acceptance
python -m ml.release prompts
python -m ml.release verify
```

For a fresh audit of supplied weights skip training. Run preparation and evaluation to reconstruct local predictions before verification. Keep a copy of supplied metrics before re-evaluating. Hardware can change floating-point outputs. The prompt comparison uses 60 real generations and needs the installed Ollama model. Acceptance runs scripted decisions with actual detector predictions. Neither task needs a running API.

[Model and dataset card](docs/data-and-model-card.md) · [Evaluation protocol](docs/evaluation.md) · [Verification log](docs/milestones.md)

## Checks

```powershell
python -m pytest backend -q
ruff check backend ml
npm run lint --prefix frontend
npm test --prefix frontend
npm run build --prefix frontend
$env:CHROME_CHANNEL='chrome'
npm run e2e --prefix frontend
```

The last check requires a trained checkpoint, generated metrics, Chrome and Ollama. Playwright starts the API and Vite if needed and stops the temporary services afterward. Set TEST_COMPOSE=1 for an already running Compose stack. For bundled Chromium instead, run `npx playwright install chromium` in frontend and unset CHROME_CHANNEL. Screenshots of fictional examples go in tmp. Raw OpenAPI schema is available at http://127.0.0.1:8000/openapi.json. There is no remote Swagger script.

## Docker Desktop with local Ollama

Use this verified option with Ollama running on the host. Release models and metrics are read-only mounts. The API connects to the fixed Docker Desktop host address. Only the web service publishes a port, on 127.0.0.1:5173. Stop any native frontend first.

```powershell
docker compose -f compose.yaml -f compose.desktop.yaml up --build -d
docker compose -f compose.yaml -f compose.desktop.yaml down
```

Use the first command to start, open http://127.0.0.1:5173/scan and use the second command when finished. Docker Desktop routes host access through its default network. Keep Ollama cloud features disabled. For a fully containerized alternative the base compose.yaml defines a separate Ollama service and a private API network. Run docker compose up --build -d and docker compose exec ollama ollama pull qwen2.5:latest during setup. That variant was configuration-checked only because the image download ended early.

## Evidence and classroom files

- [Architecture](docs/architecture.md), [technical report](docs/technical-report.pdf) and [editable source](docs/report.html). From frontend run node print-report.mjs with CHROME_CHANNEL set to chrome to reprint it.
- [Offline slides](docs/slides.html), [timed speaker notes](docs/presentation.md) and [four-minute recording plan](docs/demo-script.md). The team still needs to record and verify the video.
- [Detection results](artifacts/release/metrics/ner.json), [prompt comparison](artifacts/release/metrics/prompts.json), [scripted export cases](artifacts/release/metrics/acceptance.json).
- The submission archive contains both trained checkpoints. Both archives exclude source data, prediction arrays, environments, node_modules and Ollama weights.
