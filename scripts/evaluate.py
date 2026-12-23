"""Reproduce the evaluation table: python scripts/evaluate.py

Loads any missing library papers, tunes the two evidence thresholds on the tuning questions
only, then scores each version on the held-out questions. Retrieval needs no model calls.
Writes api/countercite/evaluation.json (the Evaluation page) and docs/evaluation_runs.json.
"""

import json
import platform
import sys
import time
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "api")]

import httpx  # noqa: E402
from countercite import db, ingest, models, pipeline  # noqa: E402
from countercite.llm import MockLLM  # noqa: E402
from countercite.metrics import balanced_threshold, p95, recall_at, reciprocal_rank  # noqa: E402
from devdb import url  # noqa: E402

BASE = pipeline.Config(fulltext=False, rerank=False, rewrite=False, followups=False, split=False)
VERSIONS = {
    "A. Vector only": BASE,
    "B. A + full-text search": replace(BASE, fulltext=True),
    "C. B + reranking": replace(BASE, fulltext=True, rerank=True),
}
NOT_MEASURED = "not measured"

questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
tune = [q for q in questions if q["split"] == "tune"]
test = [q for q in questions if q["split"] == "test"]


def run(conn, question: dict, config: pipeline.Config) -> dict:
    start = time.perf_counter()
    result = pipeline.ask(conn, question["question"], MockLLM(), config=config)
    elapsed = (time.perf_counter() - start) * 1000
    passages = result["trace"]["passages"]
    return {
        "id": question["id"],
        "kind": question["kind"],
        "expected": question["expected"],
        "refused": result["refused"],
        "kept": [p for p in passages if p["kept"]],
        "ranked": passages,
        "ms": elapsed,
    }


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


def score(runs: list[dict]) -> dict:
    answerable = [r for r in runs if r["expected"]]
    single = [r for r in answerable if r["kind"] == "single"]
    unanswerable = [r for r in runs if not r["expected"]]
    return {
        "recall": mean([recall_at(r["kept"], r["expected"], 5) for r in answerable]),
        "recall_single": mean([recall_at(r["kept"], r["expected"], 5) for r in single]),
        "mrr": mean([reciprocal_rank(r["ranked"], r["expected"]) for r in answerable]),
        "refusals": f"{sum(r['refused'] for r in unanswerable)} of {len(unanswerable)}",
        "false_refusals": f"{sum(r['refused'] for r in answerable)} of {len(answerable)}",
        "p95_ms": p95([r["ms"] for r in runs]),
    }


database = url()
db.migrate(database)
with db.connect(database) as conn, httpx.Client(timeout=60) as http:
    have = {r[0] for r in conn.execute("select arxiv_id from papers where owner_id is null")}
    conn.commit()
    if missing := [i for i in ingest.library_ids() if i not in have]:
        ingest.ingest(conn, missing, client=http)
    models.embed(["warm up"])
    models.rerank("warm up", ["warm up"])

    # thresholds come from the tuning questions only
    thresholds = {}
    for field, config, key in [
        ("min_similarity", VERSIONS["B. A + full-text search"], "similarity"),
        ("min_rerank", VERSIONS["C. B + reranking"], "rerank_score"),
    ]:
        runs = [run(conn, q, config) for q in tune]
        best = [max(p[key] for p in r["kept"]) for r in runs]
        answerable = [b for b, r in zip(best, runs, strict=True) if r["expected"]]
        unanswerable = [b for b, r in zip(best, runs, strict=True) if not r["expected"]]
        thresholds[field] = round(balanced_threshold(answerable, unanswerable), 3)
    print("thresholds from the tuning set:", thresholds)

    results, details = {}, {}
    for name, config in VERSIONS.items():
        runs = [run(conn, q, replace(config, **thresholds)) for q in test]
        results[name] = score(runs)
        details[name] = [
            {
                "id": r["id"],
                "recall": recall_at(r["kept"], r["expected"], 5) if r["expected"] else None,
                "refused": r["refused"],
                "top": [f"{p['arxiv_id']} p{p['page_start']}" for p in r["kept"]],
            }
            for r in runs
        ]
    chunks = conn.execute("select count(*) from chunks").fetchone()[0]

columns = ["Version", "Recall@5", "Recall@5, single-fact", "MRR", "Citation accuracy",
           "Correct refusals", "Wrong refusals", "p95 latency"]  # fmt: skip
rows = [
    [
        name,
        f"{s['recall']:.2f}",
        f"{s['recall_single']:.2f}",
        f"{s['mrr']:.2f}",
        NOT_MEASURED,
        s["refusals"],
        s["false_refusals"],
        f"{s['p95_ms']:.0f} ms",
    ]  # fmt: skip
    for name, s in results.items()
]
rows.append(["D. C + rewriting and retry", *[NOT_MEASURED] * 7])
note = (
    f"{len(test)} held-out questions over {chunks} passages from the preloaded library. All "
    "questions and expected sources are ai_drafted: no person has checked them yet. Refusals "
    "are from the evidence threshold alone, without a model. Rewriting, comparison splitting, "
    f"follow-up resolution and citation accuracy need a real model. Latency is retrieval on "
    f"one {platform.system()} laptop, not the hosted site."
)
report = {
    "date": date.today().isoformat(),
    "columns": columns,
    "rows": rows,
    "note": note,
    "thresholds": thresholds,
}
(ROOT / "api" / "countercite" / "evaluation.json").write_text(
    json.dumps(report, indent=1) + "\n", encoding="utf-8"
)
(ROOT / "docs" / "evaluation_runs.json").write_text(
    json.dumps(details, indent=1) + "\n", encoding="utf-8"
)
print("| " + " | ".join(columns) + " |")
for row in rows:
    print("| " + " | ".join(row) + " |")
