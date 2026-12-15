"""RAG pipeline: wraps project 01/03 retrieval + LLM answer generation."""

from __future__ import annotations

import time
from typing import Protocol


class ChatModel(Protocol):
    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""): ...


class RagPipeline:
    """Simple RAG pipeline that wraps document search + LLM generation."""

    def __init__(self, retriever, llm: ChatModel, k: int = 5):
        self.retriever = retriever
        self.llm = llm
        self.k = k

    def ask(self, question: str) -> dict:
        """Answer a question using RAG.

        Returns dict with answer, citations, tokens, latency.
        """
        start = time.perf_counter()

        hits = self.retriever.search(question, k=self.k)
        retrieval_s = time.perf_counter() - start

        # Build prompt
        parts = ["Excerpts:"]
        for n, h in enumerate(hits, start=1):
            parts.append(f"[{n}] ({h.source}, page {h.page})\n{h.text}")
        parts.append(f"Question: {question}")
        prompt = "\n\n".join(parts)

        system = """You answer questions using ONLY the numbered excerpts provided.
Rules:
- Every sentence must end with the excerpt number, e.g. [2].
- Use only information stated in the excerpts.
- If the excerpts do not contain the answer, reply with exactly: Jag vet inte / I don't know
- Answer in the same language as the question. Be concise: at most 4 sentences."""

        t0 = time.perf_counter()
        response = self.llm.chat(
            [{"role": "user", "content": prompt}],
            system=system,
            temperature=0.0,
            max_tokens=400,
            tag="rag_api",
        )
        llm_s = time.perf_counter() - t0

        citations = [
            {"n": n + 1, "source": h.source, "page": h.page, "text": h.text[:200]}
            for n, h in enumerate(hits)
        ]

        return {
            "answer": response.text.strip(),
            "citations": citations,
            "hits": hits,
            "retrieval_s": retrieval_s,
            "llm_s": llm_s,
            "total_s": time.perf_counter() - start,
            "tokens_in": response.input_tokens,
            "tokens_out": response.output_tokens,
        }
