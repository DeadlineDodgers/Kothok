# ADR-0017: MinIO (S3 API) for file storage

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@jamil`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-PO-03, NFR-S-07

## Context
Uploaded documents, crawl snapshots, reports, and (later) recordings need storage that works locally and in production and can move to a cloud provider later.

## Decision
Use **MinIO** through the **S3 API** on the server and laptops; backups go to Oracle Object Storage (S3-compatible). Objects are prefixed by `workspace_id` and served only via short-lived signed URLs.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **MinIO (S3 API)** | Same API as any cloud; runs in Docker; free | One more container |
| Local disk | Simplest | Hard to back up or move; breaks with several servers |
| Cloud storage only | No container | Needs internet in development; vendor-specific |

## Consequences
- **Positive:** portable storage.
- **Negative:** bucket policies to configure.

## Verification
Same code works against MinIO and Oracle Object Storage (integration test).
