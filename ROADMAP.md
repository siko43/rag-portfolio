# Roadmap

Built one project at a time, in this order. A project is done when it has an English README
(problem, Mermaid diagram, ≤ 5 run commands, results table from `results/`, baseline comparison,
limitations, "What I'd do next"), a Swedish + English golden set in `data/eval/`, a one-command
eval that writes `results/<date>.json`, unit tests with green CI, and an `INTERVIEW.md`.
`Needs review` means the project has known gaps and is not an active new project.
The project 01 golden set and project 06 reference labels also await independent review.

| Order | #  | Project                                  | Status      |
|-------|----|------------------------------------------|-------------|
| 0     | –  | Monorepo, `core/`, CI, gitleaks          | done        |
| 1     | 01 | [Document Q&A with Citations](projects/01-document-qa/) | done        |
| 2     | 06 | [RAG Evaluation Dashboard](projects/06-rag-eval-dashboard/) | done        |
| 3     | 02 | [Support Chatbot with Guardrails](projects/02-support-chatbot-with-guardrails/) | needs review |
| 4     | 03 | [Hybrid Search + Reranking](projects/03-hybrid-search-reranking/) | needs review |
| 5     | 04 | [Text-to-SQL](projects/04-text-to-sql/) | needs review |
| 6     | 05 | [Multimodal RAG](projects/05-multimodal-rag/) | needs review |
| 7     | 07 | [Agentic RAG](projects/07-agentic-rag/) | needs review |
| 8     | 08 | [Enterprise KB with Access Control](projects/08-enterprise-kb-access-control/) | needs review |
| 9     | 09 | [Codebase Q&A](projects/09-codebase-qa/) | needs review |
| 10    | 10 | [Production RAG API](projects/10-production-rag-api/) | in progress |
