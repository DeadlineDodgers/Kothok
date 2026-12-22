# F11: Bangla Benchmark, Design

**Version:** 0.1 · **Date:** 2026-12-22 · **Owner:** Muhammad Rahatul Islam · **Reviewers:** Md Hasan Jamil, Samidul Islam · **Status:** Draft

## 1. Summary

We need to choose AI providers for Bangla, English, and Banglish. This feature gives us one set of questions, a script that runs them against each candidate, and a page with the results and the team's choice.

## 2. Requirements covered

| ID | Requirement (short) | Task |
|---|---|---|
| FR-11.01 | A set of Bangla, English, and mixed questions with domain terms from all verticals | F11-1 |
| FR-11.02 | Measure STT, LLM, TTS, retrieval, and latency for each candidate | F11-2 |
| FR-11.03 | Publish the results and the chosen providers | F11-3 |
| NFR-L-01 | Understand Bangla script, English, and Banglish in both scripts | F11-1 |
| NFR-L-04 | Record the chosen STT provider's word error rate | F11-3 |

**Out of scope:** connecting the chosen providers with timeouts and a backup (F11-4).

## 3. How it works

*Figure 1: From questions to a decision.*

```mermaid
flowchart TB
    A[Made-up questions and texts] --> B[Benchmark script]
    B --> C[Candidate providers]
    C --> D[Saved answers and times]
    D --> E[Scores]
    E --> F[Team chooses providers]
```

*Every candidate gets the same questions and the same texts, so the scores can be compared.*

**Order of work:** F11-1 (questions) → F11-2 (script) → F11-3 (run the candidates and choose) → F11-4 (connect the chosen ones).

## 4. The data

- `benchmark/dataset.jsonl` holds the questions and `benchmark/passages.jsonl` the made-up business texts. [benchmark/README.md](../../benchmark/README.md) explains every field.
- **Size:** the first version has 27 questions, 3 for each language and vertical. It is a sample to agree on the format and to build the script.
- **Proposed target before F11-3:** at least 10 for each language and vertical (90 in total). With only 3, one wrong answer moves a group by 33%, which is too coarse to compare providers.
- **Mix:** every group has at least one question the texts answer. The set also has questions the texts do not answer, cases for a human, and cases to refuse.
- **No real customer data.** Everything is made up, so it may be sent to free-tier providers (AGENTS.md rule 15).

## 5. How each layer is scored

| Layer | Score | Who scores |
|---|---|---|
| LLM | Did it do the `expected_behaviour`, and does an answer contain `expected_answer`? Is the Bangla natural (1 to 5)? | A person reads the saved answers |
| Retrieval | How often is `passage_id` the first result, and in the first three? Failed queries count as misses. | Script |
| STT | Word error rate (WER), the share of words that are wrong; a failed file counts as 100% errors | Script |
| TTS | Naturalness and pronunciation of `domain_terms` (1 to 5) | Two people listen |
| Latency | p50 and p95; for the LLM, also the time to the first token (NFR-P-02) | Script |

**Banglish and WER.** A provider may write spoken Banglish in Bangla or Latin letters, and both are correct. So each question lists all accepted transcripts in `stt_references`, we compare with each one, and the lowest error counts. Before comparing, both sides are changed to NFC and lowercase, Bangla digits become 0–9, punctuation becomes a space (commas inside numbers are removed, and apostrophes are dropped).

**Audio.** Team members read the questions aloud, with at least two speakers for each question. Every recording uses one format: 16 kHz mono WAV. Files are named `benchmark/audio/<question-id>-<speaker>.wav`, for example `bn-ec-1-speaker1.wav`. That folder is Git ignored because a voice is personal data. Each speaker must agree first. The runner transcribes every speaker's file, compares each transcript with all `stt_references`, keeps the lowest WER, and combines word errors across all samples for the overall WER; a failed file counts as 100% errors.

## 6. Decisions and alternatives

| Decision | Alternative rejected |
|---|---|
| Accept several transcripts for each question | One Latin transcript: a perfect Bangla-script result would count as almost all wrong |
| Every candidate gets the texts of its vertical in the prompt | No texts: this tests what the model remembers, not what our product does |
| Record people for the STT audio | TTS audio: too clean, and it favours the provider that made it |

## 7. Test plan

`benchmark/test_dataset.py` checks the fields, allowed values, unique IDs, and that each expected answer has a text. `benchmark/test_run.py` tests all four runner layers with fake providers: LLM errors and timing, retrieval top-1/top-3 accuracy, STT WER normalisation and missing audio, TTS audio samples and timing, and the command-line reports. Both run in CI and in `make test`, together with lint and type checks for `benchmark/`.

## 8. Open questions

- [ ] Team: agree on the target of 90 questions.
- [ ] Team: choose the candidate providers for each layer before the live run (F11-3).
- [ ] A person with the right knowledge must check the Islamic texts and expected answers.
- [ ] A Bangla speaker other than the author must read all questions and check that they sound natural.
