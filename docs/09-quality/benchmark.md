# Bangla Benchmark Results & Provider Selection (F11-3)

**Version:** 0.1 · **Date:** 2026-12-22 · **Owner:** Muhammad Rahatul Islam · **Status:** Draft

**Requirements:** `FR-11.03`, `NFR-L-04`

## Summary

This document records the Bangla, English, and Banglish benchmark results across candidate LLM, STT, TTS, and CPU-ONNX embedding providers (`FR-11.02`), and the final provider choices before `F11-4` wires them into `backend/app/providers/`.

| Layer | Candidate | Bangla Quality / Accuracy | STT WER | TTS Naturalness & Pronunciation | Retrieval Accuracy | Latency (p50) | Selected |
|---|---|---|---|---|---|---|---|
| LLM (live) | Pending live run | — | n/a | n/a | n/a | — | TBD |
| LLM (grader) | Pending live run | — | n/a | n/a | n/a | — | TBD |
| Embedder (ONNX CPU) | Pending live run | n/a | n/a | n/a | — | — | TBD |
| STT | Pending live run | n/a | — | n/a | n/a | — | TBD |
| TTS | Pending live run | n/a | n/a | — | n/a | — | TBD |

## Next Steps

1. Run `python -m benchmark.run` (`F11-2`) against the candidate providers for each layer and record the metrics above (`F11-3`).
2. Record the selected STT provider's Word Error Rate (WER) on the Bangla benchmark set (`NFR-L-04`).
3. Team reviews the results and picks the providers; then `F11-4` connects the chosen providers with timeouts and fallbacks.
