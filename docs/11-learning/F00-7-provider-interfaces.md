# F0-7: Provider interfaces and fake providers, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-17 · **Owner:** Muhammad Rahatul Islam · **Status:** Draft

**Design:** [architecture.md §6.9](../02-architecture/architecture.md), [AGENTS.md §3 Rule 4 & §7](../../AGENTS.md) (a foundation task, so no feature design doc) · **Level:** Standard · **Issue:** #8

**Requirements:** Supports NFR-R-01 (provider fallback/timeout interface) and AGENTS.md §3 Rule 4 (no direct model provider calls outside `backend/app/providers/`).

## Progress

- [x] Stage 1: Map
- [x] Stage 2: Skeleton (skipped: foundation task)
- [x] Stage 3: Build
- [x] Stage 4: Debrief

## 1. The big picture

The Answer Engine, verification, fact extraction, and voice worker all need AI models (LLM, embeddings, reranker, speech-to-text, text-to-speech), but tests and CI must never call real paid APIs or the internet. F0-7 defines clean Python `Protocol` interfaces in `backend/app/providers/` plus deterministic fake implementations and a registry factory so every module can be built and tested in isolation before real providers are chosen in `F11`.

*Figure 1: How application modules talk to real or fake AI providers.*

```mermaid
flowchart TD
    A[Answer Engine / Verification / Voice] --> B[providers/registry.py]
    B -->|APP_ENV=ci or test| C[Fake providers: fixed Bangla/English outputs]
    B -->|local or production| D[Real provider adapters added in F11-4]
```

Application code imports only the `Protocol` types and `get_providers()`, so swapping from fakes to real models (or switching vendors) is a configuration change with zero module edits.

**Planned files**

```
backend/app/providers/__init__.py      public exports for protocols, types, and registry
backend/app/providers/base.py          Protocol interfaces (LLM, Embedder, Reranker, STT, TTS) and shared dataclasses/errors
backend/app/providers/fakes.py         deterministic FakeLLM, FakeEmbedder, FakeReranker, FakeSTT, FakeTTS for tests & CI
backend/app/providers/registry.py      config-driven factory returning a ProviderBundle (fakes by default until F11-4)
backend/tests/test_providers.py        unit tests for protocols, fake outputs, streaming, timeouts/errors, and registry
docs/11-learning/F00-7-provider-interfaces.md   this walkthrough
```

**Read first** (up to three)

| Read | Why |
|---|---|
| [architecture.md §6.9 Provider abstraction](../02-architecture/architecture.md) | Defines the five capability protocols (`LLM`, `Embedder`, `Reranker`, `STT`, `TTS`), timeouts, and fallback rules |
| [AGENTS.md §3 Rule 4 & §7](../../AGENTS.md) | Explains why no module may call model APIs outside `providers/` and why unit tests must use fakes |
| [backend/app/core/errors.py](../../backend/app/core/errors.py) | Shows how domain errors are structured in this backend so provider errors fit the same pattern |

## 2. The skeleton

Skipped: F0-7 is a foundation task (see the `feature` skill).

## 3. Build log

### F0-7: Provider interfaces and fake providers

- **What changed:**
  - `backend/app/providers/base.py`: `LLM`, `Embedder`, `Reranker`, `STT`, `TTS` runtime-checkable `Protocol`s plus `ChatMessage`, `TokenChunk`, `TranscriptChunk`, `AudioChunk`, `ProviderError`, and `ProviderTimeoutError`.
  - `backend/app/providers/fakes.py`: deterministic `FakeLLM`, `FakeEmbedder`, `FakeReranker`, `FakeSTT`, and `FakeTTS` with Bangla/English outputs and configurable failure/timeout simulation.
  - `backend/app/providers/registry.py` & `__init__.py`: `ProviderBundle` and `get_providers()` factory returning fakes until real adapters are wired in `F11-4`.
  - `backend/tests/test_providers.py`: 4 unit tests covering protocol conformance, streaming, timeouts/errors, embeddings, reranking, STT, and TTS.
- **Why this way:** `typing.Protocol` gives structural typing (`mypy --strict`) without forcing adapter classes to inherit a base class; `get_providers()` keeps `APP_ENV`-driven swapping in one place.
- **Rejected:** `abc.ABC` inheritance; calling vendor SDKs directly from `answer_engine` or `worker`.
- **Read this file:** `backend/app/providers/base.py` for the five capability contracts.

## 4. Debrief

### What happened

Implemented the full `backend/app/providers/` abstraction layer and fake providers. `make lint` (`ruff check`, `ruff format --check`, `mypy`) and `make test` (`pytest`: 14 passed, 1 DB-only RLS test skipped) all pass in Docker.

### Why

| Decision | Reason | Trade-off |
|---|---|---|
| `Protocol` over `ABC` | Any adapter with matching methods works without inheritance | Requires `@runtime_checkable` for `isinstance` checks in tests |
| `get_providers()` bundle | One place to swap fakes for real models in `F11-4` | Modules must accept or call `get_providers()` |
| Deterministic Bangla/English fakes | Offline CI and unit tests with zero API cost | Does not test real network/rate-limit behaviour until `F11-4` |

### Where to look when it breaks

| Symptom | Look in |
|---|---|
| `TypeError` or `mypy` mismatch on a new adapter | `backend/app/providers/base.py` |
| Wrong provider selected for an environment | `backend/app/providers/registry.py` |
| Fake test data or timeout behaviour | `backend/app/providers/fakes.py` |

### What to read

| Order | Read (exact section) | Why | Minutes |
|---|---|---|---|
| 1 | `docs/02-architecture/architecture.md` §6.9 | How providers, timeouts, and fallbacks fit the Answer Engine | 3 |
| 2 | `backend/app/providers/base.py` | The exact method signatures every adapter must implement | 3 |
| 3 | `backend/tests/test_providers.py` | How to test streaming and error paths with fakes | 3 |

### Try it yourself

Change `response_text` in `FakeLLM.__init__` in `backend/app/providers/fakes.py`, run `make test`, and see `test_fake_llm_streams_tokens_and_supports_timeout_error` still pass when given an explicit `response_text`.

### Worth revisiting

- **Why `LLM.stream` returns an `AsyncIterator`:** Streaming lets the chat WebSocket send tokens immediately and lets TTS start speaking at the first sentence boundary instead of waiting for the entire reply.
- **Why `timeout` raises `ProviderTimeoutError`:** Failing fast lets the Answer Engine trigger a fallback provider or polite handoff (`NFR-R-01`) instead of hanging a live voice or chat turn.
