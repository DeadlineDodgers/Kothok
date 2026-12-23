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
| `run.py` | Runs the LLM, retrieval, STT, and TTS benchmark layers and saves the reports |
| `test_run.py` | Tests the script with fake providers |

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

By default it runs all four layers: `llm`, `retrieval`, `stt`, and `tts`. Add `--layer llm` (or `retrieval`, `stt`, `tts`) to run one layer. Add `--repeat 5` to ask each LLM question 5 times instead of 3.

- **LLM:** asks every question with the real grounded prompt and saves every answer with first-token and total time p50/p95. A person scores the answers against `expected_behaviour` and `expected_answer`.
- **Retrieval:** embeds every passage and question, ranks passages by cosine similarity, and reports how often the expected `passage_id` is first (top-1) and in the first three (top-3), dividing by all answerable questions so a failed query counts as a miss, plus query time p50/p95.
- **STT:** looks for recordings in `benchmark/audio/` named `<question-id>-<speaker>.wav`, for example `bn-ec-1-speaker1.wav` (or `<question-id>.wav`). Use one recording format for every file: **16 kHz mono WAV**. It transcribes each file, compares with every transcript in `stt_references`, keeps the lowest WER per sample, and reports overall WER, failed-file count, and latency p50/p95. A failed file counts as 100% errors, and missing audio is counted, not fatal.
- **TTS:** synthesizes each question, saves mono 16-bit PCM WAV files and metadata under the report's audio folder (`benchmark/results/raw/<time>-tts-<provider>-audio/`), and reports first-audio and total time p50/p95. Two people listen and score naturalness/pronunciation.

Every report goes to `benchmark/results/raw/` (Git ignores it), with the provider name, `is_fake`, dataset hash, summary, and per-item results. A failed question or provider error is saved as an error, and the run goes on.

Only fake providers are connected today. Fake reports have `"is_fake": true`, so never publish those numbers. Real candidate providers are wired in F11-4.
