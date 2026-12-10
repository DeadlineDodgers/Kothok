# ADR-0019: Langfuse Cloud for tracing

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-P-01..05; supersedes the earlier choice of self-hosted Langfuse

## Context
Latency must be measured per step, and test failures traced to retrieved chunks and prompts. Self-hosted Langfuse was chosen first, but its current version needs ClickHouse and several other services, which is too heavy for 16 GB laptops.

## Decision
Use **Langfuse Cloud (free tier)** with separate projects for development and production. Self-hosting on the production server remains an option, and becomes required before real bank conversations are traced.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Langfuse Cloud** | No containers; full LLM tracing | Traces leave our server; free-tier limits |
| Self-hosted Langfuse | Data stays with us | Heavy (ClickHouse etc.) |
| Prometheus + Grafana | Classic metrics | No prompts or retrieved chunks |
| Logs only | Nothing to run | Hard to analyse latency |

## Consequences
- **Positive:** lighter laptops; quick setup.
- **Negative:** only demo data may be traced (SRS C-4).

## Verification
Every hot-path span is visible with p50/p95.
