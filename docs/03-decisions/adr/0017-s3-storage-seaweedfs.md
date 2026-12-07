# ADR-0017: SeaweedFS (S3 API) for file storage

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-PO-03, NFR-S-07

## Context
Uploaded documents, crawl snapshots, reports, and (later) recordings need storage that works locally and in production and can move to a cloud provider later. MinIO was the first choice, but its repository was archived in April 2026 and no longer provides ready-made builds.

## Decision
Use **SeaweedFS** through the **S3 API** on the server and laptops; backups go to Oracle Object Storage (S3-compatible). Objects are prefixed by `workspace_id` and served only via short-lived signed URLs.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **SeaweedFS (S3 API)** | Same API as any cloud; runs in Docker on x86-64 and ARM64; free | One more container; less familiar than MinIO |
| MinIO | Well known; many tutorials | Archived; no security updates or official images |
| Local disk | Simplest | Hard to back up or move; breaks with several servers |
| Cloud storage only | No container | Needs internet in development; vendor-specific |

## Consequences
- **Positive:** portable storage.
- **Negative:** bucket policies to configure.
- **Follow-up:** F0-2 checks signed URLs and the pinned ARM64 image before any feature depends on them. If either fails, choose another S3 server here.

## Verification
Same code, including signed URLs, works against SeaweedFS and Oracle Object Storage (integration test).
