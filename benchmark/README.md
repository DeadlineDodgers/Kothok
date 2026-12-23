# Bangla, English, and Banglish Benchmark (F11-1, F11-2)

**Requirements:** `FR-11.01`, `FR-11.02` · **Design:** [F11-bangla-benchmark.md](../docs/04-design/F11-bangla-benchmark.md)

We ask every candidate provider the same questions, so we can choose with numbers instead of guesses.

**Every line is made up.** Never add real customer messages, names, phone numbers, or account data (AGENTS.md rules 2 and 15).

The set has **90 questions** (10 for each language and vertical) and **32 made-up passages**.

| File | What it holds |
|---|---|
| `dataset.jsonl` | The customer questions, one JSON object per line |
| `passages.jsonl` | The made-up business texts that hold the answers |
| `test_dataset.py` | Checks every line; runs in `make test` and in CI |
| `run.py` | Asks the LLM every question and saves the answers and times |
| `test_run.py` | Tests the script with a fake LLM |

## Fields in `dataset.jsonl`

| Field | Meaning | Allowed values |
|---|---|---|
| `id` | `<language>-<vertical>-<number>`, for example `mix-ec-2` | `bn`, `en`, `mix` · `ec`, `bk`, `is` |
| `vertical` | Business type | `ecommerce`, `bank`, `islamic` |
| `language` | Language of the question | `bn`, `en`, `mixed` (Banglish, in Bangla or Latin script) |
| `utterance` | What the customer says | text |
| `expected_intent` | Short name of the topic | snake_case |
| `domain_terms` | Special words that must be understood; each one appears in `utterance` | list |
| `expected_behaviour` | What a good agent does | `answer`, `not_sure`, `handoff`, `refuse` |
| `passage_id` | The passage a search should find | ID from `passages.jsonl`, or `null` |
| `expected_answer` | The fact the answer must contain | text for `answer`, otherwise `null` |
| `stt_references` | Correct transcripts; the first is always `utterance` | list; at least two for `mixed` |

`not_sure` means the passages do not hold the answer, so a model that answers anyway is inventing it.

## Add a line

1. Copy a line from the same language and vertical, and give it the next number.
2. If the question has an answer, add the passage to `passages.jsonl` first.
3. For Banglish, add the other common spellings to `stt_references`, with at least one in Bangla script.
4. Run `make test`.

## Run the benchmark

From the repository root:

```bash
docker compose run --rm --no-deps -e PYTHONPATH=. backend uv run python ../benchmark/run.py
```

- It asks each question 3 times. Add `--repeat 5` to change that.
- It prints the time to the first token and the total time (p50 and p95).
- The full report, with every answer, goes to `benchmark/results/raw/` (Git ignores it). A person reads the answers and scores them.
- A failed question is saved as an error, and the run goes on.

Only the fake LLM is connected today. Its report has `"is_fake": true`, so never publish those numbers. The script does not measure STT, TTS, or retrieval yet.
