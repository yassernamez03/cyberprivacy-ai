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

## Boundaries

No independent human study, exhaustive privacy proof, full encoder fine-tuning, recording, OCR, batch handling or sanitized PDF export. Presentation content and a timed script are provided as editable text. The report PDF is a technical document. The sanitized document export is UTF-8 TXT. Private documents never enter the training scripts. Setup downloads are separate from live processing.
