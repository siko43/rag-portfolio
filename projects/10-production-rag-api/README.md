# 10 · Production RAG API

A production-ready FastAPI service that packages projects 01 and 03 as a
deployable Retrieval-Augmented Generation service with API key authentication,
rate limiting, caching, streaming responses, logging, health check, and Docker.

## The problem

A RAG system is only useful if it can be operated in production. Project 01 and 03
demonstrated the RAG pipeline, but there's no production-ready service around it.
Project 10 packages the retrieval + answer pipeline as a FastAPI service with
production features: API key authentication, rate limiting per key, response
caching, streaming answers, logging, health checks, and Docker.

## How it works

```mermaid
flowchart LR
    subgraph API
        API[FastAPI API] --> KEY[API-nyckelvalidering]
        KEY --> RATE[Rate limiting per nyckel]
        RATE --> CACHE[Cache-kontroll]
        CACHE -- hit --> RESP[Returnera cachat svar]
        CACHE -- miss --> RAG[RAG-pipeline (01/03)]
        RAG --> LLM[core.llm qwen2.5:7b]
        LLM --> CACHE[Spara i cache]
        CACHE --> RESP
    end
    subgraph Monitoring
        LOG[Loggning (alla anrop)]
        HEALTH[Health check]
        METRICS[Latens, QPS, cache hit rate]
    end
    API --> LOG
    API --> HEALTH
    API --> METRICS
    subgraph CI
        EVAL[Eval från projekt 06]\nKvalitetsgräns
    end
    CI -.->|spärrar bygget| API
```

- **API key authentication**: Each request requires a valid API key.
- **Rate limiting**: Token bucket per API key, configurable requests per minute.
- **Caching**: In-memory cache with TTL; repeated questions served from cache.
- **Streaming**: Optional streaming endpoint for real-time answers.
- **Health check**: `GET /health` endpoint for load balancers.
- **Docker**: Multi-stage Docker image based on Python 3.11-slim.
- **CI gate**: Project 06's evaluation runs in CI; if quality drops below a
  threshold, the build is stopped.

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b
uv run python projects/10-production-rag-api/scripts/download_data.py
uv run python projects/10-production-rag-api/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/10-production-rag-api/app.py          # demo UI
# Or run with Docker:
# docker build -t rag-api projects/10-production-rag-api/
# docker run -p 8000:8000 rag-api
```

## Data

Uses SOU 2026:43 *Åtgärder mot överskuldsättning* from Riksdagens öppna data
(same source as project 01).

**License.** Riksdagens öppna data may be used and redistributed freely as long as
the source is credited ([terms](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)).
SOU texts are also official documents without copyright under 9 § of the Swedish
Copyright Act (1960:729).

**Golden set** (`data/eval/golden.jsonl`): 30 questions in Swedish and English,
15 per language. Questions about debt, debt restructuring, Kronofogden, etc.

## Results

Resultat är **inte mätta än**. Kör `scripts/run_eval.py` och spara utdata i
`results/`; siffrorna nedan fylls i från den filen.

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Latens medel | inte mätt än | – |
| Latens p95 | inte mätt än | – |
| Cache hit rate | inte mätt än | – |
| QPS | inte mätt än | – |
| Kostnad per 1000 frågor | 0 kr (lokal Ollama) | – |

## Baseline

Projekt 01:s API utan cache och utan rate limiting. Jämförelse visar vinsten
med cachning (snabbare svar för upprepade frågor) och rate limiting (skydd mot
överbelastning).

## Limitations

- **In-memory cache:** Cache försvinner vid omstart. Redis krävs för
  produkionsanvändning med flera instanser.
- **Enkel rate limiting:** Token bucket i minnet fungerar inte över flera
  instanser. Redis krävs för distribuerad rate limiting.
- **Enkel autentisering:** API-nyckel i miljövariabler. Ingen användarhantering
  eller rollbaserad åtkomst.
- **Single document:** Kunskapsbasen innehåller endast SOU 2026:43.

## What I'd do next

1. Lägg till Redis för cache och rate limiting i produktion.
2. Lägg till användarhantering och rollbaserad åtkomst (RBAC).
3. Lägg till strömmande svar (streaming endpoint finns redan).
4. Lägg till mer detaljerade mått (latens per endpoint, felrate).
5. Lägg till automatisk skalning (Kubernetes).
