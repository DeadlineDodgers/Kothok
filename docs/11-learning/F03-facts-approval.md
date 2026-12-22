# F03: Facts & Approval, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-23 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [F03-facts-approval.md](../04-design/F03-facts-approval.md) · **Level:** Deep (F3-1: Standard) · **Issue:** [#91](https://github.com/DeadlineDodgers/Kothok/issues/91) (F3-1: [#92](https://github.com/DeadlineDodgers/Kothok/issues/92))

## Progress

- [ ] Stage 1: Map
- [ ] Stage 2: Skeleton
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Uploaded text waits as "pending" forever, because nobody can approve it, so the agent can never use it. F3 finds facts in the text, lets a person check them, and gives the approved knowledge a number that an agent version can use.

*Figure 1: From an uploaded file to an answer.*

```mermaid
flowchart TB
    A[Owner uploads a file] --> B[Worker finds facts in the text]
    B --> C[Owner checks: approve, edit, reject]
    C --> D[Update knowledge: release 1]
    D --> E[Agent version uses release 1]
    E --> F[Customer gets a checked answer]
```

*Nothing reaches the customer without passing the check in the middle.*

**Planned files**

```
backend/app/modules/facts/models.py        extracted_fact and knowledge_release tables
backend/app/modules/facts/schemas.py       API shapes
backend/app/modules/facts/router.py        /facts and /knowledge routes
backend/app/modules/facts/service.py       approve, edit, reject, conflicts, missing facts
backend/app/modules/facts/releases.py      release numbers: read the current one, make the next one
backend/app/modules/facts/jobs.py          extract_facts_job on the extract queue
backend/app/verticals/                     expected facts per vertical, and the extraction prompt
backend/alembic/versions/0007_*.py         the new tables, columns, and RLS policies
frontend/src/app/[locale]/(dashboard)/review/page.tsx   the Review page
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [ADR-0026, "Decision"](../03-decisions/adr/0026-versioned-approved-knowledge.md) | Why knowledge has numbered releases |
| [Design §6.3 and §6.4](../04-design/F03-facts-approval.md) | The two rules that keep wrong or untested facts away from customers |
| [retrieval.sql](../../backend/app/modules/answer_engine/retrieval.sql) | See how search already skips text that is not approved |
