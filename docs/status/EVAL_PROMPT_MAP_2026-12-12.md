# Evaluator Prompt Map & `call_logs` Investigation — 2026-12-12

## Part 0 — Precondition & Backup
- **0b Backup:** `C:\Users\shubh\AppData\Local\Temp\interviews_backup_20261213_000601.db` (`34,070,528` bytes, `13-Dec-26 12:01:57 AM`).

## Part 1 — Where Did the Evaluator Rows Go
- **1a Database Path:** `data/interviews.db` (all 4 components: `verify_all.py`, `status_live_c.py`, `backend`, `pytest` resolve to `data/interviews.db` by default).
- **1b Counts (before pytest):** `total_rows: 63`, `min_max_id: (1, 63)`, `per_call_type: [('cross_question', 21), ('evaluator', 5), ('llm', 14), ('resume_parse', 4), ('stt', 11), ('tts', 8)]`, `per_day: [('2026-12-12', 63)]`, `evaluator_gt_0: 0`.
- **1d V17 Timeline:** `diet_verify_all.log` saw `V17 | FAIL | Evaluator prompt input_tokens median=1622 > 1200`; after `ab_pytest.log` (`pytest`) ran, `ab_verify_all.log` saw `V17 | SKIPPED(fewer than 5 evaluator rows) | Found 0 evaluator rows in call_logs`.

## Part 2 — Which Prompt Does What
- `LIGHT_PER_ANSWER_SYSTEM_PROMPT`: `backend/interview/prompts.py:106` (`5,066` chars, `~1,266` tokens at `chars // 4`), used by `evaluate_answer` (`backend/interview/evaluator.py:1641`), logs `call_type='evaluator'`, exercised by `status_live_c.py` C5/C6 and `tests/test_evaluator_asr_robustness.py`.
- `EVALUATION_SYSTEM_PROMPT`: `backend/interview/prompts.py:28`, used by composite session evaluator (`backend/interview/evaluator.py:1396`), exercised by `tests/test_evaluator_asr_robustness.py`.

## Part 3 — Revert & Verify
- **3a Revert Commit:** `24c6c83` (`Revert "evaluator: shorten constant prompt (rules preserved); V17 token budget"`).
- **3b (`pytest`):** `23 passed in 0.94s` (targeted); `405 passed, 30 deselected, 14 warnings in 295.88s (0:04:55)` (full offline suite).
