# ADR-0003: Business knowledge via retrieval (RAG), not fine-tuning

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-4.01, NFR-S-01; ADR-0013

## Context
Each business's knowledge (prices, policies, content) changes often, must be traceable to sources, and must never leak between businesses. The team considered fine-tuning a model for Bangla and business context.

## Decision
Business knowledge is always supplied at answer time through retrieval from the workspace's approved content. Models are **not** fine-tuned on business data. Fine-tuning is considered only for a model layer where the Bangla benchmark (F11) shows a real gap, most likely STT on domain vocabulary, and only after vocabulary hints were tried.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **RAG** | Instant updates; sources for every answer; no cross-tenant leakage through weights; no training cost | Retrieval quality must be good |
| Fine-tune per business | Model "knows" the business | Slow and costly updates; no sources; hallucination remains; leakage risk |
| Fine-tune one model for Bangla | Better Bangla | Large effort; unclear gain until benchmarked |

## Consequences
- **Positive:** verification can check every claim against a source.
- **Negative:** answer quality depends on retrieval; requires a good multilingual embedding model.
- **Follow-up:** Bangla benchmark includes retrieval accuracy.

## Verification
Known-fact accuracy ≥ 90% and missing-fact safety ≥ 95% (NFR-A-01, NFR-A-02).
