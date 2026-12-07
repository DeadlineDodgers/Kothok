# ADR-0004: Cascaded voice pipeline (STT → LLM → TTS) on LiveKit

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** SRS FR-9.02, NFR-P-01

## Context
Voice must work well in Bangla, be grounded in approved content, be verifiable step by step, and start answering within ~1.5 s.

## Decision
Use a **cascaded** pipeline: streaming STT → Answer Engine (LLM + retrieval) → streaming TTS, run by **LiveKit Agents** (Python) with a self-hosted LiveKit server for WebRTC, VAD, and barge-in.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Cascaded on LiveKit** | Best Bangla provider per layer; grounding and verification at the text step; open source | Higher latency than speech-to-speech |
| Speech-to-speech realtime model | ~0.5–0.8 s latency | Little control; uncertain Bangla; hard to ground and verify |
| Own WebRTC/audio stack | Full control | Weeks of work; not our differentiator |

## Consequences
- **Positive:** the same Answer Engine serves chat, voice, and tests.
- **Negative:** latency needs streaming and parallelism (ADR-0011) to meet the budget.
- **Follow-up:** benchmark STT/TTS in Bangla (F11).

## Verification
NFR-P-01 measured in Langfuse (p50 ≤ 1.5 s).
