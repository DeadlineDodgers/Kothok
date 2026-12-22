# F11: Bangla Benchmark, Walkthrough

**Version:** 0.1 · **Date:** 2026-12-22 · **Owner:** Muhammad Rahatul Islam · **Status:** Draft

**Design:** [F11-bangla-benchmark.md](../04-design/F11-bangla-benchmark.md) · **Level:** Deep

## Progress

- [ ] Stage 1: Map
- [ ] Stage 2: Skeleton
- [ ] Stage 3: Build
- [ ] Stage 4: Debrief

## 1. The big picture

Many AI models are good in English but weak in Bangla. We ask all candidates the same questions, compare the scores, and then choose.

*Figure 1: One question from the set.*

```mermaid
flowchart TB
    A["Question: ঢাকার ভিতরে ডেলিভারি চার্জ কত?"] --> C[Candidate model]
    B["Text: ঢাকার ভিতরে ৬০ টাকা, বাইরে ১২০ টাকা"] --> C
    C --> D["Answer"]
    D --> E["Expected: ৬০ টাকা"]
```

*The model gets the question and the text; we compare its answer with the expected one.*

## 3. Build log

### F11-1: Test set (first version)

- **What changed:** 27 made-up questions and 11 made-up texts. Each question says what a good agent should do: answer, say "not sure", hand off, or refuse.
- **Why this way:** A question without a correct answer cannot be scored. The "not sure" questions catch models that invent prices or hadith.
- **Rejected:** Only checking the topic of a question (`expected_intent`): a model can understand the topic and still give a wrong price.
- **Not built yet:** The set must grow to the agreed size before the live run.
- **Read this file:** [benchmark/README.md](../../benchmark/README.md)

### F11-2: Benchmark runner (all layers)

- **What changed:** `benchmark/run.py` now runs all four layers, or one with `--layer`: LLM answers and timing, retrieval top-1/top-3 accuracy by cosine similarity, STT word error rate (WER) from `benchmark/audio/` files, and TTS audio samples with timing. Each layer saves a JSON report under `benchmark/results/raw/`. `benchmark/test_run.py` tests all four layers and their failure cases with fakes.
- **Why this way:** It uses the same prompt as our real agent and the same provider interfaces as production, so the script tests our product and not only the model. One failed question or provider error does not stop the run. STT compares every accepted transcript and keeps the lowest WER, because Banglish may be written in Bangla or Latin script.
- **Rejected:** Showing only the average time (p95 is reported too); failing the whole run on one provider error; returning human scores for naturalness from the script (two people listen to the TTS samples and read the LLM answers).
- **Still needed:** Real candidate providers are not connected until F11-4, so only fakes run today. Team must record human audio in `benchmark/audio/` for STT and choose candidates before the live run.
- **Read this file:** `benchmark/run.py`, starting at `run_retrieval`, `run_stt`, and `run_tts`
