# Architecture Decision Records

One file per decision in [adr/](adr/), using [the template](../templates/adr.md). Rules: [CONVENTIONS.md §5](../CONVENTIONS.md).

All ADRs below record decisions made during planning (2026-11-29 to 2026-12-09). They are **Proposed** until the team reviews them in the first docs PR. When `@j-ami-l`, `@cmidul`, and `@islamrahat` approve, change each status to **Accepted**.

| ADR | Decision | Status |
|---|---|---|
| [0001](adr/0001-record-architecture-decisions.md) | Record architecture decisions as ADRs | Proposed |
| [0002](adr/0002-direct-to-business-three-verticals.md) | Sell directly to businesses; three verticals | Proposed |
| [0003](adr/0003-rag-not-fine-tuning.md) | Business knowledge via retrieval (RAG), not fine-tuning | Proposed |
| [0004](adr/0004-cascaded-voice-pipeline-livekit.md) | Cascaded voice pipeline (STT → LLM → TTS) on LiveKit | Proposed |
| [0005](adr/0005-hybrid-llm-hosting.md) | Hybrid LLM hosting: hosted for live, Ollama for local batch work | Proposed |
| [0006](adr/0006-grader-different-model.md) | Grader uses a different model from the agent | Proposed |
| [0007](adr/0007-tenant-isolation-rls.md) | Tenant isolation: shared tables + workspace_id + PostgreSQL RLS | Proposed |
| [0008](adr/0008-modular-monolith-domain-modules.md) | Modular monolith organised by domain module; four process types | Proposed |
| [0009](adr/0009-fastapi-sqlalchemy-raw-sql-hot-path.md) | FastAPI + SQLAlchemy 2.0 async; raw SQL on the retrieval hot path | Proposed |
| [0010](adr/0010-postgres-pgvector-trgm-exact-search.md) | PostgreSQL + pgvector + pg_trgm; exact search for small tenants | Proposed |
| [0011](adr/0011-parallel-answer-engine-cache-fact-lookup.md) | Parallel answer path with answer cache and fact lookup | Proposed |
| [0012](adr/0012-reranker-with-skip-and-timeout.md) | Reranker in chat and voice, with skip rule and timeout | Proposed |
| [0013](adr/0013-local-onnx-query-embedding.md) | Local ONNX model for query embedding | Proposed |
| [0014](adr/0014-arq-background-jobs.md) | arq for background jobs | Proposed |
| [0015](adr/0015-websocket-chat-transport.md) | WebSocket for chat streaming | Proposed |
| [0016](adr/0016-crawler-httpx-trafilatura-playwright.md) | Crawler: httpx + trafilatura first, Playwright fallback | Proposed |
| [0017](adr/0017-s3-storage-seaweedfs.md) | SeaweedFS (S3 API) for file storage | Proposed |
| [0018](adr/0018-google-oauth-own-session.md) | Google OAuth in FastAPI with our own session cookie | Proposed |
| [0019](adr/0019-langfuse-cloud-tracing.md) | Langfuse Cloud for tracing | Proposed |
| [0020](adr/0020-nextjs-shadcn-next-intl.md) | Next.js single app; Tailwind + shadcn/ui; next-intl (bn/en) | Proposed |
| [0021](adr/0021-widget-preact-shadow-dom.md) | Widget built with Preact and Shadow DOM | Proposed |
| [0022](adr/0022-deployment-contabo-vps-vercel.md) | Build on laptops first, then deploy to a Contabo VPS + Vercel | Proposed |
| [0023](adr/0023-tooling-uv-ruff-pnpm.md) | Tooling: uv, ruff, mypy, pytest; pnpm, ESLint, Vitest, Playwright | Proposed |
| [0024](adr/0024-docs-as-code-mermaid-ieee-srs.md) | Docs as code; Mermaid only; IEEE-style SRS | Proposed |
| [0025](adr/0025-git-flow-main-dev-feature.md) | Git flow: main ← dev ← feature branches; squash merge | Proposed |
| [0026](adr/0026-versioned-approved-knowledge.md) | Approve source text and pin knowledge to agent versions | Proposed |
