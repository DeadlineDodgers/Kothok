# ADR-0021: Widget built with Preact and Shadow DOM

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@jamil`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-8.06, UI-04

## Context
`agent.js` loads on customers' websites. It must be small, fast, and unable to break (or be broken by) the host page's CSS.

## Decision
Build the widget with **Preact** inside a **Shadow DOM**, as a separate bundle (target < ~50 KB before voice). The LiveKit client loads only when the customer taps the microphone.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Preact + Shadow DOM** | React-like code; tiny runtime; style isolation | Separate build from the dashboard |
| Vanilla TypeScript | Smallest | More manual DOM code |
| React in an iframe | Strong isolation; reuse dashboard components | Heavier; iframe complicates microphone access and resizing |

## Consequences
- **Positive:** fast load on every customer site.
- **Negative:** dashboard components can't be reused directly.

## Verification
Bundle size check in CI; widget tested on a page with aggressive global CSS.
