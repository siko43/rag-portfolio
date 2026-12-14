"""BM25 keyword search in plain Python: the baseline the vector search must beat.

score(q, d) = sum over query terms t of
    idf(t) * tf(t, d) * (k1 + 1) / (tf(t, d) + k1 * (1 - b + b * len(d) / avg_len))
idf(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
"""

from __future__ import annotations

import math
import re
from collections import Counter

from core.chunking import Chunk
from doc_qa.index import Hit

_TOKEN = re.compile(r"\w+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


class BM25Index:
    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        if not chunks:
            raise ValueError("BM25Index needs at least one chunk")
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.tfs = [Counter(tokenize(c.text)) for c in chunks]
        self.lengths = [sum(tf.values()) for tf in self.tfs]
        self.avg_len = sum(self.lengths) / len(self.lengths)
        df: Counter[str] = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(chunks)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def score(self, query_terms: list[str], i: int) -> float:
        tf, length = self.tfs[i], self.lengths[i]
        total = 0.0
        for t in query_terms:
            f = tf.get(t, 0)
            if f:
                norm = f + self.k1 * (1 - self.b + self.b * length / self.avg_len)
                total += self.idf[t] * f * (self.k1 + 1) / norm
        return total

    def search(self, query: str, k: int = 5) -> list[Hit]:
        terms = tokenize(query)
        scored = [(self.score(terms, i), i) for i in range(len(self.chunks))]
        scored.sort(key=lambda x: x[0], reverse=True)
        hits = []
        for s, i in scored[:k]:
            if s > 0:  # a chunk sharing no word with the query is not a hit
                c = self.chunks[i]
                hits.append(Hit(c.id, c.text, c.source, c.page, s))
        return hits
