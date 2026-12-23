"""The database user the running site connects as: rows only, never the schema."""

from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from psycopg import sql


def create_app_user(admin_url: str, name: str, password: str) -> str:
    """Create or update the user with the migration user's connection. Returns its URL."""
    role = sql.Identifier(name)
    with psycopg.connect(admin_url, autocommit=True) as conn:
        exists = conn.execute("select 1 from pg_roles where rolname = %s", [name]).fetchone()
        verb = sql.SQL("alter" if exists else "create")
        conn.execute(
            sql.SQL("{} role {} with login password {}").format(verb, role, sql.Literal(password))
        )
        database = sql.Identifier(conn.info.dbname)
        for statement in [
            "grant connect on database {database} to {role}",
            "grant usage on schema public to {role}",
            "grant select, insert, update, delete on all tables in schema public to {role}",
            "grant usage, select on all sequences in schema public to {role}",
            "revoke insert, update, delete on schema_migrations from {role}",
            "alter default privileges in schema public "
            "grant select, insert, update, delete on tables to {role}",
            "alter default privileges in schema public grant usage, select on sequences to {role}",
        ]:
            conn.execute(sql.SQL(statement).format(database=database, role=role))
    parts = urlsplit(admin_url)
    host = parts.netloc.rsplit("@", 1)[-1]
    netloc = f"{quote(name)}:{quote(password, safe='')}@{host}"
    return urlunsplit(parts._replace(netloc=netloc))
