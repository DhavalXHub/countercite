from pathlib import Path

import psycopg
from pgvector.psycopg import register_vector

MIGRATIONS = Path(__file__).parent / "migrations"


def connect(url: str) -> psycopg.Connection:
    connection = psycopg.connect(url)
    register_vector(connection)
    connection.commit()
    return connection


def migrate(url: str) -> None:
    """Apply new SQL files in order. Run with the migration user, not the app user."""
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute("create table if not exists schema_migrations (name text primary key)")
        done = {r[0] for r in connection.execute("select name from schema_migrations")}
        for path in sorted(MIGRATIONS.glob("*.sql")):
            if path.name not in done:
                with connection.transaction():
                    connection.execute(path.read_text(encoding="utf-8").encode())
                    connection.execute("insert into schema_migrations values (%s)", [path.name])
