import json

from countercite.insights import LABELS, check_contradictions, check_facts, to_csv, to_markdown

PASSAGES = {
    "P1": {
        "paper_id": 1,
        "title": "A",
        "section": "Results",
        "page_start": 2,
        "page_end": 2,
        "arxiv_id": "1",
        "version": 1,
        "text": "x",
    },  # fmt: skip
    "P2": {
        "paper_id": 2,
        "title": "B",
        "section": "Results",
        "page_start": 3,
        "page_end": 3,
        "arxiv_id": "2",
        "version": 1,
        "text": "y",
    },  # fmt: skip
}


def test_fields_without_a_valid_citation_become_not_stated():
    reply = json.dumps({"problem": {"text": "Big models.", "cites": ["P1", "P9"]},
                        "method": {"text": "Invented.", "cites": ["P9"]},
                        "datasets": {"text": "Uncited.", "cites": []},
                        "results": "junk"})  # fmt: skip
    facts = check_facts(reply, PASSAGES)
    assert facts["problem"]["text"] == "Big models."
    assert [c["id"] for c in facts["problem"]["citations"]] == ["P1"]
    for field in ("method", "datasets", "metrics", "results", "limitations"):
        assert facts[field] == {"text": "not stated", "citations": []}


def test_unreadable_reply_gives_all_not_stated():
    assert {f["text"] for f in check_facts("no json here", PASSAGES).values()} == {"not stated"}


def test_contradictions_need_evidence_from_two_different_papers():
    good = {"claim_a": "a", "cite_a": "P1", "claim_b": "b", "cite_b": "P2",
            "label": "likely contradiction", "winner": "A"}  # fmt: skip
    same_paper = {**good, "cite_b": "P1"}
    invented = {**good, "cite_b": "P9"}
    odd_label = {**good, "label": "A is right"}
    pairs = check_contradictions(json.dumps({"pairs": [good, same_paper, invented, odd_label]}),
                                 PASSAGES)  # fmt: skip
    assert [p["label"] for p in pairs] == ["likely contradiction", "unclear"]
    assert set(pairs[0]["label"] for _ in [0]) <= set(LABELS)
    assert "winner" not in pairs[0]
    assert pairs[0]["a"]["conditions"] == {
        "dataset": "not stated", "model": "not stated", "metric": "not stated",
        "setup": "not stated"}  # fmt: skip


def test_exports_match_the_table_and_csv_cannot_run_formulas():
    rows = [{"title": "=HYPERLINK(1)", "facts": {f: {"text": "a|b, c", "citations": []} for f in
             ("method", "datasets", "metrics", "results", "limitations")}}]  # fmt: skip
    csv = to_csv(rows)
    assert csv.splitlines()[0] == "Paper,Method,Datasets,Metrics,Results,Limitations"
    assert "'=HYPERLINK(1)" in csv and '"a|b, c"' in csv
    assert r"a\|b, c" in to_markdown(rows)
