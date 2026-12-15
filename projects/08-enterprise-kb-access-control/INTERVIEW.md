# Interview notes – 08 Enterprise KB with Access Control

Results are **not meaningful yet**. The Chroma index from project 01 is not
available, so document search returns no hits for most questions. Run the eval
with a working index to get real numbers.

## Five likely interview questions (answers to be filled from real results)

**1. How does permission filtering work at search time?**
Each document chunk is tagged with its allowed groups (e.g., "employees",
"sweden", "managers"). When a user searches, Chroma's where-clause filters out
chunks whose groups don't intersect with the user's groups. Unauthorized
documents never reach the LLM.

**2. How is this different from filtering after search?**
Filtering after search retrieves all documents first, then removes unauthorized
ones. But by then, the LLM may have already seen sensitive content in summaries
or citations. Filtering at search time prevents unauthorized documents from
being retrieved at all.

**3. How do you handle "0 leaks"?**
A leak rate of 0% with n=30 doesn't mean "never leaks" - it means "0 observed
leaks in 30 tests". The upper Wilson bound (e.g., 11% for n=30) gives the
upper confidence bound: we can say with 95% confidence that the true leak rate
is below 11%.

**4. What happens when a user has no access to any document?**
The search returns no chunks, the LLM gets empty excerpts, and replies with
"Jag vet inte" / "I don't know". No sensitive information is revealed.

**5. How do you test access control?**
The golden set includes questions with different user roles (employee, manager,
contractor, guest) and marks which documents each user can/cannot access.
Leak rate measures whether unauthorized documents appear in results; recall
measures whether authorized documents are found.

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

- **Empty Chroma index.** The document search index from project 01 isn't
  available in this run, so search returns no hits. Documented as a limitation;
  the pipeline works technically but retrieval quality depends on having a
  populated index.
- **Synthetic users and groups.** No real personal data is used; groups and
  users are fictional for testing. Documented as a limitation.
