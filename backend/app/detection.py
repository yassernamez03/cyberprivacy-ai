import re
import os
import json
from pathlib import Path
from functools import lru_cache
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[2]
RUN = Path(os.getenv("NER_RUN", ROOT / "artifacts/release"))
TYPES = ("PERSON", "EMAIL", "PHONE", "ADDRESS", "IDENTIFIER")
BIO = ["O"] + [prefix + "-" + k for k in TYPES for prefix in ("B", "I")]
PATTERNS = {
    "EMAIL": r"(?<![\w.+-])[\w.+%-]+@[\w-]+(?:\.[\w-]+)+",
    "PHONE": r"(?<!\w)(?:\+\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[ .-]?)?\d(?:[ .-]?\d){7,10}(?!\w)",
    "IDENTIFIER": r"(?i)\b(?:ID|REF|DOS|ACC|MAT)[-: ]?(?=[A-Z0-9]*[0-9])[A-Z0-9]{5,18}\b|\b\d{3}-\d{2}-\d{4}\b",
}
TAG = re.compile(r"\[(?:PERSON|EMAIL|PHONE|ADDRESS|IDENTIFIER)_\d{2,}\]")


def span(a, b, k, score=None):
    return dict(
        start=a, end=b, type=k, source="rule" if score is None else "ner", score=score
    )


def rules(text):
    return [
        span(*m.span(), k) for k, p in PATTERNS.items() for m in re.finditer(p, text)
    ]


def combine(items):
    """Union overlapping suggestions of one type, preserve other conflicts."""
    result = []
    for kind in TYPES:
        last = None
        for x in sorted(
            (x.copy() for x in items if x["type"] == kind), key=lambda x: x["start"]
        ):
            if last and x["start"] < last["end"]:
                last["end"] = max(last["end"], x["end"])
                if x["source"] != last["source"]:
                    last["source"] = "merged"
                if x["score"] is not None:
                    last["score"] = max(last["score"] or 0, x["score"])
            else:
                result.append(x)
                last = x
    return sorted(result, key=lambda x: (x["start"], -x["end"]))


def hybrid(ner, structured):
    """A phone-shaped substring inside a known entity adds no new coverage."""
    return combine(
        ner
        + [
            x
            for x in structured
            if x["type"] != "PHONE"
            or not any(
                y["type"] != "PHONE"
                and y["start"] <= x["start"]
                and x["end"] <= y["end"]
                for y in ner
            )
        ]
    )


def automatic(items):
    # For benchmarks and question sanitization, cover the union of conflicts.
    out = []
    for x in combine(items):
        if out and x["start"] < out[-1]["end"]:
            out[-1]["end"] = max(out[-1]["end"], x["end"])
            if x["source"] != "ner" and x["type"] != "PHONE":
                out[-1]["type"] = x["type"]
        else:
            out.append(x)
    return out


def mask(text, items):
    names = {k: {} for k in TYPES}
    reserved = set(TAG.findall(text))
    parts = []
    i = 0
    for x in sorted(items, key=lambda x: x["start"]):
        a, b, k = x["start"], x["end"], x["type"]
        if not i <= a < b <= len(text):
            raise HTTPException(422, "conflict")
        value = text[a:b]
        if value not in names[k]:
            n = len(names[k]) + 1
            while f"[{k}_{n:02d}]" in reserved:
                n += 1
            names[k][value] = f"[{k}_{n:02d}]"
            reserved.add(names[k][value])
        parts.extend([text[i:a], names[k][value]])
        i = b
    return "".join(parts) + text[i:]


def decode(tokens):
    out = []
    scores = []
    for (a, b), (label, score) in sorted(tokens.items()):
        if not label:
            scores = []
            continue
        prefix, k = BIO[label].split("-")
        if prefix == "B" or not scores or out[-1]["type"] != k:
            scores = [score]
            out.append(span(a, b, k, score))
        else:
            scores.append(score)
            out[-1].update(end=b, score=sum(scores) / len(scores))
    return out


def predict(model, tok, texts, batch=12):
    import torch

    enc = tok(
        texts,
        truncation=True,
        max_length=256,
        stride=64,
        return_offsets_mapping=True,
        return_overflowing_tokens=True,
    )
    tokens = [{} for _ in texts]
    with torch.inference_mode():
        for i in range(0, len(enc["input_ids"]), batch):
            x = tok.pad(
                {"input_ids": enc["input_ids"][i : i + batch]}, return_tensors="pt"
            ).to(model.device)
            prob, idx = model(**x).logits.float().softmax(-1).max(-1)
            for j, (labels, scores) in enumerate(zip(idx.tolist(), prob.tolist()), i):
                target = tokens[enc["overflow_to_sample_mapping"][j]]
                for ab, label, score in zip(enc["offset_mapping"][j], labels, scores):
                    if ab[1] > ab[0] and (ab not in target or target[ab][1] < score):
                        target[ab] = (label, score)
    return [decode(t) for t in tokens]


@lru_cache(maxsize=1)
def engine():
    import hashlib

    path = Path(os.getenv("NER_THRESHOLDS_PATH", RUN / "metrics/selection.json"))
    if not path.is_file():
        raise HTTPException(503, "ner")
    try:
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        torch.set_num_threads(min(6, os.cpu_count() or 1))
        meta = json.loads(path.read_text())
        folder = Path(os.getenv("NER_MODEL_PATH", RUN / "models" / meta["winner"]))
        with (folder / "model.safetensors").open("rb") as weights:
            if (
                hashlib.file_digest(weights, "sha256").hexdigest()
                != meta["runs"][meta["winner"]]["sha256"]
            ):
                raise ValueError("Checkpoint mismatch")
        tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
        model = AutoModelForTokenClassification.from_pretrained(
            folder, local_files_only=True, use_safetensors=True
        ).eval()
        if (
            not tok.is_fast
            or list(map(model.config.id2label.get, range(len(BIO)))) != BIO
            or not 0 <= meta["review"] <= meta["threshold"] <= 1
        ):
            raise ValueError()
        return model, tok, meta
    except Exception:
        raise HTTPException(503, "ner") from None


def detect(text, residual=False):
    model, tok, meta = engine()
    clean = TAG.sub(lambda m: " " * len(m[0]), text) if residual else text
    candidates = predict(model, tok, [clean])[0]
    return hybrid(
        [
            s
            for s in candidates
            if s["score"] >= meta["review" if residual else "threshold"]
        ],
        rules(clean),
    )
