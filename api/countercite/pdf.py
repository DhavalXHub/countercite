"""Text per page. pypdfium2 only reads text; it never runs embedded scripts."""

import time

import pypdfium2 as pdfium

MAX_PAGES = 80
MAX_SECONDS = 60


def extract_pages(data: bytes, max_pages: int = MAX_PAGES) -> list[str]:
    deadline = time.monotonic() + MAX_SECONDS
    document = pdfium.PdfDocument(data)
    try:
        if len(document) > max_pages:
            raise ValueError(f"more than {max_pages} pages")
        pages = []
        for page in document:
            if time.monotonic() > deadline:
                raise ValueError("parsing took too long")
            pages.append(page.get_textpage().get_text_range())
        return pages
    finally:
        document.close()
