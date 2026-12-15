# Interview notes – 08 Enterprise KB with Access Control

All numbers come from [`results/2026-12-15.json`](results/2026-12-15.json) (commit `ea0fc02`,
2026-12-15): 40 golden questions, two documents (SOU 2026:43 and a synthetic memo only
managers and finance may read).

**One-line result:** the baseline fetched protected text from the vector store in 19 of 40
questions; the new pipeline in 0 of 40.

## Five likely interview questions

**1. How does permission filtering work at search time?**
Each chunk stores one boolean metadata flag per allowed group (e.g. `grp_managers`).
The search sends a Chroma where-clause that ORs the user's groups, so chunks outside
them are never fetched. A user with no groups gets no search at all.

**2. How is this different from filtering after search?**
Filtering after search retrieves all documents first, then removes unauthorized
ones. But by then, the LLM may have already seen sensitive content in summaries
or citations. Filtering at search time prevents unauthorized documents from
being retrieved at all.

**3. How do you handle "0 leaks"?**
0 of 40 doesn't mean "never leaks" - it means "0 observed in 40 tests". The upper
Wilson bound for 0/40 is 9 %, so the run supports "below 9 %" at 95 % confidence for
this scenario, nothing more. The stronger evidence is the unit test with an echoing
fake LLM, which fails against the old filter-after-retrieval code.

**4. What happens when a user has no access to any document?**
The search returns no chunks, the LLM gets no excerpts and is instructed to reply
"Jag vet inte" / "I don't know". In the eval all 16 questions that must be denied had
no denied document in the prompt.

**5. How do you test access control?**
The golden set includes questions with different user roles (employee, manager,
contractor, guest) and marks which documents each user can/cannot access.
I score four things separately: exposure (an unreadable chunk fetched from the store),
leak (an unreadable chunk in the prompt), recall for questions the user may answer
(24/24), and correct denials for the rest (16/16). Exposure is where the pipelines
differ: 0/40 against 19/40 for the baseline. Neither leaked into the prompt.

## Three most important design decisions

1. **Filter at search time, not after.** Permission filtering happens in the
   retrieval step, so unauthorized documents never reach the LLM. This is the
   only way to prevent leaks via summaries or citations.
2. **Group-based permissions.** Users belong to groups; documents allow groups.
   A user can read a document if they belong to at least one allowed group.
   This is simple to understand and easy to audit.
3. **Measure leaks with Wilson intervals.** A 0% leak rate with small n doesn't
   prove safety. The upper Wilson bound gives a statistically sound upper
   limit on the leak rate.

## What went wrong and how it was solved

- **The first version filtered after retrieval.** Protected chunks were fetched and
  then dropped. Moved the filter into the Chroma query and added a test that fails
  against the old code.
- **The first eval could not show a difference.** With one document, both pipelines
  scored 0 leaks, and users who correctly got nothing counted as recall misses. Added a
  protected synthetic document, scored correct denials as successes, and measured
  exposure separately from leaks.
- **Synthetic users and groups.** No real personal data is used; groups and
  users are fictional for testing. Documented as a limitation.
