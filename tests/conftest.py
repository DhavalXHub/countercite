import os

import pgserver
import pytest
from countercite import app as application
from countercite import db


@pytest.fixture(scope="session")
def database_url(tmp_path_factory):
    """TEST_DATABASE_URL in CI (a disposable database); otherwise an embedded Postgres."""
    if url := os.environ.get("TEST_DATABASE_URL"):
        yield url
        return
    server = pgserver.get_server(tmp_path_factory.mktemp("pg"), cleanup_mode="delete")
    yield server.get_uri()
    server.cleanup()


@pytest.fixture(autouse=True)
def close_pools(monkeypatch):
    """Each test builds its own app; close its connections so Postgres does not run out."""
    opened = []

    class Tracked(application.ConnectionPool):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            opened.append(self)

    monkeypatch.setattr(application, "ConnectionPool", Tracked)
    yield
    for pool in opened:
        pool.close()


@pytest.fixture
def conn(database_url):
    db.migrate(database_url)
    with db.connect(database_url) as connection:
        connection.execute(
            'truncate papers, "user", usage, cache, chats, examples, settings, audit_log cascade'
        )
        connection.commit()
        yield connection
