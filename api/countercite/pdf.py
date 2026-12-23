"""Text per page. pypdfium2 only reads text; it never runs embedded scripts."""

import time

import pypdfium2 as pdfium

MAX_PAGES = 80
MAX_SECONDS = 60


def extract_pages(data: bytes) -> list[str]:
    deadline = time.monotonic() + MAX_SECONDS
    document = pdfium.PdfDocument(data)
    try:
        if len(document) > MAX_PAGES:
            raise ValueError(f"more than {MAX_PAGES} pages")
        pages = []
        for page in document:
            if time.monotonic() > deadline:
                raise ValueError("parsing took too long")
            pages.append(page.get_textpage().get_text_range())
        return pages
    finally:
        document.close()
