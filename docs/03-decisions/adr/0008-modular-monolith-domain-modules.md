# ADR-0008: Modular monolith organised by domain module; four process types

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-M-01; architecture §6.1–6.2

## Context
Three developers, three weeks, strict latency targets. Each member owns features end to end. Batch work must not slow down live conversations.

## Decision
One Python package (`app`) organised **by domain module** (`modules/sources`, `modules/answer_engine`, …), run as four process types separated by latency class: `voice-agent` (real-time), `api` (interactive), `worker` (batch), `scheduler` (cron). Each container has CPU and memory limits.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Modular monolith by domain** | No network hops; one deploy; matches feature ownership | Module boundaries need discipline |
| Microservices | Independent scaling | Network hops, ops cost, too much for 3 people |
| Monolith by layer (api/, models/, services/) | Familiar | Every feature touches every folder; merge conflicts |

## Consequences
- **Positive:** fewer merge conflicts; identical Answer Engine code in all processes.
- **Negative:** rules needed so modules call each other only through services.
- **Follow-up:** AGENTS.md §5.1; CODEOWNERS by module.

## Verification
Code review; latency of live turns unaffected during test runs (Langfuse).
