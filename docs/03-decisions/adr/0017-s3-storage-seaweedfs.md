# ADR-0017: SeaweedFS (S3 API) for file storage

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS NFR-PO-03, NFR-S-07

## Context
Uploaded documents, crawl snapshots, reports, and (later) recordings need storage that works locally and in production and can move to a cloud provider later. MinIO was the first choice, but its repository was archived in April 2026 and no longer provides ready-made builds.

## Decision
Use **SeaweedFS** through the **S3 API** on the server and laptops; backups go to S3-compatible storage outside the server (chosen in REL-4). Objects are prefixed by `workspace_id` and served only via short-lived signed URLs. Browsers cannot reach the internal container address, so URLs are signed for a public address (`S3_PUBLIC_ENDPOINT`): `localhost` on a laptop, `files.<domain>` online.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **SeaweedFS (S3 API)** | Same API as any cloud; runs in Docker; free | One more container; less familiar than MinIO |
| MinIO | Well known; many tutorials | Archived; no security updates or official images |
| Local disk | Simplest | Hard to back up or move; breaks with several servers |
| Cloud storage only | No container | Needs internet in development; vendor-specific |

## Consequences
- **Positive:** portable storage.
- **Negative:** bucket policies to configure.
- **Follow-up:** F0-2 checks signed URLs with the pinned image before any feature depends on them. If either fails, choose another S3 server here.

## Verification
Same code, including signed URLs, works against SeaweedFS (integration test) and the backup storage provider (REL-4).

**F0-2 follow-up result (2026-12-17):** passed with `chrislusf/seaweedfs:4.58`. `make check-storage` uploads inside Docker, signs a link for `S3_PUBLIC_ENDPOINT` (`localhost:8333`), and confirms from the laptop that the signed link works, the unsigned link is refused (403), and the expired link is refused (403). SeaweedFS stays.
