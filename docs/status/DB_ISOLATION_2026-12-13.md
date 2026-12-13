# DB Isolation & Protection — 2026-12-13

## Part 0 — Safety First
- **0b Backup:** `C:\Users\shubh\AppData\Local\Temp\interviews_backup_20261213_160040.db` (`34,070,528` bytes, `SHA256: CF8448D63D5715DFB4AB5CA014BB9B41504C233EB331C9816C6E5C03742566A1`).
- **0c Table Differences (`CURRENT` vs `BACKUP_0006`):**
  - `call_logs`: `43` vs `63`
  - `interview_evaluations`: `878` vs `875`
  - `interview_sessions`: `1048` vs `1045`
  - `interview_turns`: `2448` vs `2438`
  - `otp_sessions`: `539` vs `529`
  - `practice_history`: `1478` vs `1466`
  - `question_history`: `68218` vs `66705`
  - `user_resumes`: `100` vs `98`
  - `users`: `368` vs `361`

## Part 1 — Mechanism & Bisect
- **1a:** `backend/db/database.py:11` hardcoded `DB_PATH = os.path.join(data_dir, "interviews.db")`.
- **1c:** `27` test files modified `data/interviews.db` when run against the default path.

## Part 2 — Fix
- `backend/db/database.py:11`: `DB_PATH = os.environ.get("AI_INTERVIEWER_DB_PATH") or os.path.join(data_dir, "interviews.db")`.
- `tests/conftest.py`: sets `AI_INTERVIEWER_DB_PATH` to a temporary directory before any backend module is imported, and `guard_real_db_untouched` asserts `(st_size, st_mtime, sha256)` of `data/interviews.db` is unchanged at session end.
- `tests/test_real_db_untouched.py`: verifies `DB_PATH != real_db` and writes to `call_logs` leave `data/interviews.db` untouched (`1 passed in 0.44s`).

## Part 3 — Prove It
- **3a (before):** `SHA256: CF8448D63D5715DFB4AB5CA014BB9B41504C233EB331C9816C6E5C03742566A1`, `call_logs = 43`
- **3b (after `pytest`, `406 passed, 30 deselected`):** `SHA256: CF8448D63D5715DFB4AB5CA014BB9B41504C233EB331C9816C6E5C03742566A1` (unchanged)
- **3c (`verify_all.py --offline`, exit code `0`):** `V01..V16, V18, V19 PASS`; `V17 SKIPPED(fewer than 5 evaluator rows)`

## Part 4 — Missing Facts
- **4a (`evaluate_answer` prompt for strong CS fixture):** `sys_prompt = 5,072` chars (`1,268` approx tokens at `chars//4`), `question = 110` chars (`27` tokens), `answer = 211` chars (`52` tokens), `TOTAL = 5,393` chars (`1,348` approx tokens).
- **4b (`EVALUATION_SYSTEM_PROMPT` at `evaluator.py:1396`):** used by the composite session evaluator, not called by `evaluate_answer` or `status_live_c.py`.
