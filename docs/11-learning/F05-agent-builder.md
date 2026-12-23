# F05: Agent Builder & Vertical Packs, Walkthrough

**Version:** 0.2 · **Date:** 2026-12-22 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [F05-agent-builder.md](../04-design/F05-agent-builder.md) · **Level:** Standard · **Issue:** [#42](https://github.com/DeadlineDodgers/Kothok/issues/42) (F5-1: [#43](https://github.com/DeadlineDodgers/Kothok/issues/43))

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Each business in Kothok needs its own AI agent personality (name, tone, voice, greeting) while strictly obeying the safety rules of its industry (`ecommerce`, `bank`, or `islamic`). Feature F5 saves every configuration change as a **new immutable version** pinned to a specific knowledge release, enforces vertical safety rules and AI-disclosure greetings, and records every change in a shared **audit log**.

*Figure 1: How agent versions and vertical packs fit together.*

```mermaid
flowchart TB
    A[Owner edits agent settings] --> B[Schema + AI-disclosure check]
    B --> C[Vertical pack rules attached]
    C --> D[New immutable agent_version saved]
    D --> E[Entry written to audit_log]
    E --> F[Ready + reviewer gate -> live]
```

*This diagram shows how every configuration change is validated against the vertical pack, saved as a new immutable version, and recorded in the audit log.*

**Planned files**

```
docs/04-design/F05-agent-builder.md         Full design doc, API contract, ERD, vertical rules
backend/app/modules/agents/__init__.py      Agents module package
backend/app/modules/agents/schemas.py       Pydantic v2 contracts (AgentVersionRead, AuditLogRead, ...)
backend/app/modules/agents/router.py        /api/v1/agents/* and /api/v1/audit-logs routes
backend/app/modules/agents/service.py       Stubbed service handlers (real DB in F5-2)
backend/app/verticals/__init__.py           Vertical packs package (populated in F5-3)
backend/tests/test_agents_contract.py       Contract & auth (401) tests for F5-1
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [F05-agent-builder.md](../04-design/F05-agent-builder.md) | Defines the API contract, `agent_version` & `audit_log` tables, and vertical gates |
| [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) | Explains why each `agent_version` is pinned to a `knowledge_release` |
| [SRS §3 FR-5 & Appendix C](../01-requirements/srs.md) | Lists `FR-5.01`–`FR-5.07`, `NFR-S-06`, and all `VR-*` vertical rules |

## 2. The skeleton

**Run it:** `make lint && make test` (or `make up` and call `POST /api/v1/agents/versions` after `POST /api/v1/auth/dev-login`).

*Figure 2: One request through the real files.*

```mermaid
sequenceDiagram
    participant U as User
    participant R as router.py
    participant A as require_role("owner")
    participant S as service.py
    U->>R: POST /api/v1/agents/versions
    R->>A: check session cookie & role
    A-->>R: workspace_id, user_id
    R->>S: create_version(workspace_id, user_id, body)
    S-->>R: example AgentVersionRead (draft)
    R-->>U: 201 Created
```

**Actual files added in Stage 2**

```
backend/app/modules/agents/__init__.py      Agents module package
backend/app/modules/agents/schemas.py       Pydantic v2 contracts (AgentVersionRead, VerticalPackRead, AuditLogRead)
backend/app/modules/agents/router.py        /api/v1/agents/* and /api/v1/audit-logs routes
backend/app/modules/agents/service.py       Stub handlers returning fixed example data
backend/app/verticals/__init__.py           Vertical packs package (populated in F5-3)
backend/app/main.py                         Registers agents_router under /api/v1
backend/tests/test_agents_contract.py       Proves 401 without cookie and contract shapes with cookie
frontend/src/api/schema.d.ts                Regenerated via make api-client
```

**Tour** (in the order the code runs)

1. [backend/app/main.py](../../backend/app/main.py): mounts `agents_router` under `/api/v1`.
2. [backend/app/modules/agents/router.py](../../backend/app/modules/agents/router.py): checks `require_role(...)` from the session cookie and passes `user.workspace_id` to the service.
3. [backend/app/modules/agents/schemas.py](../../backend/app/modules/agents/schemas.py): defines the exact Pydantic v2 request/response shapes and SRS status literals (`draft | not_ready | needs_fixes | ready | live | retired`).
4. [backend/app/modules/agents/service.py](../../backend/app/modules/agents/service.py): returns fixed example data (`TODO(#44)` / `TODO(#45)` mark where F5-2 and F5-3 replace each stub).
5. [backend/tests/test_agents_contract.py](../../backend/tests/test_agents_contract.py): verifies `401` without a session cookie and the contract shapes with an owner session.

**Still fake:** All `service.py` functions return hardcoded example `AgentVersionRead` / `VerticalPackRead` / `AuditLogRead` objects; `F5-2` replaces them with real DB tables, RLS, and `audit_log`, and `F5-3` populates `backend/app/verticals/`.

## 3. Build log

### F5-1: Agent design and contract

- **What changed:** Added the design doc, the API shapes in `schemas.py`, and routes that returned example data.
- **Why this way:** Teammates could build against the API before the tables existed.
- **Rejected:** Letting the browser send `knowledge_release`; the server sets it (FR-5.07).
- **Read this file:** [schemas.py](../../backend/app/modules/agents/schemas.py)

### F5-2 slice A: Saved versions and the audit log

- **What changed:** Migration `0005_add_agent_version_audit_log.py` adds the `agent_version` and `audit_log` tables. Saving settings now writes a real new version and an audit entry. A greeting that hides the virtual assistant is rejected.
- **Why this way:** The database itself refuses to change old versions or audit entries, so a bug in our code cannot rewrite history. The version and its audit entry are saved in one transaction, so one never exists without the other.
- **Rejected:** Protecting history only in Python code; retrying when two saves pick the same number (saves take turns with a lock instead).
- **Not built yet:** Publish and restore answer `501` until slice B. The vertical pack rules are still fake (F5-3).
- **Read this file:** [service.py](../../backend/app/modules/agents/service.py), function `_save_draft`

### F5-2 slice B: Publish and restore

- **What changed:** Publish makes a `ready` version live. Restore makes a `retired` version live again with its old settings and knowledge. Both retire the version they replace and write an audit entry, in one transaction. Bank and Islamic versions need a reviewer's approval.
- **Why this way:** Customers never see two live versions or none in the middle of a swap. The database allows only one live version, so two clicks at once cannot break it.
- **Rejected:** Copying an old version into a new one on restore (it would lose the tested knowledge release).
- **Still fake:** Nothing sets `ready` yet (F6 and F7 will), and chat does not read the live version yet.
- **Read this file:** [service.py](../../backend/app/modules/agents/service.py), function `_make_live`

### F5-2 slice C: Chat uses the live version

- **What changed:** For each question, chat looks up the live version and answers from its knowledge release.
- **Why this way:** Looking it up for every question means a publish or restore works at once, even in an open chat.
- **Rejected:** Reading it once when the chat opens (an old tab would keep old answers); saving it in Redis (one more thing to keep in sync for a small, indexed query).
- **Still fake:** Every version gets release 1 until F3-6 creates real knowledge releases.
- **Read this file:** [ws.py](../../backend/app/modules/conversations/ws.py), function `chat_socket`

### F5-3: Vertical packs

- **What changed:** Each business type (`ecommerce`, `bank`, `islamic`) has a pack with its restricted topics, handoff triggers, rules, default tone, and greetings. New versions save the rules, and publishing reads the approval rule from the pack.
- **Why this way:** The packs are code reviewed in Git, so a workspace cannot weaken its own safety rules.
- **Rejected:** Keeping packs in a database table; keeping a second list of verticals that need approval in `agents/service.py`.
- **Still fake:** `generate` does not use approved facts from F3 yet.
- **Read this file:** [bank.py](../../backend/app/verticals/bank.py)

### F5-3 follow-up (#84): Vertical rules in the Answer Engine

- **What changed:** Added `live_agent_policy` in `agents/service.py` (reading `rules`, `restricted_topics`, and `handoff_triggers` from the live version's `config_snapshot` or falling back to the current pack), wired them into `AnswerRequest`, `GroundedAnswerEngine`, `build_grounded_messages`, and `conversations/ws.py`, made `GroundedAnswerEngine` fail closed ("not sure") if `rules` is empty, and seeded real `workspace` rows in `scripts/seed.py`.
- **Why this way:** Passing vertical rules on every turn keeps `GroundedAnswerEngine` stateless and guarantees no answer is generated without vertical safety rules (`FR-5.06`).
- **Rejected:** Catching missing-workspace errors in `live_agent_policy` and guessing a vertical pack (a bank workspace could silently get shop rules).
- **Read this file:** [grounded.py](../../backend/app/modules/answer_engine/prompts/grounded.py)

### F5-4 (#86): Agent version history with publish and restore

- **What changed:** Added `AgentVersionHistory.tsx` and wired it into `agent/page.tsx` to display saved versions (`version_number`, `name`, `created_at`, `status`), let owners publish `ready` versions or restore `retired` ones, map `409` conflict codes (`reviewer_approval_required`, `version_not_ready`, `version_not_retired`, `live_version_changed`) to localized `bn`/`en` messages, and added Vitest tests in `agent/page.test.tsx`.
- **Why this way:** Keeping version actions disabled while an update is in flight and refreshing the version list on success or `live_version_changed` prevents stale UI state.
- **Rejected:** Letting non-owners see disabled Publish/Restore buttons (hiding them matches `FR-5.04` owner-only control).
- **Read this file:** [AgentVersionHistory.tsx](../../frontend/src/components/AgentVersionHistory.tsx)

### F5-4: Agent settings page

- **What changed:** The "Agent" menu opens a form with the name, tone, voice, greeting, and languages. It starts from the latest version, or from the vertical pack when nothing is saved yet. Saving always creates a new version.
- **Why this way:** If loading fails, we show an error and no form. An empty form could make the owner save over good settings by mistake. Switching the workspace reloads the whole page; before this, shop A's settings stayed in the form and could be saved into bank B. Staff and reviewers can read the form but not change it, because only owners may save.
- **Rejected:** Plain `fetch` (it has no CSRF token, so every save fails with 403).
- **Not built yet:** The list of old versions, and the publish and restore buttons.
- **Read this file:** [page.tsx](../../frontend/src/app/%5Blocale%5D/(dashboard)/agent/page.tsx)

## 4. Debrief

### What happened

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| | | |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| | |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | | | |

### Try it yourself

### Worth revisiting

- 
