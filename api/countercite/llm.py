"""One small interface for every provider: generate() and stream().

stream() yields text pieces and returns the final LLMResult (use `yield from`).
Keys go in headers, never in URLs, and provider error bodies are never passed on.
"""

import json
import logging
import os
import re
import time
from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Protocol

import httpx

log = logging.getLogger("countercite")
Stream = Generator[str, None, "LLMResult"]
MAX_OUTPUT_TOKENS = 1200
TIMEOUT = 20  # a stalled provider must not hold the visitor while another could answer
COOLDOWN = 90  # seconds a provider sits out after failing
COOLING: dict[tuple, float] = {}  # shared by the requests one server instance handles


@dataclass
class LLMResult:
    text: str
    provider: str
    input_tokens: int
    output_tokens: int


class Unavailable(Exception):
    def __init__(self, reason: str, *, rate_limited: bool = False):
        super().__init__(reason)
        self.rate_limited = rate_limited


class AllUnavailable(Unavailable):
    pass


class LLM(Protocol):
    def generate(self, system: str, prompt: str) -> LLMResult: ...

    def stream(self, system: str, prompt: str) -> Stream: ...


def _check(response: httpx.Response) -> None:
    if response.status_code != 200:
        raise Unavailable(f"HTTP {response.status_code}", rate_limited=response.status_code == 429)


@contextmanager
def _guard():
    try:
        yield
    except httpx.HTTPError as error:
        raise Unavailable(type(error).__name__) from None
    except (KeyError, IndexError, TypeError, ValueError):
        raise Unavailable("unexpected response") from None


def _events(response: httpx.Response) -> Iterator[dict]:
    for line in response.iter_lines():
        if line.startswith("data: ") and line != "data: [DONE]":
            yield json.loads(line[6:])


class Gemini:
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:{}"

    def __init__(self, key: str, model: str, client: httpx.Client | None = None):
        self.model = model
        self.headers = {"x-goog-api-key": key}
        self.client = client or httpx.Client(timeout=TIMEOUT)

    def _body(self, system: str, prompt: str) -> dict:
        return {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS},
        }

    @staticmethod
    def _text(data: dict) -> str:
        candidates = data.get("candidates") or [{}]
        parts = candidates[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))

    def _result(self, text: str, usage: dict) -> LLMResult:
        if not text:
            raise Unavailable("empty response")
        return LLMResult(text, f"gemini:{self.model}", usage.get("promptTokenCount", 0),
                         usage.get("candidatesTokenCount", 0))  # fmt: skip

    def generate(self, system: str, prompt: str) -> LLMResult:
        with _guard():
            response = self.client.post(
                self.URL.format(self.model, "generateContent"),
                headers=self.headers,
                json=self._body(system, prompt),
            )
            _check(response)
            data = response.json()
            return self._result(self._text(data), data.get("usageMetadata", {}))

    def stream(self, system: str, prompt: str) -> Stream:
        with _guard():
            url = self.URL.format(self.model, "streamGenerateContent") + "?alt=sse"
            with self.client.stream(
                "POST", url, headers=self.headers, json=self._body(system, prompt)
            ) as response:
                _check(response)
                text = ""
                usage: dict = {}
                for event in _events(response):
                    usage = event.get("usageMetadata", usage)
                    if piece := self._text(event):
                        text += piece
                        yield piece
            return self._result(text, usage)


class Groq:
    URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, key: str, model: str, client: httpx.Client | None = None):
        self.model = model
        self.headers = {"authorization": f"Bearer {key}"}
        self.client = client or httpx.Client(timeout=TIMEOUT)

    def _body(self, system: str, prompt: str, **extra) -> dict:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        return {"model": self.model, "messages": messages,
                "max_completion_tokens": MAX_OUTPUT_TOKENS, **extra}  # fmt: skip

    def _result(self, text: str, usage: dict) -> LLMResult:
        if not text:
            raise Unavailable("empty response")
        return LLMResult(text, f"groq:{self.model}", usage.get("prompt_tokens", 0),
                         usage.get("completion_tokens", 0))  # fmt: skip

    def generate(self, system: str, prompt: str) -> LLMResult:
        with _guard():
            response = self.client.post(
                self.URL, headers=self.headers, json=self._body(system, prompt)
            )
            _check(response)
            data = response.json()
            return self._result(data["choices"][0]["message"]["content"], data.get("usage", {}))

    def stream(self, system: str, prompt: str) -> Stream:
        body = self._body(system, prompt, stream=True, stream_options={"include_usage": True})
        with _guard():
            with self.client.stream("POST", self.URL, headers=self.headers, json=body) as response:
                _check(response)
                text = ""
                usage: dict = {}
                for event in _events(response):
                    usage = event.get("usage") or usage
                    choices = event.get("choices") or [{}]
                    if piece := choices[0].get("delta", {}).get("content"):
                        text += piece
                        yield piece
            return self._result(text, usage)


class Fallback:
    """Try each provider in order. A rate limit gets one short backoff first."""

    BACKOFF = 2.0

    def __init__(
        self,
        providers: list,
        sleep: Callable[[float], None] = time.sleep,
        cooling: dict | None = None,
        now: Callable[[], float] = time.monotonic,
    ):
        self.providers, self.sleep, self.now = providers, sleep, now
        self.cooling = {} if cooling is None else cooling

    @staticmethod
    def _name(provider) -> tuple:
        return type(provider).__name__, getattr(provider, "model", "")

    def _attempts(self):
        rested = [p for p in self.providers if self.cooling.get(self._name(p), 0) <= self.now()]
        for provider in rested or self.providers:
            yield provider, False
            yield provider, True

    def _failed(self, provider, error: Unavailable, retry: bool):
        """Returns the provider to skip. A first rate limit still gets its one retry."""
        log.warning("%s unavailable: %s", type(provider).__name__, error)
        if retry or not error.rate_limited:
            self.cooling[self._name(provider)] = self.now() + COOLDOWN
        return None if error.rate_limited else provider

    def generate(self, system: str, prompt: str) -> LLMResult:
        skip = None
        for provider, retry in self._attempts():
            if provider is skip:
                continue
            if retry:
                self.sleep(self.BACKOFF)
            try:
                return provider.generate(system, prompt)
            except Unavailable as error:
                skip = self._failed(provider, error, retry)
        raise AllUnavailable("no provider could answer")

    def stream(self, system: str, prompt: str) -> Stream:
        skip = None
        for provider, retry in self._attempts():
            if provider is skip:
                continue
            if retry:
                self.sleep(self.BACKOFF)
            started = False
            try:
                inner = provider.stream(system, prompt)
                while True:
                    try:
                        piece = next(inner)
                    except StopIteration as stop:
                        return stop.value
                    started = True
                    yield piece
            except Unavailable as error:
                skip = self._failed(provider, error, retry)
                if started:  # part of an answer is already on screen; do not splice another in
                    break
        raise AllUnavailable("no provider could answer")


class MockLLM:
    """Quotes the first sentence of the two best passages. For tests and local work."""

    def generate(self, system: str, prompt: str) -> LLMResult:
        passages = re.findall(r'<passage id="(P\d+)"[^>]*>\n(.*?)\n</passage>', prompt, re.S)
        if "Reply with JSON only" in system:
            return self._json(system, prompt, passages)
        if not passages:  # rewrite and split tasks: hand the question back unchanged
            answer = prompt.rsplit("Question: ", 1)[-1]
        else:
            answer = " ".join(
                f"{re.split(r'(?<=[.!?]) ', text)[0].rstrip('.!?')} [{pid}]."
                for pid, text in passages[:2]
            )
        return LLMResult(answer, "mock", len(prompt.split()), len(answer.split()))

    def _json(self, system: str, prompt: str, passages: list) -> LLMResult:
        """Placeholder structure built from the passages themselves, for tests and UI work."""

        def first(text: str) -> str:
            return re.split(r"(?<=[.!?]) ", text)[0][:200]

        reply: dict
        if '"gaps"' in system:
            items = [{"text": first(text), "cites": [pid]} for pid, text in passages[:3]]
            return LLMResult(json.dumps({"gaps": items}), "mock", len(prompt.split()), 0)
        if '"pairs"' in system:
            papers: dict[str, tuple] = {}
            tagged = r'<passage id="(P\d+)" paper="([^"]*)"[^>]*>\n(.*?)\n</passage>'
            for pid, paper, text in re.findall(tagged, prompt, re.S):
                papers.setdefault(paper, (pid, first(text)))
            (a, claim_a), (b, claim_b) = (list(papers.values()) * 2)[:2]
            pair = {"claim_a": claim_a, "cite_a": a, "claim_b": claim_b, "cite_b": b}
            reply = {"pairs": [pair | {"label": "unclear"}]}
        else:
            names = ["problem", "method", "datasets", "metrics", "results", "limitations"]
            reply = {
                n: {"text": first(text), "cites": [pid]}
                for n, (pid, text) in zip(names, passages, strict=False)
            }
        return LLMResult(json.dumps(reply), "mock", len(prompt.split()), 1)

    def stream(self, system: str, prompt: str) -> Stream:
        result = self.generate(system, prompt)
        yield from re.findall(r"\S+\s*", result.text)
        return result


# EU, the rest of the EEA, Switzerland and the UK: Gemini's terms allow paid services only.
PAID_ONLY = set(
    "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE "
    "IS LI NO CH GB".split()
)


def gemini_allowed(country: str | None) -> bool:
    code = (country or "").upper()
    return len(code) == 2 and code.isalpha() and code != "XX" and code not in PAID_ONLY


def from_env(country: str | None) -> LLM:
    """The providers allowed for a visitor from `country`, in order of preference."""
    if os.environ.get("LLM_PROVIDER", "mock") == "mock":
        return MockLLM()
    providers: list = []
    europe_ok = gemini_allowed(country)
    gemini = os.environ.get("GEMINI_API_KEY") if europe_ok else None
    # Groq first: it answers in about a second, and its free tier does not train on the content
    if key := os.environ.get("GROQ_API_KEY"):
        providers.append(Groq(key, os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")))
    if gemini:
        providers.append(Gemini(gemini, os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")))
        # the main free model is often overloaded; the light one usually still answers
        light = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
        providers.append(Gemini(gemini, light))
    return Fallback(providers, cooling=COOLING)
