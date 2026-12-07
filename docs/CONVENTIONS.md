# Documentation Conventions

Rules for writing every document in `docs/`. They exist so three people (and AI assistants) produce documents that read as one.

---

## 1. General

- **Language:** English. Bangla only inside examples of customer speech (e.g. `"ঢাকার ভিতরে ডেলিভারি চার্জ কত?"`).
- **Format:** Markdown (GitHub-flavoured). One `#` title per file. Headings numbered in long documents (`## 3.`, `### 3.2`).
- **Diagrams:** **Mermaid only**, inside the Markdown file. No screenshots of diagrams, no external diagram files, no diagrams drawn with text characters. Folder trees in code blocks are fine.
- **Header** on every document (except templates and indexes):
  ```markdown
  **Version:** 1.0 · **Date:** 2026-12-03 · **Owner:** <member> · **Status:** Draft | In review | Accepted
  ```
- **Dates:** `YYYY-MM-DD`. Never "last week" or "tomorrow".
- **Links:** relative links between docs (`../05-data/erd.md`), so they work on GitHub and offline.
- **Plain words:** short sentences; define every term in [glossary.md](00-overview/glossary.md) on first use.
- **Numbers over adjectives:** "p50 < 1.5 s", not "fast".

## 2. File names

| Document | Name pattern | Example |
|---|---|---|
| ADR | `docs/03-decisions/adr/NNNN-short-title.md` | `0007-tenant-isolation-rls.md` |
| Feature design | `docs/04-design/F<id>-<name>.md` | `F02-sources-ingestion.md` |
| Sequence diagram | `docs/07-flows/sequences/<flow>.md` | `voice-turn.md` |
| State diagram | `docs/07-flows/states/<entity>.md` | `agent-version.md` |
| Runbook | `docs/10-operations/runbooks/<task>.md` | `restore-database.md` |

Lowercase, hyphens, no spaces. Feature IDs are two digits in file names (`F02`), plain in text (`F2`).

## 3. ID schemes

| Item | Format | Example | Defined in |
|---|---|---|---|
| Functional requirement | `FR-<feature>.<nn>` | `FR-4.07` | SRS §3.2 |
| Non-functional requirement | `NFR-<category>-<nn>` | `NFR-P-01` | SRS §3.3 |
| Vertical requirement | `VR-<E\|B\|I>-<nn>` | `VR-B-03` (bank) | SRS §3.4 |
| Use case | `UC-<nn>` | `UC-05` | SRS Appendix A |
| ADR | `ADR-<nnnn>` | `ADR-0007` | 03-decisions |
| Feature | `F<n>` | `F4` | feature-plan.md |
| Risk | `R-<nn>` | `R-03` | risk-register.md |

NFR categories: `P` performance, `S` security, `R` reliability, `U` usability, `A` answer quality, `M` maintainability, `PO` portability, `L` localisation.

Interface requirements (SRS §3.1) use `UI-nn`, `HW-nn`, `CI-nn` (communications); software interfaces are listed as `SW-nn`; constraints `C-n`; assumptions `AS-n`; open items `TBD-n`.

**IDs are never reused or renumbered.** A removed requirement is marked `Deleted` and keeps its ID.

## 4. Writing requirements (SRS)

Each requirement:
- uses **"shall"** (mandatory) or **"should"** (desirable); never "will", "may", "etc.", "fast", "user-friendly";
- states **one** thing and is **testable**;
- has a **priority** (P1 course build · P2 MVP · P3 later), a **source**, and a **verification method** (test, demonstration, inspection, analysis).

```markdown
| ID | Requirement | Priority | Source | Verification |
|---|---|---|---|---|
| FR-4.07 | The system shall reply that it is not sure and offer a handoff when no approved source answers the question. | P1 | Blueprint §11.2 | Test + verification scenario |
```

## 5. ADRs

- Use [templates/adr.md](templates/adr.md). One decision per ADR; at least two alternatives considered.
- Status flow: `Proposed` (editable during review) → `Accepted` → (`Superseded by ADR-nnnn` | `Deprecated`).
- **Accepted ADRs are never edited** except to add the "Superseded by" line.
- Add every ADR to the index in [03-decisions/README.md](03-decisions/README.md).

## 6. Feature design docs

- Use [templates/design-doc.md](templates/design-doc.md). Written by the feature owner **before** coding, merged through a design PR reviewed by the other two members.
- Keep them short (1–3 pages). Link instead of copying from other docs.
- Update the doc when the implementation changes. It must describe what exists, not what was once planned.

## 7. Mermaid diagrams

| Diagram | Mermaid type |
|---|---|
| C4 context / container | `flowchart` (or `C4Context` where it renders well) |
| Sequence | `sequenceDiagram` |
| State machine | `stateDiagram-v2` |
| ERD | `erDiagram` |
| Use case | `flowchart LR` with actors and ellipse-like nodes |
| DFD | `flowchart` |

Rules: give every diagram a one-line caption above it; keep under ~20 nodes (split otherwise); use the same names as the code (`answer_engine`, `knowledge_chunk`).

```mermaid
sequenceDiagram
    participant W as Widget
    participant A as api
    participant E as answer_engine
    W->>A: message (WebSocket)
    A->>E: answer(workspace_id, agent_version_id, messages, channel)
    E-->>A: token stream + sources
    A-->>W: streamed reply
```

## 8. Reviews

- Docs are reviewed in PRs like code; reviewers check accuracy against the code, clarity, and that IDs and links are valid.
- The **architecture steward** (rotating weekly) runs the weekly design review: docs vs. code drift, new ADRs, risk register, traceability.
