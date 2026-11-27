import csv
import json
from datetime import datetime, timezone
from datasets import Dataset
from transformers import AutoTokenizer, AutoModelForTokenClassification
from .train import load, MODELS, OUT, DEVICE, labels, BIO
from seqeval.metrics import f1_score
from sklearn.metrics import accuracy_score
from itertools import chain
from .metrics import measure
from backend.app.detection import predict, rules, automatic, mask, combine
from .prepare_dataset import DIR


def evaluate():
    meta = json.loads((OUT / "selection.json").read_text())
    rows = load("test")
    texts = list(Dataset.from_dict({"text": [r["text"] for r in rows]})["text"])
    predictions = {"rules": [automatic(rules(t)) for t in texts]}
    for k in sorted(["A", "B"], key=lambda k: k == meta["winner"]):
        tok = AutoTokenizer.from_pretrained(MODELS / k, local_files_only=True)
        model = (
            AutoModelForTokenClassification.from_pretrained(
                MODELS / k, local_files_only=True, use_safetensors=True
            )
            .eval()
            .to(DEVICE)
        )
        threshold = meta["runs"][k]["choice"]["threshold"]
        predictions[k] = [
            [s for s in p if s["score"] >= threshold]
            for p in predict(model, tok, texts, 24)
        ]
    predictions["hybrid"] = [
        automatic(a + rules(t)) for a, t in zip(predictions[meta["winner"]], texts)
    ]
    results = {k: measure(rows, v, True) for k, v in predictions.items()}
    offsets = tok(texts, return_offsets_mapping=True)["offset_mapping"]

    def tags(spans):
        return [
            [BIO[i] for i in labels(ab, g) if i != -100]
            for ab, g in zip(offsets, spans)
        ]

    gold = tags([r["gold"] for r in rows])
    for k, items in predictions.items():
        predicted = tags(
            [[(x["start"], x["end"], x["type"]) for x in p] for p in items]
        )
        results[k]["token_accuracy"] = accuracy_score(
            list(chain.from_iterable(gold)), list(chain.from_iterable(predicted))
        )
        results[k]["bio_f1"] = float(f1_score(gold, predicted))
    safe = [mask(t, p) for t, p in zip(texts, predictions["hybrid"])]
    planted = [
        "info@example.org",
        "ID-123456",
        "+1 202 555 0100",
        "Mélia Sorrel",
        "14 rue des Nuages",
    ]
    from backend.app.detection import TAG

    remaining = [TAG.sub(lambda m: " " * len(m[0]), t) for t in safe] + planted
    checks = [
        combine([s for s in p if s["score"] >= meta["review"]] + rules(t))
        for t, p in zip(remaining, predict(model, tok, remaining, 24))
    ]
    leaks = [
        any(
            not all(any(x["start"] <= i < x["end"] for x in p) for i in range(a, b))
            for a, b, _ in r["gold"]
        )
        for r, p in zip(rows, predictions["hybrid"])
    ]
    residual = dict(
        planted=[dict(text=t, flags=v) for t, v in zip(planted, checks[len(rows) :])],
        flagged=sum(map(bool, checks[: len(rows)])),
        leaky_documents_flagged=sum(bool(p) and bad for p, bad in zip(checks, leaks)),
        leaky_documents=sum(leaks),
    )
    report = dict(
        version=1,
        date=datetime.now(timezone.utc).isoformat(),
        manifest=json.loads((OUT / "manifest.json").read_text()),
        selection=meta,
        results=results,
        residual=residual,
    )
    (DIR / "predictions.json").write_text(
        json.dumps(dict(ids=[r["id"] for r in rows], predictions=predictions))
    )
    with (OUT / "ner.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "class", *results["rules"]["micro"]])
        for k, v in results.items():
            print(k, v["micro"], v["leakage"])
            for label, m in dict(micro=v["micro"], **v["classes"]).items():
                w.writerow([k, label, *m.values()])
    (OUT / "ner.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    evaluate()
