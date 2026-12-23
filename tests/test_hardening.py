"""Failures, logging, limits on input, the restricted database user and backups."""

import logging

import httpx
import psycopg
import pytest
from countercite import app as application
from countercite import backup, db, ingest, roles
from countercite.app import create_app
from countercite.llm import AllUnavailable, MockLLM
from fastapi.testclient import TestClient
from fixtures import PAPERS, arxiv_client
from psycopg import sql
from test_access import ORIGIN, SETTINGS, add_user


def client(database_url, *, llm_for=lambda _: MockLLM(), http=None, cookie=None) -> TestClient:
    app = create_app(database_url, SETTINGS, llm_for=llm_for, http=http or arxiv_client(), delay=0)
    api = TestClient(app, headers={"origin": ORIGIN}, raise_server_exceptions=False)
    if cookie:
        api.cookies.set("better-auth.session_token", cookie)
    return api


@pytest.fixture
def library(conn):
    ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    conn.commit()
    return conn


def test_every_response_has_a_request_id_and_the_log_holds_no_content(
    library, database_url, caplog
):
    with caplog.at_level(logging.INFO, logger="countercite"):
        response = client(database_url).post("/api/ask", json={"question": "zebra XQZCANARY?"})
    request_id = response.headers["x-request-id"]
    assert request_id in caplog.text
    assert '"route": "/api/ask"' in caplog.text
    assert "XQZCANARY" not in caplog.text


def test_oversized_bodies_are_rejected_before_they_are_read(conn, database_url):
    response = client(database_url).post(
        "/api/ask", content=b"x" * 200_000, headers={"content-type": "application/json"}
    )
    assert response.status_code == 413


def test_model_outage_gives_a_clear_message(library, database_url):
    class Down(MockLLM):
        def stream(self, system, prompt):
            raise AllUnavailable("down")

    reply = client(database_url, llm_for=lambda _: Down()).post(
        "/api/ask", json={"question": "How does LoRA keep the original weights?"}
    )
    assert "Saved examples still work" in reply.text


def test_database_outage_is_a_503_without_details(conn):
    api = client("postgresql://nobody:hunter2@127.0.0.1:1/none")
    response = api.get("/api/health")
    assert response.status_code == 503
    assert "hunter2" not in response.text and "127.0.0.1" not in response.text


def down(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("no route", request=request)


def test_arxiv_outage_still_searches_the_library(library, database_url):
    api = client(database_url, http=httpx.Client(transport=httpx.MockTransport(down)))
    found = api.post("/api/search", json={"query": "pruning weights"}).json()
    assert found["items"] and "arXiv" in found["failed_sources"]


def test_arxiv_outage_when_adding_is_explained(library, database_url):
    cookie = add_user(library, "alice", "1")
    broken = httpx.Client(transport=httpx.MockTransport(down))
    response = client(database_url, http=broken, cookie=cookie).post(
        "/api/papers", json={"arxiv_id": "4444.00004"}
    )
    assert response.status_code == 502
    assert "arXiv" in response.json()["detail"]


def test_a_corrupt_pdf_is_refused(library, database_url):
    real = arxiv_client()

    def corrupt(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/pdf/"):
            return httpx.Response(200, content=b"%PDF-1.4 this is not really a PDF")
        return real.send(request)

    cookie = add_user(library, "alice", "1")
    broken = httpx.Client(transport=httpx.MockTransport(corrupt))
    response = client(database_url, http=broken, cookie=cookie).post(
        "/api/papers", json={"arxiv_id": "4444.00004"}
    )
    assert response.status_code == 422


def test_the_app_database_user_can_work_but_cannot_change_the_schema(library, database_url):
    app_url = roles.create_app_user(database_url, "countercite_app_test", "a-test-only-password")
    api = client(app_url)
    assert api.get("/api/health").status_code == 200
    reply = api.post("/api/ask", json={"question": "How does LoRA keep the original weights?"})
    assert '"type": "done"' in reply.text
    with db.connect(app_url) as limited:
        for statement in ["drop table chunks", "create table nope (x int)",
                          "truncate papers cascade"]:  # fmt: skip
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                limited.execute(statement)
            limited.rollback()


def counts(conn) -> dict:
    query = sql.SQL("select count(*) from {}")
    return {t: conn.execute(query.format(sql.Identifier(t))).fetchone()[0] for t in backup.TABLES}


def test_backup_and_restore_bring_everything_back(library, database_url, tmp_path):
    add_user(library, "alice", "1")
    library.execute("insert into chats (user_id, title, messages) values ('alice', 't', '[]')")
    library.commit()
    before = counts(library)
    library.commit()
    backup.export(database_url, tmp_path / "b.zip")

    library.execute('truncate papers, "user", usage, cache, chats, examples, settings cascade')
    library.commit()
    backup.restore(database_url, tmp_path / "b.zip")

    assert counts(library) == before
    # new rows still get fresh ids after a restore
    library.execute("insert into chats (user_id, title, messages) values ('alice', 'u', '[]')")


def test_restore_refuses_to_overwrite_a_database_with_data(library, database_url, tmp_path):
    backup.export(database_url, tmp_path / "b.zip")
    with pytest.raises(RuntimeError, match="not empty"):
        backup.restore(database_url, tmp_path / "b.zip")


def test_questions_that_cost_no_quota_are_still_rate_limited(library, database_url, monkeypatch):
    monkeypatch.setattr(application, "ASK_PER_DAY", 2)
    api = client(database_url)
    replies = [
        api.post("/api/ask", json={"question": f"What is the boiling point of metal {n}?"}).text
        for n in range(3)
    ]
    assert "today's limit" not in replies[1]
    assert "today's limit" in replies[2]


def test_api_responses_carry_security_headers(conn, database_url):
    headers = client(database_url).get("/api/me").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert "max-age" in headers["strict-transport-security"]
    assert headers["referrer-policy"] == "no-referrer"
    assert "access-control-allow-origin" not in headers


def test_search_terms_and_keys_in_outgoing_urls_are_not_logged(library, database_url, caplog):
    with caplog.at_level(logging.INFO):
        client(database_url).post("/api/search", json={"query": "XQZCANARY pruning"})
    assert "XQZCANARY" not in caplog.text
