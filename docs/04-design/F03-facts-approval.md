# F3: Facts & Approval, Design

**Version:** 0.5 · **Date:** 2026-12-23 · **Owner:** Md Hasan Jamil · **Reviewers:** Samidul Islam, Muhammad Rahatul Islam · **Status:** Approved · **Issue:** [#92](https://github.com/DeadlineDodgers/Kothok/issues/92)

Depends on [ADR-0026](../03-decisions/adr/0026-versioned-approved-knowledge.md). This document answers its follow-up question: what happens to text that contains a rejected or conflicting fact (§6.3).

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
| GET | `/knowledge/sources/{source_id}` | — | `SourceTextRead` (pages, status, held parts, parts not checked for facts) | any member |
| POST | `/knowledge/sources/{source_id}/approve` | — | `SourceTextRead` | owner, reviewer |
| POST | `/knowledge/sources/{source_id}/reject` | — | `SourceTextRead` | owner, reviewer |
| POST | `/knowledge/sources/{source_id}/extract` | — | `SourceTextRead` (`202`) | owner, staff |
| GET | `/knowledge/releases/next` | — | `ReleasePreview` (what will be added, removed, held back, and warnings) | any member |
| POST | `/knowledge/releases` | `ReleaseCreate` (`settings_from`: `live` or `newest`, optional) | `KnowledgeReleaseRead` (`201`) | owner |

`FactRead`: `id`, `kind`, `fact_key`, `name`, `value`, `name_bn`, `value_bn`, `price_bdt`, `category`, `keywords`, `review_status`, `in_use` (part of the newest release), `leaves_next_release`, `replaces_id` (the released fact it takes the place of), `conflicts_with` (ids), `sources` (source id, title, sentence), `reviewed_by`, `reviewed_at`.

**Editing an amount:** `value`, `value_bn`, and `price_bdt` say the same thing. If `FactUpdate` sends one of them, it must send every one that the fact has; `null` clears `value_bn` or `price_bdt`. Otherwise the answer is `422 amount_fields_required`, and nothing changes. So a new price can never leave the old one in the Bangla text. *Rejected:* clearing the other fields silently (the Bangla answer would disappear without a warning).

**Error codes:** `401`, `403`, `404` (not in this workspace), `409` `fact_conflict` (another value exists and `replace_others` is false), `409` `facts_not_ready` (text approved while facts are still being extracted), `409` `nothing_to_release`, `409` `newer_draft_exists` (choose `settings_from`, §6.5), `422` (validation), `422` `amount_fields_required` (see above).

## 5. Data model changes

*Figure 1: A fact points to its source. A release is a number that facts and text parts refer to.*

```mermaid
erDiagram
    WORKSPACE ||--o{ KNOWLEDGE_RELEASE : has
    SOURCE ||--o{ EXTRACTED_FACT : supports
    SOURCE ||--o{ KNOWLEDGE_CHUNK : produces
    KNOWLEDGE_CHUNK ||--o{ EXTRACTED_FACT : contains
    KNOWLEDGE_RELEASE ||--o{ AGENT_VERSION : used_by
```

- **`extracted_fact`** (new)
  - `id` (UUIDv7), `workspace_id` (FK), `source_id` (FK, `ON DELETE CASCADE`), `chunk_id` (FK, NOT NULL, `ON DELETE CASCADE`)
  - `kind`: `price | charge | hours | branch | stock | product | policy | contact | other`. The first six are the kinds the F4 fact lookup already knows.
  - `fact_key`: the name of the question it answers, for example `delivery_charge.inside_dhaka`
  - `name`, `value`, `name_bn`, `value_bn`, `price_bdt`, `category`, `keywords`: the same fields as `ApprovedFact` in F4
  - `snippet` (the supporting sentence), `extracted_value` (what the source said, never changed by an edit)
  - `review_status`: `pending | approved | rejected`; `reviewed_by`, `reviewed_at`
  - `replaces_id` (self FK, nullable): set when an edit replaces a fact that is already in a release
  - `release_from`, `release_to` (nullable), `leaves_next_release` (BOOLEAN), `created_at`
- **`knowledge_release`** (new): `id`, `workspace_id` (FK), `number`, `created_by`, `created_at`. Unique `(workspace_id, number)`. The `app` role can only `SELECT` and `INSERT`.
- **`knowledge_chunk`** (F2): add `leaves_next_release` (BOOLEAN, default false) and `facts_checked` (BOOLEAN, default false).
- **`source`** (F2): add `facts_status`: `none | processing | done | partial | failed`, default `none`. `partial` means some text parts could not be checked.
- **RLS:** both new tables get `FORCE ROW LEVEL SECURITY` and the standard `workspace_id` policy in the same migration.
- **Indexes:** `extracted_fact (workspace_id, review_status)`, `(workspace_id, fact_key)`, `(workspace_id, source_id)`, `(chunk_id)` (fast delete of a text part), `(workspace_id, kind, release_from, release_to)`.
- **Migration:** `0007_add_facts_knowledge_release.py`.

**One row per text part.** If a PDF says 60 BDT in two parts and the website says it once, there are three rows with the same `fact_key` and value. The API shows them as one fact with its sources, and one decision applies to every row. So a rejected price is held back in every part where it was found, and deleting the PDF removes only its own rows. *Rejected:* one row per source (it would hold back only the first part); one fact row with a separate table of sources (deleting a source would need extra code to find facts with no source left).

**A fact always knows its text part.** F2 can split a source's text again only while no part and no fact of it has been reviewed. The old parts and their facts are then deleted together, and the job looks for facts again.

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

- The supporting sentence must exist in the text, word for word (only spaces and line breaks may differ). Otherwise the fact is dropped. We save the whole sentence, so a quote cut from "160 BDT" to "60 BDT" cannot pass. A quote may cover at most 3 sentences.
- Text from a PDF often breaks a sentence over several lines. We join such lines before saving the sentence, so a condition ("only for orders above 2000 BDT") is not lost. Headings, list items, table rows, and product lines without a full stop stay separate. Known limit: a wrapped sentence without an end mark can look like separate lines.
- Every number in the value must be in the quoted lines (Bangla and English digits count as equal, and so do `1,200` and `1200`). Otherwise the fact is dropped.
- For a price or charge without digits, `value` ("Free") or `value_bn` ("ফ্রি") must be in the quoted lines as whole words. Otherwise the fact is dropped.
- `value_bn` and `price_bdt` must agree with `value`. If one does not, only that field is left empty.
- `fact_key` must be in the vertical's list, or our code builds it from the kind and name. The model never invents keys. A fact with an expected key gets its name from the pack, in both languages.

So the model can miss a fact, but it cannot add a number that the source does not contain. The checks do not prove the meaning: the model can still pick the wrong number from the right sentence, or describe a rule badly. That is why a person approves every fact.

**Missing:** each vertical pack lists its expected facts, for example `return_policy` for a shop. A key with no pending or approved fact is missing. **One answer per key:** a key must have only one correct answer, because two values for one key are a conflict. So a bank has `cash_withdrawal_fee.atm` and `cash_withdrawal_fee.agent`, not one key for both. **Conflict:** two facts have the same `fact_key` but different values, and neither is rejected. A fact and its own replacement are not a conflict. Both are worked out when the page loads, so they are never out of date.

**A new source repeats a fact we already know** (same `fact_key` and value). The new row gets the same decision at once: approved stays approved, and rejected stays rejected. So the API can always show one status for one fact, and a rejected price does not come back in next month's PDF. The new source's text still waits for its own approval. *Rejected:* a new `pending` row, because a person would decide the same thing again.

### 6.3 Text that contains a wrong fact

Rejecting "80 BDT" is not enough if the sentence "delivery costs 80 BDT" can still be found by search. A text part is **held back** from the next release when a fact in it:

- was rejected, here or in any other source of the workspace (same `fact_key` and value). A released fact that was removed with "Reject" (§6.4) counts too, also long after it left the release, or
- was edited to a different value, or
- is in a conflict that nobody has decided.

The other parts of the same source are still used. The Review page shows which parts are held back and why. To use them again, correct the source and add it again.

**If the model missed a copy.** The model may find "80 BDT" in one part and miss it in another. So our code also compares the text itself:

- A part that contains the same supporting sentence is held back too.
- A part that contains the same number in a different sentence gets a **warning** before "Update knowledge", because "80" may mean something else there. The owner checks it, and can reject the source text.

**Facts that nobody has checked yet.** An approved text part is still used while a fact in it is `pending`, because a person has read and approved that text. The fact itself is not used. The preview shows how many unchecked facts the approved text contains.

*Rejected:* blocking the whole source (one wrong price would hide a 20-page policy); showing only a warning (the agent could still say the wrong price).

### 6.4 Changing knowledge that customers already use

Search only finds rows with `review_status = 'approved'`. Changing a released row to `rejected` would therefore change the **live** agent at once, before any test. So a row that is in a release is never edited:

| Action on a released fact or text | What we save | Effect |
|---|---|---|
| Edit | A new `pending` row with `replaces_id` | After approval, the next release swaps them |
| Reject | `leaves_next_release = true`. It stays `true` after the release ends, so we can still see that a person rejected it | The next release stops using it |
| Delete the source | Rows are deleted | Gone from every version at once (ADR-0026) |

**Undo:** approving a released fact or text again before the next release sets `leaves_next_release` back to `false`.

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
5. Make a new draft agent version that uses `N`, with the live version's settings. If nothing is live, use the newest version's settings. If there is no version yet, skip this step.

**When the owner has unpublished settings.** If the newest version has different settings from the live one, the API answers `409 newer_draft_exists` and nothing is saved. The page then asks: "Use the live settings or your new settings?" and sends the choice as `settings_from`. So a new greeting is never hidden, and unfinished settings are never published by accident.

Text that is allowed again after it ended gets a new row, because an ended range is never reopened.

## 7. Jobs and processes

- **`extract_facts_job(workspace_id, source_id)`** runs in the `worker`, on the new `extract` queue. `sources/jobs.py` adds it to the queue by name when a source's text is saved.
- **Safe to run twice:** it replaces only `pending` facts that nobody has edited, and skips a fact this text part already has with the same key and value. A rejected fact therefore does not come back.
- **`api`** never calls the model. All review actions are short database transactions.
- **Module imports:** `facts/releases.py` reads and creates release numbers and imports nothing from `agents`. `agents/service.py` uses it for `current_knowledge_release`. `facts/service.py` uses `agents/service.py` for the audit log and the draft version. This order avoids a circular import.
- **Prompt:** the extraction prompt and expected facts live in `backend/app/verticals/` (AGENTS.md §5.5). The checks are in `facts/extraction.py`.

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| The model is down or too slow | arq tries 3 times, then `facts_status = failed`. The page offers "Try again". The text can still be approved |
| The model returns broken JSON | One more try for that text part. Then the part keeps `facts_checked = false` and the source gets `facts_status = partial`. The Review page shows "Some parts could not be checked", marks them, and offers "Try again" for those parts only |
| The same wrong price is in two parts | Both are held back (§6.3) |
| The answer is cut off, for example for a long price list | One more try. If that is cut too, the finished facts are kept, but the part keeps `facts_checked = false` and the source gets `partial`, as above |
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
- The fact lookup gets `facts/service.py: list_released_facts(workspace_id, release, kinds)`. It returns one fact for each key and value, with a list of source ids. It is one indexed query, used only when the question matches a fact kind. It runs in parallel with search. We measure p50 and p95 before it is switched on.

## 11. Dependencies and stubs

- **Depends on:** F2-5 (text parts, merged), F5-2 (agent versions and audit log, merged), demo workspace rows from `make seed` (merged in PR #88; #54 is still open for other Dev Login emails).
- **Stub until F11-4 connects a real model:** the fake model returns fixed facts for the demo shop, bank, and Islamic site. The review and release steps work without a real model.
- **Change needed in F2 (with F3-2):** today `ingest_file_job` checks only the status of the text parts, and `chunk_source_job` deletes every `pending` part. Because of `ON DELETE CASCADE`, a second run would also delete reviewed facts. Both must first check that no fact of the source has been reviewed. The F2 design changes in the same PR.
- **Provides to others:**
  - F4 and F5: `list_released_facts` (FR-5.01, #84)
  - F5: `current_release`
  - F6: missing facts and conflicts, for test scenarios
- **F4 adapter:** Samidul writes it after F3-4, and changes `ApprovedFact.source_id` to a list.
- **Still needed for full answers:** no job saves embeddings yet, so search on real text works by matching words only. Real answers need the model from F11-4. An edited value reaches customers only after F4 switches on the fact lookup, because its text part is held back.

## 12. Test plan

| Level | What |
|---|---|
| Unit | The sentence and number checks (Bangla digits, commas); key building; missing and conflict rules; which text parts are held back: the same price in two parts, a copy the model missed, a value rejected in another source, and a value rejected after its release and repeated in a new source |
| API | Each route: success, `401`, `403` for staff, `404`, `409` |
| Isolation | Both tables and all routes, with two workspaces on a real database |
| Release | A change is invisible to the live version until its new version is published; restore brings back the old answer; deleted content is gone from every version; two "Update knowledge" clicks at once; undo of a rejection; an unpublished draft gives `newer_draft_exists` |
| Verification scenarios | Conflict 60 / 80 BDT: the agent states neither; rejected price: never said, even from the text |
| Frontend / E2E | Approve, edit, reject, choose a value, and "Update knowledge", in `bn` and `en`; staff see no buttons |

## 13. Open questions

- [x] **ADR-0026:** proposed by Jamil, and accepted by Samidul and Rahatul on 2026-12-23.
- [x] **Expected facts:** 9 for a shop, 8 for a bank or MFS, 8 for an Islamic site, after Rahatul's review of PR #102.
- [ ] **F3-3:** some expected facts do not fit every business, for example an office address for an online Q&A site. Proposal: the owner can answer "We don't have this", so it is not shown as missing.
- [ ] **F3-3:** "60 BDT" and "60 Taka" are the same price. Compare `price_bdt` or the numbers before calling two values a conflict.
- [x] **Fact lookup:** the shape is agreed (§10), and Samidul writes the F4 adapter.
- [x] **Structured output:** F3-2 collects the stream and checks the JSON itself. F11-4 can add a method when we know what the chosen provider supports.
