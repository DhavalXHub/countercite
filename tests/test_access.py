"""Every endpoint, tried as guest, user A, user B and admin."""

import json
from datetime import UTC, datetime, timedelta
from urllib.parse import quote

import pytest
from countercite import ingest
from countercite.app import create_app
from countercite.llm import MockLLM
from countercite.security import COOKIE, Settings, sign
from fastapi.testclient import TestClient
from fixtures import PAPERS, arxiv_client

SECRET = "test-secret-test-secret-test-secret!"
ORIGIN = "http://testserver"
SETTINGS = Settings(auth_secret=SECRET, origin=ORIGIN, admin_github_id="999", ip_salt="s" * 16,
                    guest_limit=2, user_limit=5, global_limit=50)  # fmt: skip
ROLES = ["guest", "alice", "bob", "admin"]


def add_user(conn, name: str, github_id: str, expires=timedelta(days=1)) -> str:
    conn.execute(
        'insert into "user" (id, name, email, "emailVerified", "updatedAt") '
        "values (%s, %s, %s, true, now())",
        [name, name, f"{name}@example.com"],
    )
    conn.execute(
        'insert into account (id, "accountId", "providerId", "userId", "updatedAt") '
        "values (%s, %s, 'github', %s, now())",
        [f"acc-{name}", github_id, name],
    )
    conn.execute(
        'insert into session (id, "expiresAt", token, "userId", "updatedAt") '
        "values (%s, %s, %s, %s, now())",
        [f"s-{name}", datetime.now(UTC) + expires, f"tok-{name}", name],
    )
    conn.commit()
    return quote(f"tok-{name}.{sign(f'tok-{name}', SECRET)}", safe="")


@pytest.fixture
def world(conn, database_url):
    ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    cookies = {name: add_user(conn, name, gid) for name, gid in
               [("alice", "1"), ("bob", "2"), ("admin", "999")]}  # fmt: skip
    app = create_app(database_url, SETTINGS, llm_for=lambda _: MockLLM(), http=arxiv_client(),
                     delay=0)  # fmt: skip

    def client(role: str) -> TestClient:
        api = TestClient(app, headers={"origin": ORIGIN})
        if role != "guest":
            api.cookies.set(COOKIE, cookies[role])
        return api

    ids = dict(conn.execute("select title, id from papers where status = 'ready'").fetchall())
    conn.commit()
    lora, pruning = ids["Low Rank Adapters"], ids["Pruning Networks"]
    # alice's private paper and chat
    conn.execute(
        "insert into papers (arxiv_id, version, title, authors, abstract, published, status, "
        "owner_id) values ('9999.00009', 1, 'Alice Private', '{}', 'secret', '2024-01-01', "
        "'ready', 'alice')"
    )
    private = conn.execute("select id from papers where owner_id = 'alice'").fetchone()[0]
    conn.execute(
        "insert into chunks (paper_id, ord, section, page_start, page_end, text, content_hash, "
        "embed_model, embedding) select %s, 0, section, 1, 1, "
        "'Alice secret note XQZCANARY: LoRA keeps the original weights frozen.', 'h', "
        "embed_model, embedding "
        "from chunks where paper_id = %s limit 1",
        [private, lora],
    )
    chat = conn.execute(
        "insert into chats (user_id, title, messages) values ('alice', 't', '[]') returning id"
    ).fetchone()[0]
    conn.commit()
    return type("World", (), dict(client=staticmethod(client), conn=conn, lora=lora,
                                  pruning=pruning, private=private, chat=chat))  # fmt: skip


def matrix(w):
    """(method, route, url, body) -> expected status for guest, alice, bob, admin."""
    pair = {"paper_ids": [w.lora, w.pruning]}
    everyone = (200, 200, 200, 200)
    signed_in = (401, 200, 200, 200)
    admin_only = (401, 403, 403, 200)
    return [
        ("GET", "/api/health", "/api/health", None, everyone),
        ("GET", "/api/me", "/api/me", None, everyone),
        ("POST", "/api/ask", "/api/ask", {"question": "How does LoRA keep weights?"}, everyone),
        ("GET", "/api/library", "/api/library", None, everyone),
        ("POST", "/api/search", "/api/search", {"query": "pruning weights"}, everyone),
        ("POST", "/api/summary", "/api/summary", {"paper_id": w.lora}, everyone),
        ("POST", "/api/compare", "/api/compare", pair, everyone),
        ("POST", "/api/contradictions", "/api/contradictions", pair, everyone),
        ("POST", "/api/gaps", "/api/gaps", pair, everyone),
        ("POST", "/api/captions", "/api/captions", {"query": "pruning weights"}, everyone),
        ("POST", "/api/upload", "/api/upload", None, (401, 415, 415, 415)),
        ("GET", "/api/examples", "/api/examples", None, everyone),
        ("GET", "/api/evaluation", "/api/evaluation", None, everyone),
        ("POST", "/api/papers", "/api/papers", {"arxiv_id": "1111.00001"}, signed_in),
        ("DELETE", "/api/papers/{paper_id}", f"/api/papers/{w.private}", None,
         (401, 200, 404, 404)),
        ("GET", "/api/chats", "/api/chats", None, signed_in),
        ("GET", "/api/chats/{chat_id}", f"/api/chats/{w.chat}", None, (401, 200, 404, 404)),
        ("DELETE", "/api/chats/{chat_id}", f"/api/chats/{w.chat}", None, (401, 200, 404, 404)),
        ("DELETE", "/api/account", "/api/account", None, signed_in),
        ("GET", "/api/admin/usage", "/api/admin/usage", None, admin_only),
        ("POST", "/api/admin/live", "/api/admin/live", {"on": False}, admin_only),
        ("POST", "/api/admin/library", "/api/admin/library", {"arxiv_id": "1111.00001"},
         admin_only),
        ("DELETE", "/api/admin/library/{paper_id}", f"/api/admin/library/{w.lora}", None,
         admin_only),
    ]  # fmt: skip


def test_every_route_is_in_the_matrix(database_url, world):
    app = world.client("guest").app
    real = {(m, r.path) for r in app.routes for m in r.methods}
    assert real == {(m, route) for m, route, *_ in matrix(world)}


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("index", range(20))
def test_access(world, role, index):
    method, _, url, body, expected = matrix(world)[index]
    response = world.client(role).request(method, url, json=body)
    assert response.status_code == expected[ROLES.index(role)], response.text


@pytest.mark.parametrize("role", ["guest", "bob", "admin"])
def test_private_papers_never_appear_for_others(world, role):
    api = world.client(role)
    seen = [
        api.get("/api/library").text,
        api.post("/api/search", json={"query": "Alice secret note"}).text,
        api.post("/api/ask", json={"question": "How does LoRA keep the original weights?",
                                   "paper_ids": [world.private]}).text,
        api.post("/api/ask", json={"question": "What is the Alice secret note about LoRA?"}).text,
    ]  # fmt: skip
    # the marker is in no question, so finding it means private text was returned
    assert not any("Alice Private" in t or "XQZCANARY" in t for t in seen)
    assert api.post("/api/summary", json={"paper_id": world.private}).status_code == 404
    pair = {"paper_ids": [world.private, world.lora]}
    assert api.post("/api/compare", json=pair).status_code == 404
    assert api.post("/api/contradictions", json=pair).status_code == 404


def test_owner_does_see_their_private_paper(world):
    assert "Alice Private" in world.client("alice").get("/api/library").text


@pytest.mark.parametrize("cookie", ["tok-alice", "tok-alice.AAAA", "nobody.AAAA", "%", ""])
def test_forged_cookies_are_guests(world, cookie):
    api = world.client("guest")
    api.cookies.set(COOKIE, cookie)
    assert api.get("/api/me").json()["role"] == "guest"


def test_expired_session_is_a_guest(world):
    cookie = add_user(world.conn, "old", "5", expires=timedelta(seconds=-1))
    api = world.client("guest")
    api.cookies.set(COOKIE, cookie)
    assert api.get("/api/me").json()["role"] == "guest"


@pytest.mark.parametrize("origin", ["https://evil.example", ""])
def test_state_changes_from_other_sites_are_refused(world, origin):
    api = world.client("admin")
    response = api.post("/api/admin/live", json={"on": False}, headers={"origin": origin})
    assert response.status_code == 403
    assert api.delete("/api/account", headers={"origin": origin}).status_code == 403


def done(response) -> dict:
    events = [json.loads(ln[6:]) for ln in response.text.splitlines() if ln.startswith("data: ")]
    return events[-1]["result"]


def test_daily_limits_are_enforced_and_cached_answers_are_free(world):
    guest = world.client("guest")
    questions = ["How does LoRA keep weights?", "How does magnitude pruning remove weights?",
                 "What are low rank matrices for in LoRA?"]  # fmt: skip
    results = [done(guest.post("/api/ask", json={"question": q})) for q in questions]
    assert [bool(r.get("unavailable")) for r in results] == [False, False, True]
    again = done(guest.post("/api/ask", json={"question": questions[0]}))
    assert again["cached"] is True and again["answer"] == results[0]["answer"]


def test_admin_can_switch_live_ai_off(world):
    assert world.client("admin").post("/api/admin/live", json={"on": False}).status_code == 200
    result = done(world.client("guest").post("/api/ask", json={"question": "LoRA weights?"}))
    assert "switched off" in result["unavailable"]
    log = world.conn.execute("select actor, action from audit_log").fetchall()
    assert log == [("admin", "live_ai")]


def test_account_deletion_removes_everything_of_that_user(world):
    assert world.client("alice").delete("/api/account").status_code == 200
    for table, column in [("papers", "owner_id"), ("chats", "user_id"), ("session", '"userId"')]:
        query = f"select count(*) from {table} where {column} = 'alice'"  # noqa: S608
        assert world.conn.execute(query).fetchone()[0] == 0
