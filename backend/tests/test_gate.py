import pytest
import httpx
from fastapi import HTTPException
from backend.app import workflow as w, chat, main
from backend.app.detection import rules, TAG, span
from .test_api import client

U = "/api/v1/"
TEXT = "📚 Mélina\nmail@example.org\nWorkshop on Friday."


@pytest.fixture
def gate(monkeypatch):
    # Exercise state transitions independently of model predictions.
    monkeypatch.setattr(w, "engine", lambda: (None, None, {"winner": "test"}))
    monkeypatch.setattr(w, "detect", lambda t, residual=False: rules(TAG.sub(" ", t)))
    c = client()
    d = c.post(U + "documents/text", json={"text": TEXT}).json()
    path = U + "documents/" + d["id"] + "/"

    def act(action, rev=None, **kw):
        method = c.put if action == "review" else c.post
        return method(path + action, json=dict(revision=rev or d["revision"], **kw))

    d = act("scan").json()
    assert act("residual-check").status_code == 409
    assert act("approve", false_positives=[]).status_code == 409
    assert c.get(path + "export").status_code == 409
    assert client().get(path + "export").status_code == 404
    m = d["candidates"][0]
    edits = [
        dict(
            id=m["id"],
            start=m["start"],
            end=m["end"],
            type="EMAIL",
            decision="rejected",
        ),
        dict(start=2, end=8, type="PERSON", decision="accepted"),
    ]
    d = act("review", edits=edits).json()
    d = act("residual-check").json()
    assert (
        len(d["flags"]) == 1 and act("approve", false_positives=[]).status_code == 409
    )
    edits[0]["decision"] = "accepted"
    edits[1]["id"] = d["candidates"][1]["id"]
    d = act("review", edits=edits).json()
    d = act("residual-check").json()
    assert not d["flags"]
    d = act("approve", false_positives=[]).json()
    return c, d, path, act


def test_snapshot(gate):
    c, d, path, act = gate
    assert (
        c.get(path + "export").text == "📚 [PERSON_01]\n[EMAIL_01]\nWorkshop on Friday."
    )
    assert "Mélina" not in c.get(U + "reports/current").text
    assert act("scan", "stale").status_code == 409
    assert act("scan").status_code == 200
    assert c.get(path + "export").status_code == 409


@pytest.mark.parametrize(
    "reply,expected",
    [
        ("Friday [P003]", 200),
        ("Mélina", 409),
        ("info@example.org", 409),
        ("Friday [P099]", 409),
        ("timeout", 504),
    ],
)
def test_chat(gate, monkeypatch, reply, expected):
    c, d, path, act = gate
    plan = c.post(
        U + "chat/preflight",
        json=dict(
            question="Ask Mélina or new@example.org", revision=d["revision"], lang="en"
        ),
    ).json()
    assert plan["changed"]

    async def status():
        return {"installed": True}

    async def post(self, url, content, headers):
        assert url == chat.URL + "/api/chat"
        assert content == w.encoded(plan["payload"])
        assert list(plan["context"].values()) == d["masked"].splitlines()
        assert b"@" not in content and "Mélina" not in content.decode()
        if reply == "timeout":
            raise httpx.ReadTimeout("timeout")
        return httpx.Response(
            200,
            json={"done": True, "message": {"content": reply}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(chat, "status", status)
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    body = dict(id=plan["id"], revision=d["revision"])
    res = c.post(U + "chat/messages", json=body)
    assert res.status_code == expected
    if expected != 200:
        assert reply not in res.text or reply == "timeout"
    assert c.post(U + "chat/messages", json=body).status_code == 409


def test_unavailable(gate, monkeypatch):
    c, d, path, act = gate

    def missing():
        raise HTTPException(503, "ner")

    monkeypatch.setattr(w, "engine", missing)
    assert c.get(path + "export").status_code == 503


def test_conflicts():
    s = main.Session()
    main.ingest(s, "Test overlap", "x")
    w.update(
        s,
        [dict(span(i, i + 4, "PERSON"), decision="pending", id=str(i)) for i in [0, 1]],
    )
    assert len(s.doc["conflicts"]) == 2


def test_revoke_during_model_lookup(gate, monkeypatch):
    c, d, _, _ = gate
    body = dict(question="Which day?", revision=d["revision"], lang="en")
    plan = c.post(U + "chat/preflight", json=body).json()

    async def status():
        main.sessions[c.cookies["cp"]].revoke()
        return {"installed": True}

    async def unexpected(payload):
        pytest.fail("The revoked plan must not be sent")

    monkeypatch.setattr(chat, "status", status)
    monkeypatch.setattr(chat, "_generate", unexpected)
    assert (
        c.post(
            U + "chat/messages", json=dict(id=plan["id"], revision=d["revision"])
        ).status_code
        == 409
    )
