# ADR-0011: Parallel answer path with answer cache and fact lookup

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-4.02, FR-4.03, NFR-P-01, NFR-P-04

## Context
Model calls dominate latency. Many customer questions are common or ask for a single fact (price, hours). Running cache, fact lookup, and retrieval one after another wastes time.

## Decision
The Answer Engine runs, **in parallel**: an exact-match cache (Redis hash), a semantic cache of **pre-verified answers**, a fact-intent lookup on approved facts, and hybrid retrieval. The first sufficient result wins; the rest are cancelled. In voice, this starts on interim STT text.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Parallel with caches** | ~20–30 ms backend work; cache hits skip the LLM (~0.8 s total) | More complex code |
| Sequential pipeline | Simple | ~60–80 ms+; no early exit |
| Always RAG + LLM | Simplest | Slowest; less consistent |

## Consequences
- **Positive:** faster and more consistent; cached answers are exactly what was verified.
- **Negative:** cache invalidation when facts change (FR-4.11).
- **Follow-up:** tune similarity threshold (TBD-2).

## Verification
NFR-P-04 and cache hit rate in Langfuse.
