# PLAN – Projekt 10: Production RAG API

Status: **planerad** (2026-12-15). Ingen produktkod eller data har skapats ännu.

## Mål

Paketera projekt 01 och 03 som en driftbar FastAPI-tjänst med:
- API-nyckel och begränsning av antal anrop (rate limiting)
- Strömmande svar och cache
- Loggning, health check och Docker

Evalen från 06 körs i CI som en spärr: om kvaliteten sjunker under en gräns stoppas bygget.

## Arkitektur

```mermaid
flowchart LR
    subgraph API
        API[FastAPI API] --> KEY[API-nyckelvalidering]
        KEY --> RATE[Rate limiting]
        RATE --> CACHE[Cache-kontroll]
        CACHE --> HIT[Cache-träff?]
        HIT -- ja --> RESP[Returnera cachat svar]
        HIT -- nej --> RAG[RAG-pipeline (01/03)]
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
        EVAL[Eval från 06]\nKvalitetsgränsen
    end
    CI -.->|spärrar bygget| API
```

Komponenter i `projects/10-production-rag-api/production_rag_api/`:

| Fil | Ansvar |
|---|---|
| `__init__.py` | Paketmarkör |
| `api.py` | FastAPI-tjänst med endpoints |
| `auth.py` | API-nyckelvalidering |
| `rate_limit.py` | Rate limiting per API-nyckel |
| `cache.py` | Cache-lager (in-memory eller Redis) |
| `pipeline.py` | RAG-pipeline (återanvänder 01/03) |
| `app.py` | Huvudapplikation (FastAPI) |
| `dockerfile` | Docker-avbildning |
| `evaluate.py` | Eval-hjälpare (latens, QPS, cache hit rate) |

## Mått

| Mått | Definition |
|---|---|
| Latens p50/p95 | Per fråga, sekunder |
| Frågor per sekund | Throughput under last |
| Cache hit rate | Andel frågor som svaras från cache |
| Kostnad per 1000 frågor | 0 kr lokalt, uppskattning för Anthropic |

## Baslinje

Projekt 01:s API utan cache och utan köhantering.

## Byggordning

1. Skapa projektstruktur och koppla in `core.llm`, `core.chunking`, `core.embeddings`
2. Implementera FastAPI-tjänst med endpoints (/ask, /health)
3. Implementera API-nyckel och rate limiting
4. Implementera cache (in-memory)
5. Implementera streaming-svar
6. Implementera Docker
7. Implementera CI-kvalitetsgräns (eval från 06)
8. Skapa golden set och eval
9. Kör verklig eval och spara resultat
10. Skriv README och INTERVIEW
11. Uppdatera ROADMAP, kör ruff och pytest, gör små commits på engelska

## Definition av klart

- [ ] Engelsk README med problem, Mermaid-diagram, högst fem kommandon, resultattabell från `results/`, baslinjejämförelse, begränsningar, "What I'd do next".
- [ ] FastAPI-tjänst med API-nyckel, rate limiting, cache, streaming, health check.
- [ ] Docker-avbildning som fungerar.
- [ ] CI-kvalitetsgräns som kör eval från 06.
- [ ] Enhetstester + grön ruff och pytest.
- [ ] INTERVIEW.md med fem frågor och svarsiffror, tre designbeslut, vad som gick fel.
- [ ] ROADMAP visar projekt 10 som klart.

## Beslut att godkänna

- API-nyckel krävs för alla anrop.
- Rate limiting per API-nyckel (ej per IP, eftersom många användare kan dela IP).
- Cache lagras i minnet (enkel) eller Redis (avancerat).
- Docker-avbildning baseras på python:3.11-slim.
- Eval från 06 körs i CI som spärr; om kvaliteten sjunker under gräns stoppas bygget.