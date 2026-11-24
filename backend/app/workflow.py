from datetime import datetime, timezone
import hashlib
import json
import secrets
from collections import Counter
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .detection import mask, detect, engine, TYPES, TAG, span

token = secrets.token_urlsafe


class Revision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: str


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str | None = None
    start: int
    end: int
    type: str
    decision: Literal["pending", "accepted", "rejected"]


class Review(Revision):
    edits: list[Edit] = Field(max_length=1500)


class Approval(Revision):
    false_positives: list[str] = Field(max_length=1500)


def owned(s, id, revision=None):
    d = s.doc
    if not d or d["id"] != id:
        raise HTTPException(404, "missing")
    if revision is not None and revision != d["revision"]:
        raise HTTPException(409, "stale")
    return d


def accepted(d):
    return [x for x in d["candidates"] if x["decision"] == "accepted"]


def update(s, rows):
    if len(rows) > 1500:
        raise HTTPException(413, "limit")
    d = s.doc
    selected = sorted(
        [x for x in rows if x["decision"] == "accepted"], key=lambda x: x["start"]
    )
    preview = mask(d["text"], selected)
    conflicts = set()
    last = None
    for x in sorted(rows, key=lambda x: x["start"]):
        if x["decision"] == "rejected":
            continue
        if last and x["start"] < last["end"]:
            conflicts.update([last["id"], x["id"]])
        if not last or last["end"] <= x["end"]:
            last = x
    if not conflicts:
        # Pending suggestions are only a proposal. residual() requires explicit decisions.
        preview = mask(d["text"], [x for x in rows if x["decision"] != "rejected"])
    s.revoke()
    d.update(
        revision=token(),
        candidates=rows,
        masked=preview,
        flags=[],
        conflicts=sorted(conflicts),
        state="review",
    )
    return d


def scan(s):
    s.revoke()
    d = s.doc
    d.update(
        state="imported",
        revision=token(),
        flags=[],
        masked="",
        candidates=[],
        detected=0,
        conflicts=[],
    )
    items = detect(d["text"])
    d.update(detected=len(items), model=engine()[2]["winner"])
    return update(s, [dict(x, id=token(), decision="pending") for x in items])


def review(s, b):
    d = s.doc
    if d["state"] == "imported":
        raise HTTPException(409, "stale")
    old = {x["id"]: x for x in d["candidates"]}
    rows = []
    for v in b.edits:
        if (
            not 0 <= v.start < v.end <= len(d["text"])
            or v.type not in TYPES
            or not d["text"][v.start : v.end].strip()
        ):
            raise HTTPException(422, "invalid")
        before = old.pop(v.id, None)
        if v.id is not None and not before:
            raise HTTPException(422, "invalid")
        same = before and (v.start, v.end, v.type) == (
            before["start"],
            before["end"],
            before["type"],
        )
        rows.append(
            dict(
                start=v.start,
                end=v.end,
                type=v.type,
                id=v.id or token(),
                decision=v.decision,
                source=before["source"] if same else "manual",
                score=before["score"] if same else None,
            )
        )
    if old:
        raise HTTPException(422, "invalid")
    return update(s, rows)


def secrets_in(s):
    d = s.doc
    return {d["text"][x["start"] : x["end"]] for x in accepted(d)}


def check(s, text):
    import re

    flags = detect(text, True)
    clean = TAG.sub(lambda m: " " * len(m[0]), text)
    for value in secrets_in(s):
        if len(value.strip()) < 2:
            continue
        for m in re.finditer(re.escape(value), clean, re.I):
            if not any(x["start"] <= m.start() and x["end"] >= m.end() for x in flags):
                flags.append(dict(span(*m.span(), "IDENTIFIER"), source="repeat"))
    return flags


def residual(s):
    d = s.doc
    if (
        d["state"] == "imported"
        or d["conflicts"]
        or any(x["decision"] == "pending" for x in d["candidates"])
    ):
        raise HTTPException(409, "pending")
    s.revoke()
    d.update(state="review", flags=[], revision=token())
    flags = check(s, d["masked"])
    if len(flags) > 1500:
        raise HTTPException(413, "limit")
    d.update(state="checked", flags=[dict(x, id=token()) for x in flags])
    return d


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def approve(s, b):
    engine()
    d = s.doc
    if (
        d["state"] != "checked"
        or sorted(b.false_positives) != sorted(x["id"] for x in d["flags"])
        or any(x["source"] == "repeat" for x in d["flags"])
    ):
        raise HTTPException(409, "pending")
    d.update(state="approved")
    s.snapshot = dict(
        id=token(),
        revision=d["revision"],
        masked=d["masked"],
        hash=digest(d["masked"]),
        false_positives=b.false_positives,
        at=datetime.now(timezone.utc).isoformat(),
    )
    return d


def approved(s):
    snap = s.snapshot
    if (
        not snap
        or s.doc.get("state") != "approved"
        or s.doc["revision"] != snap["revision"]
        or digest(snap["masked"]) != snap["hash"]
    ):
        raise HTTPException(409, "approval")
    engine()
    return snap


def report(s):
    d = s.doc
    return dict(
        state=d.get("state", "empty"),
        model=d.get("model"),
        detected=d.get("detected", 0),
        selected=len(accepted(d)) if d else 0,
        types=Counter(x["type"] for x in accepted(d)) if d else {},
        decisions=Counter(x["decision"] for x in d.get("candidates", [])),
        flags=len(d.get("flags", [])),
        dismissed=len(s.snapshot.get("false_positives", [])),
        approved_at=s.snapshot.get("at"),
        messages=len(s.history),
    )


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
