"""Independently audit evidence files before handing off the classroom project."""

import hashlib
import json
from pathlib import Path
from .metrics import measure
from .prepare_dataset import DIR, OUT
from .evaluate_prompts import summary, grade, cases


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def verify():
    ner = read(OUT / "ner.json")
    assert ner["manifest"] == read(OUT / "manifest.json")
    assert ner["selection"] == read(OUT / "selection.json")
    for name, data in ner["selection"]["runs"].items():
        with Path("artifacts/models", name, "model.safetensors").open("rb") as f:
            assert hashlib.file_digest(f, "sha256").hexdigest() == data["sha256"]
    ids = set()
    for split, info in ner["manifest"]["splits"].items():
        file = DIR / (split + ".json")
        assert hashlib.sha256(file.read_bytes()).hexdigest() == info["sha256"]
        rows = read(file)
        assert len(rows) == info["rows"]
        for r in rows:
            assert r["id"] not in ids
            ids.add(r["id"])
    test = read(DIR / "test.json")
    local = read(DIR / "predictions.json")
    assert local["ids"] == [r["id"] for r in test]
    for k, v in local["predictions"].items():
        new = measure(test, v, True)
        for key, value in new.items():
            assert json.loads(json.dumps(value)) == ner["results"][k][key]
    prompts = read(OUT / "prompts.json")
    for split in ("validation", "test"):
        for v in ("A", "B"):
            rows = [
                r for r in prompts["rows"] if r["variant"] == v and r["split"] == split
            ]
            assert [r["id"] for r in rows] == [
                x["id"] for x in cases() if x["split"] == split
            ]
            for r in rows:
                assert "info@example.org" not in str(r)
                assert all(r[k] == x for k, x in grade(r, r).items())
            assert summary(rows) == prompts["metrics"][split][v]
    print(
        "Verified training hashes, disjoint IDs, four exact-span evaluations and both prompt summaries."
    )


if __name__ == "__main__":
    verify()
