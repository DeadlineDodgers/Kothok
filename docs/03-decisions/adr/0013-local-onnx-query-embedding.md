# ADR-0013: Local ONNX model for query embedding

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-P-03; ADR-0003

## Context
Every cache lookup and vector search needs the question embedded. A hosted embedding API costs ~80–200 ms per question, more than all our other backend work combined.

## Decision
Run a **small, quantized multilingual embedding model in-process (ONNX Runtime, CPU)** in `api` and `voice-agent` for questions. Documents are embedded in batches by `worker` with **the same model**. The model is chosen by the Bangla benchmark.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Local ONNX** | ~10–30 ms; no network; free | Memory per process; model choice limited to what runs on CPU |
| Hosted embedding API | Strong models | 80–200 ms per question on the hot path; rate limits |
| Ollama embeddings | Easy | Extra network hop to another container; slower |

## Consequences
- **Positive:** big latency saving; no per-query cost.
- **Negative:** re-embedding all chunks if the model changes.
- **Follow-up:** record the model version with every embedding.

## Verification
Embedding span p50 ≤ 30 ms; retrieval accuracy in the benchmark.
