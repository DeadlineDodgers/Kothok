# ADR-0024: Docs as code; Mermaid only; IEEE-style SRS

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-M-04; CONVENTIONS.md

## Context
The course requires an IEEE-style SRS. Documents written once tend to drift from the code. Diagrams in separate files can't be reviewed in PRs.

## Decision
All documentation lives in `docs/` as Markdown, reviewed in PRs. Diagrams are **Mermaid** only. The SRS follows IEEE 830 / ISO/IEC/IEEE 29148 and is the single source of requirement IDs. Docs change in the same PR as the behaviour they describe. Submission copies are exported with pandoc.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Docs as code + Mermaid** | Reviewed, versioned, diffable; renders on GitHub | Mermaid is less pretty than drawing tools |
| Word/Google Docs | Familiar formatting | Drift; no review; no history tied to code |
| draw.io diagrams | Prettier | Hard to review changes |
| PlantUML | Full UML | Not rendered natively on GitHub |

## Consequences
- **Positive:** documentation stays accurate; the course report is assembled from existing docs.
- **Negative:** discipline needed in every PR.

## Verification
Weekly design review; PR checklist item; link check in CI.
