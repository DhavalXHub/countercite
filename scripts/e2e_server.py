"""A throwaway copy of the whole app for browser tests: fake papers, mock model, fresh database.

Started by Playwright (web/playwright.config.ts). The web app must be built first.
Users are created by inserting session rows; the app itself has no test login.
"""

import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "api"), str(ROOT / "tests")]

import psycopg  # noqa: E402
import uvicorn  # noqa: E402
from countercite import db, ingest  # noqa: E402
from countercite.app import create_app  # noqa: E402
from countercite.llm import MockLLM  # noqa: E402
from countercite.security import Settings  # noqa: E402
from fixtures import PAPERS, arxiv_client  # noqa: E402

SECRET = "e" * 40  # a dummy for the throwaway database; web/e2e uses the same
ORIGIN = "http://localhost:3000"

if not (base := os.environ.get("TEST_DATABASE_URL")):
    from devdb import url

    base = url()
with psycopg.connect(base, autocommit=True) as admin:
    admin.execute("drop database if exists countercite_e2e with (force)")
    admin.execute("create database countercite_e2e")
database = urlunsplit(urlsplit(base)._replace(path="/countercite_e2e"))

db.migrate(database)
with db.connect(database) as conn:
    ingest.ingest(conn, list(PAPERS), client=arxiv_client(), delay=0)
    for name, github_id in [("alice", "1"), ("admin", "999")]:
        conn.execute(
            'insert into "user" (id, name, email, "emailVerified", "updatedAt") '
            "values (%s, %s, %s, true, now())",
            [name, name.title(), f"{name}@example.com"],
        )
        conn.execute(
            'insert into account (id, "accountId", "providerId", "userId", "updatedAt") '
            "values (%s, %s, 'github', %s, now())",
            [name, github_id, name],
        )
        conn.execute(
            'insert into session (id, "expiresAt", token, "userId", "updatedAt") '
            "values (%s, %s, %s, %s, now())",
            [name, datetime.now(UTC) + timedelta(days=1), f"token-{name}", name],
        )

environment = os.environ | {
    "DATABASE_URL": database,
    "BETTER_AUTH_SECRET": SECRET,
    "BETTER_AUTH_URL": ORIGIN,
}
npm = shutil.which("npm")
web = subprocess.Popen([npm, "run", "start"], cwd=ROOT / "web", env=environment)  # noqa: S603
settings = Settings(
    auth_secret=SECRET, origin=ORIGIN, admin_github_id="999", ip_salt="e2e-salt-e2e-salt",
    guest_limit=1000, user_limit=1000, global_limit=5000,
)  # fmt: skip
app = create_app(database, settings, llm_for=lambda _: MockLLM(), http=arxiv_client(), delay=0)
try:
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")
finally:
    web.terminate()
