"""RAG pipeline with permission filtering."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

from core.llm import LLMResponse
from enterprise_kb.kb import KB, search_with_auth


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


@dataclass
class AuthRAGAnswer:
    question: str
    user_id: str
    answer: str
    citations: list[dict] = field(default_factory=list)
    hits: list[dict] = field(default_factory=list)
    retrieval_s: float = 0.0
    total_s: float = 0.0
    llm: LLMResponse | None = None


SYSTEM_PROMPT = """You answer questions using ONLY the numbered excerpts provided.
Rules:
- Every sentence in your answer must end with the excerpt number, e.g. [2].
- Use only information stated in the excerpts. Do not use outside knowledge.
- If the excerpts do not contain the answer, reply with exactly: {refusal}
- Answer in {language}. Be concise: at most 4 sentences."""

REFUSAL = {"sv": "Jag vet inte", "en": "I don't know"}
LANGUAGE_NAME = {"sv": "Swedish", "en": "English"}


class AuthRAGPipeline:
    def __init__(self, kb: KB, llm: ChatModel, auth_groups: frozenset[str], k: int = 5):
        self.kb = kb
        self.llm = llm
        self.auth_groups = auth_groups
        self.k = k

    def ask(self, question: str, user_id: str) -> AuthRAGAnswer:
        start = time.perf_counter()

        # Detect language
        import re as _re

        words = set(_re.findall(r"\w+", question.lower()))
        sv = len(
            words
            & {
                "och",
                "att",
                "det",
                "som",
                "är",
                "vad",
                "hur",
                "vilka",
                "vilken",
                "för",
                "när",
                "jag",
                "du",
            }
        )
        sv += 2 if _re.search(r"[åäö]", question.lower()) else 0
        en = len(
            words
            & {
                "the",
                "and",
                "what",
                "how",
                "which",
                "is",
                "are",
                "of",
                "does",
                "who",
                "when",
                "i",
                "you",
            }
        )
        language = "en" if en > sv else "sv"

        # Search with permission filtering
        t0 = time.perf_counter()
        hits = search_with_auth(self.kb.index, None, self.auth_groups, question, k=self.k)
        retrieval_s = time.perf_counter() - t0

        # Build prompt
        parts = ["Excerpts:"]
        for n, h in enumerate(hits, start=1):
            parts.append(f"[{n}] (sida {h.page})\n{h.text}")
        parts.append(f"Question: {question}")
        prompt = "\n\n".join(parts)

        system = SYSTEM_PROMPT.format(refusal=REFUSAL[language], language=LANGUAGE_NAME[language])

        response = self.llm.chat(
            [{"role": "user", "content": prompt}],
            system=system,
            temperature=0.0,
            max_tokens=400,
            tag="enterprise_rag",
        )

        answer_text = response.text.strip()

        # Check citations
        import re as _re2

        valid_nums: list[int] = []
        for m in _re2.finditer(r"\[(\d+(?:\s*,\s*\d+)*)\]", answer_text):
            nums = [int(x) for x in _re2.split(r"\s*,\s*", m.group(1))]
            ok = [n for n in nums if 1 <= n <= len(hits)]
            valid_nums.extend(n for n in ok if n not in valid_nums)

        citations = [
            {
                "n": n,
                "source": hits[n - 1].source,
                "page": hits[n - 1].page,
                "text": hits[n - 1].text[:200],
            }
            for n in valid_nums
        ]

        return AuthRAGAnswer(
            question=question,
            user_id=user_id,
            answer=answer_text,
            citations=citations,
            hits=[
                {"source": h.source, "page": h.page, "score": h.score, "text": h.text} for h in hits
            ],
            retrieval_s=retrieval_s,
            total_s=time.perf_counter() - start,
            llm=response,
        )
