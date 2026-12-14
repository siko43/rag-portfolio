"""Question -> retrieved excerpts -> grounded answer with verified citations.

Three gates make sure an answer is either cited or a refusal:
  1. score gate: if the best excerpt is below `min_score`, refuse without calling the LLM;
  2. prompt: the model may only use the numbered excerpts and must say the refusal phrase otherwise;
  3. citation check: every [n] must point at an excerpt we actually sent. Invalid ones are removed,
     and an answer left without a valid citation becomes a refusal.
File and page always come from the excerpt metadata, never from the model's text.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Protocol

from core.llm import LLMResponse
from doc_qa.index import Hit

REFUSAL = {"sv": "Jag vet inte", "en": "I don't know"}
LANGUAGE_NAME = {"sv": "Swedish", "en": "English"}

SYSTEM_PROMPT = """You answer questions about documents using ONLY the numbered excerpts provided.
Rules:
- Every sentence in your answer must end with the number of the excerpt it is based on, e.g. [2].
- Use only information that is stated in the excerpts. Do not use outside knowledge.
- If the excerpts do not contain the answer, reply with exactly: {refusal}
- Answer in {language}. Be concise: at most 4 sentences."""

_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_SV_WORDS = {"och", "att", "det", "som", "är", "vad", "hur", "vilka", "vilken", "för", "när"}
_EN_WORDS = {"the", "and", "what", "how", "which", "is", "are", "of", "does", "who", "when"}


class Retriever(Protocol):
    def search(self, query: str, k: int = 5) -> list[Hit]: ...


class ChatModel(Protocol):
    def chat(
        self, messages, system=None, temperature=0.0, max_tokens=512, tag=""
    ) -> LLMResponse: ...


@dataclass(frozen=True)
class Citation:
    n: int
    source: str
    page: int


@dataclass
class Answer:
    question: str
    language: str
    text: str
    refused: bool
    refusal_reason: str | None  # "low_score" | "model_refused" | "no_valid_citation" | None
    citations: list[Citation] = field(default_factory=list)
    hits: list[Hit] = field(default_factory=list)
    top_score: float | None = None
    retrieval_s: float = 0.0
    total_s: float = 0.0
    llm: LLMResponse | None = None


def detect_language(text: str) -> str:
    """'sv' or 'en' from common function words and Swedish letters. Defaults to Swedish."""
    words = set(re.findall(r"\w+", text.lower()))
    sv = len(words & _SV_WORDS) + (2 if re.search(r"[åäö]", text.lower()) else 0)
    en = len(words & _EN_WORDS)
    return "en" if en > sv else "sv"


def build_prompt(question: str, hits: list[Hit]) -> str:
    parts = ["Excerpts:"]
    for n, h in enumerate(hits, start=1):
        parts.append(f"[{n}] ({h.source}, page {h.page})\n{h.text}")
    parts.append(f"Question: {question}")
    return "\n\n".join(parts)


def is_refusal(text: str) -> bool:
    normalised = text.strip().strip(".!\"' ").lower()
    return any(normalised.startswith(r.lower()) for r in REFUSAL.values())


def check_citations(text: str, n_hits: int) -> tuple[str, list[int]]:
    """Drop citations outside 1..n_hits. Returns (clean_text, valid numbers in order)."""
    valid: list[int] = []

    def keep_valid(match: re.Match) -> str:
        nums = [int(x) for x in re.split(r"\s*,\s*", match.group(1))]
        ok = [n for n in nums if 1 <= n <= n_hits]
        for n in ok:
            if n not in valid:
                valid.append(n)
        return f"[{', '.join(map(str, ok))}]" if ok else ""

    clean = _CITATION.sub(keep_valid, text)
    return re.sub(r"\s+([.,;:])", r"\1", clean).strip(), valid


class QAPipeline:
    def __init__(self, retriever: Retriever, llm: ChatModel, k: int = 5, min_score: float = 0.8):
        self.retriever, self.llm, self.k, self.min_score = retriever, llm, k, min_score

    def ask(self, question: str) -> Answer:
        start = time.perf_counter()
        lang = detect_language(question)
        hits = self.retriever.search(question, k=self.k)
        retrieval_s = time.perf_counter() - start
        top = hits[0].score if hits else None

        def refuse(reason: str, llm: LLMResponse | None = None) -> Answer:
            return Answer(
                question, lang, REFUSAL[lang], True, reason, [], hits, top,
                retrieval_s, time.perf_counter() - start, llm,
            )  # fmt: skip

        # Gate 1: weak evidence -> no LLM call at all.
        if top is None or top < self.min_score:
            return refuse("low_score")

        # Gate 2: grounded prompt.
        system = SYSTEM_PROMPT.format(refusal=REFUSAL[lang], language=LANGUAGE_NAME[lang])
        response = self.llm.chat(
            [{"role": "user", "content": build_prompt(question, hits)}],
            system=system,
            temperature=0.0,
            max_tokens=400,
            tag="qa",
        )
        if is_refusal(response.text):
            return refuse("model_refused", response)

        # Gate 3: citations must point at excerpts we sent.
        text, numbers = check_citations(response.text, len(hits))
        if not numbers:
            return refuse("no_valid_citation", response)

        citations = [Citation(n, hits[n - 1].source, hits[n - 1].page) for n in numbers]
        return Answer(
            question, lang, text, False, None, citations, hits, top,
            retrieval_s, time.perf_counter() - start, response,
        )  # fmt: skip
