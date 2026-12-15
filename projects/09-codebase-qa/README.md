# 09 · Codebase Q&A

A code question-answering system that parses Python code using the `ast` module,
splitting it per function and class (not by arbitrary word count). Each chunk is
cited with exact file name and line numbers, so answers can be verified against
the source code.

## The problem

Standard RAG splits text into arbitrary word-based chunks, which can cut functions
and classes in half. Citations point to arbitrary text spans, not real code
entities. Project 09 uses Python's `ast` module to split code per function and
class, so each chunk is a real code entity with exact line numbers.

## How it works

```mermaid
flowchart LR
    subgraph Indexing
        Py[Python-kod] --> AST[ast.parse: per funktion/klass]
        AST --> C[Chunk per funktion/klass]
        C --> E[E5 passage-embedding]
        E --> V[Chroma-index med fil:rad-metadata]
    end
    subgraph Retrieval
        Q[Fråga sv/en] --> EQ[E5 query-embedding]
        EQ --> V
        V --> R[Top-k kod-chunkar med fil:rad]
    end
    subgraph Answering
        R --> LLM[core.llm qwen2.5:7b]
        LLM --> A[Svar med fil:rad-citat]
    end
```

- **AST-based parsing**: Python code is parsed with `ast.parse`, and each
  top-level function and class becomes a separate chunk with exact line numbers.
- **Citations from metadata**: The model writes `[n]`; code resolves `n` to
  file name and line numbers from the chunk metadata.
- **Citation validation**: Invalid citations are removed; an answer without a
  valid citation becomes a refusal.

## Run it

```bash
uv sync --extra embeddings && ollama pull qwen2.5:7b
uv run python projects/09-codebase-qa/scripts/download_data.py
uv run python projects/09-codebase-qa/scripts/run_eval.py   # writes results/<date>.json
uv run streamlit run projects/09-codebase-qa/app.py          # demo UI
```

## Data

Uses an example Python codebase created for testing (`data/raw/example_code.py`).
The code contains functions for factorial, primality testing, Fibonacci, and a
Calculator class with basic arithmetic operations.

**License:** The example code is part of this project and is licensed under MIT.
Source: https://github.com/siko43/rag-portfolio

**Golden set** (`data/eval/golden.jsonl`): 30 questions in Swedish and English,
15 per language. Each question targets a specific function or class in the code,
with the correct function name and file marked.

## Results

From [`results/2026-12-15.json`](results/2026-12-15.json): 30 golden questions,
LLM `qwen2.5:7b` via Ollama, E5 `intfloat/multilingual-e5-small`, 4 code chunks,
commit `b229736-dirty`, run on 2026-12-15 with uncommitted changes.

| Mått | Värde | 95 % Wilson-intervall |
|---|---|---|
| Funktion hittad i top-1 | 93 % | 79 % – 98 % |
| Funktion hittad i top-5 | 93 % | 79 % – 98 % |
| Funktionsnamn i hämtad chunk (sparad som citation accuracy) | 93 % | 79 % – 98 % |

The current evaluator checks whether a retrieved chunk contains the function name;
it does not check the lines actually cited in the answer. Token counts and cost are
not recorded in the saved result.

## Baseline

Projekt 01:s pipeline: chunkning efter antal rader (inte per funktion/klass),
utan AST-baserad uppdelning. Projekt 01:s BM25-baserade sökning används som
baslinje för kodsökning.

## Limitations

- **Litet kodbibliotek.** Endast en Python-fil med 4 funktioner/klasser. Fler
  filer och mer komplex kod behövs för att utvärdera på riktigt.
- **Endast Python.** AST-baserad uppdelning fungerar bara för Python. Andra
  språk behöver sina egna parsers.
- **Enkel golden set.** 30 frågor ger breda konfidensintervall (±10–12%).

## What I'd do next

1. Lägg till fler Python-filer och mer komplex kod (klasser med arv, dekoratorer,
   generiska typer).
2. Stöd för flera programmeringsspråk (tree-sitter för parsing).
3. Lägg till import-beroenden mellan funktioner i chunk-metadata.
4. Utöka golden set till 100+ frågor med en andra granskare.
5. Jämför med projekt 01:s ordbaserad chunkning som baslinje på samma kod.
