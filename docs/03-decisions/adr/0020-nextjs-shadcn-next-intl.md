# ADR-0020: Next.js single app; Tailwind + shadcn/ui; next-intl (bn/en)

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS UI-02, NFR-L-03

## Context
We need SEO-friendly public pages and a form-heavy dashboard, in Bangla and English, built quickly by three people.

## Decision
One **Next.js (App Router) + TypeScript** app: public pages server-rendered, dashboard client-side calling FastAPI. **Tailwind + shadcn/ui**, **TanStack Query** with an OpenAPI-generated client, **react-hook-form + zod**, **next-intl** with `bn` and `en` from day one. Next.js does no auth or data access.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Next.js one app** | SEO + dashboard in one codebase and deploy | More concepts (server/client components) |
| Vite + React SPA | Simplest dashboard | Weak SEO for public pages |
| Next.js + separate static site | Best of both | Two projects for three people |
| Ant Design / Mantine | Many ready components | Heavier, harder to customise (vs shadcn) |

## Consequences
- **Positive:** one frontend; typed API; bilingual UI.
- **Negative:** every text needs two translations.

## Verification
UI-02 demonstration; no hard-coded strings (lint rule).
