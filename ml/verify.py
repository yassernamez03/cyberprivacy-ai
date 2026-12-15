"""Independently audit evidence files before handing off the classroom project."""

import hashlib
import json
from .metrics import measure
from .prepare_dataset import DIR, OUT, ROOT
from .evaluate_prompts import summary, grade, cases


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def verify_ner(
    *,
    models=ROOT / "models",
    out=OUT,
    predictions_file=DIR / "predictions.json",
):
    ner = read(out / "ner.json")
    assert ner["manifest"] == read(OUT / "manifest.json")
    assert ner["selection"] == read(out / "selection.json")
    meta = ner["selection"]
    runs = meta["runs"]
    assert set(runs) == {"A", "B"}
    assert meta["winner"] == max(runs, key=lambda k: runs[k]["choice"]["f2"])
    assert meta["threshold"] == runs[meta["winner"]]["choice"]["threshold"]
    for name, data in runs.items():
        assert data["choice"] == max(data["curve"], key=lambda x: x["f2"])
        assert data["epoch"] == 1 + data["history"].index(
            max(data["history"], key=lambda x: x["f2"])
        )
        with (models / name / "model.safetensors").open("rb") as f:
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
    local = read(predictions_file)
    assert set(local["predictions"]) == {"A", "B", "rules", "hybrid"}
    assert local["ids"] == [r["id"] for r in test]
    for k, v in local["predictions"].items():
        new = measure(test, v, True)
        for key, value in new.items():
            assert json.loads(json.dumps(value)) == ner["results"][k][key]


def verify():
    verify_ner()
    prompts = read(OUT / "prompts.json")
    if prompts["version"] >= 2:
        selection = read(OUT / "selection.json")
        assert prompts["detector"] == selection["runs"][selection["winner"]]["sha256"]
    validation = prompts["metrics"]["validation"]
    assert prompts["winner"] == max(
        ("B", "A"), key=lambda k: (validation[k]["grounded"], validation[k]["accuracy"])
    )
    for split in ("validation", "test"):
        for v in ("A", "B"):
            rows = [
                r for r in prompts["rows"] if r["variant"] == v and r["split"] == split
            ]
            assert [r["id"] for r in rows] == [
                x["id"] for x in cases() if x["split"] == split
            ]
            for r, case in zip(
                rows, [x for x in cases() if x["split"] == split], strict=True
            ):
                assert all(r[k] == v for k, v in case.items() if k != "text")
                assert all(k in r["context"] for k in r.get("citations", []))
                assert "info@example.org" not in str(r)
                assert all(r[k] == x for k, x in grade(r, r).items())
            assert summary(rows) == prompts["metrics"][split][v]
    print(
        "Verified training hashes, disjoint IDs, four exact-span evaluations and both prompt summaries."
    )


if __name__ == "__main__":
    verify()
