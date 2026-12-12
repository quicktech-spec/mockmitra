# Decision: `end_of_speech_silence_s` = 3.0s

**Date:** 2026-12-12
**Owner Decision:** Recorded in chat on 2026-12-12 — `end_of_speech_silence_s` stays at `3.0` seconds (`backend/config.yaml`). The older `4.0`s spec value is retired.

## History
- **Before `98e307f`:** `6.0`s (set in `7a99819` / `BUG-FIX-6`)
- **Since `98e307f` (`BUG-FIX-7`, 2026-11-14):** `3.0`s in `backend/config.yaml` (reason NOT FOUND in commit message or comments)

## Changed Checks & Defaults
- `backend/config.py`: default `end_of_speech_silence_s` and `vad_silence_after_speech_s` updated from `4.0` to `3.0`
- `scripts/verify_all.py`: `V01` threshold updated from `4.0` (`min_wait < 3.90`) to `3.0` (`min_wait < 2.90`)
- `scripts/audit/latency_table.py`: `vad_wait_s` threshold updated from `3.90` to `2.90`
- `tests/acceptance/framework.py`: `R06` description updated from `>= 4 s` to `>= 3 s`
- `tests/acceptance/l0_env.py`: `T-L0-ENV-05` updated to expect `3.0`
- `tests/acceptance/l2_contracts.py`: `T-L2-VAD-01` updated to `delay >= 2.9` (`>= 3.0s`); `T-L2-VAD-02` updated for `3.0s` threshold
- `tests/acceptance/l3_pipeline.py`: `T-L3-PIPE-S3` final silence comment updated from `4.2s` to `3.2s`
- `tests/test_latency_table.py`: `test_default_vad_wait_config_is_at_least_4s` updated to `>= 3.0`
- `tests/test_prompt12b_task1.py`: pause test updated from `3.90s`/`4.2s` to `2.90s`/`3.2s`
