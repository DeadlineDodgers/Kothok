# ADR-0022: Deployment on Oracle Cloud Always Free (ARM) + Vercel

**Status:** Proposed (team review pending) · **Date:** 2026-12-02  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS 2.4, NFR-PO-01, NFR-P-07, NFR-R-03; ADR-0005

## Context
The backend needs always-on processes, WebSockets, UDP for WebRTC, PostgreSQL with pgvector, low latency to Bangladesh, and $0 cost. Render's free tier sleeps after idle (30–60 s cold starts), has no free background workers or UDP, and its free database expires.

## Decision
Run the whole backend (api, worker, scheduler, voice-agent, PostgreSQL, Redis, SeaweedFS, LiveKit) with Docker Compose on one **Oracle Cloud Always Free Ampere A1 VM** (ARM64, 2 OCPU / 12 GB, the allowance in Oracle's documentation on 2026-12-07; it was 4 OCPU / 24 GB before June 2026) in **Singapore or Mumbai**. Host the frontend and widget on **Vercel**. Use a custom domain (`app.`, `api.`, `livekit.`). Build images multi-arch in CI. Ollama does not run on the server (ADR-0005).

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Oracle Always Free + Vercel** | $0; everything co-located near Bangladesh; no cold starts; UDP | ARM; only 2 OCPU / 12 GB; capacity may be scarce; idle reclamation |
| Student-credit VPS (DigitalOcean, Azure) | Simple x86 | Credits run out |
| Paid VPS | Reliable | ~$6–12/month |
| Render / Vercel for backend | Easy deploys | Sleep, no workers/UDP/WebSockets on free tiers |

## Consequences
- **Positive:** lowest latency at zero cost.
- **Negative:** home region can't change; two firewalls to configure; single machine; little spare CPU when voice and test runs overlap.
- **Follow-up:** provision in Week 1; measure NFR-P-07 on the real VM; do not plan around reports that Pay-As-You-Go accounts still get 24 GB free, because Oracle's documentation does not confirm them; nightly off-box backups; fallback to a student-credit VPS with the same Compose.

## Verification
Hello-world deployment in Week 1; NFR-P-01 measured on the VM; restore test (NFR-R-03).
