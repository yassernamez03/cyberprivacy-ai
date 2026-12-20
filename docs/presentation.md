# CyberPrivacy AI
## 1. Reviewing personal data before local AI chat
*0:00–0:18*

**On screen**

CyberPrivacy AI<br/>
Reviewing personal data before local AI chat<br/>
Projet GLOBAL CCN 2026–2027

**Speaker notes**

A student receives a meeting notice and wants to know when the meeting starts. The document also contains a name and a personal address. What does a language model actually need to answer that question?

## 2. The meeting time survives redaction
*0:18–0:42*

**On screen**

Dossier de [PERSON_01]. Contact : [EMAIL_01]. Référence [IDENTIFIER_01].

La réunion aura lieu mardi à 14 h.

**Speaker notes**

Here is the text after review. The notice still tells us that the meeting takes place on Tuesday at two. An assistant can use that sentence without receiving the original name or contact details. The difficult part is spotting everything that could identify someone.

*Evidence from samples/fr/avis.pdf and acceptance.json.*

## 3. The server controls what reaches the model
*0:42–1:10*

**On screen**

The reviewer edits the proposed masks in the browser.

FastAPI checks the new text and records approval for that revision.

Ollama receives approved excerpts and a checked question.

**Speaker notes**

A user imports text or a PDF into the local application. The server extracts plain text, runs the detector and rebuilds the preview from the reviewer’s decisions. Editing the document revokes the previous approval. Before sending a question, the user can inspect the exact request. We also scan the answer before displaying it.

*Evidence from backend/app/workflow.py and chat.py.*

## 4. English and French each supply half the data
*1:10–1:35*

**On screen**

| AI4Privacy split | English | French |
|---|---:|---:|
| Training | 6,000 | 6,000 |
| Validation | 750 | 750 |
| Test | 750 | 750 |

We label names, email addresses, phone numbers, postal addresses and identifiers.

**Speaker notes**

We verified the labeled character positions and removed repeated templates and close variants before splitting. The five classes define our measurement scope. Some sensitive categories remain outside it. We kept our fictional demonstration files separate so that they could expose failures beyond the benchmark.

*Evidence from manifest.json and the AI4Privacy dataset card.*

## 5. Full fine-tuning improved detection
*1:35–2:05*

**On screen**

| Detector | Exact-span F1 |
|---|---:|
| Rules | 20.92% |
| A, frozen encoder | 60.14% |
| B, full encoder and head | 97.04% |
| B with rules | 94.24% |

1,500 test documents with 2,194 labeled spans

**Speaker notes**

Both runs started with multilingual DistilBERT. A learned a classification head. B adapted all six transformer blocks and the embeddings. We used a fresh sample that excludes the previous study. We selected the checkpoint on validation data with a metric that favors recall. B had the best exact score. Adding rules introduced errors, particularly when a long identifier looked like a telephone number.

*Evidence from selection.json and ner.csv.*

## 6. Rules increased the review workload
*2:05–2:34*

**On screen**

B left part of 42 spans visible. The hybrid left part of 41 visible.

The hybrid produced 193 false positives, including 121 phone alerts.

**Speaker notes**

We tested whether a mask covered every character in the annotated span. A phone label can still hide the right number even when the type is wrong. That explains how adding rules reduced exposure while hurting exact classification. The cost is extra work for a reviewer who has to correct those labels and remove false positives.

*Evidence from the hybrid matrix and leakage counts in ner.json.*

## 7. The second scan missed 23 affected documents
*2:34–3:02*

**On screen**

The hybrid left incomplete masks in 40 documents. The second scan flagged 17 of them.

Only 7 of 41 incomplete spans were fully flagged.

**Speaker notes**

Even a lower detection threshold cannot catch every omission. In the English résumé the model merged a surname into an email address. A reviewer can edit the name and email boundaries before saving. The application requires explicit approval because an empty warning list can give false reassurance.

*Evidence from acceptance.json and ner.json. The ending position is exclusive.*

## 8. Explicit citations improved grounding
*3:02–3:37*

**On screen**

| Qwen2.5 on 20 final cases | Concise prompt | Structured prompt |
|---|---:|---:|
| Expected answer or refusal | 13 | 15 |
| Correct and grounded | 4 | 15 |
| Correct refusals out of 8 | 4 | 8 |

**Speaker notes**

We compared two prompts with the same fictional questions and generation settings. The second prompt asks for paragraph references and explains when to abstain. The concise prompt passed thirteen cases and the structured prompt passed fifteen. For grounding, a factual answer also needed the expected source. The structured prompt improved that score, although it sometimes refused questions that the text actually answered. Simple phrase checks can miss other errors.

*Evidence from prompts.json. The validation set of ten pairs determined the prompt choice.*

## 9. A reviewer still needs to read the result
*3:37–4:00*

**On screen**

“Quel jour aura lieu la réunion ?”

“La réunion aura lieu mardi. [P002]”

The original name never appears in the approved excerpt.

**Speaker notes**

In our live test the assistant used the second paragraph and answered Tuesday. We can check that answer against the masked text. The main limitation remains what the detector overlooks, especially in unfamiliar formats. We would test more French documents and measure how long reviewers need to correct them.

*Evidence from the French mobile Chrome journey. The quotation records that run only.*
