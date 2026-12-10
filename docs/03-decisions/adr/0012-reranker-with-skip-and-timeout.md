# ADR-0012: Reranker in chat and voice, with skip rule and timeout

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-4.05, NFR-P-01

## Context
A reranker improves which chunks reach the LLM but costs ~50–300 ms, especially on a small shared CPU. The team chose to use it in voice as well as chat.

## Decision
Rerank the top 10 retrieved chunks in **both chat and voice**, but **skip** when the top result is clearly ahead, and stop at a **hard timeout** (default 120 ms), falling back to the RRF order. Cache and fact-lookup answers never reach the reranker.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Both, guarded** | Better accuracy where it helps; bounded cost | Tuning needed |
| Chat only | No voice latency risk | Voice answers less accurate |
| Never | Fastest, simplest | Lower retrieval precision |

## Consequences
- **Positive:** accuracy without exceeding the voice budget.
- **Negative:** on a small CPU, voice may skip often.
- **Follow-up:** measure skip rate; reconsider for voice if it rarely helps.

## Verification
Rerank span p95 ≤ 120 ms; skip rate and accuracy delta reported weekly.
