import json

import httpx
import pytest
from countercite.llm import (
    COOLDOWN,
    AllUnavailable,
    Fallback,
    Gemini,
    Groq,
    LLMResult,
    Unavailable,
    from_env,
    gemini_allowed,
)


def transport(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def sse(*events):
    return httpx.Response(200, text="".join(f"data: {e}\n\n" for e in events))


def drain(stream):
    deltas = []
    while True:
        try:
            deltas.append(next(stream))
        except StopIteration as stop:
            return deltas, stop.value


def test_gemini_sends_key_in_a_header_and_reads_text_and_usage():
    seen = {}

    def handler(request):
        seen["url"], seen["key"] = str(request.url), request.headers["x-goog-api-key"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "candidates": [{"content": {"parts": [{"text": "Hello [P1]."}]}}],
                "usageMetadata": {"promptTokenCount": 7, "candidatesTokenCount": 3},
            },
        )

    result = Gemini("k-123", "gemini-x", transport(handler)).generate("sys", "ask")
    assert (result.text, result.provider, result.input_tokens, result.output_tokens) == (
        "Hello [P1].", "gemini:gemini-x", 7, 3)  # fmt: skip
    assert seen["url"].endswith("/models/gemini-x:generateContent")
    assert "k-123" not in seen["url"] and seen["key"] == "k-123"
    assert seen["body"]["systemInstruction"]["parts"][0]["text"] == "sys"


def test_gemini_streams_pieces():
    def chunk(text, **extra):
        return json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}], **extra})

    client = transport(
        lambda _: sse(chunk("Hel"), chunk("lo", usageMetadata={"promptTokenCount": 2}))
    )
    deltas, result = drain(Gemini("k", "m", client).stream("s", "p"))
    assert deltas == ["Hel", "lo"]
    assert (result.text, result.input_tokens) == ("Hello", 2)


def test_groq_reads_text_usage_and_streams():
    def handler(request):
        assert request.headers["authorization"] == "Bearer g-1"
        if json.loads(request.content).get("stream"):
            return sse(
                json.dumps({"choices": [{"delta": {"content": "Hi"}}]}),
                json.dumps({"choices": [], "usage": {"prompt_tokens": 4, "completion_tokens": 1}}),
                "[DONE]",
            )
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Hi"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 1},
            },  # fmt: skip
        )

    groq = Groq("g-1", "model-y", transport(handler))
    assert groq.generate("s", "p").text == "Hi"
    deltas, result = drain(groq.stream("s", "p"))
    assert deltas == ["Hi"] and result.output_tokens == 1


@pytest.mark.parametrize("status", [429, 500, 503, 401])
def test_provider_errors_become_unavailable_without_leaking_details(status):
    groq = Groq("secret-key", "m", transport(lambda _: httpx.Response(status, text="secret-key")))
    with pytest.raises(Unavailable) as error:
        groq.generate("s", "p")
    assert "secret-key" not in str(error.value)


def test_backup_provider_takes_over_after_one_backoff():
    calls, waits = [], []

    def limited(_):
        calls.append("first")
        return httpx.Response(429)

    backup = transport(
        lambda _: httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})
    )
    llm = Fallback([Groq("a", "m", transport(limited)), Groq("b", "n", backup)], sleep=waits.append)
    assert llm.generate("s", "p").provider == "groq:n"
    assert calls == ["first", "first"] and len(waits) == 1
    deltas_llm = Fallback([Groq("a", "m", transport(limited))], sleep=waits.append)
    with pytest.raises(AllUnavailable):
        drain(deltas_llm.stream("s", "p"))


def test_no_providers_is_unavailable():
    with pytest.raises(AllUnavailable):
        Fallback([]).generate("s", "p")


@pytest.mark.parametrize(
    ("country", "allowed"),
    [
        ("IN", True),
        ("US", True),
        ("DE", False),
        ("fr", False),
        ("NO", False),
        ("CH", False),
        ("GB", False),
        ("", False),
        (None, False),
        ("XX", False),
    ],  # fmt: skip
)
def test_free_gemini_is_not_used_for_europe_or_unknown_places(country, allowed):
    assert gemini_allowed(country) is allowed


def test_a_lighter_gemini_model_is_the_last_resort(monkeypatch):
    for name, value in [("LLM_PROVIDER", "live"), ("GEMINI_API_KEY", "k"), ("GROQ_API_KEY", "k")]:
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    order = [(type(p).__name__, p.model) for p in from_env("IN").providers]
    assert order == [
        ("Groq", "openai/gpt-oss-120b"),
        ("Gemini", "gemini-3.8-flash"),
        ("Gemini", "gemini-3.5-flash-lite"),
    ]
    assert [type(p).__name__ for p in from_env("DE").providers] == ["Groq"]


class Counting:
    def __init__(self, model, fail=False):
        self.model, self.fail, self.calls = model, fail, 0

    def generate(self, system, prompt):
        self.calls += 1
        if self.fail:
            raise Unavailable("down")
        return LLMResult("ok", self.model, 1, 1)


def test_a_provider_that_failed_sits_out_for_a_while():
    clock, cooling = [1000.0], {}
    bad, good = Counting("bad", fail=True), Counting("good")

    def ask():
        chain = Fallback([bad, good], cooling=cooling, now=lambda: clock[0])
        return chain.generate("s", "p").provider

    assert [ask(), ask()] == ["good", "good"]
    assert bad.calls == 1
    clock[0] += COOLDOWN + 1
    ask()
    assert bad.calls == 2


def test_if_everything_is_sitting_out_it_is_tried_anyway():
    only = Counting("only")
    chain = Fallback([only], cooling={("Counting", "only"): 9e12})
    assert chain.generate("s", "p").provider == "only"
