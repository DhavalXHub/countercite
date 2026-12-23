"""Offline ingestion. Resumable: each paper commits on its own, and a version is done once.

Run: python -m countercite.ingest            (the whole library.txt)
     python -m countercite.ingest 2106.09685 (just these)
"""

import hashlib
import os
import sys
from pathlib import Path

import httpx
import psycopg

from . import arxiv, db, models
from .fetch import FetchError, fetch_pdf
from .pdf import extract_pages
from .text import chunk_pages, clean_pages, extraction_problem


def _sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def _save_paper(
    conn,
    paper: arxiv.Paper,
    status: str,
    reason: str | None,
    digest: str | None,
    owner: str | None,
):
    return conn.execute(
        """insert into papers (arxiv_id, version, title, authors, abstract, published,
                               content_hash, status, skip_reason, owner_id)
           values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
        [
            paper.arxiv_id,
            paper.version,
            paper.title,
            paper.authors,
            paper.abstract,
            paper.published,
            digest,
            status,
            reason,
            owner,
        ],
    ).fetchone()[0]


def ingest_one(
    conn: psycopg.Connection,
    paper: arxiv.Paper,
    client,
    delay: float = arxiv.DELAY,
    owner: str | None = None,
) -> str:
    """Download, extract, chunk, embed and store one paper version."""
    arxiv.wait_turn(delay)
    data = fetch_pdf(paper.pdf_url, client=client)  # network errors are retried next run
    try:
        pages = extract_pages(data)
        problem = extraction_problem(pages)
    except Exception as error:  # a hostile or broken PDF must not stop the run
        pages, problem = [], f"unreadable PDF: {type(error).__name__}"
    chunks = [] if problem else chunk_pages(clean_pages(pages), models.count_tokens)
    if not problem and not chunks:
        problem = "no text outside the references"

    with conn.transaction():
        if problem:
            _save_paper(conn, paper, "skipped", problem, _sha(data), owner)
            return f"skipped: {problem}"
        paper_id = _save_paper(conn, paper, "ready", None, _sha(data), owner)
        vectors = models.embed([f"{paper.title}. {c.section}. {c.text}" for c in chunks])
        conn.cursor().executemany(
            """insert into chunks (paper_id, ord, section, page_start, page_end, text,
                                   content_hash, embed_model, embedding)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [
                (
                    paper_id,
                    i,
                    c.section,
                    c.page_start,
                    c.page_end,
                    c.text,
                    _sha(c.text),
                    models.EMBED_ID,
                    vector,
                )
                for i, (c, vector) in enumerate(zip(chunks, vectors, strict=True))
            ],
        )
    return "ready"


def library_ids() -> list[str]:
    lines = (Path(__file__).parent / "library.txt").read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.startswith("#")]


def ingest(conn, ids: list[str], *, client: httpx.Client, delay: float = arxiv.DELAY) -> dict:
    report = {}
    for paper in arxiv.fetch_metadata(ids, client, delay):
        known = conn.execute(
            "select 1 from papers where arxiv_id = %s and version = %s and owner_id is null",
            [paper.arxiv_id, paper.version],
        ).fetchone()
        conn.commit()
        if known:
            report[paper.arxiv_id] = "already ingested"
            continue
        try:
            report[paper.arxiv_id] = ingest_one(conn, paper, client, delay)
        except FetchError as error:
            report[paper.arxiv_id] = f"failed, will retry: {error}"
        conn.commit()
        print(paper.arxiv_id, report[paper.arxiv_id], flush=True)
    return report


if __name__ == "__main__":
    url = os.environ["DATABASE_MIGRATION_URL"]
    db.migrate(url)
    headers = {"user-agent": "countercite/0.1 (research paper assistant)"}
    with db.connect(url) as connection, httpx.Client(timeout=30, headers=headers) as http:
        ingest(connection, sys.argv[1:] or library_ids(), client=http)
