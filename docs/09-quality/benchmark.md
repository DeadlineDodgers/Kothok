# Bangla Benchmark Results & Provider Selection (F11-3)

**Version:** 0.1 · **Date:** 2026-12-22 · **Owner:** Muhammad Rahatul Islam · **Status:** Draft

**Requirements:** `FR-11.03`, `NFR-L-04`

## Summary

This document records the Bangla, English, and Banglish benchmark results across candidate LLM, STT, TTS, and CPU-ONNX embedding providers, and the final provider choices for `F11-4`.

| Layer | Candidate | Bangla Quality | Latency (p50) | Selected |
|---|---|---|---|---|
| LLM (live) | Pending live run | — | — | TBD |
| LLM (grader) | Pending live run | — | — | TBD |
| Embedder (ONNX CPU) | Pending live run | — | — | TBD |
| STT | Pending live run | — | — | TBD |
| TTS | Pending live run | — | — | TBD |

## Next Steps

1. Run `python -m benchmark.run` against candidate providers in `F11-4`.
2. Record STT Word Error Rate (WER) for `NFR-L-04` and update the table above.
