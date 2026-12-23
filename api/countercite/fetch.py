"""Download PDFs from allowlisted hosts only. Nothing is written to the repo or rehosted."""

import time

import httpx

ALLOWED_HOSTS = {"arxiv.org", "export.arxiv.org"}
MAX_BYTES = 20_000_000
MAX_SECONDS = 60


class FetchError(Exception):
    pass


def _check(url: httpx.URL) -> None:
    # An exact host allowlist, checked on every hop, also keeps out private addresses.
    if (
        url.scheme != "https"
        or url.host not in ALLOWED_HOSTS
        or url.port not in (None, 443)
        or url.userinfo
    ):
        raise FetchError(f"URL not allowed: {url.scheme}://{url.host}")


def fetch_pdf(url: str, *, client: httpx.Client | None = None, max_bytes: int = MAX_BYTES) -> bytes:
    own = client is None
    client = client or httpx.Client(timeout=30, headers={"user-agent": "countercite/0.1"})
    deadline = time.monotonic() + MAX_SECONDS
    try:
        target = httpx.URL(url)
        for _ in range(4):
            _check(target)
            with client.stream("GET", target, follow_redirects=False) as response:
                if response.is_redirect:
                    target = target.join(response.headers["location"])
                    continue
                response.raise_for_status()
                data = bytearray()
                for block in response.iter_bytes():
                    data += block
                    if len(data) > max_bytes:
                        raise FetchError("file too large")
                    if time.monotonic() > deadline:
                        raise FetchError("download too slow")
            if not data.startswith(b"%PDF-"):
                raise FetchError("not a PDF")
            return bytes(data)
        raise FetchError("too many redirects")
    except httpx.HTTPError as error:
        raise FetchError(f"download failed: {type(error).__name__}") from error
    finally:
        if own:
            client.close()
