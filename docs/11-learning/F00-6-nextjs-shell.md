# F0-6: Next.js shell with Bangla and English, Walkthrough

**Version:** 0.2 · **Date:** 2026-12-17 · **Owner:** Muhammad Rahatul Islam · **Status:** Draft

**Design:** [architecture.md §5](../02-architecture/architecture.md), [ADR-0020](../03-decisions/adr/0020-nextjs-shadcn-next-intl.md), [ADR-0023](../03-decisions/adr/0023-tooling-uv-ruff-pnpm.md) (a foundation task, so no feature design doc) · **Level:** Standard · **Issue:** #7

**Requirements:** UI-02 (Bangla/English language switcher), UI-03 (usable from 360 px mobile to desktop), NFR-L-03 (all text translatable with complete `bn` and `en` translations). Also covers Bangla Unicode font rendering (NFR-L-02).

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton (skipped: foundation task)
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Every dashboard and public page needs one Next.js foundation that renders Bangla and English cleanly on both phones and desktops, with zero hard-coded text. F0-6 builds this app shell, sets up `next-intl` routing (`/bn/...`, `/en/...`) with a live language switcher and Bangla font, and wires it into Docker Compose and `make` checks.

*Figure 1: How a browser request reaches the right language shell.*

```mermaid
flowchart TD
    A[Browser opens the site] --> B[Language middleware checks the URL]
    B --> C[Load Bangla or English message file]
    C --> D[Render layout with Bangla font and responsive shell]
    D --> E[Public page or Dashboard shell]
    E -->|User clicks switcher| B
```

When the user switches between Bangla and English, the URL locale changes and every label on screen updates from the matching JSON dictionary.

**Planned files**

```
frontend/package.json                                  pnpm project, Next.js, TypeScript, Tailwind, next-intl, ESLint, Vitest
frontend/pnpm-lock.yaml                                pinned frontend dependency lockfile
frontend/tsconfig.json                                 strict TypeScript configuration
frontend/next.config.ts                                Next.js config with next-intl plugin
frontend/tailwind.config.ts                            Tailwind theme + Noto Sans Bengali font config
frontend/postcss.config.mjs                            PostCSS config for Tailwind
frontend/eslint.config.mjs                             ESLint rules including check against hard-coded UI strings
frontend/vitest.config.ts                              Vitest + Testing Library setup for component unit tests
frontend/vitest.setup.ts                               Testing Library DOM matchers setup
frontend/Dockerfile                                    pinned Node + pnpm image for the frontend container
frontend/messages/en.json                              English translation dictionary
frontend/messages/bn.json                              Bangla translation dictionary
frontend/src/i18n/routing.ts                           supported locales (bn, en) and navigation helpers
frontend/src/i18n/request.ts                           loads the matching message file per request
frontend/src/middleware.ts                             redirects / to the active locale (/bn or /en)
frontend/src/lib/utils.ts                              Tailwind class-merge helper (cn) for UI components
frontend/src/app/globals.css                           Tailwind layers, Bangla font variables, line-height rules
frontend/src/app/[locale]/layout.tsx                   root HTML layout, Noto Sans Bengali + Inter fonts, NextIntlClientProvider
frontend/src/app/[locale]/(public)/page.tsx            SSR public landing page using translations
frontend/src/app/[locale]/(dashboard)/layout.tsx       responsive 360px+ dashboard shell with sidebar and language switcher
frontend/src/app/[locale]/(dashboard)/dashboard/page.tsx  placeholder dashboard home page
frontend/src/components/LanguageSwitcher.tsx           Bangla / English toggle preserving the current route
frontend/src/components/DashboardShell.tsx             responsive sidebar + mobile drawer + top bar
frontend/src/components/LanguageSwitcher.test.tsx      Vitest tests for language switching
frontend/src/components/DashboardShell.test.tsx        Vitest tests for responsive shell and navigation
frontend/src/i18n/messages.test.ts                     Vitest test verifying bn/en key parity and Bangla Unicode text
docker-compose.yml                                     add frontend service
docker-compose.override.yml                            publish 127.0.0.1:3000:3000 and mount source for hot reload
Makefile                                               add lint and test commands for frontend
docs/traceability.md                                   update UI-02, UI-03, NFR-L-02, NFR-L-03 rows
docs/11-learning/F00-6-nextjs-shell.md                 this walkthrough
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [architecture.md §5 Frontend](../02-architecture/architecture.md) | Explains the three UI surfaces, `[locale]` route groups, and why Next.js skips auth/data access |
| [ADR-0020](../03-decisions/adr/0020-nextjs-shadcn-next-intl.md) | Why we chose one Next.js app + Tailwind/shadcn + `next-intl` over separate apps or a Vite SPA |
| [ADR-0023](../03-decisions/adr/0023-tooling-uv-ruff-pnpm.md) | Why `pnpm`, ESLint, and Vitest are required for frontend code and CI |

## 2. The skeleton

Skipped: F0-6 is a foundation task (see the `feature` skill).

## 3. Build log

### F0-6: Next.js shell with Bangla and English

- **What changed:**
  - `frontend/package.json`, `frontend/tsconfig.json`, `frontend/next.config.ts`, `frontend/tailwind.config.ts`, `frontend/postcss.config.mjs`: strict TypeScript + Next.js App Router + Tailwind + `next-intl` + Vitest + `@fontsource/noto-sans-bengali` and `@fontsource/inter` (bundled locally so Bangla fonts render without external font CDN requests).
  - `frontend/eslint.config.mjs`: Next.js + TypeScript ESLint rules with `react/jsx-no-literals` enabled on `.tsx` files to prevent hard-coded UI strings (`ADR-0020`, `NFR-L-03`).
  - `frontend/messages/bn.json` & `frontend/messages/en.json`: complete matching Bangla and English translation dictionaries.
  - `frontend/src/i18n/routing.ts`, `frontend/src/i18n/request.ts`, `frontend/src/middleware.ts`: locale routing (`/bn/...`, `/en/...`, default `bn`).
  - `frontend/src/app/[locale]/layout.tsx`, `(public)/page.tsx`, `(dashboard)/layout.tsx`, `(dashboard)/dashboard/page.tsx`: `<html lang={locale}>`, Bangla line-height styling in `globals.css`, SSR landing page, and responsive 360 px–desktop `DashboardShell` with `LanguageSwitcher`.
  - `frontend/src/i18n/messages.test.ts`, `frontend/src/components/LanguageSwitcher.test.tsx`, `frontend/src/components/DashboardShell.test.tsx`: Vitest tests for translation parity, Bangla Unicode script, locale switching, and mobile menu toggle.
  - `frontend/Dockerfile`, `frontend/.dockerignore`, `docker-compose.yml`, `docker-compose.override.yml`, `Makefile`: added pinned `node:22.14.0-alpine3.21` frontend service and `make lint` / `make test` targets.
  - `docs/traceability.md`: updated `UI-02`, `UI-03`, `NFR-L-02`, `NFR-L-03` rows to `In progress` (pending container test run).
- **Why this way:**
  - Bundled `@fontsource/noto-sans-bengali` instead of `next/font/google` so Docker builds and CI never depend on `fonts.googleapis.com`.
  - Placed dashboard home at `[locale]/(dashboard)/dashboard/page.tsx` so `(public)/page.tsx` owns `/[locale]` without a Next.js App Router route collision.
- **Rejected:** storing language only in client state (breaks SSR and shareable `/bn` / `/en` URLs); running Next.js on the host outside Docker (`AGENTS.md` §9).
- **Read this file:** `frontend/src/components/DashboardShell.tsx` and `frontend/src/components/LanguageSwitcher.tsx` for the responsive layout and locale switching.
- **Pending verification:** Docker pull for `node:22.14.0-alpine3.21` failed with DNS/network error (`Temporary failure in name resolution` / IPv6 unreachable), so `pnpm-lock.yaml`, `make lint`, `make test`, and `make up` have not run yet.

## 4. Debrief

### What happened

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| | | |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| | |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | | | |

### Try it yourself

### Worth revisiting

- **Locale switching URL + dictionary lookup:** Clicking the switcher updates the URL prefix (`/en/...` ↔ `/bn/...`) while keeping the current page path, causing Next.js + `next-intl` to load `messages/bn.json` or `messages/en.json` and update `<html lang>`.
- **Catching hard-coded or missing translations:** ESLint (`react/jsx-no-literals`) fails the lint check on literal UI strings in JSX, and a Vitest check (`messages.test.ts`) fails if `en.json` and `bn.json` keys do not match.
