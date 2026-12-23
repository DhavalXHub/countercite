from countercite.text import chunk_pages, clean_pages, extraction_problem


def words(s: str) -> int:
    return len(s.split())


def body(prefix: str, n: int) -> str:
    return " ".join(f"{prefix}{i}" for i in range(n)) + "."


def test_clean_removes_running_headers_and_page_numbers():
    pages = [
        f"Preprint. Under review.\nText of page {w}.\n{i}"
        for i, w in enumerate(["one", "two", "three"], 1)
    ]
    assert clean_pages(pages) == ["Text of page one.", "Text of page two.", "Text of page three."]


def test_clean_joins_words_hyphenated_across_lines():
    assert clean_pages(["We apply quanti-\nzation to weights."]) == [
        "We apply quantization to weights."
    ]


def test_chunks_respect_size_and_keep_page_numbers():
    pages = [
        "\n".join(body(f"a{j}_", 50) for j in range(10)),
        "\n".join(body(f"b{j}_", 50) for j in range(10)),
    ]
    chunks = chunk_pages(pages, words, target=200, limit=250, overlap=30)
    assert len(chunks) > 2
    assert all(words(c.text) <= 250 for c in chunks)
    for c in chunks:
        on_page = {"a": 1, "b": 2}
        used = {on_page[w[0]] for w in c.text.split()}
        assert (c.page_start, c.page_end) == (min(used), max(used))


def test_consecutive_chunks_overlap():
    pages = ["\n".join(body(f"s{j}_", 20) for j in range(20))]
    first, second = chunk_pages(pages, words, target=100, limit=130, overlap=20)[:2]
    assert first.text.split()[-1] in second.text.split()


def test_one_huge_line_is_still_split():
    chunks = chunk_pages([body("x", 1000)], words, target=200, limit=250, overlap=20)
    assert all(words(c.text) <= 250 for c in chunks)
    assert {w.rstrip(".") for c in chunks for w in c.text.split()} == {f"x{i}" for i in range(1000)}


def test_sections_are_tracked_and_references_excluded():
    pages = [
        "Abstract\nWe propose a method.\n1 Introduction\nModels are large.",
        "3.1 Training Setup\nWe train for one epoch.\nReferences\n[1] A. Author. Some cited work.",
        "[2] Another cited work.\nA Appendix\nExtra ablation results.",
    ]
    chunks = chunk_pages(pages, words)
    assert [c.section for c in chunks] == ["Abstract", "Introduction", "Training Setup", "Appendix"]
    assert "cited work" not in " ".join(c.text for c in chunks)
    assert chunks[-1].page_start == 3


def test_failed_extraction_is_detected():
    assert extraction_problem([]) == "no pages"
    assert extraction_problem(["", " "]) == "almost no text (scanned PDF?)"
    assert extraction_problem(["\x00\x01\ufffd" * 500]) == "text is mostly unreadable"
    assert extraction_problem(["A readable sentence about models. " * 50]) is None
