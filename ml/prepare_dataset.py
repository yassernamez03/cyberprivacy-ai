"""Run from repository root with python -m ml.prepare_dataset."""

from collections import Counter, defaultdict
import hashlib
import json
import os
import random
import re
from pathlib import Path
from .download import DATA, CORPUS

ROOT = Path(os.getenv("ML_ROOT", "artifacts"))
DIR = ROOT / "data"
OUT = ROOT / "metrics"
RAW = Path("artifacts/data")
LABELS = {
    "PERSON": "FIRSTNAME MIDDLENAME LASTNAME",
    "ADDRESS": "BUILDINGNUMBER STREET SECONDARYADDRESS ZIPCODE CITY",
    "EMAIL": "EMAIL",
    "PHONE": "PHONENUMBER",
    "IDENTIFIER": "SSN ACCOUNTNUMBER PHONEIMEI IBAN VEHICLEVIN CREDITCARDNUMBER",
}
MAP = {v: k for k, values in LABELS.items() for v in values.split()}


def convert(r, lang):
    text = r["source_text"]
    spans = []
    end = 0
    for p in sorted(r["privacy_mask"], key=lambda x: x["start"]):
        a, b = p["start"], p["end"]
        if not end <= a < b <= len(text) or text[a:b] != p["value"]:
            return None
        end = b
        kind = MAP.get(p["label"])
        if not kind:
            continue
        if (
            spans
            and spans[-1][2] == kind
            and kind in ("PERSON", "ADDRESS")
            and re.fullmatch(r"[\s,]{0,3}", text[spans[-1][1] : a])
        ):
            spans[-1][1] = b
        else:
            spans.append([a, b, kind])
    words = re.findall(
        r"\w+", re.sub(r"\[[A-Z0-9_]+\]", " FIELD ", r["target_text"]).lower()
    )
    return dict(id=f"{lang}-{r['id']}", text=text, lang=lang, gold=spans, words=words)


def prepare(size=2500, *, exclude_previous=False):
    DIR.mkdir(exist_ok=True, parents=True)
    excluded = set()
    if exclude_previous:
        assert DIR.resolve() != RAW.resolve()
        previous = json.loads(Path("artifacts/metrics/manifest.json").read_text())
        for name, info in previous["splits"].items():
            file = RAW / (name + ".json")
            assert hashlib.sha256(file.read_bytes()).hexdigest() == info["sha256"]
            excluded.update(
                r["id"] for r in json.loads(file.read_text(encoding="utf8"))
            )
        assert len(excluded) == 5000
    out = {k: [] for k in ("train", "validation", "test")}
    rng = random.Random(42)
    stats = Counter()
    seen = set()
    templates = set()
    index = defaultdict(list)
    kept = []
    for lang, name in [("en", "english_pii_43k"), ("fr", "french_pii_62k")]:
        pool = []
        with (RAW / (name + ".jsonl")).open(encoding="utf8") as f:
            for line in f:
                stats[lang + "_rows"] += 1
                r = json.loads(line)
                row = convert(r, lang)
                if not row:
                    stats["bad_offsets"] += 1
                elif len(row["text"]) > 500 or len(row["words"]) < 5:
                    stats["length"] += 1
                elif not row["gold"] and rng.random() > 0.12:
                    stats["negative_subsample"] += 1
                else:
                    pool.append(row)
        rng.shuffle(pool)
        # Seed the same deduplication index with every previously used template.
        pool.sort(key=lambda r: r["id"] not in excluded)
        chosen = []
        for row in pool:
            key = " ".join(row["text"].lower().split())
            w = row.pop("words")
            template = " ".join(w)
            prior = row["id"] in excluded
            if not prior and (key in seen or template in templates):
                stats["duplicate"] += 1
                continue
            grams = set(zip(w, w[1:], w[2:]))
            shortlist = Counter(i for g in grams for i in index[g])
            if not prior and any(
                2 * c >= 0.80 * (len(grams) + kept[i]) for i, c in shortlist.items()
            ):
                stats["near_duplicate"] += 1
                continue
            for g in grams:
                index[g].append(len(kept))
            kept.append(len(grams))
            templates.add(template)
            seen.add(key)
            if prior:
                stats["excluded_prior"] += 1
                continue
            chosen.append(row)
            if len(chosen) == size:
                break
        assert len(chosen) == size
        for i, row in enumerate(chosen):
            out[
                "train"
                if i < size * 0.8
                else "validation"
                if i < size * 0.9
                else "test"
            ].append(row)
    assert stats["excluded_prior"] == len(excluded)
    manifest = dict(
        source=CORPUS,
        revision=DATA,
        license="Ai4Privacy custom Free/Corporate",
        seed=42,
        labels=LABELS,
        filters=stats,
        splits={},
    )
    ids = set()
    for split, rows in out.items():
        rng.shuffle(rows)
        path = DIR / (split + ".json")
        path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf8")
        counts = Counter(s[2] for r in rows for s in r["gold"])
        assert set(counts) == set(LABELS)
        for r in rows:
            assert r["id"] not in ids
            ids.add(r["id"])
        manifest["splits"][split] = dict(
            rows=len(rows),
            languages=Counter(r["lang"] for r in rows),
            counts=counts,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        )
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(manifest)


if __name__ == "__main__":
    prepare()
