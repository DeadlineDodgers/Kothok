# Risk Register

**Version:** 1.2 · **Date:** 2026-12-09 · **Owner:** Architecture steward · **Status:** Living document

Reviewed at every weekly design review. Likelihood/Impact: L(ow), M(edium), H(igh).

| ID | Risk | L | I | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| R-01 | Bangla speech recognition too inaccurate | M | H | Benchmark first; custom vocabulary; chat fallback; fine-tune STT later only if needed | C | Open |
| R-02 | Agent invents facts | M | H | Retrieval only; "not sure + handoff"; unknown-fact scenarios in every run | B | Open |
| R-03 | Data leaks between workspaces | L | H | RLS + `FORCE ROW LEVEL SECURITY`; isolation tests in CI and in verification | B | Open |
| R-04 | Religious misinformation (Islamic vertical) | M | H | No-ruling rule; references required; scholar approval gate | C | Open |
| R-05 | Free cloud server not available at sign-up | M | M | No longer applies: we use a paid x86-64 VPS ([ADR-0022](03-decisions/adr/0022-deployment-contabo-vps-vercel.md)) | A | Closed |
| R-06 | Free cloud server removed when idle | L | M | No longer applies: we use a paid x86-64 VPS ([ADR-0022](03-decisions/adr/0022-deployment-contabo-vps-vercel.md)) | A | Closed |
| R-07 | Free-tier rate limits stall test runs | H | M | Ollama for simulated callers on laptops; rate-limited tests and grade queues; small default suites | C | Open |
| R-08 | Voice latency above budget | M | H | Parallel answer path; local embeddings; cache; server in Singapore; Langfuse p50/p95 | B | Open |
| R-09 | Laptops and server use different processor types | M | M | No longer applies: we use a paid x86-64 VPS ([ADR-0022](03-decisions/adr/0022-deployment-contabo-vps-vercel.md)) | A | Closed |
| R-10 | Three weeks is too short for 12 features | H | H | P1 scope only; stubs and seed data; cut in the order in the team lead guide §8 | All | Open |
| R-11 | Merge conflicts between parallel work | M | M | Domain modules; contract-first PRs; small PRs; daily rebase | All | Open |
| R-12 | Docs drift from code | M | M | Docs in the same PR; weekly design review; PR checklist | Steward | Open |
| R-13 | Grader judges wrongly | M | M | Deterministic checks first; separate model; human calibration set | C | Open |
| R-14 | Bangla PDFs in legacy non-Unicode fonts | M | M | Detect and warn; ask for Unicode copy or manual facts | A | Open |
| R-15 | Server (6 vCPU / 12 GB planned) too small under load | M | H | No Ollama on the server; memory check on a laptop before buying (REL-3); CPU priority for live processes; load test (REL-2); larger VPS | A | Open |
| R-16 | arq is in maintenance-only mode | L | M | Pin the version; jobs stay plain functions; review before pilots | A | Open |
| R-17 | Member B owns the critical path (F1, F4, F8, F9) | H | H | C builds the widget bundle; stubs; voice can be cut | All | Open |
| R-18 | Contabo does not accept our payment card | M | M | Ask the bank to turn on international payments; fallback to a Bangladeshi KVM VPS with the same Compose | A | Open |
| R-19 | Shared VPS CPU is slow at busy hours, and voice suffers | M | M | Pay for one month first; measure CPU steal; move LiveKit or the whole server if needed | A | Open |
| R-20 | Online problems (HTTPS, cookies, voice) appear only after `v1.0` | M | M | Settings in environment variables; test voice between two devices early; deploy at least a week before any online demo | A | Open |
