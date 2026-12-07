# ADR-0016: Crawler: httpx + trafilatura first, Playwright fallback

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-2.02, FR-2.03, NFR-P-06

## Context
Most business pages are server-rendered; some need JavaScript. Opening a browser for every page is slow and memory-hungry. Selenium was suggested.

## Decision
Fetch pages with **httpx**, extract main content with **trafilatura**, and only when too little content is found, render the page with **Playwright** (through Crawl4AI). Selenium is not used.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **HTTP first, Playwright fallback** | ~10× faster for normal pages; light | Two code paths |
| Crawl4AI/Playwright for all pages | One path | Slow, heavy |
| Selenium | Familiar | Slowest; built for UI testing, not crawling |

## Consequences
- **Positive:** fast ingestion; low memory.
- **Negative:** heuristic for "too little content" needs tuning.
- **Follow-up:** SSRF guard in the HTTP client (NFR-S-04).

## Verification
NFR-P-06: 100-page site in ≤ 10 minutes.
