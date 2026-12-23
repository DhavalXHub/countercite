"""Research gaps, figure and table captions, PDF uploads and the weekly library update."""

import pytest
from countercite import ingest, insights, weekly
from countercite.search import find_captions
from fixtures import PAPERS, arxiv_client, make_pdf
from test_access import add_user
from test_hardening import client

PASSAGE = {"paper_id": 1, "title": "A", "arxiv_id": "1111.00001", "version": 1, "section": "s",
           "page_start": 3, "page_end": 3, "text": "t"}  # fmt: skip


@pytest.fixture
def library(conn):
    ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    conn.commit()
    return conn


def test_a_gap_without_a_real_passage_is_dropped():
    reply = (
        '{"gaps": [{"text": "Only small models were tried.", "cites": ["P1"]},'
        ' {"text": "Invented.", "cites": ["P9"]}, {"text": "No cite."}]}'
    )
    gaps = insights.check_gaps(reply, {"P1": PASSAGE})
    assert [g["gap"] for g in gaps] == ["Only small models were tried."]
    assert gaps[0]["citations"][0]["page_start"] == 3


def test_the_gap_finder_answers_with_citations(library, database_url):
    ids = [r[0] for r in library.execute("select id from papers where status = 'ready'")]
    library.commit()
    body = client(database_url).post("/api/gaps", json={"paper_ids": ids}).json()
    assert body["gaps"] and all(g["citations"] for g in body["gaps"])


def test_captions_are_found_and_mentions_are_not():
    text = (
        "As shown in Figure 3. Another strategy exists. Table 4: Accuracy of pruned models on "
        "ImageNet. 71.2 70.1 Figure 5. Memory use grows with rank."
    )
    found = find_captions(text)
    assert [(c["kind"], c["number"]) for c in found] == [("Table", 4), ("Figure", 5)]
    assert found[0]["text"] == "Accuracy of pruned models on ImageNet."


def test_caption_search_links_to_the_page(library, database_url):
    library.execute(
        "update chunks set text = text || ' Table 2: Adapter rank against accuracy.' "
        "where text like '%original weights%'"
    )
    library.commit()
    body = client(database_url).post("/api/captions", json={"query": "adapter rank"}).json()
    [first, *_] = body["captions"]
    assert first["label"] == "Table 2"
    assert first["url"] == "https://arxiv.org/pdf/1111.00001v1#page=2"


UPLOAD = make_pdf(
    [["Abstract", "Our secret XQZCANARY method freezes every layer but the last one.",
      *["The method is described here in several more lines of text."] * 10]]
)  # fmt: skip


def upload(api, data=UPLOAD, name="my draft.pdf", kind="application/pdf"):
    return api.post(f"/api/upload?name={name}", content=data, headers={"content-type": kind})


def test_upload_is_private_has_no_link_and_expires(library, database_url):
    alice = client(database_url, cookie=add_user(library, "alice", "1"))
    bob = client(database_url, cookie=add_user(library, "bob", "2"))
    paper_id = upload(alice).json()["paper_id"]

    mine = [p for p in alice.get("/api/library").json()["papers"] if p["id"] == paper_id]
    assert mine[0]["title"] == "my draft.pdf" and mine[0]["pdf_url"] == ""
    assert "my draft" not in bob.get("/api/library").text
    question = {"question": "What does the secret method freeze?", "paper_ids": [paper_id]}
    reply = alice.post("/api/ask", json=question)
    assert "XQZCANARY" in reply.text and "arxiv.org/pdf/upload" not in reply.text
    assert bob.post("/api/ask", json=question).text.count("XQZCANARY") == 0
    assert alice.get("/api/chats").json()["chats"] == []  # no copy outlives the file

    library.execute("update papers set expires_at = now() - interval '1 minute' where id = %s",
                    [paper_id])  # fmt: skip
    library.commit()
    assert "my draft" not in alice.get("/api/library").text
    for table, where in [("papers", "arxiv_id like 'upload-%'"), ("cache", "owner_id = 'alice'")]:
        query = f"select count(*) from {table} where {where}"  # noqa: S608 (constants above)
        assert library.execute(query).fetchone()[0] == 0


@pytest.mark.parametrize(
    ("data", "kind", "status"),
    [
        (b"<html>not a pdf</html>", "application/pdf", 422),
        (b"%PDF-1.4 broken", "application/pdf", 422),
        (UPLOAD, "text/plain", 415),
        (b"%PDF-" + b"0" * 4_100_000, "application/pdf", 413),
        (make_pdf([["a page of text that is long enough to count"] * 3] * 41), "application/pdf",
         422),
    ],
)  # fmt: skip
def test_bad_uploads_are_refused(library, database_url, data, kind, status):
    alice = client(database_url, cookie=add_user(library, "alice", "1"))
    assert upload(alice, data, kind=kind).status_code == status


def test_guests_cannot_upload(library, database_url):
    assert upload(client(database_url)).status_code == 401


def test_weekly_update_adds_a_few_and_respects_the_cap(library):
    added = weekly.add_new_papers(library, arxiv_client(), delay=0, per_run=1, cap=10)
    assert added == ["4444.00004"]
    library.commit()
    assert weekly.add_new_papers(library, arxiv_client(), delay=0, per_run=5, cap=3) == []
