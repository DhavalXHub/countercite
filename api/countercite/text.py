"""Clean extracted PDF text and cut it into chunks that remember their pages."""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

NAMED = (
    "abstract|introduction|background|related work|preliminaries|method|methods|methodology|"
    "approach|experiments|experimental setup|evaluation|results|discussion|limitations|"
    "conclusions?|future work|references|bibliography|acknowledge?ments?|appendix"
)
NAMED_HEADING = re.compile(rf"^(?:(?:\d+(?:\.\d+)*|[A-Z](?:\.\d+)*)\.?\s+)?({NAMED})\s*:?$", re.I)
NUMBERED_HEADING = re.compile(
    r"^(?:\d{1,2}(?:\.\d{1,2})*|[A-H](?:\.\d{1,2})+)\.?\s+([A-Z][A-Za-z][^.=%]{1,60})$"
)
AFTER_REFERENCES = re.compile(
    r"^(?:[A-Z]\.?\s+)?(appendix|appendices|supplementary material)\b|"
    r"^A(?:\.1)?\.?\s+(additional|proofs?|details|experimental|implementation)\b",
    re.I,
)


@dataclass
class Chunk:
    text: str
    section: str
    page_start: int
    page_end: int


def clean_pages(pages: list[str]) -> list[str]:
    # pdfium marks a word split over two lines with U+FFFE or U+0002
    split = [re.sub("[\ufffe\x02]\\s*", "", p.replace("\r", "")) for p in pages]
    lines = [[ln.strip() for ln in p.split("\n") if ln.strip()] for p in split]
    edge = lambda page: page[:2] + page[-2:]  # noqa: E731
    key = lambda ln: re.sub(r"\d+", "#", ln)  # noqa: E731
    seen = Counter(k for page in lines for k in {key(ln) for ln in edge(page)})
    repeated = {k for k, n in seen.items() if len(pages) >= 3 and n >= 0.6 * len(pages)}

    cleaned = []
    for page in lines:
        kept = [
            ln
            for i, ln in enumerate(page)
            if not ((i < 2 or i >= len(page) - 2) and (key(ln) in repeated or ln.isdigit()))
        ]
        cleaned.append(re.sub(r"([a-z])-\n([a-z])", r"\1\2", "\n".join(kept)))
    return cleaned


def extraction_problem(pages: list[str]) -> str | None:
    """Why a paper should be skipped, or None if the text is usable."""
    if not pages:
        return "no pages"
    text = "".join(pages)
    if len(text.strip()) < 200 * len(pages):
        return "almost no text (scanned PDF?)"
    readable = sum(c.isalnum() and c.isascii() or c.isspace() for c in text)
    if readable / len(text) < 0.6:
        return "text is mostly unreadable"
    return None


def _heading(line: str) -> str | None:
    match = NAMED_HEADING.match(line) or NUMBERED_HEADING.match(line)
    if not match:
        return None
    title = match.group(1).strip()
    return title.title() if title.isupper() or title.islower() else title


def _units(pages: list[str], count: Callable[[str], int], max_unit: int):
    """Yield (sentence, page, section), skipping the reference list."""
    section, in_references = "Front matter", False
    for number, page in enumerate(pages, 1):
        for line in page.split("\n"):
            line = line.strip()
            if in_references:
                if AFTER_REFERENCES.match(line):
                    section, in_references = "Appendix", False
                continue
            if heading := _heading(line):
                if heading.lower() in ("references", "bibliography"):
                    in_references = True
                else:
                    section = heading
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", line):
                if not sentence:
                    continue
                if count(sentence) <= max_unit:
                    yield sentence, number, section
                    continue
                part: list[str] = []
                for word in sentence.split():
                    if part and count(" ".join([*part, word])) > max_unit:
                        yield " ".join(part), number, section
                        part = []
                    part.append(word)
                if part:
                    yield " ".join(part), number, section


def _tail(buffer: list[tuple[str, int]], count: Callable[[str], int], overlap: int):
    """The last `overlap` tokens of a chunk, keeping each word's page."""
    words = [(w, page) for text, page in buffer for w in text.split()]
    tail: list[tuple[str, int]] = []
    used = 0
    for word, page in reversed(words):
        used += count(word)
        if used > overlap:
            break
        tail.append((word, page))
    return tail[::-1]


def chunk_pages(
    pages: list[str],
    count: Callable[[str], int],
    *,
    target: int = 400,
    limit: int = 480,  # the embedder reads 512 tokens, including the title prefix
    overlap: int = 50,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    buffer: list[tuple[str, int]] = []
    size, fresh, current = 0, False, ""

    def flush(carry: bool):
        nonlocal buffer, size, fresh
        if fresh:
            text = " ".join(t for t, _ in buffer)
            used = [p for _, p in buffer]
            chunks.append(Chunk(text, current, min(used), max(used)))
        buffer = _tail(buffer, count, overlap) if carry else []
        size = sum(count(t) for t, _ in buffer)
        fresh = False

    for sentence, page, section in _units(pages, count, limit - overlap):
        tokens = count(sentence)
        if section != current:
            flush(carry=False)
            current = section
        elif size + tokens > limit or size >= target:
            flush(carry=True)
        buffer.append((sentence, page))
        size += tokens
        fresh = True
    flush(carry=False)
    if any(c.section.lower() == "abstract" for c in chunks):
        # title, authors and affiliations would otherwise compete with the abstract
        chunks = [c for c in chunks if c.section != "Front matter"]
    return chunks
