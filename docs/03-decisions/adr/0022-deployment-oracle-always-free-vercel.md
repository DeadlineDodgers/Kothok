# ADR-0022: Deployment on Oracle Cloud Always Free (ARM) + Vercel

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@jamil`, `@cmidul`, `@islamrahat`  
**Related:** SRS 2.4, NFR-PO-01, NFR-R-03

## Context
The backend needs always-on processes, WebSockets, UDP for WebRTC, PostgreSQL with pgvector, low latency to Bangladesh, and $0 cost. Render's free tier sleeps after idle (30–60 s cold starts), has no free background workers or UDP, and its free database expires.

## Decision
Run the whole backend (api, worker, scheduler, voice-agent, PostgreSQL, Redis, MinIO, LiveKit, optional Ollama) with Docker Compose on one **Oracle Cloud Always Free Ampere A1 VM** (ARM64, up to 4 OCPU / 24 GB) in **Singapore or Mumbai**. Host the frontend and widget on **Vercel**. Use a custom domain (`app.`, `api.`, `livekit.`). Build images multi-arch in CI.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Oracle Always Free + Vercel** | $0; everything co-located near Bangladesh; no cold starts; UDP | ARM; capacity may be scarce; idle reclamation |
| Student-credit VPS (DigitalOcean, Azure) | Simple x86 | Credits run out |
| Paid VPS | Reliable | ~$6–12/month |
| Render / Vercel for backend | Easy deploys | Sleep, no workers/UDP/WebSockets on free tiers |

## Consequences
- **Positive:** lowest latency at zero cost.
- **Negative:** home region can't change; two firewalls to configure; single machine.
- **Follow-up:** provision in Week 1; nightly off-box backups; fallback to a student-credit VPS with the same Compose.

## Verification
Hello-world deployment in Week 1; NFR-P-01 measured on the VM; restore test (NFR-R-03).
