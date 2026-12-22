# F3: Facts & Approval, Design

**Version:** 0.1 · **Date:** 2026-12-23 · **Owner:** Md Hasan Jamil · **Reviewers:** Samidul Islam, Muhammad Rahatul Islam · **Status:** In review · **Issue:** [#92](https://github.com/DeadlineDodgers/Kothok/issues/92)

Depends on [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md) (Proposed). This document answers its follow-up question: what happens to text that contains a rejected or conflicting fact (§6.3).

## 1. Summary

F3 turns the text saved by F2 into short facts ("Delivery inside Dhaka: 60 BDT"), each with its source. An owner or reviewer checks the facts and the source text. Approved knowledge is then published as a numbered **knowledge release**, and each agent version answers from one release only.

## 2. Requirements covered

| ID | Requirement (short) | Task |
|---|---|---|
| FR-3.01 | Extract facts using the vertical's schema | F3-2 |
| FR-3.02 | Link every fact to its source and supporting text | F3-2 |
| FR-3.03 | Flag expected facts that no source contains | F3-3 |
| FR-3.04 | Flag facts on which two sources disagree | F3-3 |
| FR-3.05 | Approve, edit, or reject each fact | F3-4 |
| FR-3.06 | Use only approved facts and text | F3-4, F3-6 |
| FR-3.07 | Record who approved, edited, or rejected, and when | F3-4 |
| FR-3.08 | Approve or reject the text of each source | F3-4 |
| FR-5.07 | Each agent version answers from one fixed release | F3-6 |
| NFR-S-06 | Audit log of fact approvals | F3-4 |

**Out of scope:** approving only the changed pages after a re-crawl, and old → new value screens (F12); test runs (F6); writing embeddings (F4); turning an unanswered question into a fact (F10-1).

## 3. User flow

1. The owner adds a file or note (F2). When its text is saved, the worker looks for facts.
2. The **Review** page (`/[locale]/review`, in Bangla and English) shows four groups: facts to check, conflicts, missing facts, and source texts to check.
3. Each fact shows its value, its source, and the sentence it came from. The owner or reviewer approves, edits, or rejects it. For a conflict, they choose the correct value.
4. For each source, they read the text and approve or reject it as a whole. Text with an old Bangla font shows a warning (#90).
5. The owner presses **Update knowledge**. This makes the next release and a draft agent version that uses it. Customers see no change until that version is published (F5).

Staff can see the page but cannot decide anything ([F1 role matrix](F01-auth-workspaces.md)).

## 4. API contract

All routes live under `/api/v1`. The workspace comes from the session, never from the request. Every `POST` and `PATCH` needs the `X-CSRF-Token` header.

| Method | Path | Request | Response | Role |
|---|---|---|---|---|
| GET | `/facts` | `status`, `source_id`, `conflicts_only`, `limit`, `offset` | `FactListResponse` | any member |
| GET | `/facts/missing` | — | `MissingFactListResponse` | any member |
| PATCH | `/facts/{id}` | `FactUpdate` | `FactRead` | owner, reviewer |
| POST | `/facts/{id}/approve` | `FactApprove` (`replace_others`, default `false`) | `FactRead` | owner, reviewer |
| POST | `/facts/{id}/reject` | — | `FactRead` | owner, reviewer |
| GET | `/facts/{id}/history` | — | `FactHistoryResponse` | any member |
| GET | `/knowledge/sources/{source_id}` | — | `SourceTextRead` (pages, status, held parts) | any member |
| POST | `/knowledge/sources/{source_id}/approve` | — | `SourceTextRead` | owner, reviewer |
| POST | `/knowledge/sources/{source_id}/reject` | — | `SourceTextRead` | owner, reviewer |
| POST | `/knowledge/sources/{source_id}/extract` | — | `SourceTextRead` (`202`) | owner, staff |
| GET | `/knowledge/releases/next` | — | `ReleasePreview` (what will be added, removed, held back) | any member |
| POST | `/knowledge/releases` | — | `KnowledgeReleaseRead` (`201`) | owner |

`FactRead`: `id`, `kind`, `fact_key`, `name`, `value`, `name_bn`, `value_bn`, `price_bdt`, `category`, `keywords`, `review_status`, `in_use` (part of the newest release), `leaves_next_release`, `conflicts_with` (ids), `sources` (source id, title, sentence), `reviewed_by`, `reviewed_at`.

**Error codes:** `401`, `403`, `404` (not in this workspace), `409` `fact_conflict` (another value exists and `replace_others` is false), `409` `facts_not_ready` (text approved while facts are still being extracted), `409` `nothing_to_release`, `422` (validation).

## 5. Data model changes

*Figure 1: A fact points to its source. A release is a number that facts and text parts refer to.*

```mermaid
erDiagram
    WORKSPACE ||--o{ KNOWLEDGE_RELEASE : has
    SOURCE ||--o{ EXTRACTED_FACT : supports
    SOURCE ||--o{ KNOWLEDGE_CHUNK : produces
    KNOWLEDGE_CHUNK |o--o{ EXTRACTED_FACT : contains
    KNOWLEDGE_RELEASE ||--o{ AGENT_VERSION : used_by
```

- **`extracted_fact`** (new)
  - `id` (UUIDv7), `workspace_id` (FK), `source_id` (FK, `ON DELETE CASCADE`), `chunk_id` (FK, nullable, `ON DELETE SET NULL`)
  - `kind`: `price | charge | hours | branch | stock | product | policy | contact | other`. The first six are the kinds the F4 fact lookup already knows.
  - `fact_key`: the name of the question it answers, for example `delivery_charge.inside_dhaka`
  - `name`, `value`, `name_bn`, `value_bn`, `price_bdt`, `category`, `keywords`: the same fields as `ApprovedFact` in F4
  - `snippet` (the supporting sentence), `extracted_value` (what the source said, never changed by an edit)
  - `review_status`: `pending | approved | rejected`; `reviewed_by`, `reviewed_at`
  - `replaces_id` (self FK, nullable): set when an edit replaces a fact that is already in a release
  - `release_from`, `release_to` (nullable), `leaves_next_release` (BOOLEAN), `created_at`
- **`knowledge_release`** (new): `id`, `workspace_id` (FK), `number`, `created_by`, `created_at`. Unique `(workspace_id, number)`. The `app` role can only `SELECT` and `INSERT`.
- **`knowledge_chunk`** (F2): add `leaves_next_release` (BOOLEAN, default false).
- **`source`** (F2): add `facts_status`: `none | processing | done | failed`, default `none`.
- **RLS:** both new tables get `FORCE ROW LEVEL SECURITY` and the standard `workspace_id` policy in the same migration.
- **Indexes:** `extracted_fact (workspace_id, review_status)`, `(workspace_id, fact_key)`, `(workspace_id, source_id)`, `(workspace_id, kind, release_from, release_to)`.
- **Migration:** `0007_add_facts_knowledge_release.py`.

**One row per source.** If the website and a PDF both say 60 BDT, there are two rows with the same `fact_key` and value. The API shows them as one fact with two sources, and one decision applies to both. Deleting the PDF removes only its own row. *Rejected:* one fact row with a separate table of sources; deleting a source would then need extra code to find facts with no source left.

**No release yet = release 0.** The first release is number 1. Until then the agent finds nothing and says it is not sure. Today `current_knowledge_release` always returns 1, so agent versions saved on our laptops before F3-6 will use release 1.

## 6. Behaviour

### 6.1 From text to answer

*Figure 2: Only knowledge that a person approved reaches a release.*

```mermaid
flowchart TB
    A[Text saved by F2] --> B[Worker finds facts]
    B --> C[Owner or reviewer checks facts and text]
    C --> D[Owner presses Update knowledge]
    D --> E[New release and draft agent version]
    E --> F[Version is published: customers get it]
```

### 6.2 Finding facts

The worker sends one text part at a time to the model, with the vertical's list of expected facts. Our code then checks every fact before saving it:

- The supporting sentence must exist in the text, word for word. Otherwise the fact is dropped.
- Every number in the value must be in that sentence (Bangla and English digits count as equal). Otherwise the fact is dropped.
- `fact_key` must be in the vertical's list, or our code builds it from the kind and name. The model never invents keys.

So the model can miss a fact, but it cannot add a price that the source does not contain.

**Missing:** each vertical pack lists its expected facts, for example `return_policy` for a shop. A key with no pending or approved fact is missing. **Conflict:** two facts have the same `fact_key` but different values, and neither is rejected. A fact and its own replacement are not a conflict. Both are worked out when the page loads, so they are never out of date.

### 6.3 Text that contains a wrong fact

Rejecting "80 BDT" is not enough if the sentence "delivery costs 80 BDT" can still be found by search. A text part is **held back** from the next release when a fact in it:

- was rejected, or
- was edited to a different value, or
- is in a conflict that nobody has decided.

The other parts of the same source are still used. The Review page shows which parts are held back and why. To use them again, correct the source and add it again.

*Rejected:* blocking the whole source (one wrong price would hide a 20-page policy); showing only a warning (the agent could still say the wrong price).

### 6.4 Changing knowledge that customers already use

Search only finds rows with `review_status = 'approved'`. Changing a released row to `rejected` would therefore change the **live** agent at once, before any test. So a row that is in a release is never edited:

| Action on a released fact or text | What we save | Effect |
|---|---|---|
| Edit | A new `pending` row with `replaces_id` | After approval, the next release swaps them |
| Reject | `leaves_next_release = true` | The next release stops using it |
| Delete the source | Rows are deleted | Gone from every version at once (ADR-0026) |

A row that is not in a release yet can be changed directly.

*Figure 3: The life of one fact.*

```mermaid
stateDiagram-v2
    [*] --> pending: found by the worker
    pending --> approved: approve
    pending --> rejected: reject
    approved --> pending: edit before release
    approved --> in_release: Update knowledge
    in_release --> ended: a later release replaces or removes it
```

`in_release` and `ended` are not stored as a status. They follow from `release_from` and `release_to`.

### 6.5 Update knowledge

One transaction, with a lock per workspace so two clicks make two different numbers:

1. Take the next number, `N`.
2. Approved rows that are waiting and not held back get `release_from = N`.
3. Rows that were replaced, removed, or are now held back get `release_to = N`.
4. Save the `knowledge_release` row and the audit entry.
5. Copy the live version's settings (or the latest version's) into a new draft version that uses `N`. If there is no version yet, skip this step.

Text that is allowed again after it ended gets a new row, because an ended range is never reopened.

## 7. Jobs and processes

- **`extract_facts_job(workspace_id, source_id)`** runs in the `worker`, on the new `extract` queue. `sources/jobs.py` adds it to the queue by name when a source's text is saved.
- **Safe to run twice:** it replaces only `pending` facts that nobody has edited, and skips a fact this source already has with the same key and value. A rejected fact therefore does not come back.
- **`api`** never calls the model. All review actions are short database transactions.
- **Module imports:** `facts/releases.py` reads and creates release numbers and imports nothing from `agents`. `agents/service.py` uses it for `current_knowledge_release`. `facts/service.py` uses `agents/service.py` for the audit log and the draft version. This order avoids a circular import.
- **Prompt:** the extraction prompt and expected facts live in `backend/app/verticals/` (AGENTS.md §5.5).

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| The model is down or too slow | arq tries 3 times, then `facts_status = failed`. The page offers "Try again". The text can still be approved |
| The model returns broken JSON | One more try for that text part, then skip it and log it |
| No facts found | `facts_status = done`; expected facts show as missing |
| Two people decide on the same fact | The first one wins; the second gets `409` and sees the new state |
| Approving one value of a conflict | `409 fact_conflict`, unless `replace_others = true`. That approves this value and rejects or replaces the others |
| A source is deleted during extraction | The job sees that it is gone and stops |
| "Update knowledge" with no changes | `409 nothing_to_release` |
| An open conflict during "Update knowledge" | The release is still made; the conflict and its text parts are held back |
| A live fact now conflicts with a new source | The live version keeps its fact. The next release needs a decision, or it leaves the fact out |

## 9. Security and tenant isolation

- Every query runs inside `tenant_session`. Isolation tests cover both new tables and every route: workspace X cannot list, approve, or release anything of workspace Y.
- Source text is untrusted. It is sent to the model as quoted data, and the checks in §6.2 are done by our code, not by the model. A hidden instruction in a document still cannot approve anything, because only a person can.
- Only demo data goes to free-tier models (AGENTS.md rule 15).
- Every decision writes an `audit_log` entry in the same transaction: `fact.approved`, `fact.edited` (old and new value), `fact.rejected`, `source_text.approved`, `source_text.rejected`, `knowledge_release.created`.

## 10. Latency impact

- Search (`retrieval.sql`) already filters by approval and release, so it does not change.
- The fact lookup gets `facts/service.py: list_released_facts(workspace_id, release, kinds)`: one indexed query per question. It runs in parallel with search. We measure p50 and p95 before it is switched on.

## 11. Dependencies and stubs

- **Depends on:** F2-5 (text parts, merged), F5-2 (agent versions and audit log, merged), real workspace rows for Dev Login (#54, in PR #88).
- **Stub until F11-4 connects a real model:** the fake model returns fixed facts for the demo shop, bank, and Islamic site. The review and release steps work without a real model.
- **Provides to others:** `list_released_facts` for F4 and F5 (FR-5.01, #84); missing facts and conflicts for F6 test scenarios; `current_release` for F5.
- **Still needed for full answers:** no job saves embeddings yet, so search on real text works by matching words only. Real answers need the model from F11-4. An edited value reaches customers only after F4 switches on the fact lookup, because its text part is held back.

## 12. Test plan

| Level | What |
|---|---|
| Unit | The sentence and number checks (Bangla digits, commas); key building; missing and conflict rules; which text parts are held back |
| API | Each route: success, `401`, `403` for staff, `404`, `409` |
| Isolation | Both tables and all routes, with two workspaces on a real database |
| Release | A change is invisible to the live version until its new version is published; restore brings back the old answer; deleted content is gone from every version; two "Update knowledge" clicks at once |
| Verification scenarios | Conflict 60 / 80 BDT: the agent states neither; rejected price: never said, even from the text |
| Frontend / E2E | Approve, edit, reject, choose a value, and "Update knowledge", in `bn` and `en`; staff see no buttons |

## 13. Open questions

- [ ] **All:** accept ADR-0026 with this design.
- [ ] **Samidul:** F4 owns the fact lookup. Is `list_released_facts` the right shape, and will you write the adapter?
- [ ] **Rahatul:** should each vertical pack list its expected facts, and which ones? Proposal: about 8 per vertical.
- [ ] **Rahatul and Samidul:** the `LLM` interface only streams text. F3-2 can collect the stream and check the JSON itself. Do we want a structured output method in F11-4 instead?
