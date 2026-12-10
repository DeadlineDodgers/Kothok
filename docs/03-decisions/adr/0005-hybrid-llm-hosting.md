# ADR-0005: Hybrid LLM hosting: hosted for live, Ollama for local batch work

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS C-3, C-4, FR-6.05, NFR-R-01; ADR-0006, ADR-0022

## Context
Live answers need low latency and good Bangla. Batch work (test simulation, development) runs thousands of calls. The model budget is $0; laptops are CPU-only. The planned server has only 12 GB of memory (ADR-0022), so it has no room for a local LLM. A test is only meaningful if it exercises the model that customers will get.

## Decision
Live conversations use a **hosted LLM API** (free tier during the course). 
- **Agent under test:** a test run that sets a Readiness Score always uses the **same LLM and settings as the live agent**. Development runs may use Ollama or fake providers, but they never set a Readiness Score.
- **Simulated callers:** Ollama on laptops during development; a hosted free-tier model, through the rate-limited `tests` queue, for the `v1.0` demo and on the server.
- **Server:** Ollama does not run there.

Default test suites stay small enough for the free quotas. All calls go through the provider abstraction, so the provider is chosen by configuration.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Hybrid** | Fast live answers; free local development; tests match production | Two kinds of providers to test |
| Hosted only | Best quality, simplest | Test runs hit rate limits and cost money |
| Local only | Free | Multi-second replies on our hardware; weak Bangla |

## Consequences
- **Positive:** demos are fast; what we verify is what customers get.
- **Negative:** test runs use the live model's quota, so large suites wait in the queue. Free tiers have rate limits and may use data for training, so they're for **demo data only** (SRS C-4).
- **Follow-up:** paid tiers with no-training terms before real pilots.

## Verification
NFR-P-02 met in demos; test runs complete without exhausting free quotas.
