"""The HTTP API. Every route states who may use it; anything else is refused."""

import hashlib
import json
import logging
import os
import time
import uuid
from collections.abc import Callable
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path

import httpx
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, StreamingResponse
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field

from . import arxiv, ingest, insights, llm, pipeline, search, security
from .security import Settings, Viewer, require_admin, require_user

log = logging.getLogger("countercite")
# their INFO lines hold whole request URLs: search words, and the OpenAlex key
for _noisy in ("httpx", "httpx2", "httpcore"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
MAX_OWN_PAPERS = 25
MAX_BODY = 100_000
MAX_UPLOAD = 4_000_000  # the host accepts 4.5 MB
ASK_PER_DAY = 100  # new questions per visitor, including ones that never reach a model
HEADERS = {
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
    "strict-transport-security": "max-age=63072000; includeSubDomains",
}
EVALUATION = Path(__file__).parent / "evaluation.json"
ARXIV_ID = r"^\d{4}\.\d{4,5}$"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Turn(Strict):
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(max_length=4000)


class Question(Strict):
    question: str = Field(min_length=1, max_length=500)
    history: list[Turn] = Field(default=[], max_length=6)
    paper_ids: list[int] = Field(default=[], max_length=10)


class Search(Strict):
    query: str = Field(min_length=2, max_length=200)
    page: int = Field(default=1, ge=1, le=10)
    year_from: int | None = Field(default=None, ge=1900, le=2100)
    year_to: int | None = Field(default=None, ge=1900, le=2100)
    author: str | None = Field(default=None, max_length=80)
    topic: str | None = Field(default=None, max_length=80)


class Paper(Strict):
    paper_id: int


class Papers(Strict):
    paper_ids: list[int] = Field(min_length=2, max_length=5)


class Gaps(Strict):
    paper_ids: list[int] = Field(min_length=1, max_length=5)


class Words(Strict):
    query: str = Field(min_length=2, max_length=200)


class NewPaper(Strict):
    arxiv_id: str = Field(pattern=ARXIV_ID)


class Live(Strict):
    on: bool


class Unavailable(Exception):
    """No live answer because of a quota or the off switch; Metered.refusal says which."""


class Metered:
    """Spends one unit of quota the first time the model is really called."""

    def __init__(self, inner: llm.LLM, spend: Callable[[], str | None]):
        self.inner, self.spend, self.spent = inner, spend, False
        self.refusal = ""  # a fixed message, safe to show

    def _pay(self):
        if not self.spent:
            if reason := self.spend():
                self.refusal = reason
                raise Unavailable
            self.spent = True

    def generate(self, system, prompt):
        self._pay()
        return self.inner.generate(system, prompt)

    def stream(self, system, prompt):
        self._pay()
        return self.inner.stream(system, prompt)


BUSY = "The free AI services are busy right now. Saved examples still work."


def create_app(
    database_url: str,
    settings: Settings,
    *,
    llm_for: Callable[[str | None], llm.LLM] = llm.from_env,
    config: pipeline.Config | None = None,
    http: httpx.Client | None = None,
    delay: float = arxiv.DELAY,
) -> FastAPI:
    # Small and lazy: one serverless instance needs few connections, and the hosted database
    # pools on its side too (hence no prepared statements).
    pool = ConnectionPool(
        database_url,
        min_size=0,
        max_size=5,
        timeout=5,
        max_idle=60,
        kwargs={"autocommit": True, "prepare_threshold": None},
        configure=register_vector,
        check=ConnectionPool.check_connection,
        open=True,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        pool.close()

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.pool = pool
    config = config or pipeline.Config()
    http = http or httpx.Client(timeout=20, headers={"user-agent": "countercite/0.1"})

    def failed(request: Request, error: Exception) -> str:
        """Log the kind of failure only: messages can hold the question or connection details."""
        request_id = getattr(request.state, "request_id", "unknown")
        log.error(json.dumps({"request_id": request_id, "error": type(error).__name__}))
        return request_id

    @app.middleware("http")
    async def guard(request: Request, call_next):
        start = time.perf_counter()
        request.state.request_id = request_id = uuid.uuid4().hex[:12]
        length = request.headers.get("content-length", "0")
        if request.headers.get("transfer-encoding"):
            response = JSONResponse({"error": "Send a Content-Length."}, 411)
        elif not length.isdigit() or int(length) > (
            MAX_UPLOAD if request.url.path == "/api/upload" else MAX_BODY
        ):
            response = JSONResponse({"error": "The request is too large."}, 413)
        else:
            try:
                response = await call_next(request)
            except Exception as error:
                outage = isinstance(error, psycopg.OperationalError)
                failed(request, error)
                response = JSONResponse(
                    {"error": "Something went wrong.", "request_id": request_id},
                    503 if outage else 500,
                )
        response.headers.update(HEADERS | {"x-request-id": request_id})
        route = request.scope.get("route")
        log.info(
            json.dumps(
                {
                    "request_id": request_id,
                    "method": request.method,
                    "route": getattr(route, "path", "unmatched"),
                    "status": response.status_code,
                    "ms": round((time.perf_counter() - start) * 1000),
                }
            )
        )
        return response

    @contextmanager
    def session(request: Request):
        """A connection and who is asking; rejects cross-site state changes first."""
        security.require_same_origin(request, settings)
        with pool.connection() as conn:
            conn.execute(  # expired uploads go before anything can read them
                "with gone as (delete from papers where expires_at < now() returning owner_id) "
                "delete from cache where owner_id in (select owner_id from gone)"
            )
            yield conn, security.identify(conn, request, settings)

    def rate_limit(conn, viewer: Viewer, what: str, limit: int):
        if not security.take(conn, f"{what}:{viewer.subject}", limit):
            raise HTTPException(429, "You have reached today's limit for this. Try tomorrow.")

    def visible(conn, viewer: Viewer, paper_ids: list[int]) -> dict[int, str]:
        rows = dict(
            conn.execute(
                "select id, title from papers where id = any(%s) and status = 'ready' "
                "and (owner_id is null or owner_id = %s)",
                [paper_ids, viewer.user_id],
            ).fetchall()
        )
        if len(rows) != len(set(paper_ids)):
            raise HTTPException(404, "Paper not found.")
        return rows

    def cache_key(kind: str, payload) -> str:
        parts = [kind, insights.VERSION, pipeline.SYSTEM, payload,
                 os.environ.get("LLM_PROVIDER", "mock"), os.environ.get("GEMINI_MODEL"),
                 os.environ.get("GROQ_MODEL"), os.environ.get("GEMINI_FALLBACK_MODEL"),
                 repr(config)]  # fmt: skip
        return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()

    def cached(conn, key: str):
        row = conn.execute(
            "select value from cache where key = %s and created > now() - interval '30 days'",
            [key],
        ).fetchone()
        return row[0] if row else None

    def remember(conn, key: str, value, owner: str | None = None):
        conn.execute(
            "insert into cache (key, owner_id, value) values (%s, %s, %s) "
            "on conflict (key) do update set value = excluded.value, created = now()",
            [key, owner, Jsonb(value)],
        )

    def has_private(conn, viewer: Viewer) -> str | None:
        """Cache entries are shared unless the answer could draw on private papers."""
        row = conn.execute("select 1 from papers where owner_id = %s", [viewer.user_id]).fetchone()
        return viewer.user_id if row else None

    def metered(conn, viewer: Viewer, request: Request) -> Metered:
        country = request.headers.get("x-vercel-ip-country")
        return Metered(llm_for(country), lambda: security.spend_llm_quota(conn, viewer, settings))

    @app.get("/api/health")
    def health(request: Request):
        with session(request) as (conn, _):
            conn.execute("select 1")
        return {"status": "ok"}

    @app.get("/api/me")
    def me(request: Request):
        with session(request) as (_, viewer):
            return {"role": viewer.role, "name": viewer.name}

    @app.post("/api/ask")
    def ask(body: Question, request: Request):
        security.require_same_origin(request, settings)

        def events():
            def send(event: dict) -> str:
                return f"data: {json.dumps(event)}\n\n"

            try:
                with session(request) as (conn, viewer):
                    owner = has_private(conn, viewer)
                    history = [(t.question, t.answer) for t in body.history]
                    key = cache_key("ask", [body.question.lower(), history,
                                            sorted(body.paper_ids), owner])  # fmt: skip
                    result = cached(conn, key)
                    if result:
                        result["cached"] = True
                    elif not security.take(conn, f"ask:{viewer.subject}", ASK_PER_DAY):
                        result = {"unavailable": "You have reached today's limit. Try tomorrow."}
                    else:
                        model = metered(conn, viewer, request)
                        try:
                            for event in pipeline.ask_events(
                                conn, body.question, model,
                                config=config, history=history, paper_ids=body.paper_ids,
                                viewer=viewer.user_id,
                            ):  # fmt: skip
                                if event["type"] == "done":
                                    result = event["result"]
                                else:
                                    yield send(event)
                            remember(conn, key, result, owner)
                        except llm.AllUnavailable:
                            result = {"unavailable": BUSY}
                        except Unavailable:
                            result = {"unavailable": model.refusal}
                    if viewer.user_id and not result.get("unavailable") and not from_upload(result):
                        save_chat(conn, viewer, body, result)
                    yield send({"type": "done", "result": result})
            except Exception as error:  # the response has started, so report it as an event
                request_id = failed(request, error)
                yield send({"type": "error", "request_id": request_id})

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"cache-control": "no-store, no-transform"})  # fmt: skip

    def from_upload(result: dict) -> bool:
        """A saved chat would keep quotes from a file that is promised to be deleted."""
        return any(not c["url"] for c in result["citations"])

    def save_chat(conn, viewer: Viewer, body: Question, result: dict):
        turn = {"question": body.question, "answer": result["answer"],
                "citations": result["citations"]}  # fmt: skip
        conn.execute(
            "insert into chats (user_id, title, messages) values (%s, %s, %s)",
            [viewer.user_id, body.question[:120], Jsonb([turn])],
        )
        conn.execute(  # keep the newest 50
            "delete from chats where user_id = %s and id not in "
            "(select id from chats where user_id = %s order by id desc limit 50)",
            [viewer.user_id, viewer.user_id],
        )

    @app.get("/api/library")
    def library(request: Request):
        with session(request) as (conn, viewer):
            rows = conn.execute(
                "select id, arxiv_id, version, title, authors, extract(year from published)::int, "
                "abstract, owner_id is not null from papers where status = 'ready' "
                "and (owner_id is null or owner_id = %s) order by published desc, id",
                [viewer.user_id],
            ).fetchall()
        return {
            "papers": [
                {"id": i, "arxiv_id": a, "title": t, "authors": au, "year": y, "abstract": ab,
                 "private": private, "pdf_url": pipeline.pdf_url(a, v)}
                for i, a, v, t, au, y, ab, private in rows
            ]
        }  # fmt: skip

    @app.post("/api/search")
    def search_papers(body: Search, request: Request):
        with session(request) as (conn, viewer):
            rate_limit(conn, viewer, "search", 100)
            owner = has_private(conn, viewer)
            key = cache_key("search", [body.query.lower(), owner])
            found = cached(conn, key)
            if found is None:
                found = search.candidates(conn, body.query, viewer.user_id, http, delay)
                if not found["failed_sources"]:
                    remember(conn, key, found, owner)
        items = [
            i for i in found["items"]
            if search.matches(i, year_from=body.year_from, year_to=body.year_to,
                              author=body.author, topic=body.topic)
        ]  # fmt: skip
        start = (body.page - 1) * search.PER_PAGE
        return {
            "items": items[start : start + search.PER_PAGE],
            "total": len(items),
            "page": body.page,
            "failed_sources": found["failed_sources"],
        }

    @app.post("/api/summary")
    def summary(body: Paper, request: Request):
        with session(request) as (conn, viewer):
            title = visible(conn, viewer, [body.paper_id])[body.paper_id]
            facts = facts_for(conn, viewer, request, body.paper_id)
        if "unavailable" in facts:
            return facts
        return {"title": title, "facts": facts}

    def facts_for(conn, viewer: Viewer, request: Request, paper_id: int) -> dict:
        key = cache_key("facts", paper_id)
        if value := cached(conn, key):
            return value
        model = metered(conn, viewer, request)
        try:
            value = insights.paper_facts(conn, model, paper_id, viewer.user_id)
        except llm.AllUnavailable:
            return {"unavailable": BUSY}
        except Unavailable:
            return {"unavailable": model.refusal}
        owner = conn.execute("select owner_id from papers where id = %s", [paper_id]).fetchone()[0]
        remember(conn, key, value, owner)
        return value

    @app.post("/api/compare")
    def compare(body: Papers, request: Request):
        with session(request) as (conn, viewer):
            titles = visible(conn, viewer, body.paper_ids)
            rows = []
            for paper_id in dict.fromkeys(body.paper_ids):
                facts = facts_for(conn, viewer, request, paper_id)
                if "unavailable" in facts:
                    return facts
                rows.append({"paper_id": paper_id, "title": titles[paper_id], "facts": facts})
        return {"rows": rows, "csv": insights.to_csv(rows), "markdown": insights.to_markdown(rows)}

    @app.post("/api/contradictions")
    def contradictions(body: Papers, request: Request):
        with session(request) as (conn, viewer):
            visible(conn, viewer, body.paper_ids)
            ids = sorted(set(body.paper_ids))
            if len(ids) < 2:
                raise HTTPException(422, "Pick at least two different papers.")
            key = cache_key("contradictions", ids)
            if (pairs := cached(conn, key)) is None:
                model = metered(conn, viewer, request)
                try:
                    pairs = insights.contradictions(conn, model, ids, viewer.user_id)
                except llm.AllUnavailable:
                    return {"unavailable": BUSY}
                except Unavailable:
                    return {"unavailable": model.refusal}
                remember(conn, key, pairs, has_private(conn, viewer))
        return {"pairs": pairs}

    @app.post("/api/gaps")
    def gaps(body: Gaps, request: Request):
        with session(request) as (conn, viewer):
            visible(conn, viewer, body.paper_ids)
            ids = sorted(set(body.paper_ids))
            key = cache_key("gaps", ids)
            if (found := cached(conn, key)) is None:
                model = metered(conn, viewer, request)
                try:
                    found = insights.research_gaps(conn, model, ids, viewer.user_id)
                except llm.AllUnavailable:
                    return {"unavailable": BUSY}
                except Unavailable:
                    return {"unavailable": model.refusal}
                remember(conn, key, found, has_private(conn, viewer))
        return {"gaps": found}

    @app.post("/api/captions")
    def captions(body: Words, request: Request):
        with session(request) as (conn, viewer):
            rate_limit(conn, viewer, "search", 100)
            return {"captions": search.captions(conn, body.query, viewer.user_id)}

    def store_upload(data: bytes, name: str, request: Request) -> dict:
        with session(request) as (conn, viewer):
            require_user(viewer)
            if request.headers.get("content-type") != "application/pdf":
                raise HTTPException(415, "Send a PDF file.")
            if not data.startswith(b"%PDF-"):
                raise HTTPException(422, "That file is not a PDF.")
            rate_limit(conn, viewer, "upload", 5)
            own = conn.execute(
                "select count(*) from papers where owner_id = %s", [viewer.user_id]
            ).fetchone()[0]
            if own >= MAX_OWN_PAPERS:
                raise HTTPException(409, f"Your collection is full ({MAX_OWN_PAPERS} papers).")
            title = " ".join("".join(c for c in name if c.isprintable()).split())[:200]
            try:
                paper_id = ingest.ingest_upload(conn, data, title or "Uploaded file",
                                                viewer.user_id)  # fmt: skip
            except Exception as error:  # hostile and broken files are expected here
                log.info("upload refused: %s", type(error).__name__)
                raise HTTPException(
                    422, "That PDF could not be read. It needs real text and at most 40 pages."
                ) from error
        return {"paper_id": paper_id, "status": "added"}

    @app.post("/api/upload")
    async def upload(request: Request, name: str = ""):
        # the guard above has already capped the size from Content-Length
        return await run_in_threadpool(store_upload, await request.body(), name, request)

    @app.get("/api/examples")
    def examples(request: Request):
        with session(request) as (conn, _):
            rows = conn.execute("select question, payload from examples order by id").fetchall()
        return {"examples": [{"question": q, "result": p} for q, p in rows]}

    @app.get("/api/evaluation")
    def evaluation(request: Request):
        security.require_same_origin(request, settings)
        if not EVALUATION.exists():
            return {"status": "not measured"}
        return json.loads(EVALUATION.read_text(encoding="utf-8"))

    def add_paper(conn, arxiv_id: str, owner: str | None) -> dict:
        """Add to the shared library (owner None) or one user's private collection."""
        existing = conn.execute(
            "select id from papers where arxiv_id = %s and status = 'ready' "
            "and (owner_id is null or owner_id = %s) order by owner_id nulls first limit 1",
            [arxiv_id, owner],
        ).fetchone()
        if existing:
            return {"paper_id": existing[0], "status": "already there"}
        try:
            papers = arxiv.fetch_metadata([arxiv_id], http, delay)
        except arxiv.FetchError as error:
            raise HTTPException(502, "arXiv is not answering. Try again later.") from error
        if not papers:
            raise HTTPException(404, "arXiv has no paper with that ID.")
        conn.execute(
            "delete from papers where arxiv_id = %s and status = 'skipped' "
            "and owner_id is not distinct from %s",
            [arxiv_id, owner],
        )
        status = ingest.ingest_one(conn, papers[0], http, delay, owner)
        if status != "ready":
            raise HTTPException(422, "That PDF could not be read.")
        row = conn.execute(
            "select id from papers where arxiv_id = %s and owner_id is not distinct from %s",
            [arxiv_id, owner],
        ).fetchone()
        return {"paper_id": row[0], "status": "added"}

    @app.post("/api/papers")
    def add(body: NewPaper, request: Request):
        with session(request) as (conn, viewer):
            require_user(viewer)
            rate_limit(conn, viewer, "add", 10)
            own = conn.execute(
                "select count(*) from papers where owner_id = %s", [viewer.user_id]
            ).fetchone()[0]
            if own >= MAX_OWN_PAPERS:
                raise HTTPException(409, f"Your collection is full ({MAX_OWN_PAPERS} papers).")
            return add_paper(conn, body.arxiv_id, viewer.user_id)

    @app.delete("/api/papers/{paper_id}")
    def remove(paper_id: int, request: Request):
        with session(request) as (conn, viewer):
            require_user(viewer)
            gone = conn.execute(
                "delete from papers where id = %s and owner_id = %s returning id",
                [paper_id, viewer.user_id],
            ).fetchone()
            if not gone:  # same answer for "not yours" and "does not exist"
                raise HTTPException(404, "Paper not found.")
            conn.execute("delete from cache where owner_id = %s", [viewer.user_id])
        return {"status": "deleted"}

    @app.get("/api/chats")
    def chats(request: Request):
        with session(request) as (conn, viewer):
            require_user(viewer)
            rows = conn.execute(
                "select id, title, created from chats where user_id = %s order by id desc",
                [viewer.user_id],
            ).fetchall()
        return {"chats": [{"id": i, "title": t, "created": c.isoformat()} for i, t, c in rows]}

    @app.get("/api/chats/{chat_id}")
    def chat(chat_id: int, request: Request):
        with session(request) as (conn, viewer):
            require_user(viewer)
            row = conn.execute(
                "select title, messages from chats where id = %s and user_id = %s",
                [chat_id, viewer.user_id],
            ).fetchone()
        if not row:
            raise HTTPException(404, "Chat not found.")
        return {"title": row[0], "messages": row[1]}

    @app.delete("/api/chats/{chat_id}")
    def delete_chat(chat_id: int, request: Request):
        with session(request) as (conn, viewer):
            require_user(viewer)
            gone = conn.execute(
                "delete from chats where id = %s and user_id = %s returning id",
                [chat_id, viewer.user_id],
            ).fetchone()
        if not gone:
            raise HTTPException(404, "Chat not found.")
        return {"status": "deleted"}

    @app.delete("/api/account")
    def delete_account(request: Request):
        with session(request) as (conn, viewer):
            require_user(viewer)
            # sessions, accounts, chats, private papers and cache rows cascade
            conn.execute('delete from "user" where id = %s', [viewer.user_id])
        return {"status": "deleted"}

    def audit(conn, viewer: Viewer, action: str, detail: str):
        conn.execute(
            "insert into audit_log (actor, action, detail) values (%s, %s, %s)",
            [viewer.user_id, action, detail],
        )

    @app.get("/api/admin/usage")
    def usage(request: Request):
        with session(request) as (conn, viewer):
            require_admin(viewer)
            today = conn.execute(
                "select split_part(subject, ':', 1), sum(count)::int from usage "
                "where day = current_date group by 1"
            ).fetchall()
            size = conn.execute("select pg_database_size(current_database())").fetchone()[0]
        return {"today": dict(today), "database_bytes": size}

    @app.post("/api/admin/live")
    def set_live(body: Live, request: Request):
        with session(request) as (conn, viewer):
            require_admin(viewer)
            value = "on" if body.on else "off"
            conn.execute(
                "insert into settings (key, value) values ('live_ai', %s) "
                "on conflict (key) do update set value = excluded.value",
                [value],
            )
            audit(conn, viewer, "live_ai", value)
        return {"live_ai": value}

    @app.post("/api/admin/library")
    def library_add(body: NewPaper, request: Request):
        with session(request) as (conn, viewer):
            require_admin(viewer)
            result = add_paper(conn, body.arxiv_id, None)
            audit(conn, viewer, "library_add", body.arxiv_id)
        return result

    @app.delete("/api/admin/library/{paper_id}")
    def library_remove(paper_id: int, request: Request):
        with session(request) as (conn, viewer):
            require_admin(viewer)
            gone = conn.execute(
                "delete from papers where id = %s and owner_id is null returning arxiv_id",
                [paper_id],
            ).fetchone()
            if not gone:
                raise HTTPException(404, "Paper not found.")
            conn.execute("delete from cache")
            audit(conn, viewer, "library_remove", gone[0])
        return {"status": "deleted"}

    return app


def from_env() -> FastAPI:
    """uvicorn --factory countercite.app:from_env"""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    return create_app(
        os.environ["DATABASE_URL"], Settings.from_env(), config=pipeline.Config.from_env()
    )
