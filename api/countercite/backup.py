"""Export every table to one zip file, and restore it into an empty, migrated database.

    python -m countercite.backup export data/backup.zip
    python -m countercite.backup restore data/backup.zip

The file holds accounts and sessions: keep it private. data/ is ignored by git.
"""

import os
import sys
import zipfile
from pathlib import Path

import psycopg
from psycopg import sql

# parents before children
TABLES = ["user", "account", "session", "verification", "rateLimit", "papers", "chunks",
          "usage", "cache", "chats", "examples", "settings", "audit_log"]  # fmt: skip


def _columns(conn, table: str) -> list[str]:
    rows = conn.execute(
        "select column_name from information_schema.columns where table_schema = 'public' "
        "and table_name = %s and is_generated = 'NEVER' order by ordinal_position",
        [table],
    ).fetchall()
    return [r[0] for r in rows]


def _copy(direction: str, table: str, columns: list[str]) -> sql.Composed:
    names = sql.SQL(", ").join(map(sql.Identifier, columns))
    return sql.SQL("copy {} ({}) " + direction).format(sql.Identifier(table), names)


def export(url: str, path: Path) -> None:
    with psycopg.connect(url) as conn, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        conn.execute("set transaction isolation level repeatable read")  # one moment in time
        for table in TABLES:
            columns = _columns(conn, table)
            out.writestr(f"{table}.columns", "\n".join(columns))
            with out.open(f"{table}.copy", "w", force_zip64=True) as file:
                with conn.cursor().copy(_copy("to stdout", table, columns)) as copy:
                    for block in copy:
                        file.write(block)


def restore(url: str, path: Path) -> None:
    with psycopg.connect(url) as conn, zipfile.ZipFile(path) as source:
        for table in TABLES:
            count = sql.SQL("select 1 from {} limit 1").format(sql.Identifier(table))
            if conn.execute(count).fetchone():
                raise RuntimeError(f"The database is not empty ({table} has rows).")
        for table in TABLES:
            columns = source.read(f"{table}.columns").decode().split("\n")
            with source.open(f"{table}.copy") as file:
                with conn.cursor().copy(_copy("from stdin", table, columns)) as copy:
                    while block := file.read(1 << 16):
                        copy.write(block)
            for column in columns:  # new rows must not reuse restored ids
                quoted = sql.Identifier(table).as_string(conn)
                found = conn.execute(
                    "select pg_get_serial_sequence(%s, %s)", [quoted, column]
                ).fetchone()
                sequence = found[0] if found else None
                if sequence:
                    conn.execute(
                        sql.SQL("select setval(%s, coalesce(max({}), 0) + 1, false) from {}")
                        .format(sql.Identifier(column), sql.Identifier(table)),
                        [sequence],
                    )  # fmt: skip


if __name__ == "__main__":
    database = os.environ.get("DATABASE_MIGRATION_URL") or os.environ["DATABASE_URL"]
    action = {"export": export, "restore": restore}[sys.argv[1]]
    action(database, Path(sys.argv[2]))
    print(sys.argv[1], "done")
