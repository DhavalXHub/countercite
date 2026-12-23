import logging
import os
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import db, pipeline
from .llm import LLM, MockLLM

log = logging.getLogger("countercite")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Turn(Strict):
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(max_length=4000)


class Question(Strict):
    question: str = Field(min_length=1, max_length=500)
    history: list[Turn] = Field(default=[], max_length=6)
    paper_ids: list[int] = Field(default=[], max_length=10)


def create_app(database_url: str, llm: LLM, config: pipeline.Config | None = None) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.exception_handler(Exception)
    def unexpected(_: Request, error: Exception):
        request_id = uuid.uuid4().hex[:12]
        # type only: messages can hold the question or connection details
        log.error("request %s failed: %s", request_id, type(error).__name__)
        return JSONResponse({"error": "Something went wrong.", "request_id": request_id}, 500)

    @app.get("/api/health")
    def health():
        with db.connect(database_url) as conn:
            conn.execute("select 1")
        return {"status": "ok"}

    @app.post("/api/ask")
    def ask(body: Question):
        with db.connect(database_url) as conn:
            history = [(t.question, t.answer) for t in body.history]
            return pipeline.ask(
                conn,
                body.question,
                llm,
                config=config,
                history=history,
                paper_ids=body.paper_ids,
            )

    return app


def from_env() -> FastAPI:
    """uvicorn --factory countercite.app:from_env"""
    if os.environ.get("LLM_PROVIDER", "mock") != "mock":
        raise RuntimeError("only the mock provider exists so far")
    return create_app(os.environ["DATABASE_URL"], MockLLM(), pipeline.Config.from_env())
