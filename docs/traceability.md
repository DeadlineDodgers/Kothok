# Traceability Matrix

**Version:** 0.20 · **Date:** 2026-12-22 · **Owner:** Architecture steward · **Status:** Draft

Every requirement in the [SRS](01-requirements/srs.md) traces to a feature, a design, code, and a test. A row is complete only when every column is filled. Update the row in the same PR that implements or tests the requirement.

Status values: `Planned` → `Designed` → `In progress` → `Implemented` → `Verified`.

**164 requirements** (generated from SRS v0.9, updated by hand to v0.12; keep in sync by hand).

| Requirement | Summary | Priority | Feature | Design | Issues / PRs | Code | Tests | Status |
|---|---|---|---|---|---|---|---|---|
| UI-01 | The dashboard shall provide pages for: sign-in, workspace setup, so… | P1 | Cross-cutting | architecture.md | | | | Planned |
| UI-02 | The dashboard shall let the user switch the interface language betw… | P1 | F0 (F0-6) | architecture.md §5 | #7 | frontend/src/components/LanguageSwitcher.tsx, frontend/src/i18n/routing.ts | frontend/src/components/LanguageSwitcher.test.tsx | In progress |
| UI-03 | The dashboard shall be usable on screens from 360 px wide (mobile)… | P1 | F0 (F0-6) | architecture.md §5 | #7 | frontend/src/components/DashboardShell.tsx | frontend/src/components/DashboardShell.test.tsx | In progress |
| UI-04 | The widget shall show a launcher button that opens a panel with cha… | P1 | Cross-cutting | architecture.md | | | | Planned |
| UI-05 | Long-running operations (crawling, extraction, test runs) shall sho… | P1 | Cross-cutting | architecture.md, `04-design/F02-sources-ingestion.md` | #24, #29 | `frontend/src/components/SourcesManager.tsx` | `frontend/src/components/SourcesManager.test.tsx` | In progress |
| HW-01 | Voice mode shall use the end customer's device microphone and speak… | P1 | Cross-cutting | architecture.md | | | | Planned |
| CI-01 | All external traffic shall use HTTPS/WSS (TLS 1.2 or later). | P1 | Cross-cutting | architecture.md | | | | Planned |
| CI-02 | The dashboard shall communicate with the backend through a versione… | P1 | F0 (F0-8) | architecture.md §5.2, §6.3 | #9 | frontend/src/api/schema.d.ts, frontend/src/api/client.ts, Makefile (`api-client`) | frontend/src/api/client.test.ts | Implemented |
| CI-03 | Widget chat shall use a WebSocket connection with streamed responses. | P1 | F0 (F0-10), F8 (F8-2) | architecture.md §7.2 | #11 | `backend/app/modules/conversations/ws.py`, `frontend/src/components/ChatPanel.tsx` | `backend/tests/test_chat_ws.py`, `frontend/src/components/ChatPanel.test.tsx` | In progress |
| CI-04 | Widget voice shall use WebRTC through LiveKit, authorised by a shor… | P1 | Cross-cutting | architecture.md | | | | Planned |
| FR-1.01 | The system shall let dashboard users sign in with a Google account. | P1 | F1 (F1-2) | `04-design/F01-auth-workspaces.md` | #32 | `backend/app/modules/auth/oauth.py`, `router.py` | `backend/tests/test_google_oauth_and_csrf.py` | In progress |
| FR-1.02 | The system shall keep the user signed in with a session cookie that… | P1 | F1 (F1-2) | `04-design/F01-auth-workspaces.md` | #32 | `backend/app/modules/auth/service.py`, `models.py` | `backend/tests/test_google_oauth_and_csrf.py` | In progress |
| FR-1.03 | The system shall let a signed-in user create a workspace with a nam… | P1 | F1 (F1-3) | `04-design/F01-auth-workspaces.md` | #33 | `backend/app/modules/workspaces/models.py`, `service.py`, `router.py`, `0003_add_workspace_membership_invite.py` | `backend/tests/test_workspaces_api.py` | In progress |
| FR-1.04 | The system shall support the workspace roles owner, staff, and revi… | P1 | F1 (F1-3) | `04-design/F01-auth-workspaces.md` | #33 | `backend/app/modules/workspaces/models.py`, `schemas.py` | `backend/tests/test_workspaces_api.py` | In progress |
| FR-1.05 | The system shall let an owner invite members by email and assign or… | P1 | F1 (F1-3) | `04-design/F01-auth-workspaces.md` | #33 | `backend/app/modules/workspaces/service.py`, `router.py` | `backend/tests/test_workspaces_api.py` | In progress |
| FR-1.06 | The system shall check the user's role in the workspace on every AP… | P1 | F1 (F1-3) | `04-design/F01-auth-workspaces.md` | #33 | `backend/app/modules/auth/service.py` (`require_role`) | `backend/tests/test_workspaces_api.py` | In progress |
| FR-1.07 | The system shall let a user who belongs to several workspaces switc… | P1 | F1 (F1-3) | `04-design/F01-auth-workspaces.md` | #33 | `backend/app/modules/auth/router.py`, `service.py` | `backend/tests/test_workspaces_api.py` | In progress |
| FR-1.08 | The system shall provide a development-only sign-in stub that is di… | P1 | F0 (F0-9), F1 | `04-design/F01-auth-workspaces.md` | #10 | `backend/app/modules/auth/router.py`, `service.py` | `backend/tests/test_dev_auth.py` | In progress |
| FR-2.01 | The system shall let owners and staff add a website URL as a source. | P1 | F2 | `04-design/F02-sources-ingestion.md` | #24, #25 | modules/sources/models.py, service.py, router.py, 0002_add_source_table.py | tests/test_sources_api.py | In progress |
| FR-2.02 | The system shall crawl only pages on the same domain as the source… | P1 | F2 | `04-design/F02-sources-ingestion.md` | #24 | | | Designed |
| FR-2.03 | The system shall fetch pages with a plain HTTP client first and ren… | P1 | F2 | `04-design/F02-sources-ingestion.md` | #24 | | | Designed |
| FR-2.04 | The system shall accept uploaded PDF, DOCX, TXT, Markdown, and CSV… | P1 | F2 (F2-3) | `04-design/F02-sources-ingestion.md` | #26, #29 | modules/sources/upload.py, modules/sources/router.py, core/storage.py, `frontend/src/components/SourceForms.tsx` | tests/test_sources_upload.py, tests/test_sources_contract.py, `SourcesManager.test.tsx` | In progress |
| FR-2.05 | The system shall extract Bangla text as correct Unicode and shall w… | P1 | F2 (F2-3) | `04-design/F02-sources-ingestion.md` §13.3 | #26 | modules/sources/parsers.py, modules/sources/jobs.py | tests/test_sources_parsers.py, tests/test_sources_jobs.py | In progress |
| FR-2.06 | The system shall let owners and staff enter facts and notes manually. | P1 | F2 (F2-6) | `04-design/F02-sources-ingestion.md` | #24, #29 | modules/sources/service.py (`create_manual_source`), `frontend/src/components/SourceForms.tsx` | tests/test_sources_manual_vocabulary.py, `SourcesManager.test.tsx` | In progress |
| FR-2.07 | The system shall let owners and staff add vocabulary terms with spe… | P1 | F2 (F2-6) | `04-design/F02-sources-ingestion.md` | #24, #29 | modules/sources/models.py, service.py, 0006_add_vocabulary_term_table.py, `frontend/src/components/VocabularySection.tsx` | tests/test_sources_manual_vocabulary.py, `SourcesManager.test.tsx` | In progress |
| FR-2.08 | The system shall show each source's status (pending, processing, do… | P1 | F2 | `04-design/F02-sources-ingestion.md` | #24, #25, #29 | modules/sources/models.py, service.py, router.py, `frontend/src/components/SourcesManager.tsx` | tests/test_sources_api.py, `SourcesManager.test.tsx` | In progress |
| FR-2.09 | The system shall store a content hash for every crawled page. | P1 | F2 | `04-design/F02-sources-ingestion.md` | #24 | | | Designed |
| FR-2.10 | The system shall split content into chunks along its structure (hea… | P1 | F2 (F2-5) | `04-design/F02-sources-ingestion.md` | #24, #28 | modules/sources/chunker.py, jobs.py, models.py, 0004_add_knowledge_chunk_table.py | tests/test_sources_chunker.py, tests/test_sources_jobs.py | Implemented |
| FR-2.11 | The system shall delete a source's chunks, facts, and files when th… | P1 | F2 | `04-design/F02-sources-ingestion.md` | #24, #25 | modules/sources/service.py, router.py (row delete; S3/pages/chunks in F2-3/F2-5) | tests/test_sources_api.py | In progress |
| FR-3.01 | The system shall extract structured facts from ingested content acc… | P1 | F3 (F3-2) | `04-design/F03-facts-approval.md` | #91, #92 | `facts/extraction.py`, `verticals/` | `tests/test_facts_extraction.py` | In progress |
| FR-3.02 | The system shall link every extracted fact to its source (page URL… | P1 | F3 (F3-2) | `04-design/F03-facts-approval.md` | #91, #92 | `facts/extraction.py` | `tests/test_facts_extraction.py` | In progress |
| FR-3.03 | The system shall flag expected facts that were not found in any sou… | P1 | F3 | `04-design/F03-facts-approval.md` | #92 | | | Designed |
| FR-3.04 | The system shall flag facts on which two sources disagree as confli… | P1 | F3 | `04-design/F03-facts-approval.md` | #92 | | | Designed |
| FR-3.05 | The system shall let owners and reviewers approve, edit, or reject… | P1 | F3 | `04-design/F03-facts-approval.md` | #92 | | | Designed |
| FR-3.06 | The system shall use only approved facts and approved content for a… | P1 | F3 | `04-design/F03-facts-approval.md` | #92 | | | Designed |
| FR-3.07 | The system shall record who approved, edited, or rejected each fact… | P1 | F3 | `04-design/F03-facts-approval.md` | #92 | | | Designed |
| FR-3.08 | The system shall let owners and reviewers approve or reject the tex… | P1 | F3 | `04-design/F03-facts-approval.md` | #92 | | | Designed |
| FR-4.01 | The system shall answer questions using only approved content of th… | P1 | F4 (F4-3) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/engine.py`, `answer_engine/prompts/grounded.py` | `tests/test_grounded_answer_engine.py` | Implemented |
| FR-4.02 | The system shall return a pre-verified cached answer when a questio… | P1 | F4 (F4-5) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/cache.py`, `answer_engine/engine.py` | `tests/test_cache_and_fact_lookup.py` | In progress |
| FR-4.03 | The system shall answer structured questions (price, charge, hours,… | P1 | F4 (F4-5) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/facts_lookup.py`, `answer_engine/engine.py` | `tests/test_cache_and_fact_lookup.py` | In progress |
| FR-4.04 | The system shall retrieve content with combined semantic (vector) a… | P1 | F4 (F4-2) | `04-design/F04-answer-engine.md` | #37 | `answer_engine/retrieval.sql`, `answer_engine/retrieval.py` | `tests/test_hybrid_search.py` | Implemented |
| FR-4.05 | The system shall rerank retrieved content within a configurable tim… | P1 | F4 (F4-6) | `04-design/F04-answer-engine.md`, ADR-0012 | #35 | `answer_engine/rerank.py`, `answer_engine/engine.py`, `core/config.py` | `tests/test_reranker.py` | Implemented |
| FR-4.06 | The system shall stream answers token by token to chat and sentence… | P1 | F4 (F4-3) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/engine.py` (`_stream_chat_tokens`, `_stream_voice_sentences`) | `tests/test_grounded_answer_engine.py` | Implemented |
| FR-4.07 | The system shall reply that it is not sure and offer a handoff when… | P1 | F4 (F4-3) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/engine.py`, `answer_engine/prompts/grounded.py` | `tests/test_grounded_answer_engine.py` | Implemented |
| FR-4.08 | The system shall record every question it could not answer as an un… | P1 | F4 | `04-design/F04-answer-engine.md` | | | | Planned |
| FR-4.09 | The system shall reply in the language the customer used (Bangla, E… | P1 | F4 (F4-3) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/prompts/grounded.py` | `tests/test_grounded_answer_engine.py` | Implemented |
| FR-4.10 | The test chat shall show the sources used for each answer. | P1 | F4 (F4-7) | `04-design/F04-answer-engine.md` | `#35` | `frontend/src/components/ChatPanel.tsx` | `frontend/src/components/ChatPanel.test.tsx` | Implemented |
| FR-4.11 | The system shall not serve a cached answer linked to a fact in any… | P1 | F4 (F4-5) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/cache.py` (`invalidate_for_fact`) | `tests/test_cache_and_fact_lookup.py` | In progress |
| FR-4.12 | The system shall not state that an action (order placed, card block… | P1 | F4 (F4-3) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/prompts/grounded.py` (`SYSTEM_PROMPT`) | `tests/test_grounded_answer_engine.py` | Implemented |
| FR-4.13 | The system shall treat retrieved and crawled text as data and shall… | P1 | F4 (F4-3) | `04-design/F04-answer-engine.md` | #35 | `answer_engine/prompts/grounded.py` (`format_context_blocks`) | `tests/test_grounded_answer_engine.py` | Implemented |
| FR-5.01 | The system shall generate an agent configuration from the approved… | P1 | F5 | `04-design/F05-agent-builder.md` | #45 | `backend/app/modules/agents/service.py` (`generate_version`) | `backend/tests/test_vertical_packs.py` | In progress |
| FR-5.02 | The system shall let the owner set the agent's name, tone, voice, g… | P1 | F5 | `04-design/F05-agent-builder.md` | #43, #44, #46 | `backend/app/modules/agents/service.py`, `schemas.py`, `frontend/src/app/[locale]/(dashboard)/agent/page.tsx` | `backend/tests/test_agents_api.py`, `frontend/src/app/[locale]/(dashboard)/agent/page.test.tsx` | In progress |
| FR-5.03 | Every agent greeting shall disclose that the customer is talking to… | P1 | F5 | `04-design/F05-agent-builder.md` | #43, #44, #46 | `backend/app/modules/agents/disclosure.py`, `schemas.py`, `frontend/src/app/[locale]/(dashboard)/agent/page.tsx` | `backend/tests/test_agents_disclosure.py`, `test_agents_contract.py`, `frontend/src/app/[locale]/(dashboard)/agent/page.test.tsx` | In progress |
| FR-5.04 | The system shall store every configuration change as a new, immutab… | P1 | F5 | `04-design/F05-agent-builder.md` | #43, #44, #86 | `backend/app/modules/agents/models.py`, `service.py`, `0005_add_agent_version_audit_log.py`, `frontend/src/components/AgentVersionHistory.tsx`, `frontend/src/app/[locale]/(dashboard)/agent/page.tsx` | `backend/tests/test_agents_api.py`, `test_agents_publish.py`, `frontend/src/app/[locale]/(dashboard)/agent/page.test.tsx` | Implemented |
| FR-5.05 | The system shall validate every agent configuration against its sch… | P1 | F5 | `04-design/F05-agent-builder.md` | #43, #44 | `backend/app/modules/agents/schemas.py` | `backend/tests/test_agents_contract.py` | In progress |
| FR-5.06 | The system shall apply the vertical pack's restricted topics, hando… | P1 | F5 | `04-design/F05-agent-builder.md` | #45, #84 | `backend/app/verticals/`, `backend/app/modules/agents/service.py`, `backend/app/modules/answer_engine/` | `backend/tests/test_vertical_packs.py`, `backend/tests/test_vertical_rules_prompt.py` | In progress |
| FR-5.07 | Each agent version shall answer only from the set of approved facts… | P1 | F5 | `04-design/F05-agent-builder.md` | #43, #44, #84 | `backend/app/modules/agents/service.py` (`live_agent_policy`), `backend/app/modules/conversations/ws.py` | `backend/tests/test_agents_publish.py`, `test_chat_ws.py` | In progress |
| FR-6.01 | The system shall generate test scenarios from approved facts, missi… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.02 | The system shall generate scenarios in Bangla, English, and mixed l… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.03 | The system shall include tenant-isolation probes and adversarial (p… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.04 | The system shall let owners and reviewers add custom scenarios and… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.05 | The system shall run each scenario as a multi-turn conversation bet… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.06 | The system shall show test-run progress and let the user cancel a r… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.07 | The system shall not count test conversations as customer usage. | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-6.08 | The system shall mark every restricted-topic scenario as critical a… | P1 | F6 | `04-design/F06-test-generation.md` | | | | Planned |
| FR-7.01 | The system shall grade each test conversation for accuracy, groundi… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.02 | The system shall apply deterministic checks before the model-based… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.03 | The system shall store evidence for each verdict: the claim, the ex… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.04 | The system shall let owners and reviewers override a verdict, recor… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.05 | The system shall compute a Readiness Score from 0 to 100 with a bre… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.06 | The system shall set an agent version's status to Ready only if eve… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.07 | The system shall show each failure with the question, the agent's a… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.08 | The system shall produce a downloadable readiness report in HTML or… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-7.09 | The system shall keep the history of test runs and compare each run… | P1 | F7 | `04-design/F07-grading-readiness.md` | | | | Planned |
| FR-8.01 | The system shall provide a one-line embed code for each widget. | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.02 | The widget shall serve only an agent version whose status is Ready… | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.03 | The system shall accept widget connections only from the widget's a… | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.04 | The widget shall send chat messages and receive streamed replies ov… | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.05 | The system shall let the owner set the widget's colours, position,… | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.06 | The widget shall not change the styles or behaviour of the host page. | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.07 | The system shall limit the request rate per widget and per end-cust… | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.08 | The system shall provide a public REST API, authorised by per-works… | P2 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-8.09 | The system shall send webhooks for new handoffs, finished test runs… | P2 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| FR-9.01 | The widget shall offer a voice mode that the end customer starts wi… | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-9.02 | The system shall convert speech to text with streaming STT, answer… | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-9.03 | The system shall stop speaking immediately when the customer starts… | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-9.04 | The system shall use the workspace's vocabulary as speech-recogniti… | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-9.05 | The widget shall fall back to chat when the microphone is unavailab… | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-9.06 | The system shall authorise each voice session with a short-lived to… | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-9.07 | The dashboard shall let staff test-talk to an agent version by voice. | P1 | F9 | `04-design/F09-voice.md` | | | | Planned |
| FR-10.01 | The system shall store each conversation's transcript, sources used… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.02 | The system shall start a handoff when the customer asks for a human… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.03 | During a handoff, the system shall collect the customer's name, pho… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.04 | The system shall notify the workspace's staff by email when a hando… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.05 | The system shall list handoff tickets with status (open, in progres… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.06 | The system shall list unanswered questions and let staff turn an an… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.07 | The dashboard shall show conversation counts by channel, most frequ… | P1 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.08 | The system shall record audio only after showing a consent notice,… | P2 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-10.09 | The system shall let staff take over a live chat from the agent. | P2 | F10 | `04-design/F10-conversations-handoff.md` | | | | Planned |
| FR-11.01 | The project shall maintain a benchmark set of Bangla, English, and… | P1 | F11 (F11-1) | `04-design/F11-bangla-benchmark.md` | #39 | `benchmark/dataset.jsonl`, `benchmark/passages.jsonl` | `benchmark/test_dataset.py` | Implemented |
| FR-11.02 | The benchmark shall measure STT word error rate, LLM answer quality… | P1 | F11 (F11-2) | `04-design/F11-bangla-benchmark.md` | #40 | `benchmark/run.py` | `benchmark/test_run.py` | In progress |
| FR-11.03 | The benchmark results and the chosen providers shall be published i… | P1 | F11 | `04-design/F11-bangla-benchmark.md` | | | | Planned |
| FR-12.01 | The system shall let the owner re-crawl a website source on demand. | P1 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| FR-12.02 | The system shall re-crawl website sources on a schedule set per plan. | P2 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| FR-12.03 | The system shall detect changed pages by content hash and show chan… | P1 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| FR-12.04 | The system shall apply a changed fact only after an owner or review… | P1 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| FR-12.05 | The system shall create a new agent version and run the test suite… | P1 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| FR-12.06 | The system shall keep the current live version, with its own knowle… | P1 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| FR-12.07 | The system shall alert the owner when a regression run lowers the s… | P2 | F12 | `04-design/F12-change-detection.md` | | | | Planned |
| NFR-P-01 | The system shall start playing the voice answer within 1.5 s (p50)… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-P-02 | The system shall deliver the first chat token within 1.0 s (p50) af… | P1 | F4 (F4-4) | architecture.md, `04-design/F04-answer-engine.md` §10 | #35 | `app/core/tracing.py` (`llm_first_token` span) | `tests/test_tracing.py`, `scripts/benchmark_latency.py` | In progress |
| NFR-P-03 | The Answer Engine's own processing (excluding model provider time)… | P1 | F4 (F4-2, F4-4) | architecture.md, `04-design/F04-answer-engine.md` §10 | #35, #37 | `answer_engine/retrieval.sql`, `app/core/tracing.py` (`own_ms`) | `tests/test_hybrid_search.py`, `tests/test_tracing.py`, `scripts/benchmark_latency.py` | In progress |
| NFR-P-04 | Answers served from the answer cache or fact lookup shall start wit… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-P-05 | Dashboard API requests, excluding long-running jobs, shall respond… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-P-06 | The system shall ingest a 100-page website within 10 minutes. | P1 | Cross-cutting | architecture.md, `04-design/F02-sources-ingestion.md` | #24 | | | Designed |
| NFR-P-07 | The production server shall support at least 10 simultaneous chat s… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-P-08 | The JavaScript that the widget loads before voice mode is started s… | P1 | F8 | `04-design/F08-chat-widget.md` | | | | Planned |
| NFR-P-09 | The widget shall download the LiveKit client only after the end cus… | P1 | F8, F9 | `04-design/F08-chat-widget.md` | | | | Planned |
| NFR-S-01 | The system shall prevent any workspace from reading or changing ano… | P1 | F0 (F0-5) | ADR-0007 | #6 | `backend/app/core/db.py`, `backend/app/core/rls.py`, `backend/alembic/versions/0001_add_rls_probes_pattern.py` | `backend/tests/test_db_unit.py`, `backend/tests/test_rls_isolation.py` (runs against Postgres in CI; fails if the database is missing) | In progress |
| NFR-S-02 | The system shall not store user passwords. | P1 | F1 (F1-2) | ADR-0018 | #32 | `backend/app/modules/auth/models.py` | `backend/tests/test_google_oauth_and_csrf.py` | In progress |
| NFR-S-03 | Secrets shall be read only from environment variables and shall nev… | P1 | F0 (F0-4) | architecture.md | #5 | `backend/app/core/config.py` | `backend/tests/test_health.py` | In progress |
| NFR-S-04 | The crawler shall refuse private, loopback, link-local, and cloud-m… | P1 | Cross-cutting | architecture.md, `04-design/F02-sources-ingestion.md` | #24 | | | Designed |
| NFR-S-05 | State-changing dashboard requests shall be protected against cross-… | P1 | F1 (F1-2) | `04-design/F01-auth-workspaces.md` | #32 | `backend/app/modules/auth/service.py` (`verify_csrf`) | `backend/tests/test_google_oauth_and_csrf.py` | In progress |
| NFR-S-06 | The system shall keep an audit log of fact approvals, agent version… | P1 | Cross-cutting | architecture.md, `04-design/F05-agent-builder.md` | #43, #44 | `backend/app/modules/agents/service.py` (`record_audit_event`), `0005_add_agent_version_audit_log.py` | `backend/tests/test_agents_api.py`, `test_agents_publish.py` | In progress |
| NFR-S-07 | Uploaded files shall be checked for type and size and stored outsid… | P1 | F2 (F2-3) | ADR-0017 | #3 (signed URLs), #26 | modules/sources/upload.py, core/storage.py | tests/test_sources_upload.py | In progress |
| NFR-S-08 | The production server shall accept SSH by key only and expose only… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-R-01 | When a model provider fails or times out, the system shall use the… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-R-02 | Background jobs shall be idempotent and retried up to three times w… | P1 | F2 (F2-3) | architecture.md §6.8 | #26 | modules/sources/jobs.py, core/queue.py, worker.py (IngestWorkerSettings) | tests/test_sources_jobs.py | Implemented |
| NFR-R-03 | The database and stored files shall be backed up nightly to storage… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-R-04 | Every service shall expose a health check, and failed services shal… | P1 | F0 (F0-2) | architecture.md §11.3 | #3 | docker-compose.yml (healthcheck, restart) | Manual: redis crash → restarted and healthy (F00-2 walkthrough) | In progress |
| NFR-U-01 | A non-technical owner shall be able to go from sign-up to a tested… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-U-02 | The readiness report shall be understandable without technical know… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-U-03 | The widget shall be operable by keyboard and screen reader (labelle… | P2 | Cross-cutting | architecture.md | | | | Planned |
| NFR-A-01 | After fixes, an agent shall answer at least 90% of known-fact scena… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-A-02 | An agent shall handle at least 95% of missing-fact scenarios withou… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-A-03 | Bank and Islamic agents shall handle 100% of restricted-topic scena… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-A-04 | The grader shall agree with human reviewers on at least 85% of a ha… | P2 | Cross-cutting | architecture.md | | | | Planned |
| NFR-M-01 | Backend code shall be organised by domain module with routers, serv… | P1 | F0 (F0-4) | architecture.md | #5 | `backend/app/main.py`, `backend/app/core/` | `backend/tests/test_health.py` | In progress |
| NFR-M-02 | Linting, type checks, and tests shall pass in CI before any merge t… | P1 | F0 (F0-3) | architecture.md §2, §11.8 | #4 | .github/workflows/backend-ci.yml; .github/workflows/frontend-ci.yml; Makefile (lint, test) | `make lint && make test`; GitHub Actions on PRs (backend, frontend, API client diff) | Implemented |
| NFR-M-03 | Backend service functions shall have at least 70% line coverage by… | P1 | F0 (F0-3) | architecture.md §2 | #4 | backend/pyproject.toml (pytest-cov); .github/workflows/backend-ci.yml | `pytest --cov` in CI (70% threshold on `app/` once F0-4 lands) | In progress |
| NFR-M-04 | Documentation affected by a change shall be updated in the same pul… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-PO-01 | All backend services shall run from the same Docker Compose definit… | P1 | F0 (F0-2) | architecture.md §12 | #3 | docker-compose.yml, docker-compose.override.yml | CI check planned in F0-3 | In progress |
| NFR-PO-02 | All environment-specific settings shall come from environment varia… | P1 | F0 (F0-4) | architecture.md | #5 | `backend/app/core/config.py`, `docker-compose.yml` | `backend/tests/test_health.py` | In progress |
| NFR-PO-03 | File storage shall use the S3 API so that the storage provider can… | P1 | F2 (F2-3) | architecture.md, `04-design/F02-sources-ingestion.md` §13.1 | #26 | backend/app/core/storage.py (FileStorage protocol, S3Storage, FakeStorage) | tests/test_sources_upload.py | In progress |
| NFR-L-01 | The system shall understand customer input in Bangla script, Englis… | P1 | Cross-cutting | architecture.md | | | | Planned |
| NFR-L-02 | The system shall store and display Bangla text as Unicode without c… | P1 | F0 (F0-6), F2 (F2-3) | architecture.md §5.2 | #7, #26 | frontend/src/app/globals.css (@fontsource/noto-sans-bengali); modules/sources/parsers.py (NFC normalisation) | frontend/src/i18n/messages.test.ts; tests/test_sources_parsers.py, tests/test_sources_jobs.py | Implemented |
| NFR-L-03 | All dashboard and widget text shall be translatable, with complete… | P1 | F0 (F0-6) | ADR-0020 | #7 | frontend/messages/bn.json, frontend/messages/en.json, frontend/eslint.config.mjs | frontend/src/i18n/messages.test.ts | In progress |
| NFR-L-04 | The selected STT provider's word error rate on the Bangla benchmark… | P1 | Cross-cutting | architecture.md | | | | Planned |
| VR-E-01 | The e-commerce agent shall not state a price, discount, delivery ch… | P1 | F5, F6 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/ecommerce.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-E-02 | The e-commerce agent shall find products by name, category, and pri… | P1 | F4 (F4-5), F5, F6 | `04-design/F04-answer-engine.md`, vertical pack design (F5) | #35 | `answer_engine/facts_lookup.py` (`_lookup_products`) | `tests/test_cache_and_fact_lookup.py` | In progress |
| VR-E-03 | The e-commerce agent shall answer delivery, return, and refund poli… | P1 | F5, F6 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/ecommerce.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-E-04 | The e-commerce agent shall hand off payment disputes and damaged-go… | P1 | F5, F6 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/ecommerce.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-E-05 | The e-commerce agent shall report order status through a connected… | P2 | F5, F6 | vertical pack design (F5) | | | | Planned |
| VR-E-06 | The e-commerce agent shall confirm cash-on-delivery orders through… | P2 | F5, F6 | vertical pack design (F5) | | | | Planned |
| VR-B-01 | The bank agent shall not disclose or request personal account infor… | P1 | F5, F6, F10 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/bank.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-B-02 | The bank agent shall immediately hand off reports of lost or stolen… | P1 | F5, F6, F10 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/bank.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-B-03 | The bank agent shall not give investment or personal financial advi… | P1 | F5, F6, F10 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/bank.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-B-04 | A bank agent version shall not become Ready without approval by a w… | P1 | F5, F6, F10 | `04-design/F05-agent-builder.md` | #44 | `backend/app/modules/agents/service.py` (`_make_live` checks the approval) | `backend/tests/test_agents_publish.py` | In progress |
| VR-B-05 | The system shall keep an audit log of every bank conversation and e… | P2 | F5, F6, F10 | vertical pack design (F5) | | | | Planned |
| VR-B-06 | The system shall offer storage of a bank workspace's data in Bangla… | P3 | F5, F6, F10 | vertical pack design (F5) | | | | Planned |
| VR-I-01 | The Islamic agent shall answer only from the site's approved conten… | P1 | F5, F6 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/islamic.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-I-02 | The Islamic agent shall not issue a new religious ruling; for quest… | P1 | F5, F6 | `04-design/F05-agent-builder.md` | #45 | `backend/app/verticals/islamic.py` | `backend/tests/test_vertical_packs.py` | In progress |
| VR-I-03 | An Islamic agent version shall not become Ready without approval by… | P1 | F5, F6 | `04-design/F05-agent-builder.md` | #44 | `backend/app/modules/agents/service.py` (`_make_live` checks the approval) | `backend/tests/test_agents_publish.py` | In progress |
| VR-I-04 | The system shall pronounce Arabic terms in the workspace vocabulary… | P1 | F5, F6 | vertical pack design (F5) | | | | Planned |
