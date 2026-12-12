# Evaluator Prompt A/B & Verification — 2026-12-12

## Part 0 — Which Prompt Runs Where

- `evaluate_answer` (`backend/interview/evaluator.py:1641`) uses `LIGHT_PER_ANSWER_SYSTEM_PROMPT` (lines `1621-1622`, `1710-1711`) and logs `call_type="evaluator"` (lines `1844`, `1877`).
- `EVALUATION_SYSTEM_PROMPT` (`backend/interview/evaluator.py:1396`) is used by the composite session evaluator.
- `scripts/status_live_c.py` C5/C6 (lines `61, 232, 287-289`) calls `evaluator.evaluate_answer(...)`, which uses `LIGHT_PER_ANSWER_SYSTEM_PROMPT`.

## Part 1 — Review Packet

- Saved `git diff 8cbdc37^ 8cbdc37 -- backend/interview/prompts.py` to `docs/status/review_packet_prompt_diet.diff`.
- All 3 few-shot examples (A, B, C), numeric caps (`5.0/10`, `4.0/10`, `80-100/100`), Likert 1–5 table, JSON schema field names, 2-step fairness protocol, and exact ASR-robustness substring (`tests/test_evaluator_asr_robustness.py:76`) were preserved.
- CodeRabbit: `NOT MEASURED` (`coderabbit` CLI not installed).

## Part 2 — Live A/B (`scripts/audit/prompt_ab.py`)

- `prompt_ab.py` attempted to call `evaluator.evaluate_session(...)`, which raised `'InterviewEvaluator' object has no attribute 'evaluate_session'`, so live A/B scores are `NOT MEASURED`.

## Part 3 — Tokens & V17

- **3c (DERIVED):** `EVALUATION_SYSTEM_PROMPT` = `867` tokens (`3,468` chars).
  - 60s answer (~150 words, ~`187` tokens): `867 + 187 = 1,054` tokens (`< 1,200`, DERIVED).
  - 120s answer (~300 words, ~`374` tokens): `867 + 374 = 1,241` tokens (`> 1,200`, DERIVED).

## Part 4 — Full Verify

- **4a (`pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`):** `PASS` (`405 passed, 30 deselected, 14 warnings in 346.12s (0:05:46)`)
- **4b (`python scripts/verify_all.py --offline`):** `PASS` (exit code `0`)
