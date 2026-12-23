"""The model may only cite passage IDs it was given; everything else is removed here."""

import re
from dataclasses import dataclass

MARKER = re.compile(r"\s*\[\s*(P\d+(?:\s*[,;]\s*P\d+)*)\s*\]")


@dataclass
class Checked:
    text: str
    cited: list[str]
    unknown: list[str]
    uncited_sentences: list[str]


def check_citations(answer: str, allowed: set[str]) -> Checked:
    cited: dict[str, None] = {}
    unknown: dict[str, None] = {}

    def rewrite(match: re.Match) -> str:
        kept = []
        for pid in re.findall(r"P\d+", match.group(1)):
            (cited if pid in allowed else unknown)[pid] = None
            if pid in allowed:
                kept.append(pid)
        return "".join(f" [{p}]" if i == 0 else f"[{p}]" for i, p in enumerate(kept))

    text = MARKER.sub(rewrite, answer).strip()
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)
    uncited = [s for s in sentences if s and not MARKER.search(s)]
    return Checked(text, list(cited), list(unknown), uncited)
