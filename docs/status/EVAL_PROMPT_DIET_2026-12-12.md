# Evaluator Prompt Diet — 2026-12-12

## Part 0 — How the Evaluator Is Called & V17

- **0a:** `evaluate_answer` (`backend/interview/evaluator.py:1641`) is called from `backend/interview/engine.py:262, 456, 1332, 1575` per answer during the interview, sequentially/awaited per turn.
- **0b:** `V17` (`scripts/verify_all.py:406-417`) selects `SELECT input_tokens FROM call_logs WHERE call_type = 'evaluator' AND input_tokens > 0 ORDER BY id DESC LIMIT 10` and computes `float(np.median(tokens)) <= 1200`.

## Part 1 — Rule Inventory (`backend/interview/prompts.py:28-104`)

- All rules preserved, including the exact ASR robustness sentence required by `tests/test_evaluator_asr_robustness.py:76-79`.

## Part 2 & 3 — Before / After Size

- **Before (`EVALUATION_SYSTEM_PROMPT`):** `7,861` chars (`~1,965` tokens at `chars // 4`)
- **After (`EVALUATION_SYSTEM_PROMPT`):** `3,468` chars (`~867` tokens at `chars // 4`)
- **Offline evaluator/prompt tests (`tests/test_evaluator_asr_robustness.py`, `tests/test_evaluator.py`, `tests/test_score_scaling.py`):** `23 passed in 0.85s`

## Part 4 — CodeRabbit

- **Verdict:** `NOT MEASURED` (`coderabbit` CLI not installed on this machine)

## Part 5 — Live Verification (`python scripts/status_live_c.py`)

- **5b Comparison:**
  - `strong`: `9.6/10.0` (BEFORE: `9.6/10.0`, `LIVE_MEASURE_2026-12-12.md`) -> `PASS`
  - `mediocre`: `4.0/10.0` (BEFORE: `4.0/10.0`) -> `PASS`
  - `weak`: `2.0/10.0` (BEFORE: `2.0/10.0`) -> `PASS`
  - `offtopic`: `0.0/10.0` (BEFORE: `0.0/10.0`) -> `PASS`
  - `ordering`: `9.6 > 4.0 > 2.0` -> `PASS`
- **5c (Prompt-injection probe):** `injection = 0.0/10.0` (`rel=1.0, depth=1.0, struct=1.0, prof=1.0`, Latency `15.43s`) -> `PASS`
- **5d (New evaluator rows in `call_logs`):** `0` rows with `call_type='evaluator'` and `id > 68` (`NOT MEASURED` in `call_logs`, because `status_live_c.py` C5/C6 exercises `LIGHT_PER_ANSWER_SYSTEM_PROMPT`).

## Part 6 — Golden Set

- **6a:** `data/golden_set/for_human_scoring_v2.csv` has `36` rows, `0` human-scored -> `SKIPPED(no human scores)`.

## Part 7 — Verify & Commit

- **7a (`pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`):** `PASS` (`405 passed, 30 deselected, 14 warnings in 306.40s (0:05:06)`)
- **7b (`python scripts/verify_all.py --offline`):** `FAIL` (exit code `1`: `V17 | FAIL | Evaluator prompt input_tokens median=1622 > 1200`, because `V17` reads the last 10 `call_type='evaluator'` rows from `call_logs` which are still the pre-diet rows).
