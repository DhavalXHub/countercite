from countercite.metrics import balanced_threshold, p95, recall_at, reciprocal_rank

EXPECTED = [{"arxiv_id": "a", "pages": [2]}, {"arxiv_id": "b", "pages": [5, 6]}]


def passage(arxiv_id, start, end=None):
    return {"arxiv_id": arxiv_id, "page_start": start, "page_end": end or start}


def test_recall_counts_each_expected_source_once():
    found = [passage("a", 2), passage("a", 2), passage("b", 4, 5)]
    assert recall_at(found, EXPECTED, 5) == 1.0
    assert recall_at(found, EXPECTED, 2) == 0.5


def test_right_paper_wrong_page_does_not_count():
    assert recall_at([passage("a", 3), passage("b", 7)], EXPECTED, 5) == 0.0


def test_reciprocal_rank_of_the_first_relevant_passage():
    assert reciprocal_rank([passage("c", 1), passage("b", 6)], EXPECTED) == 0.5
    assert reciprocal_rank([passage("c", 1)], EXPECTED) == 0.0


def test_p95():
    assert p95(list(range(1, 101))) == 95
    assert p95([7.0]) == 7.0


def test_threshold_separates_answerable_from_unanswerable():
    answerable, unanswerable = [3.0, 4.0, 5.0], [-8.0, -7.0]
    assert -7.0 < balanced_threshold(answerable, unanswerable) <= 3.0
