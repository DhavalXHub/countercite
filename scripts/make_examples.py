"""Saved example answers, shown when live AI is unavailable and labelled as saved.

    python scripts/make_examples.py          # ask the real models, write eval/examples.json
    python scripts/make_examples.py --load   # put eval/examples.json into the hosted database

Answers are generated against the local database and reviewed by a person (or the assistant)
before they are loaded; answers with a factual error are left out rather than edited.
API keys and database URLs come from .env.local and are never printed.
"""

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "api")]

from countercite import db, llm, pipeline  # noqa: E402
from devdb import url as local_url  # noqa: E402
from psycopg.types.json import Jsonb  # noqa: E402

FILE = ROOT / "eval" / "examples.json"
PAUSE_SECONDS = 70
QUESTIONS = [
    "How does speculative decoding speed up generation without changing the output?",
    "Which pruning methods work on large language models in one shot?",
    "How much of BERT's performance does DistilBERT keep, and how much faster is it?",
    "What problem does PagedAttention solve when serving language models?",
    "What is the boiling point of tungsten?",
]


def load_env() -> None:
    for line in (ROOT / ".env.local").read_text(encoding="utf-8-sig").splitlines():
        name, found, value = line.partition("=")
        if found and not name.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def generate(only: list[str]) -> None:
    os.environ["LLM_PROVIDER"] = "live"
    model = llm.from_env("IN")
    old = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else []
    saved = {e["question"]: e["result"] for e in old}
    with db.connect(local_url()) as conn:
        for n, question in enumerate(only or QUESTIONS):
            time.sleep(PAUSE_SECONDS if n else 0)  # the free tiers allow few tokens a minute
            events = pipeline.ask_events(conn, question, model)
            result = next(e["result"] for e in events if e["type"] == "done")
            saved[question] = result
            print(f"\nQ: {question}\n{result['answer']}")
            for c in result["citations"]:
                print(f"  {c['id']} {c['title']} p.{c['page_start']}: {c['quote']}\n")
            write(saved)


def write(saved: dict) -> None:
    ordered = [{"question": q, "result": saved[q]} for q in QUESTIONS if q in saved]
    FILE.write_text(json.dumps(ordered, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def load() -> None:
    examples = json.loads(FILE.read_text(encoding="utf-8"))
    with db.connect(os.environ["DATABASE_MIGRATION_URL"]) as conn, conn.transaction():
        conn.execute("delete from examples")
        for e in examples:
            conn.execute(
                "insert into examples (question, payload) values (%s, %s)",
                [e["question"], Jsonb(e["result"])],
            )
    print("loaded", len(examples), "saved examples")


if __name__ == "__main__":
    load_env()
    load() if "--load" in sys.argv else generate(sys.argv[1:])
