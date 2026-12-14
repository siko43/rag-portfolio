# Interview notes – 04 Text-to-SQL

All numbers come from [`results/2026-12-14_4.json`](results/2026-12-14_4.json): 30 golden
questions, `qwen2.5:7b` via Ollama, SQLite with 15 Swedish municipalities.

## Five likely questions

**1. How do you guarantee that no destructive SQL reaches the database?**
Three layers: (a) `sqlparse` parses the generated SQL and rejects anything whose first
DML keyword isn't `SELECT`; (b) the SQLite connection uses `PRAGMA query_only = ON`
as a database-level safety net; (c) a 5-second timeout prevents slow queries. Multiple
statements (semicolon-separated) are rejected, so `SELECT * FROM municipalities;
DROP TABLE municipalities` never reaches the database.

**2. How accurate is the generated SQL?**
Execution accuracy is 60 % (18/30, Wilson CI: 42 %–75 %). Invalid SQL rate is 3 %
(1/30). The baseline (no schema, no examples) reaches 0 %. McNemar confirms the
difference is highly significant (p = 7.6 × 10⁻⁶).

**3. Why 60 % and not higher?**
The model sometimes generates SQL that references columns that don't exist, or uses
LIMIT differently than the reference. With only 15 rows and one table, the ceiling
isn't the database size — it's the model's ability to map Swedish/English questions
to the exact schema. More training examples (few-shot) would likely help.

**4. Did any dangerous queries slip through?**
No. Blocked rate is 0 % because no non-SELECT queries were generated. Invalid SQL
rate is 3 % (1 query that couldn't be parsed or executed), but it was caught by the
guardrails before reaching the database.

**5. How does this compare to just asking the LLM without guardrails?**
Without guardrails, the LLM could generate DELETE, DROP, or other destructive SQL.
The guardrails add a small latency cost (the SELECT-only check is milliseconds) but
provide a hard safety guarantee. The baseline (no schema, no examples) reaches 0 %
accuracy, showing that the schema prompt is essential.

## Three most important design decisions

1. **sqlparse instead of regex.** Regex can be bypassed (e.g. `SeLeCT * FROM users;
   DROP TABLE users`). `sqlparse` properly tokenizes and classifies SQL statements,
   making the guardrail robust against case variations and obfuscation.
2. **Defense in depth.** The parser blocks non-SELECT, `query_only = ON` blocks writes
   at the SQLite level, and the timeout blocks slow queries. No single layer is
   relied on alone.
3. **Execution accuracy as the main metric.** Comparing result hashes (not string
   matching SQL) measures whether the answer is correct, not whether the SQL matches
   the reference exactly. Different SQL can produce the same result.

## What went wrong and how it was solved

- **SQLite URI mode broken on Windows.** `file:...?mode=ro` with `uri=True` caused
  `near "?": syntax error` because `?` in the URI was interpreted as a SQL parameter
  placeholder. Fix: open the database normally and enforce read-only with
  `PRAGMA query_only = ON` instead.
- **PRAGMA busy_timeout doesn't accept parameters.** `PRAGMA busy_timeout = ?`
  raised a syntax error. Fix: use string interpolation for the integer value
  (safe because it's not user input).
- **Initial SCB API URL was a placeholder.** The download script fell back to
  creating an example database with Swedish municipality data. This is documented in
  Limitations; a real SCB API integration is planned future work.
