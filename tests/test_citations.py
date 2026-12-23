from countercite.citations import check_citations


def test_known_ids_are_kept_in_order_of_first_use():
    r = check_citations("It saves memory [P2]. It is fast [P1][P2].", {"P1", "P2"})
    assert r.cited == ["P2", "P1"]
    assert r.unknown == []
    assert r.uncited_sentences == []


def test_unknown_ids_are_removed_from_the_answer():
    r = check_citations("It saves memory [P9]. It is fast [P1, P7].", {"P1"})
    assert r.unknown == ["P9", "P7"]
    assert r.text == "It saves memory. It is fast [P1]."


def test_sentences_without_a_valid_citation_are_reported():
    r = check_citations("Supported claim [P1]. Invented claim [P4].", {"P1"})
    assert r.uncited_sentences == ["Invented claim."]
