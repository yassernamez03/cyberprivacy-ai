"""Real API + detector, scripted gold decisions on never-trained fictional fixtures."""

from pathlib import Path
import json
from fastapi.testclient import TestClient
from backend.app.main import app
from .prepare_dataset import OUT

EXAMPLES = [
    (
        "samples/en/support.txt",
        dict(PERSON="Nora Bellwood", EMAIL="nora@example.org", IDENTIFIER="ID-246810"),
    ),
    (
        "samples/fr/avis.pdf",
        dict(PERSON="Léa Mirabel", EMAIL="lea@example.org", IDENTIFIER="ID-842716"),
    ),
    ("samples/fr/empty-of-pii.txt", {}),
    ("samples/en/edge.txt", dict(PERSON="Zoë Solenn", EMAIL="zoe@example.org")),
]


def run():
    examples = EXAMPLES.copy()
    for row in json.loads(
        Path("frontend/src/examples.json").read_text(encoding="utf8")
    ):
        assert Path(row["path"]).read_text(encoding="utf8") == row["text"]
        examples.append((row["path"], row["values"]))
    actual = []
    with TestClient(app, headers={"X-Privacy": "1"}) as c:
        c.post("/api/v1/sessions").raise_for_status()
        for file, values in examples:
            path = Path(file)
            mime = "application/pdf" if file.endswith("pdf") else "text/plain"
            d = (
                c.post(
                    "/api/v1/documents",
                    files={"file": (path.name, path.read_bytes(), mime)},
                )
                .raise_for_status()
                .json()
            )
            base = "/api/v1/documents/" + d["id"] + "/"

            def action(step, **parts):
                method = c.put if step == "review" else c.post
                return (
                    method(base + step, json=dict(revision=d["revision"], **parts))
                    .raise_for_status()
                    .json()
                )

            d = action("scan")
            original = d["text"]
            detected = [
                {k: x[k] for k in ("type", "start", "end", "score", "source")}
                for x in d["candidates"]
            ]
            edits = [
                dict(
                    id=x["id"],
                    start=x["start"],
                    end=x["end"],
                    type=x["type"],
                    decision="rejected",
                )
                for x in d["candidates"]
            ]
            for kind, value in values.items():
                a = original.index(value)
                edits.append(
                    dict(start=a, end=a + len(value), type=kind, decision="accepted")
                )
            d = action("review", edits=edits)
            d = action("residual-check")
            assert c.get(base + "export").status_code == 409
            flags = d["flags"]
            assert all(v not in d["masked"] for v in values.values())
            d = action("approve", false_positives=[f["id"] for f in flags])
            txt = c.get(base + "export").raise_for_status().text
            assert txt == d["masked"] and all(v not in txt for v in values.values())
            assert all(
                v not in c.get("/api/v1/reports/current").text for v in values.values()
            )
            actual.append(
                dict(
                    file=file,
                    labels=edits[len(detected) :],
                    automatic=detected,
                    scripted_export=txt,
                    review_flags=len(flags),
                )
            )
        c.delete("/api/v1/sessions/current")
    assert any(x["score"] is not None for r in actual for x in r["automatic"])
    (OUT / "acceptance.json").write_text(json.dumps(actual, indent=2))
    print(len(actual), "scripted exports verified")


if __name__ == "__main__":
    run()
