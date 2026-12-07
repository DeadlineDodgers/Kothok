# ADR-0021: Widget built with Preact and Shadow DOM

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-8.06, UI-04, NFR-P-08, NFR-P-09

## Context
`agent.js` loads on customers' websites. It must be small, fast, and unable to break (or be broken by) the host page's CSS.

## Decision
Build the widget with **Preact** inside a **Shadow DOM**, as a separate bundle (at most 50 KB of minified, gzipped JavaScript before voice starts). The LiveKit client loads only when the customer taps the microphone.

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
NFR-P-08: CI fails when the widget exceeds 50 KB gzipped. NFR-P-09: a browser test confirms the LiveKit client is not requested before the microphone is tapped; widget tested on a page with aggressive global CSS.
