"""Add a few newly published papers to the shared library, up to a fixed size.

DATABASE_URL=... python -m countercite.weekly
"""

import os
import re

import httpx

from . import arxiv, db, ingest

PER_RUN = 3
LIBRARY_CAP = 150  # keeps the free database and the deploy small
QUERY = (
    "(cat:cs.LG OR cat:cs.CL) AND (abs:quantization OR abs:pruning OR abs:LoRA "
    'OR abs:distillation OR abs:"efficient inference") AND abs:"language models"'
)


def recent_ids(client: httpx.Client, delay: float) -> list[str]:
    arxiv.wait_turn(delay)
    response = client.get(
        "https://export.arxiv.org/api/query",
        params={"search_query": QUERY, "sortBy": "submittedDate", "max_results": 20},
    )
    response.raise_for_status()
    return re.findall(r"<id>https?://arxiv\.org/abs/(\d{4}\.\d{4,5})v\d+</id>", response.text)


def add_new_papers(
    conn, client, delay: float = arxiv.DELAY, *, per_run: int = PER_RUN, cap: int = LIBRARY_CAP
) -> list[str]:
    rows = conn.execute("select arxiv_id, status from papers where owner_id is null").fetchall()
    conn.commit()
    room = min(per_run, cap - sum(status == "ready" for _, status in rows))
    if room <= 0:
        return []
    known = {arxiv_id for arxiv_id, _ in rows}
    wanted = [i for i in recent_ids(client, delay) if i not in known][:room]
    if not wanted:
        return []
    report = ingest.ingest(conn, wanted, client=client, delay=delay)
    return [arxiv_id for arxiv_id, status in report.items() if status == "ready"]


if __name__ == "__main__":
    headers = {"user-agent": "countercite/0.1 (research paper assistant)"}
    with db.connect(os.environ["DATABASE_URL"]) as connection:
        with httpx.Client(timeout=30, headers=headers) as http:
            print("added:", add_new_papers(connection, http))
