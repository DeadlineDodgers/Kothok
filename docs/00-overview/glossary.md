# Glossary

**Version:** 1.2 · **Date:** 2026-12-09 · **Owner:** All · **Status:** Accepted

Use these terms exactly, in docs, code, and UI. Add new terms here in the same PR that introduces them.

| Term | Meaning | In code |
|---|---|---|
| **Kothok** | The product name (Bangla form to be confirmed). The platform as a whole. | `kothok` (repo, packages, images) |
| **Workspace** | One business's isolated environment (its "context environment"): sources, facts, agents, tests, conversations. One workspace = one tenant. | `workspace`, `workspace_id` |
| **Tenant isolation** | Guarantee that no workspace can read or affect another's data, enforced by `workspace_id` + PostgreSQL RLS. | RLS policy `tenant_isolation` |
| **RLS** | PostgreSQL Row-Level Security: the database filters rows by `app.workspace_id`. | `SET LOCAL app.workspace_id` |
| **Vertical** | The business type: `ecommerce`, `bank`, `islamic`. | `workspace.vertical` |
| **Vertical pack** | Per-vertical rules, restricted topics, scenario templates, integrations, and readiness gates. | `app/verticals/<vertical>/` |
| **Source** | A website URL, uploaded document, or manual entry supplied by the business. | `knowledge_source` |
| **Chunk** | A piece of cleaned source text, embedded for retrieval. | `knowledge_chunk` |
| **Fact** | A structured piece of business information extracted from sources, linked to its source, with a review status. | `extracted_fact` |
| **Approved fact** | A fact accepted by the owner/reviewer; only approved facts are used by agents. | `review_status = approved` |
| **Approved content** | Approved facts plus source text (chunks) that an owner or reviewer approved. The only material agents may use. | `review_status = approved` |
| **Knowledge release** | A numbered set of approved content in a workspace. Each agent version is pinned to one release. | `knowledge_release` |
| **Missing fact / conflict** | An expected fact not found / two sources disagreeing. Both become test scenarios. | flags on facts |
| **Vocabulary** | Business-specific terms (product names, banking or Arabic terms) with spellings and pronunciation, used by STT, TTS, and search. | `vocabulary_term` |
| **Agent** | A business's AI assistant; its behaviour is defined by an agent version. | `agent` |
| **Agent version** | An immutable agent configuration plus the knowledge release it uses, with its own test results. | `agent_version` |
| **Answer Engine** | The shared module that answers a question: cache, fact lookup, and hybrid retrieval run in parallel, then rerank and LLM if needed. Used by chat, voice, and tests. | `modules/answer_engine` |
| **Answer cache** | Pre-verified question/answer pairs returned without calling the LLM. | `answer_cache` |
| **Hybrid retrieval** | Vector search + trigram keyword search merged with RRF. | `retrieval.sql` |
| **RRF** | Reciprocal Rank Fusion: merges two ranked lists into one. | — |
| **Reranker** | A model that re-orders retrieved chunks by relevance; time-limited. | `providers.Reranker` |
| **Grounded answer** | An answer whose every factual claim is supported by approved content. | — |
| **Handoff** | Passing a conversation to a human (ticket in P1, live takeover later). | `handoff` |
| **Unanswered question** | A question the agent couldn't answer; shown to the owner to add knowledge. | `unanswered_question` |
| **Verification** | Automatically testing an agent with generated scenarios and grading the results. | `modules/verification` |
| **Scenario** | One generated test case (persona, goal, language, expected behaviour). | `test_scenario` |
| **Simulated caller** | An LLM playing a customer in a test conversation. | — |
| **Grader** | The model + rules that judge a test conversation; a different model from the agent. | — |
| **Critical scenario** | A scenario that must pass for the agent to be "Ready". | `is_critical` |
| **Readiness Score** | 0–100 score from a test run, with gates; status Ready / Needs fixes / Not ready. | `test_run.readiness_score` |
| **Reviewer gate** | Required approval by a domain reviewer (scholar, compliance officer) before "Ready". | `reviewer_approved` |
| **Regression run** | Running the test suite on the new agent version created by a knowledge or configuration change. | `trigger = fact_change` |
| **Widget** | The embeddable `agent.js` (voice + chat) placed on a business's website. | `widget` |
| **Channel** | Where a conversation happens: `widget_chat`, `widget_voice`, `api`, `test`. | `conversation.channel` |
| **Banglish** | Mixed Bangla and English speech or text, in either script. | `language_mode = mixed` |
| **Hot path** | Code that runs during a live conversation turn, where latency matters. | — |
| **Provider** | An external or local model service (LLM, embedder, reranker, STT, TTS) behind our interfaces. | `app/providers` |
| **Owner / Staff / Reviewer** | Workspace roles. | `membership.role` |
| **End customer** | A person talking to a business's agent; never logs in. | — |
| **ADR** | Architecture Decision Record: a short document recording one decision and why. | `docs/03-decisions/adr` |
| **SRS** | Software Requirements Specification (IEEE-style). | `docs/01-requirements/srs.md` |
