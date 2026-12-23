"""Retrieval scores used by scripts/evaluate.py."""

import math


def _matches(passage: dict, source: dict) -> bool:
    pages = range(passage["page_start"], passage["page_end"] + 1)
    return passage["arxiv_id"] == source["arxiv_id"] and any(p in source["pages"] for p in pages)


def recall_at(found: list[dict], expected: list[dict], k: int) -> float:
    """Share of expected sources that appear among the first k passages."""
    hits = sum(any(_matches(p, source) for p in found[:k]) for source in expected)
    return hits / len(expected)


def reciprocal_rank(found: list[dict], expected: list[dict]) -> float:
    for rank, passage in enumerate(found, 1):
        if any(_matches(passage, source) for source in expected):
            return 1 / rank
    return 0.0


def p95(values: list[float]) -> float:
    """Nearest-rank 95th percentile."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def balanced_threshold(answerable: list[float], unanswerable: list[float]) -> float:
    """The evidence score that best separates the two, weighting both groups equally."""
    scores = sorted(set(answerable + unanswerable))
    cuts = [(a + b) / 2 for a, b in zip(scores, scores[1:], strict=False)] or scores

    def quality(cut: float) -> float:
        accepted = sum(s >= cut for s in answerable) / len(answerable)
        refused = sum(s < cut for s in unanswerable) / len(unanswerable)
        return accepted + refused

    return max(cuts, key=quality)
