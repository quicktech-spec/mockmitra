# Evaluator Prompt Size & Latency Investigation — 2026-12-12

## Part 1 — What V17 Measures

- `scripts/verify_all.py:406-417`: queries `SELECT input_tokens FROM call_logs WHERE call_type = 'evaluator' AND input_tokens > 0 ORDER BY id DESC LIMIT 10`.
- Requires at least 5 rows; computes `float(np.median(tokens))` and asserts `median_tokens <= 1200`.
- **Origin (`1b`):** Introduced in commit `c337a9d` (`2026-11-03`, `Prompt 13-R: Speculative processing, honest verification gate V01-V19, zero socket warnings`). Reason for `1200` NOT FOUND in `verify_all.py`.

## Part 2 — Where the 1622 Tokens Go (Offline)

Tokenizer estimate: `len(text) // 4` (~4 chars/token). `EVALUATION_SYSTEM_PROMPT` alone is **7,861 chars (~1,965 tokens)**, explaining the `1,622` token median in `call_logs`.

| Block | Chars | Approx Tokens (`chars//4`) | Constant or Answer-Dependent |
| :--- | :---: | :---: | :--- |
| `MANDATORY FAIRNESS AND SCORING RULES` | 3875 | 968 | Constant |
| `JSON output schema` | 1136 | 284 | Constant |
| `Example C (Sales Objection Handling)` | 900 | 225 | Constant |
| `Example A (Technical Database Optimization)` | 843 | 210 | Constant |
| `Example B (Production Incident & Accountability)` | 747 | 186 | Constant |
| `System role intro` | 230 | 57 | Constant |
| `Strict JSON instruction` | 77 | 19 | Constant |
| `Few-shot header` | 39 | 9 | Constant |
| `Answer (strong)` | 321 | 80 | Answer-dependent |
| `Answer (mediocre)` | 83 | 20 | Answer-dependent |
| `Answer (weak)` | 54 | 13 | Answer-dependent |
| `Answer (offtopic)` | 59 | 14 | Answer-dependent |
| `Answer (60s / 150 words)` | 749 | 187 | Answer-dependent |
| `Answer (120s / 300 words)` | 1499 | 374 | Answer-dependent |

## Part 3 — The 45-Second Calls

- **3a (`backend/llm/rate_limiter.py:24-30`):** Uses an 85% working budget (`6,800 TPM`, `25 RPM`, `850 RPD`, `170,000 tokens/day` for `qwen/qwen3.8-27b`). When rolling 60s budget is reached, `rate_limiter.py` sleeps until tokens expire from the 60s window.
- **3b:** Waiting vs generating time cannot be separated from `call_logs` (`NOT MEASURED`; would require a `rate_limit_wait_ms` column).
- **3c:** `evaluate_answer` (`backend/interview/evaluator.py:1641`) is called per answer. For a 6-question session:
  - Derived input tokens: `6 * 1622 = 9,732` tokens (derived).
  - Derived worst measured latency: `6 * 45.47s = 272.82s` (derived).

## Part 4 — The C6 Parse Fallback

- **4a:** In `call_logs`, `qwen/qwen3.8-27b` has `1` logged JSON parse error (`[q_2] Expecting value: line 1 column 1 (char 0)`) and `1` HTTP 500 error, plus `3` rate-limit rows.
- **4b:** `backend/interview/evaluator.py` catches `json.loads` errors in `_evaluate_answer_guarded` (`line 1673`) and falls back to Gemini.
