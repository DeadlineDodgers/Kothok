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
