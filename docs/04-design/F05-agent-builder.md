# F5: Agent Builder & Vertical Packs, Design

**Version:** 0.2 · **Date:** 2026-12-22 · **Owner:** Md Hasan Jamil · **Reviewers:** Samidul Islam, Muhammad Rahatul Islam · **Status:** Draft

Depends on [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) (Proposed).

**Build status:** F5-2 and F5-3 are built: both tables, creating, listing and reading versions, the disclosure check, the audit log, and publish and restore. The dashboard chat answers from the live version's release. If no version is live yet, it uses the current release, so owners can test before their first publish; the customer widget (F8) must refuse instead. The three vertical packs are real, and their rules are saved in every new version. The Answer Engine does not read those rules yet (FR-5.06), and `generate` does not use approved facts yet (FR-5.01).

## 1. Summary

Feature F5 lets workspace owners configure their AI agent (name, tone, voice, greeting with mandatory AI disclosure, and supported languages) and stores every change as an **immutable agent version** pinned to a knowledge release (`ADR-0026`). Each workspace inherits mandatory safety rules, restricted topics, handoff triggers, and readiness gates from its **vertical pack** (`ecommerce`, `bank`, or `islamic`), and every version change or approval is recorded in a shared **audit log** (`NFR-S-06`).

## 2. Requirements covered

| ID | Requirement (short) |
|---|---|
| FR-5.01 | Generate an initial agent configuration from approved facts and the workspace's vertical pack |
| FR-5.02 | Let the owner set the agent's name, tone, voice, greeting, and languages |
| FR-5.03 | Every agent greeting must disclose that the customer is talking to a virtual assistant |
| FR-5.04 | Store every configuration change as a new, immutable agent version and allow restoring a previous version |
| FR-5.05 | Validate every agent configuration against its schema before saving |
| FR-5.06 | Apply the vertical pack's restricted topics, handoff triggers, and readiness gates to every agent of that vertical |
| FR-5.07 | Each agent version answers only from the knowledge release fixed when the version was created (except deletions) |
| NFR-S-06 | Keep an immutable audit log of agent version changes, fact approvals, verdict overrides, and integration actions |
| VR-E-01..VR-E-04 | E-commerce rules: no invented prices/stock/discounts, product lookup, policy answers, dispute/damage handoff |
| VR-B-01..VR-B-04 | Bank rules: no personal account data in P1, immediate lost/stolen card + fraud handoff, no financial advice, reviewer gate |
| VR-I-01..VR-I-04 | Islamic rules: cite approved sources only, no new religious rulings (refer to scholar), reviewer gate, Arabic term pronunciation |

**Out of scope:** Fact extraction and knowledge-release creation (F3), automated scenario execution and Readiness Score calculation (F6/F7), and live widget embedding (F8).

## 3. User flow

1. An owner opens **Agent Settings** (`/[locale]/(dashboard)/agent`) in Bangla or English. Staff and reviewers see the same form, read-only.
2. When a workspace has no agent version yet, the owner can generate an initial configuration (`POST /api/v1/agents/generate`) pre-filled from the workspace's vertical pack defaults (`ecommerce`, `bank`, or `islamic`) and current knowledge release.
3. The owner edits the agent's `name`, `tone`, `voice`, `greeting` (validated to include AI/virtual-assistant disclosure in Bangla or English), and `languages` (`["bn", "en", "mixed"]`).
4. Saving (`POST /api/v1/agents/versions`) validates the config against its Pydantic/vertical schema (`FR-5.05`), creates a **new** immutable `agent_version` row (`version_number + 1`, `status = "draft"`), and writes an `audit_log` entry (`NFR-S-06`).
5. Restoring a previous `retired` version (`POST /api/v1/agents/versions/{id}/restore`) makes that version `live` again with its own config and its own `knowledge_release` (nothing is overwritten and no new copy is made); the current `live` version becomes `retired`, and an `audit_log` entry is written.
6. Publishing (`POST /api/v1/agents/versions/{id}/publish`) marks a `ready` version as `live` (and marks the previous `live` version `retired`). For `bank` and `islamic` workspaces, a version cannot become `ready` or be published without a `reviewer` approval (`VR-B-04`, `VR-I-03`, `FR-7.06` — the approve endpoint belongs to F7; F5 checks the stored approval on publish).

## 4. API contract

All routes live under `/api/v1`, require a signed-in user (`current_workspace_user`), and take `workspace_id` **only** from the authenticated session—never from the request body. Similarly, `knowledge_release` is pinned by the server when a version is created (`FR-5.07`), never chosen by the request. State-changing routes (`POST`) require the `X-CSRF-Token` header (`CSRFMiddleware`).

| Method | Path | Request | Response | Auth / role |
|---|---|---|---|---|
| GET | `/api/v1/agents/versions` | — | `AgentVersionListResponse` (`200`) | owner, staff, reviewer |
| GET | `/api/v1/agents/versions/{id}` | Path: `id` (`UUID`) | `AgentVersionRead` (`200`) | owner, staff, reviewer |
| POST | `/api/v1/agents/generate` | `AgentGenerateRequest` (optional `name`) | `AgentVersionRead` (`201`) | owner |
| POST | `/api/v1/agents/versions` | `AgentVersionCreate` | `AgentVersionRead` (`201`) | owner |
| POST | `/api/v1/agents/versions/{id}/restore` | Path: `id` (`UUID`) | `AgentVersionRead` (`200`) | owner |
| POST | `/api/v1/agents/versions/{id}/publish` | Path: `id` (`UUID`) | `AgentVersionRead` (`200`) | owner |
| GET | `/api/v1/agents/vertical-pack` | — | `VerticalPackRead` (`200`) | owner, staff, reviewer |
| GET | `/api/v1/audit-logs` | Query: optional `entity_type`, `limit` | `AuditLogListResponse` (`200`) | owner, reviewer |

**Error codes:** `401` (not signed in), `403` (insufficient role or missing CSRF token), `404` (version not found in this workspace), `409` (`version_not_ready`: publishing a version that is not `ready`; `version_not_retired`: restoring one that is not `retired`; `reviewer_approval_required`: bank/islamic without approval; `live_version_changed`: another version was made live at the same moment), `422` (schema validation error, e.g., greeting missing AI disclosure).

## 5. Data model changes

Every table includes `workspace_id UUID NOT NULL`, a `(workspace_id, ...)` index, UUIDv7 primary keys, UTC timestamps, and Row-Level Security via `enable_rls_sql` (implemented in F5-2).

*Figure 1: Entity-relationship diagram for F5 tables.*

```mermaid
erDiagram
    WORKSPACE ||--o{ AGENT_VERSION : owns
    WORKSPACE ||--o{ AUDIT_LOG : records
    AGENT_VERSION ||--o{ AUDIT_LOG : logs_changes
```

*Each workspace owns numbered immutable `agent_version` rows and an append-only `audit_log` recording every version change, approval, and publish event.*

- **`agent_version`**:
  - `id` (UUIDv7 PK)
  - `workspace_id` (UUID NOT NULL, FK → `workspace.id` ON DELETE CASCADE)
  - `version_number` (INT NOT NULL — monotonic per workspace, unique `(workspace_id, version_number)`)
  - `vertical` (TEXT NOT NULL — `ecommerce | bank | islamic`)
  - `name` (TEXT NOT NULL)
  - `tone` (TEXT NOT NULL — `friendly | formal | concise`)
  - `voice` (TEXT NOT NULL)
  - `greeting` (TEXT NOT NULL — validated to disclose AI/virtual assistant)
  - `languages` (JSONB NOT NULL — e.g. `["bn", "en"]`)
  - `knowledge_release` (INT NOT NULL — no DB default; set by the server when the version is created, not from the request, per `FR-5.07` and ADR-0026)
  - `config_snapshot` (JSONB NOT NULL — full validated vertical + prompt settings)
  - `status` (TEXT NOT NULL DEFAULT `'draft'` — `draft | not_ready | needs_fixes | ready | live | retired`)
  - `reviewer_approved_by` (UUID nullable — set by F7's approve endpoint per `FR-7.06`; F5 checks it on publish)
  - `reviewer_approved_at` (TIMESTAMPTZ nullable — set by F7's approve endpoint per `FR-7.06`)
  - `created_by` (UUID NOT NULL)
  - `created_at` (TIMESTAMPTZ NOT NULL)
  - Immutability: `config_snapshot` and `knowledge_release` never change after insert; only `status`, `reviewer_approved_by`, and `reviewer_approved_at` can change. The database enforces this: the `app` role may update only those three columns and may not delete rows.
  - `config_snapshot` holds the owner's settings and the vertical pack's `requires_reviewer_approval`, `restricted_topics`, `handoff_triggers`, and `rules`. Versions saved before F5-3 have no rules, so a reader must use the current pack when `rules` is missing.
  - Indexes: `UNIQUE (workspace_id, version_number)`, `UNIQUE (workspace_id) WHERE status = 'live'` (prevents two concurrent publishes from making two live versions; the second gets `409`), `(workspace_id, status)`.
- **`audit_log`** (shared across F3, F5, F7, F10):
  - `id` (UUIDv7 PK)
  - `workspace_id` (UUID NOT NULL, FK → `workspace.id` ON DELETE CASCADE)
  - `actor_id` (UUID NOT NULL)
  - `actor_role` (TEXT NOT NULL)
  - `action` (TEXT NOT NULL — e.g. `agent_version.created`, `agent_version.published`, `fact.approved`)
  - `entity_type` (TEXT NOT NULL — e.g. `agent_version`, `extracted_fact`, `test_run`)
  - `entity_id` (UUID NOT NULL)
  - `details` (JSONB NOT NULL DEFAULT `{}`)
  - `created_at` (TIMESTAMPTZ NOT NULL)
  - Indexes: `(workspace_id, created_at DESC)`, `(workspace_id, entity_type, entity_id)`.
- **Migration name:** `0005_add_agent_version_audit_log.py` (F5-2).

## 6. Behaviour

*Figure 2: Creating and publishing an immutable agent version.*

```mermaid
flowchart TB
    A[Owner edits agent settings] --> B[Schema + greeting AI-disclosure check]
    B --> C[Vertical pack rules attached]
    C --> D[New immutable agent_version saved]
    D --> E[Entry written to audit_log]
    E --> F[Ready + reviewer gate -> live]
```

*Every save validates the config and vertical rules, writes a new immutable `agent_version` row, and appends an `audit_log` record.*

### Agent version lifecycle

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

*Copied from SRS Figure B.5: editing creates a new `draft`; restoring moves a `retired` version back to `live` (retiring the current `live` version) without copying or overwriting.*

### Decisions made in this design

1. **Vertical packs live in versioned Python/YAML modules under `backend/app/verticals/` (not mutable DB rows):**
   - *Why:* Restricted topics (`VR-B-01..03`, `VR-I-01..02`, `VR-E-01..04`) and reviewer gates (`VR-B-04`, `VR-I-03`) are mandatory safety rules reviewed in Git, not optional user settings.
   - *Alternative rejected:* Storing vertical rules in editable database tables (risks accidental weakening by a tenant).
2. **Every edit creates a new `version_number`; restore makes a `retired` version `live` again (no new row):**
   - *Why:* `config_snapshot` and `knowledge_release` never change after insert (`FR-5.04`, `ADR-0026`), so the live version never changes under customers' feet and rollback restores the exact old config and knowledge release.
   - *Alternative rejected:* Updating an existing `agent_version`'s config in place (loses history and invalidates Readiness Scores) or copying a restored version into a new row (loses its tested Readiness Score).

## 7. Jobs and processes

- **`api` process:** Validates schemas, reads vertical packs from `backend/app/verticals/`, creates/restores/publishes `agent_version` rows inside `tenant_session(workspace_id)`, and writes `audit_log` entries via a shared `record_audit_event(...)` service function.
- **`worker` / `voice-agent`:** Read the pinned `agent_version` (and its `config_snapshot` + `knowledge_release`) when running tests (`F6`) or serving live voice/chat (`F4`, `F8`, `F9`).

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| Greeting does not mention virtual assistant / AI (`FR-5.03`) | Rejected with `422` (`validation_error`, detail type `ai_disclosure_missing`) before saving. The check (`agents/disclosure.py`) needs an AI or virtual word near an assistant word (or `bot` / `chatbot`), in Bangla or English, and rejects a denial such as "I am not an AI assistant". It is a phrase check, so unusual wording can be rejected or missed |
| `bank` or `islamic` version published without `reviewer` approval | Rejected with `409` (`reviewer_approval_required`) |
| `staff` or `reviewer` tries to create/edit/publish a version | Rejected with `403` (`forbidden`) |
| Two concurrent edits on the same workspace | Saves take turns through a per-workspace database lock, so both succeed with different numbers; `UNIQUE (workspace_id, version_number)` is the safety net |
| Publishing a version that is not `ready`, or restoring one that is not `retired` | Rejected with `409` (`version_not_ready` / `version_not_retired`); the live version stays |
| Two versions made live at the same moment | One wins; an overlapping request gets `409` (`live_version_changed`). If the first is already finished, the second simply replaces it |
| Double click on publish | The first click publishes; the others get `409` (`version_not_ready`), and there is one audit entry |
| The audit entry cannot be written | The version is not saved, published, or restored either (one transaction) |
| Restoring a `retired` version | Makes that version `live` again (keeping its own config and `knowledge_release`); retires the current `live` version; writes `audit_log` |

## 9. Security and tenant isolation

- **Role enforcement:** Only `owner` can create, restore, or publish agent versions; `staff` and `reviewer` can read versions and the vertical pack.
- **Immutable audit log (`NFR-S-06`):** `audit_log` has no `UPDATE` or `DELETE` endpoints, and the `app` database role has no `UPDATE` or `DELETE` right on it. Entries disappear only when the whole workspace is deleted.
- **Isolation:** Both `agent_version` and `audit_log` have `workspace_id UUID NOT NULL` + `FORCE ROW LEVEL SECURITY` (`enable_rls_sql`).

## 10. Latency impact

Does **not** touch the chat/voice hot path during configuration edits. At runtime, the active `agent_version` and its vertical rules are loaded once per session/cache key (`0 ms` on hot path).

## 11. Dependencies and stubs

- **Depends on:** `F1-3` (`workspace` table, `require_role`), `F0-10` (thin slice), `ADR-0026` (pending acceptance).
- **Provides to others:** `AgentVersionRead`, `VerticalPackRead`, `AuditLogRead` contracts, and `record_audit_event` service interface for `F3` (fact approvals), `F6`/`F7` (verification + readiness gates), and `F4` (system prompt + release pin).

## 12. Test plan

| Level | What |
|---|---|
| Unit | Greeting AI-disclosure validator (`bn` & `en`), vertical pack schema + restricted topics + reviewer gate rules |
| API | Create, list, get, generate, restore, publish; `401` unauthenticated; `403` for `staff`/`reviewer`; `409` publish gate & concurrent publish (`UNIQUE (workspace_id) WHERE status = 'live'`); `422` missing AI disclosure |
| Isolation | Workspace X cannot list, read, restore, or publish Workspace Y's `agent_version` or `audit_log` |
| Verification scenarios | Vertical restricted topics (`VR-E-*`, `VR-B-*`, `VR-I-*`) enforced in `F6-2` |
| Frontend / E2E | Agent settings page (`F5-4`) loads and saves the config in `bn` and `en`; version history with publish and restore is a follow-up issue |

## 13. Open questions

- [ ] Accept [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) as a team.
- [ ] Confirm with Samidul (`F4`) the exact `config_snapshot` fields `answer_engine` reads for system prompts.
