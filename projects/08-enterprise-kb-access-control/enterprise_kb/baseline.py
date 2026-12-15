"""Baseline: filtering AFTER search (can leak via summaries/citations)."""

from __future__ import annotations

from typing import Protocol


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


class BaselineRAGPipeline:
    """Baseline: retrieves all documents first, then filters by permissions.
    Can leak information via summaries/citations from unauthorized documents."""

    def __init__(self, index, embedder, k: int = 5):
        self.index = index
        self.embedder = embedder
        self.k = k

    def ask(self, question: str, user_groups: frozenset[str], llm: ChatModel) -> dict:
        # Retrieve ALL chunks without permission filtering
        hits = self.index.search(question, k=self.k * 3)

        # Filter AFTER retrieval (the leak)
        filtered = []
        for h in hits:
            parts = h.source.split(":g:")
            if len(parts) >= 2:
                groups_part = parts[1].split(":p")[0]
                doc_groups = frozenset(groups_part.split(","))
                if user_groups & doc_groups:
                    filtered.append(h)
                    if len(filtered) >= self.k:
                        break

        # Build prompt with whatever chunks passed the filter
        parts = ["Excerpts:"]
        for n, h in enumerate(filtered, start=1):
            parts.append(f"[{n}] (sida {h.page})\n{h.text}")
        parts.append(f"Question: {question}")
        prompt = "\n\n".join(parts)

        system = """You answer questions using ONLY the numbered excerpts provided.
Rules:
- Every sentence must end with the excerpt number, e.g. [2].
- Use only information stated in the excerpts.
- If the excerpts do not contain the answer, reply with exactly: {refusal}
- Answer in {language}. Be concise: at most 4 sentences."""

        REFUSAL = {"sv": "Jag vet inte", "en": "I don't know"}
        LANGUAGE_NAME = {"sv": "Swedish", "en": "English"}

        # Simple language detection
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

        system = system.format(refusal=REFUSAL[language], language=LANGUAGE_NAME[language])

        response = llm.chat(
            [{"role": "user", "content": prompt}],
            system=system,
            temperature=0.0,
            max_tokens=400,
            tag="baseline",
        )

        return {
            "retrieved": [h.source for h in hits],  # everything pulled from the store
            "answer": response.text.strip(),
            "hits": [
                {"source": h.source, "page": h.page, "score": h.score, "text": h.text}
                for h in filtered
            ],
            "llm": response,
        }
