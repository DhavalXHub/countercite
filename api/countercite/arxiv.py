"""arXiv metadata. Terms: one request every three seconds, one connection at a time."""

import re
import time
from dataclasses import dataclass
from datetime import date

import httpx
from defusedxml import ElementTree

from .fetch import FetchError

DELAY = 3.0
ATOM = "{http://www.w3.org/2005/Atom}"
ID = re.compile(r"abs/(\d{4}\.\d{4,5})v(\d+)$")
_last = 0.0


def wait_turn(delay: float) -> None:
    global _last
    time.sleep(max(0.0, _last + delay - time.monotonic()))
    _last = time.monotonic()


@dataclass
class Paper:
    arxiv_id: str
    version: int
    title: str
    authors: list[str]
    abstract: str
    published: date

    @property
    def pdf_url(self) -> str:
        return f"https://arxiv.org/pdf/{self.arxiv_id}v{self.version}"


def fetch_metadata(ids: list[str], client: httpx.Client, delay: float = DELAY) -> list[Paper]:
    wait_turn(delay)
    try:
        response = client.get(
            "https://export.arxiv.org/api/query",
            params={"id_list": ",".join(ids), "max_results": len(ids)},
        )
        response.raise_for_status()
    except httpx.HTTPError as error:
        raise FetchError(f"arXiv metadata failed: {type(error).__name__}") from error

    def text(entry, tag):
        return " ".join((entry.findtext(f"{ATOM}{tag}") or "").split())

    papers = []
    for entry in ElementTree.fromstring(response.text).findall(f"{ATOM}entry"):
        if match := ID.search(text(entry, "id")):
            papers.append(
                Paper(
                    arxiv_id=match.group(1),
                    version=int(match.group(2)),
                    title=text(entry, "title"),
                    authors=[text(a, "name") for a in entry.findall(f"{ATOM}author")],
                    abstract=text(entry, "summary"),
                    published=date.fromisoformat(text(entry, "published")[:10]),
                )
            )
    return papers
