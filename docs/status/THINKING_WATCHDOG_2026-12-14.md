# Thinking Watchdog — 2026-12-14

## Part 1 & 2 — Loopback
- Loopback on port `8010` with `POST /api/session/start` returned `HTTP 400` (`NOT REPRODUCED`).

## Part 3 & 4 — Watchdog & Tests
- Added `interview.turn_processing_timeout_s: 20` to `config.yaml` and `backend/config.yaml`, loaded in `backend/config.py`.
- Added `ProviderBusy(Exception)` in `backend/llm/rate_limiter.py`.
- Added `tests/test_turn_watchdog.py` (`5 passed in 1.00s`):
  - `test_turn_processing_timeout_pinned_in_both_configs`
  - `test_provider_busy_raised_on_long_sleep`
  - `test_hanging_provider_triggers_watchdog_fallback`
  - `test_watchdog_negative_control_high_timeout_fails`
  - `test_event_loop_keeps_ticking_while_provider_hangs`

## Part 5 — Gates
- `pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`: `413 passed, 30 deselected` (`exit code 0`).
- `acceptance.py --layers L0,L1`: `HUNG` / timed out after `900s` (killed).
