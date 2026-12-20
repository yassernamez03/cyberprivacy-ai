# Verification ledger

1. Parse bounded TXT, PDF and paste inputs. Build and test the bilingual scanner shell.
2. Audit annotation offsets and split isolation. Train and validate A and B, freeze selection and measure test performance.
3. Exercise human review, conflicts, residual flags, revocation and approved downloads with real inference.
4. Test local chat payloads and output checks, then compare both prompts.
5. Check evaluation and report views against disk, run browser journeys, document limitations and package the submission.

Only completed runs are recorded below.

## Completed on 19 December 2026

| Milestone | Verified evidence |
| --- | --- |
| Import | Initial API and parser suite passed 12 tests. Frontend Vitest passed one component test. Ruff, ESLint, strict TypeScript and Vite build passed. |
| Gates | The expanded 20-test suite passed, including captured request bytes, revision revocation, repeat masking, timeouts and response suppression. These deterministic checks use test doubles. |
| Preparation | python -m ml.download verified the large file hashes. python -m ml.prepare_dataset read 105,459 rows and selected 4,000/500/500. The fast tokenizer processed 167 training batches. |
| Training | python -m ml.train completed two runs of three epochs each on CPU. Best A epoch 3, best B epoch 2. B won by validation F2. Weights and tokenizer files saved independently. |
| Hold-out | python -m ml.evaluate produced ner.json and ner.csv after loading Arrow before Torch to avoid a Windows native import failure. Exact F1 for rules, A, B and hybrid was 0.2115, 0.5393, 0.7382 and 0.6197. |
| Reviewed export | python -m ml.acceptance verified four exports through the API including a real French PDF. The scripted decisions remove the annotated values. The English example exposed a false match on the word Reference. Requiring a digit fixed it before the completed hold-out measurement. |
| Generation | python -m ml.evaluate_prompts completed 60 real Qwen2.5 calls across 10 validation and 20 final pairs. Both prompts achieved 0.65 on the test answer rubric. B won validation grounding. A separate incomplete Qwen3 pilot was abandoned due to inline reasoning markers and excluded. |
| Final Python | ruff check backend ml passed. python -m pytest backend -q passed 22 tests, including real long-window NER. The installed Starlette test client warns about its httpx compatibility path. python -m ml.verify recalculated exact metrics from local predictions, graded stored answers, checked split IDs and validated hashes successfully. |
| Final frontend | npm run lint, npm run build and npm test passed. The build runs tsc then Vite. npm run e2e with installed Chrome passed three journeys including two actual local Ollama calls. The French PDF required the missing name to be added. The English answer referred to Friday and the French answer to Tuesday. Both cited P002. |
| Visual and network checks | Inspected the scanner at widths 1440, 1100, 820 and 390. Inspected desktop review, chat and evaluation and mobile French review, chat and dark theme. The final browser scan with non-loopback requests blocked observed zero such requests. API model loading used HF_HUB_OFFLINE=1. This does not audit all host traffic or certify accessibility. |
| Packaging | docker compose config -q passed. Docker Desktop engine was unavailable. The native servers and local model ran. The report was printed with Chrome and all nine rendered pages inspected. |

## Release verification on 21 December 2026

- The initial CUDA retry completed with a verified PyTorch wheel. Full tuning on the original split yielded 94.50% F1. This exploratory run reused the old test set.
- Running ml.release prepare excluded all 5,000 prior examples and created a new 12,000 / 1,500 / 1,500 split with equal language counts. A separate ID check found 20,000 distinct IDs across both studies.
- ml.release train ran both models for three epochs with PyTorch 2.9.1+cu128. Validation F2 selected epoch 3 for both. ml.release evaluate yielded exact F1 of 20.92% for rules, 60.14% for A, 97.04% for B and 94.24% for the hybrid. The hybrid left 41 incomplete spans in 40 documents. Its residual pass touched 17 missed spans and covered seven fully.
- ml.release acceptance checked ten real detector scans and scripted exports. ml.release prompts completed 60 local calls to Qwen2.5. Prompt B won on validation and passed 15 of 20 final cases. ml.release verify and the original ml.verify passed.
- Ruff passed. The backend suite passed 27 tests, including overlap handling, PDF pagination, batch isolation, rejection after revocation and repeated-value detection. Starlette issued one warning about the httpx test client.
- ESLint, TypeScript, Vite and the Vitest component test passed. Four Chrome journeys passed on Windows and on Docker Desktop with host Ollama. The last Compose run also checked displayed scores against disk. The batch test blocked non-loopback requests and recorded none. Two live questions were sent per successful browser run. Temporary services were stopped.
- Docker built the web and API images. The separate Ollama image download ended early. Only the host Ollama override was verified end to end.
- Review evidence and the rendered PDF were inspected. OCR, human accuracy measurement, legal certification and the team recording are outside this implementation. No privacy guarantee is implied.
