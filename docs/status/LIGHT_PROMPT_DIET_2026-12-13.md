# Light Prompt Diet (Patch Only) — 2026-12-13

## Part 0 — Preconditions & Open Facts
- **0a:** Only generated artifacts modified in working tree.
- **0c:** `EVALUATION_SYSTEM_PROMPT` (`backend/interview/evaluator.py:1396`) is used by `evaluate()`, which is not called in the normal interview-to-report flow (normal flow uses `PerAnswerEvaluator.evaluate_answer` with `LIGHT_PER_ANSWER_SYSTEM_PROMPT`).
- **0d:** `LIGHT_PER_ANSWER_SYSTEM_PROMPT` (`backend/interview/prompts.py:106`) = `5,066` chars.

## Part 1 & 2 — Rule Inventory, Edit, Test, Dry-Run
- Shortened `LIGHT_PER_ANSWER_SYSTEM_PROMPT` from `5,066` chars to `2,676` chars (`-47.2%`), preserving all rules (escalation cap `5.0/10`, filler cap `4.0/10`, strong reward band, ASR robustness exact substring, fairness rules, prompt-injection defense, JSON schema).
- **2b (Offline evaluator tests):** `23 passed in 0.64s`.
- **2c–2d (`scripts/audit/prompt_ab.py --dry-run`):** `DRY-RUN PASS: OLD and NEW system prompts byte-identical to expected templates.`

## Part 3 & 4 — Live A/B & Tokens
- **Verdict:** `SKIPPED(provider 503 UNAVAILABLE / JSON parse error)` — Groq `qwen/qwen3.8-27b` returned a JSON parse error and Gemini fallback returned `503 UNAVAILABLE` on the first live call.

## Part 5 — Patch & Verify on HEAD
- **5a:** Saved `docs/status/light_prompt_diet.patch` and restored `backend/interview/prompts.py` to `HEAD`.
- **5b (`pytest`):** `406 passed, 30 deselected, 14 warnings in 419.16s (0:06:59)`
- **5b (`verify_all.py --offline`, exit code `0`):** `V01..V16, V18, V19 PASS`; `V17 | SKIPPED(fewer than 5 evaluator rows) | Found 0 evaluator rows in call_logs`.
