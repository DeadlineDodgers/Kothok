# ADR-0006: Grader uses a different model from the agent

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-7.02, NFR-A-04

## Context
If the agent's own model grades its answers, it tends to share the same blind spots ("grading its own homework").

## Decision
Grading applies **deterministic checks first** (fact matching, forbidden claims), then an LLM judge using a **different hosted model** from the agent, with a fixed rubric. Grading runs in a rate-limited queue.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Different hosted model** | Independent judgement; good Bangla | A second provider and quota |
| Same model, different prompt | Simple | Shared blind spots |
| Local Ollama judge | Free, unlimited | Weaker in Bangla; less reliable grades |

## Consequences
- **Positive:** more trustworthy Readiness Score.
- **Negative:** extra provider configuration; slower grading under rate limits.
- **Follow-up:** human calibration set (NFR-A-04).

## Verification
Grader agreement with human labels ≥ 85% (NFR-A-04).
