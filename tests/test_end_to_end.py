import pytest
from countercite import ingest
from countercite.app import create_app
from countercite.llm import LLMResult, MockLLM
from fastapi.testclient import TestClient
from fixtures import PAPERS, arxiv_client


@pytest.fixture
def library(conn):
    report = ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    return conn, report


def test_ingest_stores_pages_skips_bad_pdfs_and_never_repeats(library):
    conn, report = library
    assert report["1111.00001"] == "ready"
    assert report["3333.00003"] == "skipped: almost no text (scanned PDF?)"
    count = conn.execute("select count(*) from chunks").fetchone()[0]
    again = ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    assert again["1111.00001"] == "already ingested"
    assert conn.execute("select count(*) from chunks").fetchone()[0] == count


def test_question_gets_an_answer_whose_citations_point_at_the_right_page(library, database_url):
    api = TestClient(create_app(database_url, MockLLM()))
    body = api.post(
        "/api/ask", json={"question": "How does LoRA keep the original weights?"}
    ).json()
    assert body["refused"] is False
    first = body["citations"][0]
    assert first["title"] == "Low Rank Adapters"
    assert first["page_start"] == 2
    assert first["url"] == "https://arxiv.org/pdf/1111.00001v1#page=2"
    for citation in body["citations"]:
        assert f"[{citation['id']}]" in body["answer"]
        pages = PAPERS[citation["url"].split("/pdf/")[1].split("v1")[0]][1]
        source = " ".join(
            " ".join(p) for p in pages[citation["page_start"] - 1 : citation["page_end"]]
        )
        assert citation["quote"].split(". ")[0] in source


def test_invented_passage_ids_never_reach_the_reader(library, database_url):
    class Liar:
        def generate(self, system, prompt):
            return LLMResult("The moon is cheese [P99].", "liar", 0, 0)

    body = (
        TestClient(create_app(database_url, Liar()))
        .post("/api/ask", json={"question": "How does LoRA keep the original weights?"})
        .json()
    )
    assert body["refused"] is True
    assert "cheese" not in body["answer"]
    assert body["citations"] == []


@pytest.mark.parametrize(
    "payload", [{}, {"question": "  "}, {"question": "x" * 501}, {"question": "ok", "extra": 1}]
)
def test_bad_input_is_rejected(payload, database_url):
    assert (
        TestClient(create_app(database_url, MockLLM())).post("/api/ask", json=payload).status_code
        == 422
    )
