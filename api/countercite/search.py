"""Paper search: the library by meaning, plus arXiv and OpenAlex, reranked by meaning."""

import logging
import os
import re

import httpx
from defusedxml import ElementTree

from . import arxiv, models
from .pipeline import pdf_url

log = logging.getLogger("countercite")
ATOM = arxiv.ATOM
PER_PAGE = 15
MODEL_CHARS = 400  # of each title and abstract; more made search take 20 s on the one-CPU host
ARXIV_ID = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", re.I)


def _item(**values) -> dict:
    base: dict = {"arxiv_id": None, "paper_id": None, "title": "", "authors": [], "year": None,
            "abstract": "", "source": "", "topics": [], "pdf_url": None, "url": None}  # fmt: skip
    return base | values


def parse_arxiv(xml: str) -> list[dict]:
    def text(entry, tag):
        return " ".join((entry.findtext(f"{ATOM}{tag}") or "").split())

    items = []
    for entry in ElementTree.fromstring(xml).findall(f"{ATOM}entry"):
        if match := arxiv.ID.search(text(entry, "id")):
            paper_id, version = match.groups()
            items.append(
                _item(
                    arxiv_id=paper_id,
                    title=text(entry, "title"),
                    authors=[text(a, "name") for a in entry.findall(f"{ATOM}author")],
                    year=int(text(entry, "published")[:4]),
                    abstract=text(entry, "summary"),
                    source="arXiv",
                    topics=[c.get("term") for c in entry.findall(f"{ATOM}category")],
                    pdf_url=f"https://arxiv.org/pdf/{paper_id}v{version}",
                    url=f"https://arxiv.org/abs/{paper_id}v{version}",
                )
            )
    return items


def _https(url) -> str | None:
    return url if isinstance(url, str) and url.startswith("https://") else None


def openalex_item(work: dict) -> dict:
    index = work.get("abstract_inverted_index") or {}
    words = sorted((position, word) for word, places in index.items() for position in places)
    location = work.get("best_oa_location") or {}
    links = " ".join(str(location.get(k)) for k in ("landing_page_url", "pdf_url"))
    links += " " + str(work.get("doi"))
    match = ARXIV_ID.search(links)
    return _item(
        arxiv_id=match.group(1) if match else None,
        title=" ".join((work.get("title") or "").split()),
        authors=[a.get("author", {}).get("display_name", "") for a in work.get("authorships", [])],
        year=work.get("publication_year"),
        abstract=" ".join(word for _, word in words),
        source="OpenAlex",
        topics=[(work.get("primary_topic") or {}).get("display_name") or ""],
        pdf_url=_https(location.get("pdf_url")),
        url=_https(work.get("doi")) or _https(location.get("landing_page_url")),
    )


def matches(item, *, year_from=None, year_to=None, author=None, topic=None) -> bool:
    year = item["year"] or 0
    if (year_from and year < year_from) or (year_to and year > year_to):
        return False
    if author and not any(author.lower() in a.lower() for a in item["authors"]):
        return False
    return not topic or any(topic.lower() == t.lower() for t in item["topics"])


def _from_arxiv(query: str, client: httpx.Client, delay: float) -> list[dict]:
    words = re.findall(r"[A-Za-z0-9-]{3,}", query)[:8]
    if not words:
        return []
    arxiv.wait_turn(delay)
    response = client.get(
        "https://export.arxiv.org/api/query",
        params={
            "search_query": " OR ".join(f"all:{w}" for w in words),
            "sortBy": "relevance",
            "max_results": 25,
        },  # fmt: skip
    )
    response.raise_for_status()
    return parse_arxiv(response.text)


def _from_openalex(query: str, client: httpx.Client) -> list[dict]:
    params = {"search": query, "per-page": "25"}
    if key := os.environ.get("OPENALEX_API_KEY"):
        params["api_key"] = key
    response = client.get("https://api.openalex.org/works", params=params)
    response.raise_for_status()
    return [openalex_item(w) for w in response.json().get("results", []) if w.get("title")]


def _from_library(conn, query: str, viewer) -> list[dict]:
    vector = models.embed([query], query=True)[0]
    rows = conn.execute(
        """select p.id, p.arxiv_id, p.version, p.title, p.authors, p.published, p.abstract
           from papers p join chunks c on c.paper_id = p.id
           where p.status = 'ready' and (p.owner_id is null or p.owner_id = %s)
           group by p.id order by min(c.embedding <=> %s) limit 20""",
        [viewer, vector],
    ).fetchall()
    return [
        _item(
            paper_id=pid,
            arxiv_id=aid,
            title=title,
            authors=authors,
            year=published.year,
            abstract=abstract,
            source="Library",
            pdf_url=pdf_url(aid, version) or None,
            url=None if aid.startswith("upload-") else f"https://arxiv.org/abs/{aid}v{version}",
        )  # fmt: skip
        for pid, aid, version, title, authors, published, abstract in rows
    ]


def candidates(conn, query: str, viewer, client: httpx.Client, delay: float) -> dict:
    """All matches, best first by meaning. A source that fails is named, not fatal."""
    found, failed = _from_library(conn, query, viewer), []
    for name, fetch in [("arXiv", lambda: _from_arxiv(query, client, delay)),
                        ("OpenAlex", lambda: _from_openalex(query, client))]:  # fmt: skip
        try:
            found += fetch()
        except Exception as error:
            log.warning("%s search failed: %s", name, type(error).__name__)
            failed.append(name)

    unique: dict = {}
    for item in found:  # library entries come first, so they win over duplicates
        key = item["arxiv_id"] or re.sub(r"\W", "", item["title"].lower())
        unique.setdefault(key, item)
    items = list(unique.values())
    if items:
        texts = [f"{i['title']}. {i['abstract']}"[:MODEL_CHARS] for i in items]
        similarity = models.embed(texts) @ models.embed([query], query=True)[0]
        order = sorted(range(len(items)), key=lambda n: -similarity[n])
        head = order[:PER_PAGE]
        scores = dict(zip(head, models.rerank(query, [texts[n] for n in head]), strict=True))
        order = sorted(head, key=lambda n: -scores[n]) + order[PER_PAGE:]
        items = [items[n] for n in order]
    return {"items": items, "failed_sources": failed}


CAPTION = re.compile(r"\b(Table|Figure|Fig\.)\s?(\d{1,2})[:.]\s+(?=[A-Z])(.{10,300}?\.)(?=\s|$)")
MENTION = re.compile(r"\b(in|see|of|the|and|to)\s*$", re.I)


def find_captions(text: str) -> list[dict]:
    """Figure and table captions in extracted text; "as shown in Figure 3." is not one."""
    found = []
    for match in CAPTION.finditer(text):
        if not MENTION.search(text[: match.start()][-8:]):
            kind = "Table" if match.group(1) == "Table" else "Figure"
            found.append({"kind": kind, "number": int(match.group(2)), "text": match.group(3)})
    return found


def captions(conn, query: str, viewer) -> list[dict]:
    """Captions that match the words, most relevant first. Tables and charts are not read."""
    rows = conn.execute(
        r"""with q as (select replace(plainto_tsquery('english', %s)::text, '&', '|')::tsquery as q)
           select p.title, p.arxiv_id, p.version, c.page_start, c.text
           from chunks c join papers p on p.id = c.paper_id, q
           where c.search @@ q.q and c.text ~ '(Table|Figure|Fig\.) ?[0-9]+[:.]'
             and p.status = 'ready' and (p.owner_id is null or p.owner_id = %s)
           order by ts_rank_cd(c.search, q.q) desc, c.id limit 40""",
        [query, viewer],
    ).fetchall()
    found: dict[tuple, dict] = {}
    for title, arxiv_id, version, page, text in rows:
        for caption in find_captions(text):
            label = f"{caption['kind']} {caption['number']}"
            found.setdefault(
                (arxiv_id, label),
                {"title": title, "label": label, "text": caption["text"], "page": page,
                 "url": pdf_url(arxiv_id, version, page)},
            )  # fmt: skip
    items = list(found.values())
    scores = models.rerank(query, [c["text"] for c in items])
    ranked = sorted(zip(scores, range(len(items)), strict=True), reverse=True)
    return [items[i] for _, i in ranked[:10]]
