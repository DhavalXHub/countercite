"""Local Postgres + pgvector without Docker. Run: python scripts/devdb.py (prints the URL)."""

import os
from pathlib import Path

import pgserver


def url() -> str:
    data = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "countercite" / "pgdata"
    data.parent.mkdir(parents=True, exist_ok=True)
    return pgserver.get_server(data, cleanup_mode=None).get_uri()


if __name__ == "__main__":
    print(url())
