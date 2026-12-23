"""Load library.txt into the local development database. Safe to stop and rerun."""

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[1] / "api")]

import httpx  # noqa: E402
from devdb import url  # noqa: E402

from countercite import db, ingest  # noqa: E402

database = url()
db.migrate(database)
with db.connect(database) as conn, httpx.Client(timeout=60) as http:
    report = ingest.ingest(conn, ingest.library_ids(), client=http)
    print("--- titles")
    for row in conn.execute("select arxiv_id, status, title from papers order by arxiv_id"):
        print(*row, sep=" | ")
    missing = set(ingest.library_ids()) - set(report)
    print("not returned by arXiv:", sorted(missing))
    print("failed:", {k: v for k, v in report.items() if v.startswith(("failed", "skipped"))})
    print("chunks:", conn.execute("select count(*) from chunks").fetchone()[0])
    size = conn.execute("select pg_database_size(current_database())").fetchone()[0]
    print(f"database size: {size / 1e6:.0f} MB")
