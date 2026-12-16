import pytest
import pymupdf
from fastapi import HTTPException
from backend.app import workflow as w, main
from backend.app.detection import hybrid, span, mask, rules
from backend.app.extraction import clean_pdf
from .test_api import client

U = "/api/v1/documents"


def test_confident_identifier_preserved():
    text = "1234567890"
    item = span(0, 10, "IDENTIFIER", 0.9)
    assert rules(text) and hybrid([item], rules(text)) == [item]
    assert hybrid([span(0, 5, "ADDRESS", 0.9)], rules(text)) == [
        rules(text)[0],
        span(0, 5, "ADDRESS", 0.9),
    ]
    assert (
        mask("A [PERSON_01] A", [span(0, 1, "PERSON"), span(14, 15, "PERSON")])
        == "[PERSON_02] [PERSON_01] [PERSON_02]"
    )


def test_repeated_values_are_not_dismissible(monkeypatch):
    monkeypatch.setattr(w, "engine", lambda: (None, None, {"winner": "test"}))
    monkeypatch.setattr(
        w, "detect", lambda text, residual: [span(12, len(text), "PERSON", 0.9)]
    )
    s = main.Session()
    main.ingest(s, "Léa Martin", "x")
    w.update(s, [dict(span(0, 10, "PERSON"), id="x", decision="accepted")])
    s.doc["masked"] = "[PERSON_01] LE\u0301A\u200b  MARTIN"
    d = w.residual(s)
    assert len(d["flags"]) == 1 and d["flags"][0]["source"] == "repeat"
    with pytest.raises(HTTPException):
        w.approve(
            s, w.Approval(revision=d["revision"], false_positives=[d["flags"][0]["id"]])
        )


def test_batch_snapshot_isolation(monkeypatch):
    monkeypatch.setattr(w, "engine", lambda: (None, None, {"winner": "test"}))
    monkeypatch.setattr(w, "detect", lambda t, residual=False: rules(t))
    c = client()
    files = [
        ("files", ("private.txt", "Été a@example.org".encode(), "text/plain")),
        ("files", ("two.txt", b"second", "text/plain")),
    ]
    assert c.post(U + "/batch", files=files * 3).status_code == 413
    d = c.post(U + "/batch", files=files).json()
    other = d["queue"][1]["id"]
    path = U + "/" + d["id"] + "/"
    assert c.get(path + "export?format=pdf").status_code == 409
    d = c.post(
        path + "scan", json=dict(revision=d["revision"], sensitivity="review")
    ).json()
    assert d["sensitivity"] == "review"
    x = d["candidates"][0]
    edit = {k: x[k] for k in ("id", "start", "end", "type")}
    d = c.put(
        path + "review",
        json=dict(revision=d["revision"], edits=[dict(edit, decision="accepted")]),
    ).json()
    d = c.post(path + "residual-check", json=dict(revision=d["revision"])).json()
    d = c.post(
        path + "approve", json=dict(revision=d["revision"], false_positives=[])
    ).json()
    assert c.get(path + "export?format=pdf&revision=old").status_code == 409
    with pymupdf.open(
        stream=c.get(path + "export?format=pdf").content, filetype="pdf"
    ) as pdf:
        assert pdf[0].get_text().strip() == "Été [EMAIL_01]"
        assert (
            not pdf.embfile_count()
            and not pdf.metadata["title"]
            and not pdf[0].get_links()
        )
    assert (
        client().post(path + "activate", json=dict(revision=d["revision"])).status_code
        == 404
    )
    d2 = c.post(U + "/" + other + "/activate", json=dict(revision=d["revision"])).json()
    assert d2["state"] == "imported" and c.get("/api/v1/chat").json() is None
    assert c.get(path + "export").status_code == 404
    assert c.get(U + "/" + other + "/export").status_code == 409
    back = c.post(path + "activate", json=dict(revision=d2["revision"])).json()
    assert (
        back["state"] == "approved" and c.get(path + "export").text == "Été [EMAIL_01]"
    )
    assert (
        c.post(path + "scan", json=dict(revision=back["revision"])).status_code == 200
    )
    assert c.get(path + "export?format=pdf").status_code == 409


def test_pdf_pagination():
    typography = "L’été — Zoë, cœur et rendez-vous à 14 h."
    with pymupdf.open(stream=clean_pdf(typography), filetype="pdf") as pdf:
        assert pdf[0].get_text().strip() == typography
    with pymupdf.open(
        stream=clean_pdf("start\\n" + "a" * 9000 + "\\nend"), filetype="pdf"
    ) as doc:
        assert len(doc) > 1 and "end" in doc[-1].get_text()
    with pytest.raises(HTTPException):
        clean_pdf("😀")
