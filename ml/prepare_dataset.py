"""Run from repository root with python -m ml.prepare_dataset."""

from collections import Counter, defaultdict
import hashlib
import json
import random
import re
from pathlib import Path
from .download import DATA, CORPUS

DIR = Path("artifacts/data")
OUT = Path("artifacts/metrics")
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


def prepare(size=2500):
    out = {k: [] for k in ("train", "validation", "test")}
    rng = random.Random(42)
    stats = Counter()
    seen = set()
    templates = set()
    index = defaultdict(list)
    kept = []
    for lang, name in [("en", "english_pii_43k"), ("fr", "french_pii_62k")]:
        pool = []
        with (DIR / (name + ".jsonl")).open(encoding="utf8") as f:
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
        chosen = []
        for row in pool:
            key = " ".join(row["text"].lower().split())
            w = row.pop("words")
            template = " ".join(w)
            if key in seen or template in templates:
                stats["duplicate"] += 1
                continue
            grams = set(zip(w, w[1:], w[2:]))
            shortlist = Counter(i for g in grams for i in index[g])
            if any(
                2 * c >= 0.80 * (len(grams) + kept[i]) for i, c in shortlist.items()
            ):
                stats["near_duplicate"] += 1
                continue
            for g in grams:
                index[g].append(len(kept))
            kept.append(len(grams))
            templates.add(template)
            seen.add(key)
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
