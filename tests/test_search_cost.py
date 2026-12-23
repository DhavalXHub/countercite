import numpy as np
from countercite import search


def test_search_gives_the_models_little_to_read(monkeypatch):
    """The hosted function has one CPU: long abstracts made search take 20 seconds."""
    seen = {}

    def embed(texts, **kwargs):
        if not kwargs.get("query"):
            seen["embed"] = max(map(len, texts))
        return np.ones((len(texts), 1))

    def rerank(query, passages):
        seen["rerank"] = len(passages)
        return [0.0] * len(passages)

    items = [search._item(title=f"Paper {n}", abstract="word " * 1000) for n in range(40)]
    monkeypatch.setattr(search.models, "embed", embed)
    monkeypatch.setattr(search.models, "rerank", rerank)
    monkeypatch.setattr(search, "_from_library", lambda *a: items)
    monkeypatch.setattr(search, "_from_arxiv", lambda *a: [])
    monkeypatch.setattr(search, "_from_openalex", lambda *a: [])

    found = search.candidates(None, "query", None, None, 0)

    assert len(found["items"]) == 40
    assert seen == {"embed": search.MODEL_CHARS, "rerank": search.PER_PAGE}
