import httpx
import pytest
from countercite.fetch import FetchError, fetch_pdf


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def pdf(_):
    return httpx.Response(200, content=b"%PDF-1.7 data")


@pytest.mark.parametrize(
    "url",
    [
        "http://arxiv.org/pdf/1",
        "https://evil.example/pdf/1",
        "https://arxiv.org.evil.example/pdf/1",
        "https://127.0.0.1/pdf/1",
        "https://user@arxiv.org/pdf/1",
        "https://arxiv.org:8443/pdf/1",
        "file:///etc/passwd",
    ],
)
def test_only_allowlisted_https_hosts(url):
    with pytest.raises(FetchError):
        fetch_pdf(url, client=client(pdf))


def test_redirect_to_another_host_is_refused():
    def handler(_):
        return httpx.Response(302, headers={"location": "https://169.254.169.254/latest"})

    with pytest.raises(FetchError):
        fetch_pdf("https://arxiv.org/pdf/1", client=client(handler))


def test_rejects_non_pdf_and_oversized_files():
    with pytest.raises(FetchError, match="not a PDF"):
        fetch_pdf(
            "https://arxiv.org/pdf/1",
            client=client(lambda _: httpx.Response(200, content=b"<html>")),
        )
    with pytest.raises(FetchError, match="too large"):
        fetch_pdf("https://arxiv.org/pdf/1", client=client(pdf), max_bytes=4)


def test_returns_pdf_bytes():
    assert fetch_pdf("https://arxiv.org/pdf/1", client=client(pdf)).startswith(b"%PDF-")
