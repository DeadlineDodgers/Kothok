# ADR-0022: Build on laptops first, then deploy to a Contabo VPS + Vercel

**Status:** Proposed (team review pending) · **Date:** 2026-12-09  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS 2.4, C-2, C-3, C-6, NFR-PO-01, NFR-P-07, NFR-S-08, NFR-R-03; ADR-0005

## Context
The backend needs always-on processes, WebSockets, UDP for WebRTC, PostgreSQL with pgvector, and low latency to Bangladesh. It already runs in Docker Compose on our laptops, so the first version does not need a server. Paying for one before there is something to deploy wastes money.

## Decision
1. **Build and demo `v1.0` on laptops** with Docker Compose. No server is bought before then.
2. **After `v1.0`, deploy** the whole backend (api, worker, scheduler, voice-agent, PostgreSQL, Redis, SeaweedFS, LiveKit) with Docker Compose on one **Contabo Cloud VPS** in **Singapore**. Host the frontend and widget on **Vercel**. Use a custom domain (`app.`, `api.`, `livekit.`).
3. **Planned size:** Cloud VPS 6 (6 vCPU, 12 GB RAM, NVMe storage, x86-64, Ubuntu LTS). Confirm it with memory measured on a laptop before buying.
4. **Pay for one month first.** Continue only if the load test passes.

Ollama does not run on the server (ADR-0005).

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Laptops first, then Contabo + Vercel** | No cost until `v1.0`; 12 GB at a low price; same processor type as our laptops; Singapore region | Online problems appear late; shared CPU speed varies; needs an international payment method |
| Contabo from Week 1 | Finds online problems early | Pays for a mostly unused server |
| Bangladeshi KVM VPS | Some accept bKash; close to users | Prices and quality vary; international speed to AI providers must be checked |
| Oracle Cloud free tier | $0 | Sign-up card was declined; free capacity not guaranteed |
| Render / Vercel for backend | Easy deploys | Free tiers sleep or lack workers, UDP, and WebSockets |

## Consequences
- **Positive:** nothing blocks development; the server uses the same x86-64 images as the laptops.
- **Negative:** a monthly cost after `v1.0`; single machine; HTTPS, cookies across subdomains, and voice over the internet are first tested after `v1.0`. CPU may be slowed by other customers on the same machine, which affects voice most.
- **Follow-up, before buying (REL-1):** check the one-month price, setup and location fees, tax, and cancellation notice in the order form (the site listed Cloud VPS 6 from €7.06/month on a 24-month term on 2026-12-09); confirm with Contabo that Docker and inbound UDP work; confirm that our card is accepted.
- **Fallback:** a Bangladeshi KVM VPS with the same Compose file. If only voice is slow, move LiveKit to LiveKit Cloud or use a server with dedicated CPU.

## Verification
- Before `v1.0`: the full stack runs on a laptop with the production memory limits (REL-3).
- After deployment: NFR-P-01 and NFR-P-07 measured on the server, with CPU steal (`vmstat`, column `st`) recorded at busy hours (REL-2); restore test (NFR-R-03, REL-4).
