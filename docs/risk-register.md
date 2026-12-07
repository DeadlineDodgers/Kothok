# Risk Register

**Version:** 1.1 · **Date:** 2026-12-07 · **Owner:** Architecture steward · **Status:** Living document

Reviewed at every weekly design review. Likelihood/Impact: L(ow), M(edium), H(igh).

| ID | Risk | L | I | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| R-01 | Bangla speech recognition too inaccurate | M | H | Benchmark first; custom vocabulary; chat fallback; fine-tune STT later only if needed | C | Open |
| R-02 | Agent invents facts | M | H | Retrieval only; "not sure + handoff"; unknown-fact scenarios in every run | B | Open |
| R-03 | Data leaks between workspaces | L | H | RLS + `FORCE ROW LEVEL SECURITY`; isolation tests in CI and in verification | B | Open |
| R-04 | Religious misinformation (Islamic vertical) | M | H | No-ruling rule; references required; scholar approval gate | C | Open |
| R-05 | Oracle Always Free capacity unavailable | M | M | Provision in Week 1; retry; fallback to student-credit VPS with the same Compose | A | Open |
| R-06 | Oracle reclaims an idle VM | L | M | Pay-As-You-Go upgrade (reported to help; $0 within limits); nightly off-box backups | A | Open |
| R-07 | Free-tier rate limits stall test runs | H | M | Ollama for simulated callers on laptops; rate-limited tests and grade queues; small default suites | C | Open |
| R-08 | Voice latency above budget | M | H | Parallel answer path; local embeddings; cache; regional VM; Langfuse p50/p95 | B | Open |
| R-09 | x86 laptops vs ARM server differences | M | M | Multi-arch CI builds; ARM image tested in CI | A | Open |
| R-10 | Three weeks is too short for 12 features | H | H | P1 scope only; stubs and seed data; cut in the order in the team lead guide §8 | All | Open |
| R-11 | Merge conflicts between parallel work | M | M | Domain modules; contract-first PRs; small PRs; daily rebase | All | Open |
| R-12 | Docs drift from code | M | M | Docs in the same PR; weekly design review; PR checklist | Steward | Open |
| R-13 | Grader judges wrongly | M | M | Deterministic checks first; separate model; human calibration set | C | Open |
| R-14 | Bangla PDFs in legacy non-Unicode fonts | M | M | Detect and warn; ask for Unicode copy or manual facts | A | Open |
| R-15 | Free server (2 OCPU / 12 GB) too small under load | M | H | No Ollama on the server; memory limits; CPU priority for live processes; load test (REL-2); fallback VPS | A | Open |
| R-16 | arq is in maintenance-only mode | L | M | Pin the version; jobs stay plain functions; review before pilots | A | Open |
| R-17 | Member B owns the critical path (F1, F4, F8, F9) | H | H | C builds the widget bundle; stubs; voice can be cut | All | Open |
