# F03: Facts & Approval, Walkthrough

**Version:** 0.3 · **Date:** 2026-12-23 · **Owner:** Md Hasan Jamil · **Status:** Draft

**Design:** [F03-facts-approval.md](../04-design/F03-facts-approval.md) · **Level:** Deep (F3-1: Standard) · **Issue:** [#91](https://github.com/DeadlineDodgers/Kothok/issues/91) (F3-1: [#92](https://github.com/DeadlineDodgers/Kothok/issues/92))

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton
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
backend/app/modules/facts/example_data.py  example facts, only until the real code exists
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

## 2. The skeleton

**Run it:** `make migrate`, then `make up`. Sign in with Dev Login, open <http://localhost:8000/docs>, and try `GET /api/v1/facts`. You should see three facts of a made-up shop: 60 BDT and 80 BDT (a conflict), and the opening hours. `POST` calls in `/docs` answer 403, because they need the `X-CSRF-Token` header; [test_facts_contract.py](../../backend/tests/test_facts_contract.py) shows how they work.

*Figure 2: Approving a fact that has a conflict.*

```mermaid
sequenceDiagram
    participant O as Owner
    participant R as facts/router.py
    participant S as facts/service.py
    O->>R: POST /facts/{id}/approve
    R->>S: approve_fact()
    S-->>O: 409 fact_conflict
    O->>R: the same, with replace_others = true
    R->>S: approve_fact()
    S-->>O: approved fact (example, not saved)
```

*The router checks the role first; the service decides.*

**Tour** (in the order the code runs)

1. [router.py](../../backend/app/modules/facts/router.py): the 12 routes, and which role may use each one.
2. [schemas.py](../../backend/app/modules/facts/schemas.py): the shape of every request and answer; this is the contract.
3. [service.py](../../backend/app/modules/facts/service.py): each function returns example data, and its `TODO` names the task that replaces it.
4. [models.py](../../backend/app/modules/facts/models.py): the two real tables, still empty.
5. [0007_add_facts_knowledge_release.py](../../backend/alembic/versions/0007_add_facts_knowledge_release.py): creates the tables with tenant isolation, and stops the app from changing a release.

**Still fake:** every route returns the same example shop and saves nothing. `list_released_facts`, which will feed customer answers, returns an empty list, so an example price can never reach a customer.

## 3. Build log

### F3-2 A: Find and check facts in one text part

*Figure 3: Our code, not the model, decides what is kept.*

```mermaid
flowchart TB
    A[One text part] --> B[Model suggests facts with a quote]
    B --> C{Is the quote in the text?}
    C -->|no| X[Dropped]
    C -->|yes| D{Are the numbers in that sentence?}
    D -->|no| X
    D -->|yes| E[Kept, for a person to check]
```

*A price that the text does not contain cannot get through.*

- **What changed:** each vertical pack lists 8 or 9 expected facts, `verticals/extraction_prompt.py` holds the prompt, and `facts/extraction.py` asks the model and checks its answer. Nothing calls it yet; the job comes in part B.
- **Why this way:** a model can invent a price, but simple code can compare a sentence and a number exactly. The checks work the same with any model.
- **Rejected:** trusting the model's own quote (it can cut "160 BDT" to "60 BDT", so we save the whole sentence); dropping a fact when only an extra field is wrong (we leave that field empty).
- **Changed after review:** the first version treated every line as a sentence, so a PDF line break could hide a condition: "Delivery is free / only above 2000 BDT". Now wrapped lines are joined for the saved sentence, but numbers are still checked on the quoted lines only. Rahatul also found expected facts that did not fit, for example a credit card fee for a mobile banking service. Each key now has one possible answer, so an ATM fee and an agent fee do not look like a conflict.
- **Not tested yet:** a real model. The tests use fixed answers until F11-4.
- **Read this file:** [extraction.py](../../backend/app/modules/facts/extraction.py), from `_supporting_text` to `_check`

## 4. Debrief

### Worth revisiting

- A new release changes nothing for customers until an agent version that uses it is published. Before that, they still hear the old price.
- Staff can look at facts but cannot approve them: the API answers 403.
- The F3-1 routes only show example data. Pressing "Update knowledge" saves nothing until F3-6.
- A text part with a rejected price is held back, so the agent cannot repeat the price from the original text.
