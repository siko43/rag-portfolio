# rag-portfolio

Retrieval-Augmented Generation projects built on one small shared core, with every
reported number coming from a saved evaluation run.

- **Runs locally for free:** Ollama (`qwen2.5:7b`) + `intfloat/multilingual-e5-small` embeddings.
- **Swappable LLM:** set `LLM_PROVIDER=anthropic` (or `openai`) in `.env`. Every call goes
  through `core/llm.py`, which logs tokens, latency and cost per call.
- **Plain Python core:** chunking, retrieval metrics and the LLM client are written by hand,
  no framework, so every step can be read and explained.

See [ROADMAP.md](ROADMAP.md) for the project list and status.

## Layout

```
core/       config, LLM client, embeddings, chunking, eval metrics
projects/   one folder per project, each with its own README and results/
tests/      unit tests for core/ (+ integration tests against local models)
```

## Setup

```bash
uv sync --extra embeddings      # Python 3.11+, installs deps incl. sentence-transformers
cp .env.example .env            # defaults to local Ollama
ollama pull qwen2.5:7b
uv run pre-commit install       # gitleaks + ruff on every commit
uv run pytest                   # unit + integration tests (needs Ollama running)
```

CI runs ruff, the unit tests (`-m "not integration"`) and gitleaks on every push.

## License

MIT, see [LICENSE](LICENSE). Document data: see each project's README for source and license.
