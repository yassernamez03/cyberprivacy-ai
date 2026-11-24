from collections import Counter
import unicodedata
from backend.app.detection import TYPES, mask, automatic


def rates(tp, fp, fn):
    return dict(
        precision=tp / max(1, tp + fp),
        recall=tp / max(1, tp + fn),
        f1=2 * tp / max(1, 2 * tp + fp + fn),
        support=tp + fn,
        fp=fp,
        fn=fn,
    )


def norm(s):
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


def measure(rows, preds, detail=False):
    mat = {k: dict.fromkeys((*TYPES, "NONE"), 0) for k in (*TYPES, "NONE")}
    missed = docs = values = 0
    examples = []
    for r, p in zip(rows, preds, strict=True):
        gold = {(a, b): k for a, b, k in r["gold"]}
        pred = {(x["start"], x["end"]): x["type"] for x in p}
        for ab in sorted(gold.keys() | pred.keys()):
            g, h = gold.get(ab, "NONE"), pred.get(ab, "NONE")
            mat[g][h] += 1
            if detail and g != h and len(examples) < 16:
                examples.append(
                    dict(
                        id=r["id"],
                        offset=ab,
                        gold=g,
                        predicted=h,
                        excerpt=r["text"][max(0, ab[0] - 25) : ab[1] + 25],
                    )
                )
        if detail:
            union = automatic(p)
            safe = norm(mask(r["text"], union))
            covered = {i for x in union for i in range(x["start"], x["end"])}
            n = sum(not covered.issuperset(range(a, b)) for a, b in gold)
            missed += n
            docs += int(n > 0)
            values += sum(norm(r["text"][a:b]) in safe for a, b in gold)
    classes = {}
    counts = Counter()
    for k in TYPES:
        tp = mat[k][k]
        fp = sum(row[k] for row in mat.values()) - tp
        fn = sum(mat[k].values()) - tp
        classes[k] = rates(tp, fp, fn)
        counts.update(dict(tp=tp, fp=fp, fn=fn))
    micro = rates(**counts)
    if not detail:
        return micro
    return dict(
        micro=micro,
        classes=classes,
        matrix=mat,
        examples=examples,
        languages={
            lang: measure(
                [r for r in rows if r["lang"] == lang],
                [p for r, p in zip(rows, preds) if r["lang"] == lang],
            )
            for lang in ("en", "fr")
        },
        leakage=dict(
            missed=missed,
            total=micro["support"],
            percent=100 * missed / max(1, micro["support"]),
            documents=docs,
            rows=len(rows),
            values=values,
            false_discovery=micro["fp"] / max(1, counts["tp"] + micro["fp"]),
        ),
    )


def objective(m):
    p, r = m["precision"], m["recall"]
    return 5 * p * r / (4 * p + r) if p + r else 0


def sweep(rows, preds):
    result = []
    for t in (0.0, 0.3, 0.45, 0.6, 0.75, 0.9):
        m = measure(rows, [[s for s in p if s["score"] >= t] for p in preds])
        result.append(dict(threshold=t, **m, f2=objective(m)))
    return result
