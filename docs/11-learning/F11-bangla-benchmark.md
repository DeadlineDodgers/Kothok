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

### F11-1: Test set

- **What changed:** Expanded the set to 90 made-up questions (10 for each language and vertical) and 32 made-up texts, covering answers, "not sure", handoffs, and refusals. Each question says what a good agent should do: answer, say "not sure", hand off, or refuse.
- **Why this way:** A question without a correct answer cannot be scored. The "not sure" questions catch models that invent prices or hadith, and 10 questions per group make group scores meaningful.
- **Rejected:** Only checking the topic of a question (`expected_intent`): a model can understand the topic and still give a wrong price.
- **Still needed:** A person with the right knowledge must check the Islamic texts, and a second Bangla speaker must check that the questions sound natural before the live run.
- **Read this file:** [benchmark/README.md](../../benchmark/README.md)

### F11-2: Benchmark script (LLM part)

- **What changed:** `benchmark/run.py` asks the LLM every question 3 times, measures the first token and the total time, and saves every answer in a report.
- **Why this way:** It uses the same prompt as our real agent, so we test our product and not only the model. One failed question does not stop the run.
- **Rejected:** Showing only the average time: one very slow answer hides in an average, but p95 shows it.
- **Not built yet:** Choosing a real candidate, and the STT, TTS, and retrieval parts. Only the fake LLM runs today.
- **Read this file:** `benchmark/run.py`, starting at `run_llm`

## 4. Debrief

### Worth revisiting

- Why the benchmark includes `not_sure`, `handoff`, and `refuse` questions: they catch models that invent answers or agree to unsafe requests, not only models that answer well.
