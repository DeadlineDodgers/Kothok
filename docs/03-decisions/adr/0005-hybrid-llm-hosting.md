# ADR-0005: Hybrid LLM hosting: hosted for live, Ollama for batch

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@jamil`, `@cmidul`, `@islamrahat`  
**Related:** SRS C-3, C-4; ADR-0006

## Context
Live answers need low latency and good Bangla. Batch work (test simulation, development) runs thousands of calls. Budget is $0; laptops are CPU-only.

## Decision
Live conversations use a **hosted LLM API** (free tier during the course). Development and batch jobs, especially simulated callers, use **Ollama** locally. All calls go through the provider abstraction, so the provider is chosen by configuration.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Hybrid** | Fast live answers; unlimited free batch work | Two kinds of providers to test |
| Hosted only | Best quality, simplest | Test runs hit rate limits and cost money |
| Local only | Free | Multi-second replies on our hardware; weak Bangla |

## Consequences
- **Positive:** demos are fast; verification is affordable.
- **Negative:** free tiers have rate limits and may use data for training, so they're for **demo data only** (SRS C-4).
- **Follow-up:** paid tiers with no-training terms before real pilots.

## Verification
NFR-P-02 met in demos; test runs complete without exhausting free quotas.
