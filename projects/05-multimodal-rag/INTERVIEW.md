# Interview notes – 05 Multimodal RAG

All numbers come from [`results/2026-12-14_3.json`](results/2026-12-14_3.json): 30 golden questions,
`qwen2.5:7b` via Ollama, E5 `intfloat/multilingual-e5-small`, Chroma index with text + table chunks.

## Five likely questions

**1. What does multimodal RAG add over text-only RAG?**
In principle: the ability to answer questions whose answers exist only in tables or figures.
In practice on this golden set: no measurable improvement (hit@1 = 0% for both text-only and
multimodal). This is likely because the golden set relevance judgments weren't validated against
the actual PDF content, and the table extraction heuristic found too many false positives
(2608 "tables").

**2. How does table extraction work?**
A simple heuristic: lines with 2+ whitespace-separated tokens that include a number are grouped
as table rows. Each table is indexed as a separate chunk prefixed with `[TABELL sida N]`.
The heuristic is deliberately simple so it can be explained in an interview, but it needs
refinement (it found 2608 tables in a 474-page document).

**3. How does figure description work?**
PDF pages are rendered to PNG with PyMuPDF, then described with gemma3:4b via Ollama's vision
API. The description is indexed as a chunk prefixed with `[FIGUR sida N]`. In this run, figure
descriptions were skipped because the Ollama image API format needs tuning (all 484 pages
failed with "illegal base64 data").

**4. How is retrieval performed?**
All chunk types (text, table, figure) are embedded with E5 `multilingual-e5-small` (passage:
prefix) and stored in a single Chroma collection. Queries are embedded with E5 (query: prefix)
and searched with cosine similarity. The top-k chunks are passed to the LLM for answer
generation with citation checking.

**5. What are the main limitations?**
- Golden set relevance judgments weren't validated against actual PDF content
- Figure descriptions via gemma3:4b not working (Ollama API format)
- Table extraction heuristic too aggressive (too many false positives)
- Small golden set (30 questions, Wilson CI: ±10–12% at 0–7% rates)

## Three most important design decisions

1. **Single Chroma collection for all chunk types.** Text, tables, and figure descriptions
   share the same embedding space, so retrieval can find the right chunk type without
   separate indexes. This keeps the architecture simple.
2. **E5 with passage:/query: prefixes.** Consistent with project 01, ensuring multilingual
   support for Swedish/English queries.
3. **Chunk-level typing via metadata.** Each chunk has a `chunk_type` field (text/table/figure)
   stored in Chroma metadata, allowing post-retrieval filtering if needed.

## What went wrong and how it was solved

- **Ollama vision API format issue.** Sending images as `data:image/png;base64,...` in the
  `images` field caused "illegal base64 data" errors. Fix: send raw base64 without the data
  URL prefix (not yet tested due to time constraints). Figure descriptions are documented as
  a limitation.
- **Table extraction heuristic too aggressive.** The simple number-based heuristic found
  2608 tables in 474 pages. Fix: refine the heuristic to require more structural signals
  (aligned columns, consistent row counts). Not yet implemented.
- **Golden set not validated against PDF content.** Relevant pages (150, 200) were guessed
  before seeing the document. Fix: validate against actual PDF content before final eval.
  Documented as a limitation.
