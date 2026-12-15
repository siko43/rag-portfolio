# Interview notes – 07 Agentic RAG

Results are **not meaningful yet**. The agent loop experiences high loop rates because the
Chroma index from project 01 is not available in this run. Run the eval with a working
document search index to get real numbers.

## Five likely interview questions (answers to be filled from real results)

**1. How does the agentic loop work?**
The LLM selects one tool per step from {document_search, sql, calculator, answer}. It can
run up to 5 steps, with loop detection (same tool 3 times in a row triggers a stop). Each
step's result is fed back into the next step's context.

**2. What tools are available?**
- Document search: searches the Chroma index for relevant text chunks.
- SQL: executes SELECT queries against a SQLite database (with sqlparse validation).
- Calculator: performs arithmetic expressions.
- Answer: provides the final answer and ends the loop.

**3. How do you prevent infinite loops?**
Two mechanisms: (a) a maximum step limit (5 steps), and (b) loop detection that blocks the
same tool from being selected 3 times consecutively. When either triggers, the agent stops
and returns the best answer it has.

**4. Is the agent better than single-step RAG?**
Not yet measured meaningfully. The agent adds flexibility (multi-step reasoning) but also
complexity (higher token costs, latency, loop risk). A proper comparison with project 01's
single-step RAG requires a working document search index.

**5. What are the main limitations?**
The document search tool returns no results without a populated Chroma index, causing high
loop rates (86.7% in a test run). The golden set needs real multi-step questions validated
against actual document content.

## Three most important design decisions

1. **Step limit of 5.** Prevents runaway agent loops that waste tokens and time. The limit
   is low enough to keep costs predictable but high enough for meaningful multi-step reasoning.
2. **Loop detection (3 consecutive same tool).** Catches the common failure mode where the
   agent keeps retrying the same failing tool. More nuanced than a simple step counter.
3. **JSON-based tool selection.** The LLM replies with `{"tool": "name", "input": "..."}`,
   which is parsed deterministically. This is more reliable than free-text parsing.

## What went wrong and how it was solved

- **Empty Chroma index.** The document search tool returns no results because project 01's
  Chroma index isn't available. Documented as a limitation; the agent can still use SQL and
  calculator tools.
- **High loop rate.** Without document search results, the agent retries the same tools.
  The loop detector (3 consecutive same tool) prevents infinite loops but produces
  incomplete answers. Documented as a limitation.
- **JSON parsing failures.** The LLM sometimes doesn't return valid JSON. Caught with
  try/except and falls back to treating the response as an answer.
