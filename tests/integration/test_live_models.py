"""Tests against the real local models. They need:
  - Ollama running with qwen2.5:7b pulled  (ollama pull qwen2.5:7b)
  - the embeddings extra installed          (uv sync --extra embeddings)

Run with:  uv run pytest -m integration
They fail loudly (not skip) if the prerequisites are missing.
"""

import pytest

from core.config import settings_from_env
from core.embeddings import E5Embedder, cosine_similarity
from core.llm import LLMClient

pytestmark = pytest.mark.integration


def test_ollama_answers_and_reports_tokens(tmp_path):
    settings = settings_from_env({"LLM_LOG_PATH": str(tmp_path / "llm.jsonl")})
    r = LLMClient(settings).chat(
        [{"role": "user", "content": "Svara bara med ordet: hej"}], max_tokens=10
    )
    assert r.text.strip()
    assert r.input_tokens > 0 and r.output_tokens > 0
    assert r.cost_usd == 0.0


def test_e5_ranks_cross_lingual_match_highest():
    emb = E5Embedder()
    q = emb.embed_query("Hur många invånare har Sverige?")
    docs = emb.embed_documents(
        [
            "Sweden has a population of about ten million people.",
            "The recipe needs two eggs and a cup of flour.",
        ]
    )
    assert len(q) == 384
    assert cosine_similarity(q, docs[0]) > cosine_similarity(q, docs[1])
