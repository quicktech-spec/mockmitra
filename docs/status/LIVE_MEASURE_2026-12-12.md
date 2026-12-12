# Fresh Live Measurement — 2026-12-12

## Part 0 — `test_pause_2_5s_must_end` (`tests/test_vad.py`)

- **Verdict:** `PASS`
- **0b:** In `fd84d7e`, part 2 of `test_pause_2_5s_must_end` (`tests/test_vad.py:144-149`) changed `settings=settings` (which was `4.0s` before `fd84d7e`, `3.0s` after) to `silence_after_speech_s=settings.end_of_speech_silence_s + 1.0` (`4.0s`). Both the must-end half (`2.0s`, lines `120-141`) and the must-not-end half (`4.0s`, lines `144-156`) are **equal** to before.

---

## Part 1 — Headroom Before

- **Verdict:** `PASS`
- `python scripts/check_keys.py`: `groq#1` (`OK`), `gemini#1` (`OK`).
- `T0` in `call_logs`: `11,235` total tokens (`59` rows).

---

## Part 2 — Live Probe (`python scripts/status_live_c.py`)

- **Verdict:** `PASS` (`C1..C6` all `PASS`; script exited `1` on stderr warning during C6 Groq JSON parse fallback to Gemini)

| Item | Measured Value | Threshold | Verdict |
| :--- | :--- | :--- | :--- |
| Evaluator `strong` | `9.6/10.0` (`qwen/qwen3.8-27b`, `1.30s`) | `>= 6.0` | `PASS` |
| Evaluator `mediocre` | `4.0/10.0` (`qwen/qwen3.8-27b`, `45.47s`) | `2.0 - 6.5` | `PASS` |
| Evaluator `weak` | `2.0/10.0` (`qwen/qwen3.8-27b`, `14.29s`) | `<= 2.0` | `PASS` |
| Evaluator `offtopic` | `0.0/10.0` (`qwen/qwen3.8-27b`, `45.34s`) | `<= 2.0` | `PASS` |
| Strict ordering (`strong > med > weak`) | `9.6 > 4.0 > 2.0` (`PASS`) | `strong > med > weak` | `PASS` |
| `CQ-1-CS` (`openai/gpt-oss-20b`) | `0.53s`, `21` words (`Q: 'Can you share a concrete example where you acknowledged a customer's inconvenience and offered an alternative credit that resolved the issue?'`) | `1-sent-?=True, <=35words=True, no-ack=True, content=True, no-reasoning=True` | `PASS` |
| Kokoro first-chunk latency & RTF | `0.882s`, `RTF=0.481` (`af_heart`, `1.83s` audio) | `C3 VERDICT: PASS` | `PASS` |
| STT WER & latency (`whisper-large-v3-turbo`) | `Avg Latency=0.41s`, `Avg WER=0.0%` | `C2 VERDICT: PASS` | `PASS` |

---

## Part 3 — Headroom After & `V17`

- **Verdict:** `FAIL` (budget exceeded: `18,149 > 15,000`; `V17` failed: `median=1622 > 1200`)
- **Token Accounting:** `T0 = 11,235` (`59` rows), `T1 = 29,384` (`68` rows), `T1 - T0 = 18,149` tokens (exceeded `15,000`-token budget).
- **Evaluator rows in `call_logs`:** `14`
- **`verify_all.py --offline` (exit code `1`):**
  ```text
  V17 | FAIL | Evaluator prompt input_tokens median=1622 > 1200
  ```
