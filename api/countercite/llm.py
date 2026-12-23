"""One small interface for every provider. Only the mock exists until keys are needed."""

import re
from dataclasses import dataclass
from typing import Protocol


@dataclass
class LLMResult:
    text: str
    provider: str
    input_tokens: int
    output_tokens: int


class LLM(Protocol):
    def generate(self, system: str, prompt: str) -> LLMResult: ...


class MockLLM:
    """Quotes the first sentence of the two best passages. For tests and local work."""

    def generate(self, system: str, prompt: str) -> LLMResult:
        passages = re.findall(r'<passage id="(P\d+)"[^>]*>\n(.*?)\n</passage>', prompt, re.S)
        if not passages:  # rewrite and split tasks: hand the question back unchanged
            question = prompt.rsplit("Question: ", 1)[-1]
            return LLMResult(question, "mock", len(prompt.split()), len(question.split()))
        sentences = [
            f"{re.split(r'(?<=[.!?]) ', text)[0].rstrip('.!?')} [{pid}]."
            for pid, text in passages[:2]
        ]
        answer = " ".join(sentences)
        return LLMResult(answer, "mock", len(prompt.split()), len(answer.split()))
