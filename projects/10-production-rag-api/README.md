# 10 · Production RAG API

**Status: in progress.** This prototype aims to package retrieval and answer
generation as a FastAPI service. It is not production-ready or runnable as
documented yet: required modules are missing, the pipeline has no LLM client,
and the project has no saved evaluation or project-specific tests.

## The problem

A RAG system is only useful if it can be operated in production. Project 01 and 03
demonstrated the RAG pipeline, but there's no production-ready service around it.
Project 10 aims to add API key authentication, rate limiting, response caching,
streaming, logging, health checks, and Docker to a retrieval + answer pipeline.

## How it works

The following diagram describes the intended design, not a verified implementation.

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
```

- API, authentication, rate-limiting and pipeline source files exist, but the API
  imports a missing cache module and its pipeline is initialized without an LLM.
- The evaluation imports missing modules and has no saved run. No project-specific
  tests are present, and the Docker image has not been verified.

## Run it

Run instructions will be verified after the missing components are implemented.
The Dockerfile currently references a `data/` directory missing from the repository
root, so the image cannot yet be built as specified. When it is ready, build with the
repository root as context and pass secrets at runtime via environment variables,
for example `docker run -e API_KEYS ...`; never bake `.env` into the image.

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

Resultat är **inte mätta än**. När evalens saknade moduler har implementerats kan
`scripts/run_eval.py` köras och resultaten sparas i `results/`.

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Latens medel | inte mätt än | – |
| Latens p95 | inte mätt än | – |
| Cache hit rate | inte mätt än | – |
| QPS | inte mätt än | – |
| Kostnad per 1000 frågor | inte mätt än | – |

## Baseline

Projekt 01:s API utan cache och utan rate limiting är den planerade baslinjen.
Ingen jämförelse är sparad.

## Limitations

- **Saknade moduler och tester:** cache och eval-hjälpare saknas; API:et och
  evalen kan inte köras komplett.
- **Ingen sparad mätning:** kvalitet, latens, cache och baslinje är inte utvärderade.
- **Docker:** imagen är inte verifierad och dess byggkontext behöver rättas.

## What I'd do next

1. Färdigställ saknade moduler och koppla in den lokala LLM-klienten.
2. Testa API, autentisering, cache, streaming och Docker.
3. Kör en riktig eval och spara resultaten och baslinjejämförelsen.
