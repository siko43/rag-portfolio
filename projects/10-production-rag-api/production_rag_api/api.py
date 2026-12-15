"""Production RAG API: FastAPI service with API key, rate limiting, cache."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parents[1]
sys.path[:0] = [str(REPO), str(PROJECT), str(REPO / "projects" / "01-document-qa")]

from core.config import load_settings  # noqa: E402
from core.embeddings import E5Embedder  # noqa: E402
from doc_qa.index import VectorIndex  # noqa: E402
from production_rag_api.auth import Authenticator  # noqa: E402
from production_rag_api.cache import Cache  # noqa: E402
from production_rag_api.pipeline import RagPipeline  # noqa: E402
from production_rag_api.rate_limit import RateLimiter  # noqa: E402

app = FastAPI(title="Production RAG API", version="1.0.0")

settings = load_settings(str(REPO / ".env"))
embedder = E5Embedder(settings.embedding_model)
index = VectorIndex(
    embedder,
    collection="docs_w100",
    persist_dir=str(REPO / "projects" / "01-document-qa" / ".chroma" / "eval"),
)

pipeline = RagPipeline(index, llm=None, k=5)  # LLM set at runtime
authenticator = Authenticator(api_keys={})  # Populated from env
rate_limiter = RateLimiter()
cache = Cache(ttl=3600)


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    citations: list[dict]
    latency_s: float
    cached: bool


@app.on_event("startup")
async def startup():
    """Initialize API keys from environment."""
    import os

    api_keys_str = os.getenv("API_KEYS", "")
    if api_keys_str:
        for pair in api_keys_str.split(","):
            parts = pair.split(":")
            if len(parts) == 2:
                key, rate = parts
                authenticator._keys[key.strip()] = type(
                    "ApiKey", (), {"key": key.strip(), "rate_limit": int(rate.strip())}
                )()


def get_api_key(x_api_key: str | None = None):
    """Dependency: validate API key and rate limit."""
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
        )
    rate_limit = authenticator.validate(x_api_key)
    if rate_limit is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
    if not rate_limiter.allow(x_api_key, rate_limit):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded",
        )
    return x_api_key


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest, api_key: str = Depends(get_api_key)):
    """Ask a question using RAG."""
    cache_key = f"{api_key}:{request.question}"

    # Check cache
    cached = cache.get(cache_key)
    if cached:
        return AskResponse(
            answer=cached,
            citations=[],
            latency_s=0.0,
            cached=True,
        )

    # Run RAG pipeline
    result = pipeline.ask(request.question)

    # Cache the answer
    cache.set(cache_key, result["answer"])

    return AskResponse(
        answer=result["answer"],
        citations=result["citations"],
        latency_s=result["total_s"],
        cached=False,
    )


@app.post("/ask/stream")
async def ask_stream(request: AskRequest, api_key: str = Depends(get_api_key)):
    """Ask a question with streaming response."""

    async def generate():
        result = pipeline.ask(request.question)
        yield result["answer"]

    return StreamingResponse(generate(), media_type="text/plain")


@app.get("/metrics")
async def metrics(api_key: str = Depends(get_api_key)):
    """Return API metrics."""
    return {
        "cache_hit_rate": cache.hit_rate(),
        "status": "healthy",
    }
