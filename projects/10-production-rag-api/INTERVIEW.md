# Interview notes – 10 Production RAG API

Results are **not measured yet**. Run `scripts/run_eval.py` first, then fill in
the real numbers from `results/`.

## Five likely interview questions (answers to be filled from saved results)

**1. How does API key authentication work?**
Each request requires an `X-API-Key` header. The key is validated against a
configured map of keys to rate limits. Invalid keys return 401.

**2. How does rate limiting work?**
Each API key has a token bucket with a configurable rate (requests per minute).
Tokens are added over time; each request consumes one token. If no tokens are
available, the request is rejected with 429.

**3. How does caching work?**
Answers are cached by (API key, question) with a TTL (default 3600 seconds).
Repeated questions are served from cache without calling the LLM, reducing
latency and cost.

**4. How does the CI quality gate work?**
Project 06's evaluation runs in CI. If quality metrics (e.g., answer correctness)
drop below a threshold, the build is stopped. This prevents regressions from
being deployed.

**5. How does Docker deployment work?**
The Docker image is based on Python 3.11-slim, installs all dependencies,
copies the portfolio code, and runs uvicorn on port 8000.

## Three most important design decisions

1. **API key per client, not per IP.** Multiple users can share an IP address
   (e.g., behind a NAT), so API keys are the correct granularity for rate
   limiting.
2. **In-memory cache with TTL.** Simple and fast, but lost on restart. Redis
   would be needed for production with multiple instances.
3. **CI gate from project 06.** Reuses the existing evaluation infrastructure
   instead of building a new quality gate from scratch.

## What went wrong and how it was solved

Not applicable yet — no production eval has been run. Will be filled in after
the first run.
