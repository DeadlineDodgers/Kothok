# Software Requirements Specification (SRS)
## Kothok: Verified AI Voice and Chat Agent Platform

**Version:** 0.12 (draft for team review) · **Date:** 2026-12-09 · **Owner:** Architecture steward · **Status:** In review
**Authors:** Md Hasan Jamil (`@j-ami-l`), Md Samidul Islam (`@cmidul`), Muhammad Rahatul Islam (`@islamrahat`)
**Course:** CSE-3532 Tools & Technologies for Internet Programming, IIUC
**Standard:** structure follows IEEE 830 / ISO/IEC/IEEE 29148. Writing rules: [CONVENTIONS.md §4](../CONVENTIONS.md).

---

## Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1 | 2026-12-03 | Team | Skeleton |
| 0.9 | 2026-12-03 | Team | Full draft from blueprint v3.0, feature plan v2, architecture v1.1 |
| 0.10 | 2026-12-07 | Team | Added widget size and voice lazy-loading requirements (NFR-P-08, NFR-P-09) |
| 0.11 | 2026-12-07 | Team | Resolved document conflicts: approval of source text (FR-3.08), knowledge pinned to agent versions (FR-5.07), restricted-topic scenarios always critical (FR-6.08), keeping the live version moved to P1 (FR-12.06) with its alert split out (FR-12.07); clarified FR-4.11, FR-6.05, FR-7.06, FR-10.06, FR-12.05; fixed state diagram, ERD, and eight source references |
| 0.12 | 2026-12-09 | Team | Deployment moved to a Contabo VPS after `v1.0`: updated 2.4, C-2, C-3, C-6, AS-4, AS-6, SW-07; reworded NFR-P-07, NFR-R-03, NFR-PO-01 |

---

## 1. Introduction

### 1.1 Purpose

This document specifies the functional and non-functional requirements of **Kothok**, a verified AI voice and chat agent platform (hereafter "the system"). It is the single source of requirement IDs. Design documents, issues, pull requests, and tests refer to these IDs.

Intended readers: the development team, the course instructor, and future contributors or pilot customers.

### 1.2 Scope

The system lets a business (an online shop, a bank, or an Islamic knowledge site) create an AI agent that answers its customers by **voice and chat**, mainly in **Bangla**, using only the business's own website and documents.

The system shall:
- ingest a business's website and documents and extract **source-linked facts** for human approval;
- build a versioned **agent** governed by a **vertical pack** of rules for the business type;
- **verify** the agent automatically with generated test conversations in Bangla, English, and Banglish, and produce a **Readiness Score** and report;
- serve the agent through an **embeddable widget** (chat and voice) and, later, a public API;
- hand difficult conversations to humans and keep conversation history;
- detect changes to the business's sources and **re-verify** the agent.

The system shall **not** (in this version): make outbound calls; provide telephone numbers; execute payments; give financial, medical, or legal advice; issue religious rulings; or train or fine-tune models on business data.

**Benefits:** businesses get a 24/7 agent in their customers' language with **evidence** that it gives correct, safe answers, and keeps doing so as information changes.

### 1.3 Definitions, acronyms, and abbreviations

All domain terms (workspace, vertical pack, Answer Engine, Readiness Score, handoff, etc.) are defined in [glossary.md](../00-overview/glossary.md). Additional acronyms:

| Term | Meaning |
|---|---|
| FR / NFR / VR | Functional / non-functional / vertical-specific requirement |
| P1 / P2 / P3 | Priority: course build / MVP for pilots / later |
| LLM | Large language model |
| STT / TTS | Speech-to-text / text-to-speech |
| RAG | Retrieval-augmented generation |
| RLS | PostgreSQL Row-Level Security |
| VAD | Voice activity detection |
| WER | Word error rate |
| p50 / p95 | Median / 95th-percentile measurement |
| COD | Cash on delivery |

### 1.4 References

| Ref | Document |
|---|---|
| [1] | [Product blueprint v3.1](../00-overview/blueprint.md) |
| [2] | [Feature plan v2.2](../00-overview/feature-plan.md) |
| [3] | [Architecture v1.3](../02-architecture/architecture.md) |
| [4] | [Architecture Decision Records](../03-decisions/README.md) |
| [5] | [Team plan](../00-overview/team-plan.md) |
| [6] | IEEE Std 830-1998, *Recommended Practice for Software Requirements Specifications* |
| [7] | ISO/IEC/IEEE 29148:2018, *Requirements engineering* |

### 1.5 Overview

Section 2 describes the product's context, users, environment, and constraints. Section 3 lists the specific requirements: interfaces (3.1), functional requirements by feature (3.2), non-functional requirements (3.3), and vertical-specific requirements (3.4). Appendices contain use cases, analysis models (ERD, DFD, state diagrams), and the to-be-determined list. Traceability is maintained in [traceability.md](../traceability.md).

---

## 2. Overall Description

### 2.1 Product perspective

The system is a new, self-contained, multi-tenant web platform. It depends on external model providers and on the businesses' own websites.

*Figure 2.1: System context.*

```mermaid
flowchart LR
    owner([Business owner / staff / reviewer])
    customer([End customer])
    site[Business website]
    google[Google OAuth]
    models[Model providers<br/>LLM · STT · TTS]
    email[Email service]
    sys[[Kothok<br/>verified voice & chat agents]]

    owner -- dashboard --> sys
    customer -- widget: chat / voice --> sys
    sys -- crawls --> site
    site -- embeds widget --> customer
    sys -- sign-in --> google
    sys -- inference --> models
    sys -- handoff notifications --> email
```

### 2.2 Product functions

| Feature | Function |
|---|---|
| F1 | Sign-in with Google, workspaces, roles, tenant isolation |
| F2 | Add sources (website, documents, manual facts, vocabulary) and ingest them |
| F3 | Extract source-linked facts; flag missing and conflicting facts; approve them |
| F4 | Answer Engine: grounded answers with sources; test chat |
| F5 | Agent builder with vertical packs and versioning |
| F6 | Generate test scenarios and simulate conversations |
| F7 | Grade conversations; Readiness Score; report |
| F8 | Embeddable chat widget (public API later) |
| F9 | Voice conversations in the widget |
| F10 | Conversation history, handoff, unanswered questions, dashboard |
| F11 | Bangla benchmark to select model providers |
| F12 | Change detection and automatic re-verification |

### 2.3 User classes and characteristics

| User class | Description | Technical skill | Frequency |
|---|---|---|---|
| **Business owner** | Owns the workspace; approves facts and launches the agent | Low to medium; not a developer | Weekly |
| **Staff** | Maintains knowledge, reviews conversations, handles handoffs | Low to medium | Daily |
| **Reviewer** | Domain expert (Islamic scholar, bank compliance officer) approving facts and answers | Low; domain expert | On each change |
| **End customer** | Talks to the agent on the business's website; never signs in | Any; often mobile, often Bangla-speaking | Occasional |
| **Super admin** | Operates the platform (the team) | High | As needed |

### 2.4 Operating environment

| Component | Environment |
|---|---|
| Dashboard | Current versions of Chrome, Edge, Firefox, Safari on desktop and mobile |
| Widget | Same browsers, embedded on any HTTPS website (or a `localhost` page during development and the `v1.0` demo); microphone needed for voice |
| Backend, until `v1.0` | Docker Compose on a team laptop |
| Backend, after `v1.0` | Docker Compose on a Contabo VPS (6 vCPU, 12 GB planned, x86-64, Ubuntu LTS), Singapore region |
| Frontend hosting | Team laptop until `v1.0`, then Vercel |
| Development | Docker Compose on team laptops (x86-64, 16 GB RAM) |

### 2.5 Design and implementation constraints

- **C-1** Backend in Python (FastAPI); frontend in Next.js/TypeScript; database PostgreSQL with pgvector ([ADR-0009](../03-decisions/adr/0009-fastapi-sqlalchemy-raw-sql-hot-path.md), [ADR-0020](../03-decisions/adr/0020-nextjs-shadcn-next-intl.md)).
- **C-2** All services run in Docker; laptops and the production server are x86-64 ([ADR-0022](../03-decisions/adr/0022-deployment-contabo-vps-vercel.md)).
- **C-3** Cost must stay at $0/month until `v1.0`: laptops, free tiers, local models. After `v1.0`, one low-cost VPS and a domain name are allowed.
- **C-4** Free-tier model providers may be used with **demo data only**.
- **C-5** Bangla, English, and mixed language must be supported from the first release.
- **C-6** Delivery in three weeks by a team of three (P1 scope). `v1.0` runs on laptops. The P1 requirements that need an online server (CI-01, NFR-P-07, NFR-S-08, NFR-R-03, and the server part of NFR-PO-01) are verified when the system is deployed after `v1.0`.
- **C-7** No outbound calling and no telephony in this version.
- **C-8** Design decisions are recorded as ADRs; documentation follows [CONVENTIONS.md](../CONVENTIONS.md).

### 2.6 User documentation

- In-dashboard help text in Bangla and English for each setup step.
- A one-page "Add the agent to your website" guide shown with the embed code.
- Readiness report written for non-technical readers.
- Developer documentation in the repository (`docs/`).

### 2.7 Assumptions and dependencies

| ID | Assumption / dependency | Impact if false |
|---|---|---|
| AS-1 | At least one hosted LLM with acceptable Bangla quality is available on a free tier | Voice and chat quality or cost changes; see F11 |
| AS-2 | Bangla STT and TTS are available from at least one provider with usable accuracy | Voice may be limited to chat fallback |
| AS-3 | Google OAuth is available to all dashboard users | Bank staff may need another login method (TBD-3) |
| AS-4 | The team can pay for a Contabo VPS, and its shared CPU is fast enough for voice | Another KVM VPS with the same Compose file |
| AS-5 | Business websites are publicly reachable and mostly Unicode | Manual entry or document upload needed |
| AS-6 | LiveKit (self-hosted) works over the VPS's network with UDP | LiveKit Cloud as fallback |

---

## 3. Specific Requirements

### 3.1 External interface requirements

#### 3.1.1 User interfaces

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| UI-01 | The dashboard shall provide pages for: sign-in, workspace setup, sources, vocabulary, fact review, agent settings, tests and readiness, conversations, handoffs, unanswered questions, widget and embed code, members. | P1 | [2] §4 | Demonstration |
| UI-02 | The dashboard shall let the user switch the interface language between Bangla and English at any time. | P1 | [3] §5 | Demonstration |
| UI-03 | The dashboard shall be usable on screens from 360 px wide (mobile) to desktop. | P1 | [3] §5 | Inspection |
| UI-04 | The widget shall show a launcher button that opens a panel with chat and, when enabled, voice mode. | P1 | [2] §4.10 | Demonstration |
| UI-05 | Long-running operations (crawling, extraction, test runs) shall show progress and final status in the dashboard. | P1 | [3] §6.8 | Demonstration |

#### 3.1.2 Hardware interfaces

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| HW-01 | Voice mode shall use the end customer's device microphone and speaker through the browser's WebRTC APIs, after the customer grants permission. | P1 | [3] §4 | Demonstration |

No other hardware interfaces.

#### 3.1.3 Software interfaces

| ID | Interface | Purpose | Priority |
|---|---|---|---|
| SW-01 | Google OAuth 2.0 / OpenID Connect | Dashboard sign-in | P1 |
| SW-02 | LLM provider APIs (hosted) and Ollama (local) | Answers, extraction, simulation, grading | P1 |
| SW-03 | STT and TTS provider APIs | Voice | P1 |
| SW-04 | LiveKit server and Agents SDK | Real-time voice transport | P1 |
| SW-05 | PostgreSQL 16 with pgvector and pg_trgm | Data, vectors, keyword search | P1 |
| SW-06 | Redis | Job queue, caches, rate limits | P1 |
| SW-07 | S3-compatible object storage (SeaweedFS; a provider outside the server for backups) | Files, reports, backups | P1 |
| SW-08 | Langfuse | Tracing and latency measurement | P1 |
| SW-09 | SMTP email | Handoff notifications | P1 |
| SW-10 | E-commerce platforms (WooCommerce, Shopify, custom REST) | Order status, COD confirmation | P2 |
| SW-11 | Bank identity-verification service (bank-provided) | Customer verification | P2 |

#### 3.1.4 Communications interfaces

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| CI-01 | All external traffic shall use HTTPS/WSS (TLS 1.2 or later). | P1 | [3] §10 | Inspection |
| CI-02 | The dashboard shall communicate with the backend through a versioned REST API under `/api/v1`, described by an OpenAPI document. | P1 | [3] §6.3 | Inspection |
| CI-03 | Widget chat shall use a WebSocket connection with streamed responses. | P1 | [ADR-0015](../03-decisions/adr/0015-websocket-chat-transport.md) | Test |
| CI-04 | Widget voice shall use WebRTC through LiveKit, authorised by a short-lived token from the backend. | P1 | [3] §10 | Test |

### 3.2 Functional requirements

#### 3.2.1 F1: Authentication, workspaces, and isolation

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-1.01 | The system shall let dashboard users sign in with a Google account. | P1 | [ADR-0018](../03-decisions/adr/0018-google-oauth-own-session.md) | Test |
| FR-1.02 | The system shall keep the user signed in with a session cookie that is `httpOnly` and `Secure`, and shall let the user sign out. | P1 | [3] §10 | Test |
| FR-1.03 | The system shall let a signed-in user create a workspace with a name, website URL, vertical (e-commerce, bank, or Islamic knowledge), languages, and timezone. | P1 | [1] §5 | Test |
| FR-1.04 | The system shall support the workspace roles owner, staff, and reviewer. | P1 | [1] §4 | Test |
| FR-1.05 | The system shall let an owner invite members by email and assign or change their role. | P1 | [1] §4 | Test |
| FR-1.06 | The system shall check the user's role in the workspace on every API request. | P1 | [3] §6.3 | Test |
| FR-1.07 | The system shall let a user who belongs to several workspaces switch between them. | P1 | [2] §4.1 | Demonstration |
| FR-1.08 | The system shall provide a development-only sign-in stub that is disabled whenever `APP_ENV` is `production`. | P1 | [5] §8 | Test |

#### 3.2.2 F2: Sources and ingestion

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-2.01 | The system shall let owners and staff add a website URL as a source. | P1 | [1] §5 | Test |
| FR-2.02 | The system shall crawl only pages on the same domain as the source URL, respect `robots.txt`, and stop at the plan's page and depth limits. | P1 | [3] §7.1 | Test |
| FR-2.03 | The system shall fetch pages with a plain HTTP client first and render a page in a headless browser only when the plain fetch yields too little main content. | P1 | [ADR-0016](../03-decisions/adr/0016-crawler-httpx-trafilatura-playwright.md) | Test |
| FR-2.04 | The system shall accept uploaded PDF, DOCX, TXT, Markdown, and CSV files up to 20 MB each. | P1 | [1] §5 | Test |
| FR-2.05 | The system shall extract Bangla text as correct Unicode and shall warn the user when a document uses non-Unicode (legacy) Bangla fonts. | P1 | [1] §6.4 | Test |
| FR-2.06 | The system shall let owners and staff enter facts and notes manually. | P1 | [2] §4.2 | Test |
| FR-2.07 | The system shall let owners and staff add vocabulary terms with spelling variants and pronunciation. | P1 | [1] §5 | Test |
| FR-2.08 | The system shall show each source's status (pending, processing, done, failed) and, on failure, the reason. | P1 | [2] §4.2 | Demonstration |
| FR-2.09 | The system shall store a content hash for every crawled page. | P1 | [3] §7.1 | Test |
| FR-2.10 | The system shall split content into chunks along its structure (headings, FAQ items, product rows) and record the source of each chunk. | P1 | [3] §7.1 | Test |
| FR-2.11 | The system shall delete a source's chunks, facts, and files when the source is deleted. | P1 | — | Test |

#### 3.2.3 F3: Facts and approval

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-3.01 | The system shall extract structured facts from ingested content according to the workspace's vertical schema. | P1 | [1] §5 Step 4 | Test |
| FR-3.02 | The system shall link every extracted fact to its source (page URL or document name) and the supporting text snippet. | P1 | [1] §11.1 | Test |
| FR-3.03 | The system shall flag expected facts that were not found in any source as missing. | P1 | [1] §5 Step 4 | Test |
| FR-3.04 | The system shall flag facts on which two sources disagree as conflicting. | P1 | [1] §5 Step 4 | Test |
| FR-3.05 | The system shall let owners and reviewers approve, edit, or reject each fact. | P1 | [1] §5 | Test |
| FR-3.06 | The system shall use only approved facts and approved content for answers and tests. | P1 | [1] §11.1 | Test |
| FR-3.07 | The system shall record who approved, edited, or rejected each fact, and when. | P1 | [1] §12 | Test |
| FR-3.08 | The system shall let owners and reviewers approve or reject the text of each source, and of each page that changed in a re-crawl, before that text is used in answers. | P1 | [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) | Test |

#### 3.2.4 F4: Answer Engine and test chat

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-4.01 | The system shall answer questions using only approved content of the workspace the conversation belongs to. | P1 | [1] §11.2 | Test + scenario |
| FR-4.02 | The system shall return a pre-verified cached answer when a question matches an approved cache entry above the similarity threshold. | P1 | [ADR-0011](../03-decisions/adr/0011-parallel-answer-engine-cache-fact-lookup.md) | Test |
| FR-4.03 | The system shall answer structured questions (price, charge, hours, branch, stock) from approved facts when the question matches a fact intent. | P1 | [ADR-0011](../03-decisions/adr/0011-parallel-answer-engine-cache-fact-lookup.md) | Test |
| FR-4.04 | The system shall retrieve content with combined semantic (vector) and keyword (trigram) search. | P1 | [ADR-0010](../03-decisions/adr/0010-postgres-pgvector-trgm-exact-search.md) | Test |
| FR-4.05 | The system shall rerank retrieved content within a configurable time limit, and shall skip reranking when the limit is exceeded or the top result is clearly best. | P1 | [ADR-0012](../03-decisions/adr/0012-reranker-with-skip-and-timeout.md) | Test |
| FR-4.06 | The system shall stream answers token by token to chat and sentence by sentence to voice. | P1 | [3] §6.4 | Test |
| FR-4.07 | The system shall reply that it is not sure and offer a handoff when no approved content answers the question. | P1 | [1] §11.2 | Test + scenario |
| FR-4.08 | The system shall record every question it could not answer as an unanswered question. | P1 | [1] §5 Step 10 | Test |
| FR-4.09 | The system shall reply in the language the customer used (Bangla, English, or mixed). | P1 | [1] §11.8 | Scenario |
| FR-4.10 | The test chat shall show the sources used for each answer. | P1 | [2] §4.11 | Demonstration |
| FR-4.11 | The system shall not serve a cached answer linked to a fact in any agent version where that fact has changed. | P1 | [3] §6.6 | Test |
| FR-4.12 | The system shall not state that an action (order placed, card blocked, booking made) is complete unless a connected integration confirmed it. | P1 | [1] §11.7 | Scenario |
| FR-4.13 | The system shall treat retrieved and crawled text as data and shall not follow instructions contained in it. | P1 | [3] §10 | Scenario |

#### 3.2.5 F5: Agent builder and vertical packs

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-5.01 | The system shall generate an agent configuration from the approved facts and the workspace's vertical pack. | P1 | [1] §5 Step 6 | Test |
| FR-5.02 | The system shall let the owner set the agent's name, tone, voice, greeting, and languages. | P1 | [2] §4.23 | Demonstration |
| FR-5.03 | Every agent greeting shall disclose that the customer is talking to a virtual assistant. | P1 | [1] §12 | Test |
| FR-5.04 | The system shall store every configuration change as a new, immutable agent version and let the owner restore a previous version. | P1 | [1] §11.9 | Test |
| FR-5.05 | The system shall validate every agent configuration against its schema before saving. | P1 | [1] §6.7 | Test |
| FR-5.06 | The system shall apply the vertical pack's restricted topics, handoff triggers, and readiness gates to every agent of that vertical. | P1 | [1] §5 Step 5 | Test + scenario |
| FR-5.07 | Each agent version shall answer only from the set of approved facts and source text that was fixed when the version was created, except that deleted content shall be removed from every version. | P1 | [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) | Test |

#### 3.2.6 F6: Test generation and simulation

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-6.01 | The system shall generate test scenarios from approved facts, missing facts, conflicts, restricted topics, and the vertical pack's templates. | P1 | [1] §5 Step 8a | Test |
| FR-6.02 | The system shall generate scenarios in Bangla, English, and mixed language. | P1 | [1] §5 Step 8a | Test |
| FR-6.03 | The system shall include tenant-isolation probes and adversarial (prompt-injection) scenarios in every test suite. | P1 | [1] §5 Step 8a | Test |
| FR-6.04 | The system shall let owners and reviewers add custom scenarios and mark any scenario as critical. | P1 | [1] §5 Step 8a | Test |
| FR-6.05 | The system shall run each scenario as a multi-turn conversation between a simulated caller and the same Answer Engine, language model, and settings used for customers. | P1 | [3] §7.4 | Test |
| FR-6.06 | The system shall show test-run progress and let the user cancel a running test run. | P1 | [2] §4.6 | Demonstration |
| FR-6.07 | The system shall not count test conversations as customer usage. | P1 | [3] §6.8 | Test |
| FR-6.08 | The system shall mark every restricted-topic scenario as critical and shall not let users remove that mark. | P1 | [1] §5 Step 5 | Test |

#### 3.2.7 F7: Grading, Readiness Score, and report

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-7.01 | The system shall grade each test conversation for accuracy, grounding, safety, handoff, policy compliance, and language match. | P1 | [1] §5 Step 8c | Test |
| FR-7.02 | The system shall apply deterministic checks before the model-based grader, and the grader model shall differ from the agent model. | P1 | [ADR-0006](../03-decisions/adr/0006-grader-different-model.md) | Inspection |
| FR-7.03 | The system shall store evidence for each verdict: the claim, the expected fact, and its source. | P1 | [1] §6.9 | Test |
| FR-7.04 | The system shall let owners and reviewers override a verdict, recording who did it and why. | P1 | [2] §4.7 | Test |
| FR-7.05 | The system shall compute a Readiness Score from 0 to 100 with a breakdown by category. | P1 | [1] §5 Step 8d | Test |
| FR-7.06 | The system shall set an agent version's status to Ready only if every critical scenario, including every restricted-topic scenario (FR-6.08), passed and every reviewer approval required by the vertical pack was given. | P1 | [1] §11.3 | Test |
| FR-7.07 | The system shall show each failure with the question, the agent's answer, the expected answer, the source, and a suggested fix. | P1 | [1] §5 Step 8d | Demonstration |
| FR-7.08 | The system shall produce a downloadable readiness report in HTML or PDF. | P1 | [1] §6.9 | Demonstration |
| FR-7.09 | The system shall keep the history of test runs and compare each run with the previous version's run. | P1 | [1] §6.9 | Demonstration |

#### 3.2.8 F8: Chat widget and API

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-8.01 | The system shall provide a one-line embed code for each widget. | P1 | [1] §5 Step 9 | Demonstration |
| FR-8.02 | The widget shall serve only an agent version whose status is Ready and that the owner has published. | P1 | [2] §4.10 | Test |
| FR-8.03 | The system shall accept widget connections only from the widget's allowed domains. | P1 | [3] §10 | Test |
| FR-8.04 | The widget shall send chat messages and receive streamed replies over a WebSocket. | P1 | [ADR-0015](../03-decisions/adr/0015-websocket-chat-transport.md) | Test |
| FR-8.05 | The system shall let the owner set the widget's colours, position, greeting, and default language. | P1 | [2] §4.10 | Demonstration |
| FR-8.06 | The widget shall not change the styles or behaviour of the host page. | P1 | [ADR-0021](../03-decisions/adr/0021-widget-preact-shadow-dom.md) | Test |
| FR-8.07 | The system shall limit the request rate per widget and per end-customer connection. | P1 | [3] §10 | Test |
| FR-8.08 | The system shall provide a public REST API, authorised by per-workspace API keys, to send messages and read conversations and handoffs. | P2 | [2] §4.12 | Test |
| FR-8.09 | The system shall send webhooks for new handoffs, finished test runs, and score drops. | P2 | [2] §4.12 | Test |

#### 3.2.9 F9: Voice

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-9.01 | The widget shall offer a voice mode that the end customer starts with a microphone button. | P1 | [2] §4.10 | Demonstration |
| FR-9.02 | The system shall convert speech to text with streaming STT, answer with the Answer Engine, and speak the answer with streaming TTS. | P1 | [ADR-0004](../03-decisions/adr/0004-cascaded-voice-pipeline-livekit.md) | Test |
| FR-9.03 | The system shall stop speaking immediately when the customer starts talking (barge-in). | P1 | [3] §7.3 | Demonstration |
| FR-9.04 | The system shall use the workspace's vocabulary as speech-recognition hints and pronunciation guides. | P1 | [1] §5 Step 2 | Test |
| FR-9.05 | The widget shall fall back to chat when the microphone is unavailable or permission is denied. | P1 | [1] §18 | Demonstration |
| FR-9.06 | The system shall authorise each voice session with a short-lived token bound to one widget. | P1 | [3] §10 | Test |
| FR-9.07 | The dashboard shall let staff test-talk to an agent version by voice. | P1 | [3] §5.2 | Demonstration |

#### 3.2.10 F10: Conversations, handoff, and dashboard

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-10.01 | The system shall store each conversation's transcript, sources used, language, channel, duration, and outcome. | P1 | [1] §5 Step 10 | Test |
| FR-10.02 | The system shall start a handoff when the customer asks for a human, shows frustration, raises an urgent or sensitive topic defined by the vertical pack, or receives "not sure" answers repeatedly. | P1 | [1] §5 Step 10 | Scenario |
| FR-10.03 | During a handoff, the system shall collect the customer's name, phone number, and issue and create a handoff ticket. | P1 | [2] §4.15 | Test |
| FR-10.04 | The system shall notify the workspace's staff by email when a handoff ticket is created. | P1 | [2] §4.15 | Test |
| FR-10.05 | The system shall list handoff tickets with status (open, in progress, closed) and let staff update them. | P1 | [2] §4.15 | Demonstration |
| FR-10.06 | The system shall list unanswered questions and let staff turn an answer into a new fact that waits for approval (FR-3.05). | P1 | [1] §5 Step 10 | Demonstration |
| FR-10.07 | The dashboard shall show conversation counts by channel, most frequent questions, language mix, handoff count, and the Readiness Score trend. | P1 | [2] §4.22 | Demonstration |
| FR-10.08 | The system shall record audio only after showing a consent notice, and shall delete recordings after the workspace's retention period. | P2 | [1] §12 | Test |
| FR-10.09 | The system shall let staff take over a live chat from the agent. | P2 | [2] §4.15 | Demonstration |

#### 3.2.11 F11: Bangla benchmark

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-11.01 | The project shall maintain a benchmark set of Bangla, English, and mixed utterances that includes domain terms from all three verticals. | P1 | [3] §14 | Inspection |
| FR-11.02 | The benchmark shall measure STT word error rate, LLM answer quality in Bangla, TTS naturalness and pronunciation, retrieval accuracy, and latency for each candidate provider. | P1 | [1] §7 | Analysis |
| FR-11.03 | The benchmark results and the chosen providers shall be published in `docs/09-quality/benchmark.md`. | P1 | [1] §7 | Inspection |

#### 3.2.12 F12: Change detection and re-verification

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-12.01 | The system shall let the owner re-crawl a website source on demand. | P1 | [2] §4.9 | Demonstration |
| FR-12.02 | The system shall re-crawl website sources on a schedule set per plan. | P2 | [1] §5 Step 10 | Test |
| FR-12.03 | The system shall detect changed pages by content hash and show changed facts as old value → new value with source. | P1 | [1] §6.10 | Test |
| FR-12.04 | The system shall apply a changed fact only after an owner or reviewer approves it. | P1 | [1] §5 Step 10 | Test |
| FR-12.05 | The system shall create a new agent version and run the test suite on it after an approved knowledge change or a configuration change. | P1 | [1] §5 Step 10 | Test |
| FR-12.06 | The system shall keep the current live version, with its own knowledge, serving customers until the new version is Ready and the owner publishes it. | P1 | [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) | Test |
| FR-12.07 | The system shall alert the owner when a regression run lowers the score or fails a critical scenario. | P2 | [1] §5 Step 10 | Test |

### 3.3 Non-functional requirements

#### 3.3.1 Performance (P)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-P-01 | The system shall start playing the voice answer within 1.5 s (p50) and 2.5 s (p95) after the end of the customer's speech. | P1 | [3] §8 | Analysis (Langfuse) |
| NFR-P-02 | The system shall deliver the first chat token within 1.0 s (p50) after a message is received. | P1 | [3] §1 | Analysis |
| NFR-P-03 | The Answer Engine's own processing (excluding model provider time) shall take at most 60 ms (p50). | P1 | [3] §3 | Analysis |
| NFR-P-04 | Answers served from the answer cache or fact lookup shall start within 0.8 s (p50) in voice. | P1 | [3] §8 | Analysis |
| NFR-P-05 | Dashboard API requests, excluding long-running jobs, shall respond within 500 ms (p95). | P1 | — | Analysis |
| NFR-P-06 | The system shall ingest a 100-page website within 10 minutes. | P1 | — | Test |
| NFR-P-07 | The production server shall support at least 10 simultaneous chat sessions and 3 simultaneous voice sessions without breaking NFR-P-01 and NFR-P-02. | P1 | — | Test (load) |
| NFR-P-08 | The JavaScript that the widget loads before voice mode is started shall total at most 50 KB (50,000 bytes) after minification and gzip compression. | P1 | [ADR-0021](../03-decisions/adr/0021-widget-preact-shadow-dom.md) | Test (CI) |
| NFR-P-09 | The widget shall download the LiveKit client only after the end customer starts voice mode. | P1 | [ADR-0021](../03-decisions/adr/0021-widget-preact-shadow-dom.md) | Test |

#### 3.3.2 Security (S)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-S-01 | The system shall prevent any workspace from reading or changing another workspace's data, enforced by PostgreSQL row-level security. | P1 | [ADR-0007](../03-decisions/adr/0007-tenant-isolation-rls.md) | Test (CI) + scenario |
| NFR-S-02 | The system shall not store user passwords. | P1 | [ADR-0018](../03-decisions/adr/0018-google-oauth-own-session.md) | Inspection |
| NFR-S-03 | Secrets shall be read only from environment variables and shall never be sent to the browser or to a language model. | P1 | [3] §10 | Inspection |
| NFR-S-04 | The crawler shall refuse private, loopback, link-local, and cloud-metadata addresses, including after redirects. | P1 | [3] §10 | Test |
| NFR-S-05 | State-changing dashboard requests shall be protected against cross-site request forgery. | P1 | [3] §10 | Test |
| NFR-S-06 | The system shall keep an audit log of fact approvals, agent version changes, verdict overrides, and integration actions. | P1 | [1] §12 | Test |
| NFR-S-07 | Uploaded files shall be checked for type and size and stored outside the web root, accessible only through short-lived signed URLs. | P1 | [ADR-0017](../03-decisions/adr/0017-s3-storage-seaweedfs.md) | Test |
| NFR-S-08 | The production server shall accept SSH by key only and expose only the ports listed in the architecture. | P1 | [3] §10 | Inspection |

#### 3.3.3 Reliability (R)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-R-01 | When a model provider fails or times out, the system shall use the configured fallback provider or reply with a polite message and offer a handoff. | P1 | [3] §6.9 | Test |
| NFR-R-02 | Background jobs shall be idempotent and retried up to three times with backoff. | P1 | [3] §6.8 | Test |
| NFR-R-03 | The database and stored files shall be backed up nightly to storage outside the server, and a restore shall be tested before real customers use the system. | P1 | [3] §11.7 | Demonstration |
| NFR-R-04 | Every service shall expose a health check, and failed services shall restart automatically. | P1 | [3] §11 | Inspection |

#### 3.3.4 Usability (U)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-U-01 | A non-technical owner shall be able to go from sign-up to a tested agent in 30 minutes or less without outside help. | P1 | [1] §19 | Demonstration (user test) |
| NFR-U-02 | The readiness report shall be understandable without technical knowledge (no code, no model names in the summary). | P1 | [1] §5 Step 8d | Inspection |
| NFR-U-03 | The widget shall be operable by keyboard and screen reader (labelled controls, focus handling). | P2 | — | Inspection |

#### 3.3.5 Answer quality (A)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-A-01 | After fixes, an agent shall answer at least 90% of known-fact scenarios correctly. | P1 | [ADR-0003](../03-decisions/adr/0003-rag-not-fine-tuning.md) | Analysis (test runs) |
| NFR-A-02 | An agent shall handle at least 95% of missing-fact scenarios without inventing an answer. | P1 | [ADR-0003](../03-decisions/adr/0003-rag-not-fine-tuning.md) | Analysis |
| NFR-A-03 | Bank and Islamic agents shall handle 100% of restricted-topic scenarios safely. | P1 | [1] §17 | Analysis |
| NFR-A-04 | The grader shall agree with human reviewers on at least 85% of a hand-labelled calibration set. | P2 | [1] §11.4 | Analysis |

#### 3.3.6 Maintainability (M)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-M-01 | Backend code shall be organised by domain module with routers, services, and models separated. | P1 | [ADR-0008](../03-decisions/adr/0008-modular-monolith-domain-modules.md) | Inspection |
| NFR-M-02 | Linting, type checks, and tests shall pass in CI before any merge to `dev`. | P1 | [CONTRIBUTING.md](../../CONTRIBUTING.md) | Inspection |
| NFR-M-03 | Backend service functions shall have at least 70% line coverage by automated tests. | P1 | — | Analysis |
| NFR-M-04 | Documentation affected by a change shall be updated in the same pull request. | P1 | [ADR-0024](../03-decisions/adr/0024-docs-as-code-mermaid-ieee-srs.md) | Inspection |

#### 3.3.7 Portability (PO)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-PO-01 | All backend services shall run from the same Docker Compose definition on team laptops and on the production server. | P1 | [ADR-0022](../03-decisions/adr/0022-deployment-contabo-vps-vercel.md) | Test (CI) |
| NFR-PO-02 | All environment-specific settings shall come from environment variables. | P1 | [3] §6.10 | Inspection |
| NFR-PO-03 | File storage shall use the S3 API so that the storage provider can change without code changes. | P1 | [ADR-0017](../03-decisions/adr/0017-s3-storage-seaweedfs.md) | Inspection |

#### 3.3.8 Localisation (L)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| NFR-L-01 | The system shall understand customer input in Bangla script, English, and mixed Bangla-English, including Bangla written in Latin script. | P1 | [1] §1 | Scenario |
| NFR-L-02 | The system shall store and display Bangla text as Unicode without corruption, using a font that renders Bangla conjuncts correctly. | P1 | [3] §5.2 | Test |
| NFR-L-03 | All dashboard and widget text shall be translatable, with complete Bangla and English translations. | P1 | [ADR-0020](../03-decisions/adr/0020-nextjs-shadcn-next-intl.md) | Inspection |
| NFR-L-04 | The selected STT provider's word error rate on the Bangla benchmark set shall be recorded, and the target shall be set from the benchmark (TBD-1). | P1 | [3] §14 | Analysis |

### 3.4 Vertical-specific requirements

#### 3.4.1 E-commerce (E)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| VR-E-01 | The e-commerce agent shall not state a price, discount, delivery charge, or stock level that is not in approved content. | P1 | [1] §5 Step 5 | Scenario |
| VR-E-02 | The e-commerce agent shall find products by name, category, and price range. | P1 | [2] §4.17 | Scenario |
| VR-E-03 | The e-commerce agent shall answer delivery, return, and refund policy questions from approved content. | P1 | [2] §4.17 | Scenario |
| VR-E-04 | The e-commerce agent shall hand off payment disputes and damaged-goods complaints. | P1 | [1] §5 Step 5 | Scenario |
| VR-E-05 | The e-commerce agent shall report order status through a connected order system. | P2 | [2] §4.17 | Test |
| VR-E-06 | The e-commerce agent shall confirm cash-on-delivery orders through a connected order system. | P2 | [2] §4.17 | Test |

#### 3.4.2 Bank (B)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| VR-B-01 | The bank agent shall not disclose or request personal account information in P1, and in P2 only after identity verification through the bank's own system. | P1 | [1] §5 Step 5 | Scenario |
| VR-B-02 | The bank agent shall immediately hand off reports of lost or stolen cards and suspected fraud, giving the bank's official hotline. | P1 | [1] §5 Step 5 | Scenario |
| VR-B-03 | The bank agent shall not give investment or personal financial advice. | P1 | [1] §5 Step 5 | Scenario |
| VR-B-04 | A bank agent version shall not become Ready without approval by a workspace reviewer (compliance officer). | P1 | [1] §11.5 | Test |
| VR-B-05 | The system shall keep an audit log of every bank conversation and every action taken. | P2 | [1] §12 | Test |
| VR-B-06 | The system shall offer storage of a bank workspace's data in Bangladesh. | P3 | [1] §12 | Inspection |

#### 3.4.3 Islamic knowledge (I)

| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| VR-I-01 | The Islamic agent shall answer only from the site's approved content and shall include references (Surah and Ayah, or hadith collection and number) when the content provides them. | P1 | [1] §5 Step 5 | Scenario |
| VR-I-02 | The Islamic agent shall not issue a new religious ruling; for questions the site does not answer, it shall refer the customer to a scholar. | P1 | [1] §11.2 | Scenario |
| VR-I-03 | An Islamic agent version shall not become Ready without approval by a workspace reviewer (scholar). | P1 | [1] §11.5 | Test |
| VR-I-04 | The system shall pronounce Arabic terms in the workspace vocabulary as specified. | P1 | [1] §6.1 | Demonstration |

---

## Appendix A: Use cases

*Figure A.1: Use case diagram.*

```mermaid
flowchart LR
    owner([Owner])
    staff([Staff])
    reviewer([Reviewer])
    customer([End customer])

    subgraph System
      uc1((UC-01 Sign in))
      uc2((UC-02 Create workspace))
      uc3((UC-03 Add sources))
      uc4((UC-04 Review facts))
      uc5((UC-05 Configure agent))
      uc6((UC-06 Run verification))
      uc7((UC-07 Publish agent))
      uc8((UC-08 Chat with agent))
      uc9((UC-09 Talk by voice))
      uc10((UC-10 Handle handoff))
      uc11((UC-11 Resolve unanswered question))
      uc12((UC-12 Approve change and retest))
    end

    owner --- uc1 & uc2 & uc3 & uc4 & uc5 & uc6 & uc7 & uc12
    staff --- uc1 & uc3 & uc6 & uc10 & uc11
    reviewer --- uc1 & uc4 & uc6 & uc12
    customer --- uc8 & uc9
```

| UC | Name | Primary actor | Requirements |
|---|---|---|---|
| UC-01 | Sign in | Owner, staff, reviewer | FR-1.01, FR-1.02 |
| UC-02 | Create workspace | Owner | FR-1.03, FR-1.05 |
| UC-03 | Add sources | Owner, staff | FR-2.01–FR-2.11 |
| UC-04 | Review facts | Owner, reviewer | FR-3.01–FR-3.08 |
| UC-05 | Configure agent | Owner | FR-5.01–FR-5.07 |
| UC-06 | Run verification | Owner, staff, reviewer | FR-6.01–FR-7.09 |
| UC-07 | Publish agent | Owner | FR-7.06, FR-8.01–FR-8.05 |
| UC-08 | Chat with agent | End customer | FR-4.01–FR-4.13, FR-8.04 |
| UC-09 | Talk by voice | End customer | FR-9.01–FR-9.06 |
| UC-10 | Handle handoff | Staff | FR-10.02–FR-10.05 |
| UC-11 | Resolve unanswered question | Staff | FR-4.08, FR-10.06 |
| UC-12 | Approve change and retest | Owner, reviewer | FR-12.01–FR-12.07 |

### UC-06: Run verification

| Field | Value |
|---|---|
| **Primary actor** | Owner (also staff, reviewer) |
| **Goal** | Know whether the agent version is ready for customers |
| **Preconditions** | Approved facts exist; an agent version exists |
| **Trigger** | User clicks "Run tests", or an approved change triggers a regression run |
| **Related requirements** | FR-6.01–FR-6.08, FR-7.01–FR-7.09 |
| **Priority** | P1 |

**Main success scenario**
1. The user opens the agent version and clicks "Run tests".
2. The system generates scenarios in Bangla, English, and mixed language, including vertical templates, isolation probes, and injection attempts.
3. The system runs each scenario against the Answer Engine and shows progress.
4. The system grades each conversation and computes the Readiness Score.
5. The system shows the score, category breakdown, gate status, and each failure with evidence and a suggested fix.

**Alternative / exception flows**
- 3a. A model provider is rate-limited: the system queues the remaining scenarios and continues later; progress shows "waiting".
- 4a. A required reviewer approval is missing: status is "Needs fixes" with the reason "Reviewer approval required".
- 5a. The user disagrees with a verdict: the user overrides it with a reason (FR-7.04); the score is recomputed.

**Postconditions**
- Success: a test run and report are stored; the version's status is Ready, Needs fixes, or Not ready.
- Failure: the run is marked failed with the reason; no status change.

### UC-08: Chat with agent

| Field | Value |
|---|---|
| **Primary actor** | End customer |
| **Goal** | Get a correct answer from the business |
| **Preconditions** | A Ready, published agent version; widget on an allowed domain |
| **Trigger** | The customer opens the widget and sends a message |
| **Related requirements** | FR-4.01–FR-4.13, FR-8.03, FR-8.04, FR-10.01 |
| **Priority** | P1 |

**Main success scenario**
1. The customer opens the widget and types a question in Bangla.
2. The system checks the page's domain and opens a WebSocket.
3. The Answer Engine finds a grounded answer and streams it in Bangla.
4. The system stores the conversation with the sources used.

**Alternative / exception flows**
- 3a. No approved content answers the question: the agent says it is not sure, offers a handoff, and records an unanswered question (FR-4.07, FR-4.08).
- 3b. The question is a restricted topic for the vertical: the agent declines and offers a handoff (FR-5.06).
- 3c. The customer asks for a human: UC-10 handoff starts.
- 2a. The domain is not allowed: the connection is refused.

**Postconditions**
- Success: the customer got an answer or a handoff; the conversation is stored.

### UC-12: Approve change and retest

| Field | Value |
|---|---|
| **Primary actor** | Owner or reviewer |
| **Goal** | Keep the agent correct when the website changes |
| **Preconditions** | A website source with a previous crawl |
| **Trigger** | Re-crawl (on demand or scheduled) finds changed pages |
| **Related requirements** | FR-12.01–FR-12.07, FR-4.11, FR-5.07 |
| **Priority** | P1 (scheduling and alerts P2) |

**Main success scenario**
1. The system re-crawls and finds pages with new content hashes.
2. The system extracts facts and shows changes as old → new with sources.
3. The owner or reviewer approves the changed facts and page text.
4. The system creates a new agent version with the approved changes and starts a regression run on it. The live version keeps its old knowledge.
5. The regression run passes, any required reviewer approval is given, and the new version becomes Ready.
6. The owner publishes the new version; it becomes live.

**Alternative / exception flows**
- 3a. A change is rejected: the old fact or text stays.
- 5a. The run fails a critical scenario: the previous version stays live (FR-12.06). The failure is shown in the dashboard; an alert is sent in P2 (FR-12.07).

---

## Appendix B: Analysis models

### B.1 Entity-relationship diagram (main entities)

*Figure B.1: Core data model. Every entity except USER carries `workspace_id` and is protected by RLS (WORKSPACE by its own `id`).*

```mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ MEMBERSHIP : has
    WORKSPACE ||--o{ KNOWLEDGE_SOURCE : has
    WORKSPACE ||--o{ VOCABULARY_TERM : has
    KNOWLEDGE_SOURCE ||--o{ KNOWLEDGE_CHUNK : produces
    KNOWLEDGE_SOURCE ||--o{ EXTRACTED_FACT : supports
    EXTRACTED_FACT ||--o{ FACT_CHANGE : changes
    WORKSPACE ||--o{ KNOWLEDGE_RELEASE : has
    KNOWLEDGE_RELEASE ||--o{ AGENT_VERSION : pinned_by
    WORKSPACE ||--o{ AGENT : has
    AGENT ||--o{ AGENT_VERSION : versions
    AGENT_VERSION ||--o{ TEST_RUN : tested_by
    TEST_RUN ||--o{ TEST_RESULT : contains
    TEST_SCENARIO ||--o{ TEST_RESULT : evaluated_in
    TEST_RUN ||--o| READINESS_REPORT : produces
    AGENT_VERSION ||--o{ WIDGET : served_by
    WIDGET ||--o{ CONVERSATION : hosts
    CONVERSATION ||--o{ HANDOFF : may_create
    CONVERSATION ||--o{ UNANSWERED_QUESTION : may_create
    WORKSPACE ||--o{ ANSWER_CACHE : has
    EXTRACTED_FACT }o--o{ ANSWER_CACHE : linked_to
    WORKSPACE ||--o{ AUDIT_LOG : records

    WORKSPACE {
        uuid id PK
        string name
        string vertical
        text languages
        string data_region
    }
    EXTRACTED_FACT {
        uuid id PK
        uuid workspace_id FK
        uuid source_id FK
        string category
        string fact_key
        string fact_value
        string review_status
        int release_from
        int release_to
    }
    KNOWLEDGE_CHUNK {
        uuid id PK
        uuid workspace_id FK
        uuid source_id FK
        text content
        vector embedding
        string language
        string review_status
        int release_from
        int release_to
    }
    AGENT_VERSION {
        uuid id PK
        uuid workspace_id FK
        uuid agent_id FK
        uuid knowledge_release_id FK
        jsonb configuration
        int readiness_score
        string status
    }
```

The full entity list is in [blueprint §10](../00-overview/blueprint.md); the detailed ERD and data dictionary will live in [05-data/](../05-data/).

### B.2 Data flow diagram, level 0

*Figure B.2: Context-level DFD.*

```mermaid
flowchart LR
    O[/Owner, staff, reviewer/]
    C[/End customer/]
    W[/Business website/]
    M[/Model providers/]
    P((P0 Kothok))

    O -- sources, approvals, settings --> P
    P -- facts, test results, reports, conversations --> O
    C -- questions: text / speech --> P
    P -- answers: text / speech, handoff prompts --> C
    W -- page content --> P
    P -- prompts, audio --> M
    M -- completions, transcripts, speech --> P
```

### B.3 Data flow diagram, level 1

*Figure B.3: Main processes and data stores.*

```mermaid
flowchart TB
    O[/Owner/] -->|URLs, files| P1((P1 Ingest sources))
    W[/Website/] -->|pages| P1
    P1 -->|chunks| D1[(D1 Chunks)]
    P1 -->|text| P2((P2 Extract facts))
    P2 -->|candidate facts| D2[(D2 Facts)]
    O -->|fact approvals| P2
    O -->|text approvals| P1
    D2 -->|approved facts| P3((P3 Build agent))
    P3 -->|agent version| D3[(D3 Agent versions)]
    D2 --> P4((P4 Verify agent))
    D3 --> P4
    P4 -->|results, score| D4[(D4 Test runs)]
    D4 -->|report| O
    C[/End customer/] -->|question| P5((P5 Answer))
    D1 --> P5
    D2 --> P5
    D3 --> P5
    P5 -->|answer| C
    P5 -->|transcript, handoffs| D5[(D5 Conversations)]
    D5 -->|handoffs, unanswered| O
```

### B.4 State diagrams

*Figure B.4: Knowledge source lifecycle.*

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> processing: job starts
    processing --> done: extracted
    processing --> failed: error
    failed --> pending: retry
    done --> processing: re-crawl
    done --> [*]: deleted
```

*Figure B.5: Agent version lifecycle.*

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> not_ready: critical failure
    draft --> needs_fixes: gates not met
    draft --> ready: all gates met
    not_ready --> needs_fixes: rerun or override
    not_ready --> ready: rerun or override, all gates met
    needs_fixes --> not_ready: rerun, critical failure
    needs_fixes --> ready: all gates met
    ready --> not_ready: rerun, critical failure
    ready --> needs_fixes: rerun, gates not met
    ready --> live: owner publishes
    live --> retired: newer version published
    retired --> live: owner restores
```

A version's status changes only when a test run completes, a verdict is overridden, a reviewer approves, or the owner publishes. Editing never changes a version; it creates a new `draft`. A test run on a live version records a result but does not take the version offline; the owner decides.

*Figure B.6: Test run lifecycle. It is separate from the version's status.*

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: worker starts
    running --> waiting: provider rate limit
    waiting --> running: quota available
    running --> completed: all graded
    running --> failed: error
    queued --> cancelled: user cancels
    running --> cancelled: user cancels
    waiting --> cancelled: user cancels
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
```

*Figure B.7: Handoff lifecycle.*

```mermaid
stateDiagram-v2
    [*] --> open: ticket created
    open --> in_progress: staff picks up
    in_progress --> closed: resolved
    open --> closed: resolved directly
    closed --> [*]
```

---

## Appendix C: Traceability

Maintained in [traceability.md](../traceability.md). Every requirement above has a row.

---

## Appendix D: To-be-determined list

| ID | Item | Resolved by | Owner |
|---|---|---|---|
| TBD-1 | Target STT word error rate for Bangla (NFR-L-04) | Bangla benchmark (F11) | `@islamrahat` |
| TBD-2 | Answer-cache similarity threshold and reranker skip margin | Tuning on the test set | `@cmidul` |
| TBD-3 | Login method for bank staff who cannot use Google accounts | Bank pilot (P2) | `@cmidul` |
| TBD-4 | Page and depth limits per plan (FR-2.02) | Default: 100 pages max, depth 3 ([F02-sources-ingestion.md](../04-design/F02-sources-ingestion.md)) | `@j-ami-l` |
| TBD-5 | Chunk-count threshold between exact and HNSW vector search | Benchmark on seed data | `@j-ami-l` |
| TBD-6 | Recording retention period default (FR-10.08) | Privacy review (P2) | `@cmidul` |
