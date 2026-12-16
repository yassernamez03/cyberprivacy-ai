import asyncio
import json
from typing import Literal
from . import workflow as flow, chat
from .detection import engine, RUN
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from .extraction import clean_pdf, parse, canonical, SIZE, PAGES, LIMIT

ROOT = Path(__file__).resolve().parents[2]
TTL = int(os.getenv("SESSION_TTL_SECONDS", "1800"))
CAP = int(os.getenv("SESSION_MAX_BYTES", "4194304"))
ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://127.0.0.1:5173")
token = secrets.token_urlsafe


@dataclass
class Session:
    touched: float = field(default_factory=time.monotonic)
    doc: dict = field(default_factory=dict)
    snapshot: dict = field(default_factory=dict)
    preflight: dict = field(default_factory=dict)
    history: list = field(default_factory=list)
    generation: int = 0
    parked: dict = field(default_factory=dict)
    requests: deque = field(default_factory=deque)

    def revoke(self):
        self.generation += 1
        self.snapshot.clear()
        self.preflight.clear()
        self.history.clear()


sessions: dict[str, Session] = {}


def expire():
    for k, s in list(sessions.items()):
        if time.monotonic() - s.touched >= TTL:
            sessions.pop(k, None).revoke()


async def clean():
    while True:
        await asyncio.sleep(min(TTL, 60))
        expire()


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(clean())
    yield
    task.cancel()
    sessions.clear()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
api = APIRouter(prefix="/api/v1")


def error(code, status):
    return JSONResponse(
        {"error": {"code": code, "message": code}},
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(StarletteError)
async def rejected(request, e):
    return error(e.detail if isinstance(e.detail, str) else "invalid", e.status_code)


@app.exception_handler(RequestValidationError)
async def invalid(request, e):
    return error("invalid", 422)


@app.middleware("http")
async def guard(r: Request, call_next):
    if r.url.hostname not in ("127.0.0.1", "localhost", "testserver"):
        return error("origin", 403)
    if r.method != "GET":
        if (
            r.headers.get("origin", ORIGIN) != ORIGIN
            or r.headers.get("x-privacy") != "1"
        ):
            return error("origin", 403)
        size = r.headers.get("content-length", "0")
        if (
            "transfer-encoding" in r.headers
            or not size.isdigit()
            or int(size) > SIZE + 4096
        ):
            return error("limit", 413)
    try:
        res = await call_next(r)
        s = sessions.get(r.cookies.get("cp"))
        if (
            s
            and r.method != "GET"
            and len(flow.encoded([s.doc, s.snapshot, s.history, s.preflight, s.parked]))
            > CAP
        ):
            s.revoke()
            s.doc.clear()
            s.parked.clear()
            return error("limit", 413)
    except Exception:
        return error("failure", 500)
    res.headers["Cache-Control"] = "no-store"
    res.headers["X-Content-Type-Options"] = "nosniff"
    return res


def session(r):
    expire()
    s = sessions.get(r.cookies.get("cp"))
    if not s:
        raise HTTPException(401, "expired")
    now = time.monotonic()
    while s.requests and s.requests[0] < now - 60:
        s.requests.popleft()
    if len(s.requests) >= 120:
        raise HTTPException(429, "busy")
    s.requests.append(now)
    s.touched = now
    return s


@api.post("/sessions")
async def start(r: Request, response: Response):
    expire()
    if r.cookies.get("cp") not in sessions:
        if len(sessions) >= 32:
            sessions.pop(min(sessions, key=lambda k: sessions[k].touched)).revoke()
        key = token()
        sessions[key] = Session()
        response.set_cookie(
            "cp",
            key,
            httponly=True,
            samesite="strict",
            secure=ORIGIN.startswith("https://"),
        )
    return {"ttl": TTL}


@api.delete("/sessions/current")
async def clear(r: Request, response: Response):
    s = sessions.pop(r.cookies.get("cp"), None)
    if s:
        s.revoke()
    response.delete_cookie("cp")
    return {"cleared": True}


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Paste(Input):
    text: str


def ingest(s, text, name):
    if len(text.encode()) * 4 > CAP:
        raise HTTPException(413, "limit")
    s.revoke()
    s.parked.clear()
    s.doc = dict(
        id=token(),
        revision=token(),
        name=name,
        text=text,
        offset_encoding="unicode_code_points",
        candidates=[],
        masked="",
        flags=[],
        state="imported",
        detected=0,
    )
    return s.doc


@api.post("/documents")
async def upload(r: Request, file: UploadFile):
    s = session(r)
    data = await file.read(SIZE + 1)
    return ingest(
        s,
        parse(file.filename or "", file.content_type or "", data),
        (file.filename or "")[-140:],
    )


@api.post("/documents/text")
async def paste(r: Request, b: Paste):
    return ingest(session(r), canonical(b.text), "text.txt")


def view(s):
    if not s.parked:
        return s.doc or None
    docs = [s.doc] + [v[0] for v in s.parked.values()]
    return dict(
        s.doc,
        queue=sorted(
            [
                dict(id=d["id"], name=d["name"], state=d["state"], index=d["index"])
                for d in docs
            ],
            key=lambda v: v["index"],
        ),
    )


@api.post("/documents/batch")
async def batch(r: Request, files: list[UploadFile]):
    s = session(r)
    if not 2 <= len(files) <= 4 or sum(f.size or 0 for f in files) > SIZE:
        raise HTTPException(413, "batch_limit")
    staged = []
    for index, f in enumerate(files):
        data = await f.read(SIZE + 1)
        doc = ingest(
            Session(),
            parse(f.filename or "", f.content_type or "", data),
            (f.filename or "")[-140:],
        )
        staged.append(dict(doc, index=index))
    if len(flow.encoded(staged)) > CAP:
        raise HTTPException(413, "limit")
    if session(r) is not s:
        raise HTTPException(401, "expired")
    s.revoke()
    s.doc = staged[0]
    s.parked = {d["id"]: (d, {}) for d in staged[1:]}
    return view(s)


@api.post("/documents/{id}/activate")
async def activate(r: Request, id: str, b: flow.Revision):
    s = session(r)
    if id not in s.parked:
        raise HTTPException(404, "missing")
    if b.revision != s.doc["revision"]:
        raise HTTPException(409, "stale")
    s.parked[s.doc["id"]] = (s.doc, s.snapshot.copy())
    s.revoke()
    s.doc, s.snapshot = s.parked.pop(id)
    return view(s)


@api.get("/documents/current")
async def current(r: Request):
    return view(session(r))


@api.get("/health")
@api.get("/models")
async def health():
    try:
        meta = engine()[2]
        model = meta["winner"]
    except HTTPException:
        model = None
    return dict(
        size=SIZE,
        pages=PAGES,
        limit=LIMIT,
        ner=model,
        threshold=meta["threshold"] if model else None,
        review=meta["review"] if model else None,
        checkpoint=meta["runs"][model]["sha256"] if model else None,
        **await chat.status(),
    )


def target(r, id, b):
    s = session(r)
    flow.owned(s, id, b.revision)
    return s


@api.post("/documents/{id}/scan")
async def scan(r: Request, id: str, b: flow.Scan):
    s = target(r, id, b)
    flow.scan(s, b.sensitivity)
    return view(s)


@api.put("/documents/{id}/review")
async def review(r: Request, id: str, b: flow.Review):
    s = target(r, id, b)
    flow.review(s, b)
    return view(s)


@api.post("/documents/{id}/residual-check")
async def residual(r: Request, id: str, b: flow.Revision):
    s = target(r, id, b)
    flow.residual(s)
    return view(s)


@api.post("/documents/{id}/approve")
async def approve(r: Request, id: str, b: flow.Approval):
    s = target(r, id, b)
    flow.approve(s, b)
    return view(s)


@api.get("/documents/{id}/export")
async def export(
    r: Request,
    id: str,
    format: Literal["txt", "pdf"] = "txt",
    revision: str | None = None,
):
    s = session(r)
    flow.owned(s, id, revision)
    text = flow.approved(s)["masked"]
    if format == "pdf":
        return Response(
            clean_pdf(text),
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="sanitized.pdf"'},
        )
    return Response(
        text,
        media_type="text/plain",
        headers={"Content-Disposition": 'attachment; filename="sanitized.txt"'},
    )


class Question(flow.Revision):
    question: str
    lang: Literal["en", "fr"]


class Send(flow.Revision):
    id: str


@api.get("/chat")
async def context(r: Request):
    s = session(r)
    if not s.snapshot:
        return None
    snap = flow.approved(s)
    return dict(masked=snap["masked"], history=s.history, revision=snap["revision"])


@api.post("/chat/preflight")
async def preflight(r: Request, b: Question):
    s = session(r)
    if flow.approved(s)["revision"] != b.revision:
        raise HTTPException(409, "stale")
    return chat.preflight(s, canonical(b.question), b.lang)


generating = False


@api.post("/chat/messages")
async def messages(r: Request, b: Send):
    global generating
    if generating:
        raise HTTPException(429, "busy")
    generating = True
    try:
        return await asyncio.wait_for(
            chat.answer(session(r), b.id, b.revision), chat.TIMEOUT
        )
    except TimeoutError:
        raise HTTPException(504, "timeout") from None
    finally:
        generating = False


@api.delete("/chat")
async def forget(r: Request):
    s = session(r)
    s.generation += 1
    s.preflight.clear()
    s.history.clear()
    s.preflight = {}
    return {"cleared": True}


@api.get("/reports/current")
async def report(r: Request):
    return flow.report(session(r))


@api.get("/reports/current/export")
async def download(r: Request, format: Literal["json"] = "json"):
    return JSONResponse(
        flow.report(session(r)),
        headers={"Content-Disposition": 'attachment; filename="report.json"'},
    )


@api.get("/evaluation")
@api.get("/evaluation/prompts")
async def evaluation(r: Request):
    folder = RUN / "metrics"
    p = (
        folder / "prompts.json"
        if r.url.path.endswith("prompts")
        else Path(os.getenv("EVALUATION_ARTIFACT_PATH", folder / "ner.json"))
    )
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf8"))


app.include_router(api)
