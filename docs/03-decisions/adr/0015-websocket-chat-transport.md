# ADR-0015: WebSocket for chat streaming

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS CI-03, FR-8.04, FR-10.09

## Context
Chat replies must stream token by token. Later, staff must be able to take over a live chat.

## Decision
The widget and the dashboard test chat use a **WebSocket** to `api` for messages and streamed replies.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **WebSocket** | Two-way; supports live takeover; one connection per session | Connection management, reconnects |
| Server-Sent Events | Simple, plain HTTP | One-way; a request per message; takeover harder |
| Polling | Simplest | Slow, wasteful |

## Consequences
- **Positive:** streaming and live takeover on the same channel.
- **Negative:** with several `api` instances later, Redis pub/sub is needed to route messages.

## Verification
NFR-P-02 first-token latency; reconnect test.
