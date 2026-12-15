# Interview notes – 09 Codebase Q&A

All numbers come from [`results/2026-12-15.json`](results/2026-12-15.json): 30 golden questions,
`qwen2.5:7b` via Ollama, E5 `intfloat/multilingual-e5-small`, 4 code chunks.

## Five likely questions

**1. How does AST-based chunking differ from word-based chunking?**
Word-based chunking (project 01) splits text by word count, which can cut functions
and classes in half. AST-based chunking parses Python code and splits per function
and class, so each chunk is a real code entity with exact line numbers.

**2. How do citations work?**
Each chunk has file name and line numbers as metadata. The model writes `[n]`; code
resolves `n` to file and line from the chunk metadata. Invalid citations are removed,
and an answer without valid citations becomes a refusal.

**3. How accurate is the retrieval?**
Function hit@1 is 93% (28/30, Wilson CI: 79%–98%). The model finds the right function
in nearly all cases, showing that AST-based chunking works well for code Q&A.

**4. What are the limitations?**
Only one Python file with 4 chunks. Only Python is supported (AST parsing).
Small golden set (30 questions). Real codebases have hundreds of files and more
complex structures.

**5. How does this compare to project 01?**
Project 01 uses word-based chunking and BM25/vector search on documents.
Project 09 uses AST-based chunking and vector search on code. The concepts are
similar, but the chunking granularity is different (functions/classes vs word windows).

## Three most important design decisions

1. **AST-based chunking per function/class.** This ensures each chunk is a real
   code entity, not an arbitrary text span. Citations point to exact lines.
2. **Chunk-level metadata for citations.** File name and line numbers are stored
   as metadata, not extracted from the model's text. This prevents hallucinated
   citations.
3. **Same pipeline as project 01.** E5 embeddings, Chroma, Ollama qwen2.5:7b.
   Only the chunking is different, making the comparison clean.

## What went wrong and how it was solved

- **AST parsing only works for Python.** Other languages need their own parsers
  (e.g., tree-sitter). Documented as a limitation; future work would add multi-
  language support.
- **Small codebase.** Only one file with 4 chunks limits the evaluation. Documented
  as a limitation; future work would add more files and functions.
