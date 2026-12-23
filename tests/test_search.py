from countercite.search import matches, openalex_item, parse_arxiv

FEED = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
<id>http://arxiv.org/abs/2305.14314v1</id><title>Quantized  Finetuning</title>
<summary>Small models.</summary><published>2023-05-23T00:00:00Z</published>
<author><name>Tim D</name></author><category term="cs.LG"/></entry></feed>"""


def test_arxiv_results_link_to_the_original_pdf():
    [item] = parse_arxiv(FEED)
    assert item["title"] == "Quantized Finetuning"
    assert item["pdf_url"] == "https://arxiv.org/pdf/2305.14314v1"
    assert (item["arxiv_id"], item["year"], item["topics"]) == ("2305.14314", 2023, ["cs.LG"])


def test_openalex_without_free_pdf_has_publisher_link_only():
    item = openalex_item(
        {
            "title": "Closed work",
            "publication_year": 2020,
            "authorships": [],
            "abstract_inverted_index": {"world": [1], "Hello": [0]},
            "doi": "https://doi.org/10.1/x",
            "best_oa_location": None,
        }  # fmt: skip
    )
    assert item["abstract"] == "Hello world"
    assert item["pdf_url"] is None and item["arxiv_id"] is None
    assert item["url"] == "https://doi.org/10.1/x"


def test_openalex_unsafe_links_are_dropped():
    item = openalex_item({"title": "t", "doi": "javascript:alert(1)",
                          "best_oa_location": {"pdf_url": "http://x/y.pdf"}})  # fmt: skip
    assert item["url"] is None and item["pdf_url"] is None


def test_filters():
    item = parse_arxiv(FEED)[0]
    assert matches(item, year_from=2023, year_to=2023, author="tim", topic="cs.LG")
    assert not matches(item, year_from=2024)
    assert not matches(item, author="nobody")
    assert not matches(item, topic="cs.CV")
