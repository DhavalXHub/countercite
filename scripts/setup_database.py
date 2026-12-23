"""Prepare the hosted database: tables, the restricted app user and the library.

    python scripts/setup_database.py

Reads DATABASE_MIGRATION_URL from .env.local and writes DATABASE_URL (the restricted user,
pooled) back into it. Copies the library from the local development database. Safe to run
again: it keeps an existing library and only gives the app user a new password.
Nothing secret is printed.
"""

import secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "api")]

import psycopg  # noqa: E402
from devdb import url as local_url  # noqa: E402
from psycopg import sql  # noqa: E402

from countercite import backup, db, roles  # noqa: E402

APP_USER = "countercite_app"
ENV = ROOT / ".env.local"


def setting(name: str) -> str:
    for line in ENV.read_text(encoding="utf-8-sig").splitlines():
        key, found, value = line.partition("=")
        if found and key.strip() == name:
            return value.strip().strip("\"'")
    return ""


def save(name: str, value: str) -> None:
    lines = [
        ln for ln in ENV.read_text(encoding="utf-8-sig").splitlines()
        if not ln.startswith(f"{name}=")
    ]  # fmt: skip
    ENV.write_text("\n".join([*lines, f"{name}={value}"]) + "\n", encoding="utf-8")


def pooled(url: str) -> str:
    """Neon's pooled host is the same name with -pooler on the first label."""
    parts = urlsplit(url)
    credentials, _, host = parts.netloc.rpartition("@")
    first, _, rest = host.partition(".")
    if first.startswith("ep-") and not first.endswith("-pooler"):
        host = f"{first}-pooler.{rest}"
    return urlunsplit(parts._replace(netloc=f"{credentials}@{host}"))


def copy_library(source_url: str, target_url: str) -> int:
    with psycopg.connect(source_url) as source, psycopg.connect(target_url) as target:
        count = "select count(*) from papers where owner_id is null"
        if existing := target.execute(count).fetchone()[0]:
            return existing
        where = {
            "papers": "select {} from papers where owner_id is null",
            "chunks": "select {} from chunks where paper_id in "
            "(select id from papers where owner_id is null)",
        }
        for table, select in where.items():
            columns = backup._columns(source, table)
            names = sql.SQL(", ").join(map(sql.Identifier, columns))
            out = sql.SQL("copy (" + select + ") to stdout").format(names)
            into = sql.SQL("copy {} ({}) from stdin").format(sql.Identifier(table), names)
            with source.cursor().copy(out) as reading, target.cursor().copy(into) as writing:
                for block in reading:
                    writing.write(block)
            target.execute(
                sql.SQL(
                    "select setval(pg_get_serial_sequence({}, 'id'), max(id)) from {}"
                ).format(sql.Literal(table), sql.Identifier(table))
            )
        return target.execute(count).fetchone()[0]


def main() -> None:
    admin = setting("DATABASE_MIGRATION_URL")
    if not admin:
        sys.exit("DATABASE_MIGRATION_URL is not set in .env.local")
    db.migrate(admin)
    print("tables ready")
    app_url = pooled(roles.create_app_user(admin, APP_USER, secrets.token_urlsafe(32)))
    save("DATABASE_URL", app_url)
    print("app user ready; DATABASE_URL written to .env.local")
    print("library papers:", copy_library(local_url(), admin))
    with psycopg.connect(admin) as conn:
        chunks, size = conn.execute(
            "select (select count(*) from chunks), "
            "pg_size_pretty(pg_database_size(current_database()))"
        ).fetchone()
    print("chunks:", chunks, "| database size:", size)


if __name__ == "__main__":
    main()
