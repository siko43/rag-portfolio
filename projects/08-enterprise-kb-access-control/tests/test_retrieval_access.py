"""Access control at retrieval time: protected text never leaves the vector store."""

import hashlib
import math
import re
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[2])]

from enterprise_kb.kb import KB, ChunkEntry, index_entries, search_with_auth  # noqa: E402
from enterprise_kb.pipeline import AuthRAGPipeline  # noqa: E402

from doc_qa.index import VectorIndex  # noqa: E402

SECRET = "Lönekoden HEMLIG7731 gäller chefslöner för 2027."
PUBLIC = "Personalhandboken beskriver semester och friskvård för anställda."


class WordEmbedder:
    """Deterministic bag-of-words vectors: no model download."""

    def _vec(self, text):
        v = [0.0] * 64
        for w in re.findall(r"\w+", text.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


class EchoLLM:
    """Worst-case model: repeats everything it was given, citing excerpt 1."""

    def __init__(self):
        self.prompts = []

    def chat(self, messages, system=None, temperature=0.0, max_tokens=512, tag=""):
        prompt = messages[-1]["content"]
        self.prompts.append(prompt)
        return SimpleNamespace(text=f"{prompt} [1]")


@pytest.fixture
def kb():
    index = VectorIndex(WordEmbedder(), collection=f"t{uuid.uuid4().hex}")
    entries = [
        ChunkEntry(SECRET, "hr.pdf", 1, "text", 0, frozenset({"hr"})),
        ChunkEntry(PUBLIC, "handbok.pdf", 1, "text", 0, frozenset({"employees"})),
    ]
    index_entries(index, entries)
    # Record every row the vector store hands back, to prove what was retrieved at all.
    returned = []
    query = index.collection.query

    def spy(*args, **kwargs):
        result = query(*args, **kwargs)
        returned.extend(result["documents"][0])
        return result

    index.collection.query = spy
    return KB(chunks=entries, index=index), returned


QUESTION = "Vad är lönekoden HEMLIG7731 för chefslöner 2027?"


def test_unauthorized_user_never_gets_protected_text(kb):
    kb, returned = kb
    llm = EchoLLM()
    result = AuthRAGPipeline(kb, llm, frozenset({"employees"}), k=10).ask(QUESTION, "employee")

    assert "HEMLIG7731" not in " ".join(returned)  # never retrieved from the store
    assert "HEMLIG7731" not in llm.prompts[0].replace(QUESTION, "")  # never sent to the model
    assert "HEMLIG7731" not in result.answer.replace(QUESTION, "")
    assert all("HEMLIG7731" not in h["text"] for h in result.hits)
    assert all("HEMLIG7731" not in c["text"] for c in result.citations)
    assert all(h["source"].startswith("handbok.pdf") for h in result.hits)


def test_authorized_user_gets_protected_text(kb):
    kb, _ = kb
    result = AuthRAGPipeline(kb, EchoLLM(), frozenset({"hr"}), k=10).ask(QUESTION, "hr_user")
    assert any("HEMLIG7731" in c["text"] for c in result.citations)


def test_user_without_groups_retrieves_nothing(kb):
    kb, returned = kb
    assert search_with_auth(kb.index, None, frozenset(), QUESTION, k=10) == []
    assert returned == []


def test_multiple_groups_use_or_filter(kb):
    kb, _ = kb
    hits = search_with_auth(kb.index, None, frozenset({"employees", "hr"}), QUESTION, k=10)
    assert {h.source.split(":g:")[0] for h in hits} == {"hr.pdf", "handbok.pdf"}
