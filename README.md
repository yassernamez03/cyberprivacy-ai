# CyberPrivacy AI

A local teaching project for reviewing personal information in English and French. Use fictional documents in class. Masking can miss or distort important details. A successful check does not establish anonymity or legal compliance.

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

Import a sample, select Scan document, then inspect every type and boundary. Adjust half-open positions or select missing text in Original and press Add selection. Resolve overlaps by keeping one suggestion and adjusting its boundaries. Accept or reject every pending row and save. Review the new preview. Run the residual check. Mask real omissions and check again. Dismiss only a verified false alarm. Explicitly approve the current version, download sanitized.txt or open chat. Inspect the proposed payload before sending. Questions are independent. A blocked answer remains hidden. Revisions revoke approval when saved. Clear session before leaving.

## Rebuild on another machine

Use Python 3.12, a supported Node LTS matching frontend/package.json and npm. Install curl for initial model acquisition. Python 3.12.13, CPU PyTorch 2.9.1, Node 26.13.0 and npm 11.20.0 were used here. The lock targets Windows x64 CPU. Linux can preinstall the corresponding PyTorch CPU wheel as in backend/Dockerfile. Use a single API worker. No database is required.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
```

Alternatively use `uv venv --python 3.12` and `uv pip install -r backend/requirements.txt`. Environment variables in .env.example are optional. Export them in the terminal if overriding defaults. The application does not read .env automatically. If compatible trained weights are supplied, keep the models and metrics directories together. Otherwise reconstruct them below. Model weights, downloaded data, Python environments and npm caches are excluded from Git.

## Reproduce the experiment

Check the [AI4Privacy dataset terms](https://huggingface.co/datasets/ai4privacy/pii-masking-200k/blob/7c22e6816b8fc24b7781e9f4e22016c698842dd0/LICENSE) before downloading. This run is for academic use. Both downloads are explicit. No private document is part of training. Run the following in order, with the environment active. Stop the API during retraining and restart it to refresh the cached model. Archive a prior run before replacing its files.

```powershell
python -m ml.download
python -m ml.prepare_dataset
python -m ml.train
python -m ml.evaluate
python -m ml.acceptance
python -m ml.evaluate_prompts
```

The downloader verifies hashes of the large objects and reuses completed range files. Rerun on a network interruption. Training runs A and B in sequence. The best checkpoints are under artifacts/models/A and B. See [experiment design](docs/data-and-model-card.md), [evaluation](docs/evaluation.md) and [verification log](docs/milestones.md). Repeating training on other hardware may change scores. Evaluation files are regenerated, never filled with placeholder metrics. Missing weights block approval and chat.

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

The last check requires the running API with trained checkpoint, generated metrics, Chrome and Ollama. Playwright starts Vite if needed. For bundled Chromium instead, run `npx playwright install chromium` in frontend and unset CHROME_CHANNEL. Screenshots of fictional examples go in tmp. Raw OpenAPI schema is available at http://127.0.0.1:8000/openapi.json. There is no remote Swagger script.

## Compose alternative

After producing the native models and metrics, stop the native frontend to release 5173. With Docker running, use `docker compose config -q`, `docker compose up --build -d`, then `docker compose exec ollama ollama pull qwen2.5:latest` once. Open the same loopback URL. This uses its own Ollama volume. Weights and metrics are read-only mounts. Only the web service publishes a port. Use `docker compose down` to stop. The Compose configuration was checked, but the Docker daemon was unavailable for a container run.

## Submission

See [architecture and privacy](docs/architecture.md), [demo plan](docs/demo-script.md) and the report and slide sources in docs. The four-minute video still requires recording and playback verification by the team. Keep all examples fictional. Never include real user sessions in screenshots, archives or logs.


## Evidence and classroom files

- [Technical report](docs/technical-report.pdf) and [editable source](docs/report.html). From frontend run node print-report.mjs with CHROME_CHANNEL set to chrome to reprint the current source.
- [Nine-slide content with speaker notes](docs/presentation.md) and [recording plan](docs/demo-script.md).
- [Detection results](artifacts/metrics/ner.json), [prompt cases](artifacts/metrics/prompts.json) and [scripted acceptance cases](artifacts/metrics/acceptance.json).
- After running the full experiment, use python -m ml.verify to check local prediction arrays, splits, weights and metric summaries. The submission ZIP includes the saved checkpoints and excludes the source dataset, local split files, Python environment, node_modules and Ollama weights. Reconstruct data and predictions before running the verification script on a fresh extraction.
