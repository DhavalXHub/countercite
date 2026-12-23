"""Ingest 5 papers, ask 5 questions, and check each top citation against its PDF page.

Run: python scripts/check_citations.py OUT_DIR
Writes one PNG per cited page to OUT_DIR so a person can check them by eye.
Rendering needs Pillow: uv run --with pillow python scripts/check_citations.py OUT_DIR
"""

import re
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[1] / "api")]

import httpx  # noqa: E402
import pypdfium2 as pdfium  # noqa: E402
from countercite import arxiv, db, ingest, pipeline  # noqa: E402
from countercite.fetch import fetch_pdf  # noqa: E402
from countercite.llm import MockLLM  # noqa: E402
from devdb import url  # noqa: E402

PAPERS = ["2106.09685", "2305.14314", "1910.01108", "1803.03635", "2208.07339"]
QUESTIONS = [
    "How does LoRA reduce the number of trainable parameters?",
    "What is NF4 quantization in QLoRA?",
    "How much smaller and faster is DistilBERT than BERT?",
    "What is the lottery ticket hypothesis?",
    "How does LLM.int8() handle outlier features?",
]


def letters(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
database = url()
db.migrate(database)
with db.connect(database) as conn, httpx.Client(timeout=60) as http:
    ingest.ingest(conn, PAPERS, client=http)
    counts = conn.execute(
        "select count(distinct p.id), count(*) from chunks c join papers p on p.id = c.paper_id"
    ).fetchone()
    print(f"library: {counts[0]} papers, {counts[1]} chunks")
    for number, question in enumerate(QUESTIONS, 1):
        answer = pipeline.ask(conn, question, MockLLM())
        cite = answer["citations"][0]
        arxiv.wait_turn(arxiv.DELAY)
        document = pdfium.PdfDocument(fetch_pdf(cite["url"].split("#")[0], client=http))
        pages = "".join(
            document[i].get_textpage().get_text_range()
            for i in range(cite["page_start"] - 1, cite["page_end"])
        )
        # first 60 letters of the quote, ignoring spacing and hyphenation
        found = letters(cite["quote"])[:60] in letters(pages.replace("\ufffe", ""))
        document[cite["page_start"] - 1].render(scale=1.3).to_pil().save(out / f"q{number}.png")
        print(
            f"\nQ{number}: {question}\n  {cite['title']} | {cite['section']} | "
            f"pages {cite['page_start']}-{cite['page_end']} | text found on page: {found}\n"
            f"  quote: {cite['quote'][:260]}"
        )
