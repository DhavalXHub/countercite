"""A fake arXiv serving small real PDFs."""

import httpx


def make_pdf(pages: list[list[str]]) -> bytes:
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    kids = []
    for lines in pages:
        escaped = (ln.replace("(", r"\(").replace(")", r"\)") for ln in lines)
        body = " T* ".join(f"({ln}) Tj" for ln in escaped)
        stream = f"BT /F1 10 Tf 14 TL 40 760 Td {body} ET"
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {len(objects)} 0 R >>"
        )
        kids.append(f"{len(objects)} 0 R")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out, offsets = bytearray(b"%PDF-1.4\n"), []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{obj}\nendobj\n".encode("latin-1")
    start = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode()
    )
    return bytes(out)


def filler(topic: str) -> list[str]:
    return [f"This section discusses {topic} in some detail, point number {i}." for i in range(8)]


PAPERS = {
    "1111.00001": (
        "Low Rank Adapters",
        [
            ["Abstract", *filler("fine tuning large models")],
            [
                "2 Method",
                "LoRA trains small low rank matrices and keeps the original weights frozen.",
                *filler("adapter rank"),
            ],
        ],
    ),
    "2222.00002": (
        "Pruning Networks",
        [
            ["Abstract", *filler("removing unimportant connections")],
            [
                "4 Results",
                "Magnitude pruning removes ninety percent of weights with little accuracy loss.",
                *filler("sparsity"),
            ],
        ],
    ),
    "3333.00003": ("Scanned Paper", [["x"]]),
}

# found by search but not yet in the library
EXTRA = {
    "4444.00004": (
        "Knowledge Distillation",
        [
            [
                "Abstract",
                "A small student model learns from a large teacher model.",
                *filler("teachers"),
            ]
        ],
    ),
}

ENTRY = """<entry><id>http://arxiv.org/abs/{id}v1</id><title>{title}</title>
<summary>About {title}.</summary><published>2023-05-01T00:00:00Z</published>
<author><name>Ada Example</name></author></entry>"""


def arxiv_client() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        every = PAPERS | EXTRA
        if request.url.host == "api.openalex.org":
            return httpx.Response(200, json={"results": []})
        if request.url.path == "/api/query":
            listed = request.url.params.get("id_list")
            ids = listed.split(",") if listed else ["4444.00004", "1111.00001", "2222.00002"]
            entries = "".join(ENTRY.format(id=i, title=every[i][0]) for i in ids)
            return httpx.Response(
                200, text=f'<feed xmlns="http://www.w3.org/2005/Atom">{entries}</feed>'
            )
        paper_id = request.url.path.removeprefix("/pdf/").removesuffix("v1")
        return httpx.Response(200, content=make_pdf(every[paper_id][1]))

    return httpx.Client(transport=httpx.MockTransport(handler))
