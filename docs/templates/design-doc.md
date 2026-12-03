# F<id>: <Feature name>, Design

**Version:** 0.1 · **Date:** YYYY-MM-DD · **Owner:** <member> · **Reviewers:** <other two> · **Status:** Draft | In review | Accepted | Implemented

## 1. Summary

<Two or three sentences: what this feature does and for whom.>

## 2. Requirements covered

| ID | Requirement (short) |
|---|---|
| FR-x.xx | |
| NFR-x-xx | |

**Out of scope:** <what this feature deliberately does not do>

## 3. User flow

<Steps from the user's point of view, including the UI pages involved (Bangla/English).>

## 4. API contract

| Method | Path | Request | Response | Auth / role |
|---|---|---|---|---|
| POST | `/api/v1/...` | `XCreate` | `XRead` | owner, staff |

<Pydantic schema sketches if not obvious. Error codes this feature can return.>

## 5. Data model changes

```mermaid
erDiagram
    WORKSPACE ||--o{ NEW_TABLE : has
```

- New/changed tables and columns
- `workspace_id` + RLS policy: <confirm>
- Indexes
- Migration name

## 6. Behaviour

```mermaid
sequenceDiagram
    participant U as User
    participant A as api
    U->>A: ...
```

<State diagram if the feature has a lifecycle (stateDiagram-v2).>

## 7. Jobs and processes

<Which work runs in api / worker / voice-agent; queue names; idempotency; progress reporting.>

## 8. Edge cases and failures

| Case | Behaviour |
|---|---|
| | |

## 9. Security and tenant isolation

<Trust boundaries, untrusted input, permission checks, isolation test plan.>

## 10. Latency impact

<Does this touch the hot path? Expected time per step; Langfuse spans added.>

## 11. Dependencies and stubs

- Depends on: <features, interfaces>
- Stub/seed data used until dependencies are ready:
- Provides to others: <interfaces, stubs>

## 12. Test plan

| Level | What |
|---|---|
| Unit | |
| API | |
| Isolation | |
| Verification scenarios | |
| Frontend / E2E | |

## 13. Open questions

- [ ]
