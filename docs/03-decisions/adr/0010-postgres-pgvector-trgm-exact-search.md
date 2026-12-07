# ADR-0010: PostgreSQL + pgvector + pg_trgm; exact search for small tenants

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-4.04, NFR-P-03

## Context
We need relational data, vector search, and keyword search that tolerates Bangla spelling variants, all filtered by tenant. PostgreSQL's full-text search has no Bangla stemmer. A global HNSW index filters by tenant *after* searching, so small tenants can get too few results.

## Decision
One **PostgreSQL** database with **pgvector** (vectors) and **pg_trgm** (trigram keyword search), merged with Reciprocal Rank Fusion in one SQL query. Tenants with fewer than a threshold of chunks (initially ~20k, TBD-5) use **exact** vector search over their own rows; larger tenants use HNSW with iterative index scans.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Postgres + pgvector + pg_trgm** | One database, tenant filter and RLS in the same query | Must handle filtered-ANN behaviour |
| Qdrant / dedicated vector DB | Faster at very large scale | Another service; sync and isolation to maintain |
| Postgres full-text search | Built in | No Bangla stemming |

## Consequences
- **Positive:** one round trip; 100% recall for typical tenants.
- **Negative:** threshold tuning; HNSW only for large tenants.
- **Follow-up:** benchmark retrieval on seed data.

## Verification
Retrieval accuracy in the benchmark; query time in Langfuse.
