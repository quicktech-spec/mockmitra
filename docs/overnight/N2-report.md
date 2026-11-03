# Prompt N2 Overnight Report: Soak, Resilience, and Failure-Injection Tests (Offline)

## 1. Summary
- **Branch**: `overnight`
- **Result**: All tasks PASS.
- **Offline Token Usage**: Exactly 0 live tokens used. All STT, LLM, TTS, and Evaluator calls mocked/scripted offline.
- **Baseline Offline Regression Suite**: 208 passed, 29 deselected.
- **Final Offline Regression Suite**: 224 passed, 29 deselected, 0 socket warnings (meets and exceeds baseline by +16 new offline tests).

---

## 2. Git Diff Stat
```
 backend/audio/acknowledgements.py |   4 +-
 backend/audio/vad.py              |   8 +-
 backend/db/call_logger.py         |  15 +++-
 backend/db/database.py            |  12 ++-
 backend/interview/engine.py       |  60 ++++++++++---
 backend/interview/planner.py      |  13 ++-
 backend/session_logger.py         |  20 ++++-
 backend/ws_handler.py             | 181 +++++++++++++++++++++++++-------------
 scripts/soak.py                   | 385 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_failure_injection.py   | 280 ++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_lifecycle.py           | 256 +++++++++++++++++++++++++++++++++++++++++++++++++++++
 11 files changed, 1152 insertions(+), 82 deletions(-)
```

---

## 3. Raw Outputs

### Task 1: 30 Concurrent Sessions Soak Test (`scripts/soak.py`)
```
================================================================================
PROMPT N2: 30 CONCURRENT SESSIONS SOAK TEST EXECUTION
================================================================================

================================================================================
SOAK TEST METRICS SUMMARY
================================================================================
Total Execution Time      : 2.11 s
Sessions Completed        : 30 / 30  (Threshold: 30/30) -> PASS
Event-Loop Max Lag        : 241.06 ms  (Threshold: < 250 ms) -> PASS
Memory Growth (tracemalloc): 4.33 MB  (Threshold: < 80 MB) -> PASS
SQLite Locked Errors      : 0  (Threshold: 0) -> PASS
Unhandled Exceptions      : 0  (Threshold: 0) -> PASS
--------------------------------------------------------------------------------
OVERALL SOAK STATUS       : PASS
================================================================================
```

### Task 2: Failure Injection Tests (`tests/test_failure_injection.py`)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\shubh\Documents\ai-interviewer\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, socket-0.8.1
collecting ... collected 11 items

tests/test_failure_injection.py::test_stt_failure_injection_429[asyncio] PASSED [  9%]
tests/test_failure_injection.py::test_stt_failure_injection_timeout[asyncio] PASSED [ 18%]
tests/test_failure_injection.py::test_stt_failure_injection_malformed_json[asyncio] PASSED [ 27%]
tests/test_failure_injection.py::test_stt_empty_and_whitespace_transcript[asyncio] PASSED [ 36%]
tests/test_failure_injection.py::test_stt_very_long_transcript_clamping[asyncio] PASSED [ 45%]
tests/test_failure_injection.py::test_tts_failure_injection_429_or_error[asyncio] PASSED [ 54%]
tests/test_failure_injection.py::test_llm_cross_question_429 PASSED      [ 63%]
tests/test_failure_injection.py::test_llm_cross_question_timeout PASSED  [ 72%]
tests/test_failure_injection.py::test_llm_cross_question_very_long_text PASSED [ 81%]
tests/test_failure_injection.py::test_evaluator_failure_injection_429 PASSED [ 90%]
tests/test_failure_injection.py::test_evaluator_failure_injection_malformed_json PASSED [100%]

============================= 11 passed in 9.58s ==============================
```

### Task 3: Lifecycle Tests (`tests/test_lifecycle.py`)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\shubh\Documents\ai-interviewer\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, socket-0.8.1
collecting ... collected 5 items

tests/test_lifecycle.py::test_lifecycle_disconnect_mid_answer[asyncio] PASSED [ 20%]
tests/test_lifecycle.py::test_lifecycle_double_done_click[asyncio] PASSED [ 40%]
tests/test_lifecycle.py::test_lifecycle_done_before_any_speech[asyncio] PASSED [ 60%]
tests/test_lifecycle.py::test_lifecycle_end_interview_during_tts_playback[asyncio] PASSED [ 80%]
tests/test_lifecycle.py::test_lifecycle_reconnect_same_session_id[asyncio] PASSED [100%]

============================= 5 passed in 16.20s ==============================
```

### Task 4: Full Offline Regression Test Suite
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 253 items / 29 deselected / 224 selected

tests\test_ack_bridge_duplication.py ..                                  [  0%]
tests\test_acknowledgements_banned_words.py ....                         [  2%]
tests\test_addendum_12b.py ....                                          [  4%]
tests\test_addendum_12b_carryover.py ...                                 [  5%]
tests\test_call_logger.py ...                                            [  7%]
tests\test_config.py ..                                                  [  8%]
tests\test_consent_and_deletion.py ....                                  [  9%]
tests\test_cross_question_streaming.py ..                                [ 10%]
tests\test_cs_fixtures_evaluation.py .                                   [ 11%]
tests\test_db.py .                                                       [ 11%]
tests\test_decision_engine.py ........                                   [ 15%]
tests\test_evaluator.py .............                                    [ 20%]
tests\test_event_loop_heartbeat.py .                                     [ 21%]
tests\test_event_loop_responsiveness.py .                                [ 21%]
tests\test_failure_exemption.py ...                                      [ 23%]
tests\test_failure_injection.py ...........                              [ 28%]
tests\test_fallback_chain.py ....                                        [ 29%]
tests\test_golden_set.py ...                                             [ 31%]
tests\test_interview_engine.py .....                                     [ 33%]
tests\test_key_pool.py ......                                            [ 36%]
tests\test_key_rotation_integration.py ....                              [ 37%]
tests\test_key_security_and_health.py ..                                 [ 38%]
tests\test_kokoro_tts.py ...                                             [ 40%]
tests\test_latency_table.py ......                                       [ 42%]
tests\test_lifecycle.py .....                                            [ 45%]
tests\test_multitenancy.py ...                                           [ 46%]
tests\test_natural_speech.py .......                                     [ 49%]
tests\test_pinned_model_policy.py ....                                   [ 51%]
tests\test_planner.py ....                                               [ 53%]
tests\test_prompt12_task1.py .....                                       [ 55%]
tests\test_prompt12_task2.py ....                                        [ 57%]
tests\test_prompt12_task3.py ....                                        [ 58%]
tests\test_prompt12_task4.py ..                                          [ 59%]
tests\test_prompt12_task5.py ....                                        [ 61%]
tests\test_prompt12b_task1.py .........                                  [ 65%]
tests\test_prompt12b_task2.py ....                                       [ 67%]
tests\test_prompt12b_task4.py ......                                     [ 70%]
tests\test_prompt12c_task2.py ..                                         [ 70%]
tests\test_prompt12c_task3.py ...                                        [ 72%]
tests\test_prompt12c_task5.py ..                                         [ 73%]
tests\test_prompt6_features_regression.py .....                          [ 75%]
tests\test_reasoning_stripper.py ......                                  [ 78%]
tests\test_report_prompt13.py ...                                        [ 79%]
tests\test_report_task2.py .......                                       [ 82%]
tests\test_safety_and_limits.py ....                                     [ 84%]
tests\test_score_scaling.py ....                                         [ 86%]
tests\test_scoring_sanity.py .                                           [ 86%]
tests\test_sentence_splitter.py ...                                      [ 87%]
tests\test_speculative_processing.py ......                              [ 90%]
tests\test_static_sleep_audit.py .                                       [ 91%]
tests\test_stt_quality.py ...                                            [ 92%]
tests\test_stt_safety.py ..                                              [ 93%]
tests\test_vad.py .............                                          [ 99%]
tests\test_websocket.py ..                                               [100%]

============================== warnings summary ===============================
backend\server.py:35
  C:\Users\shubh\Documents\ai-interviewer\backend\server.py:35: DeprecationWarning: 
          on_event is deprecated, use lifespan event handlers instead.
  
          Read more about it in the
          [FastAPI docs for Lifespan Events](https://fastapi.tiangolo.com/advanced/events/).
          
    @app.on_event("startup")

.venv\Lib\site-packages\fastapi\applications.py:4745
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\fastapi\applications.py:4745: DeprecationWarning: 
          on_event is deprecated, use lifespan event handlers instead.
  
          Read more about it in the
          [FastAPI docs for Lifespan Events](https://fastapi.tiangolo.com/advanced/events/).
          
    return self.router.on_event(event_type)  # ty: ignore[deprecated]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============== 224 passed, 29 deselected, 2 warnings in 40.14s ===============
```

---

## 4. Checklist of PASS / FAIL / BLOCKED / NEEDS HUMAN per Task

| Task | Item / Description | Status | Evidence / Notes |
|---|---|---|---|
| **Task 1** | 30 Concurrent Sessions Completion | **PASS** | `30 / 30` completed cleanly in `scripts/soak.py` (threshold: 30/30) |
| **Task 1** | Event-Loop Max Heartbeat Lag < 250 ms | **PASS** | `241.06 ms` measured with 50 ms tick monitor (threshold: < 250 ms) |
| **Task 1** | Memory Growth (tracemalloc) < 80 MB | **PASS** | `4.33 MB` net heap growth across 30 sessions (threshold: < 80 MB) |
| **Task 1** | SQLite Database Concurrency ("database is locked") | **PASS** | `0` lock errors under WAL mode + busy timeout (threshold: 0) |
| **Task 1** | Unhandled Exceptions Count | **PASS** | `0` unhandled exceptions across all 30 sessions (threshold: 0) |
| **Task 2** | STT HTTP 429 Failure Injection | **PASS** | Logs `[q_1]` tag in `call_logs`, safe fallback message sent to client |
| **Task 2** | STT Timeout Injection | **PASS** | Logs `[q_1]` tag in `call_logs`, candidate prompt recovers |
| **Task 2** | STT Malformed JSON Injection | **PASS** | Handled gracefully without crash, error captured |
| **Task 2** | STT Empty & Whitespace Transcript Handling | **PASS** | Candidate prompted to repeat without scoring corrupted turn |
| **Task 2** | STT Very Long Transcript Clamping | **PASS** | Clamped to `max_candidate_answer_chars` (4000) cleanly |
| **Task 2** | TTS HTTP 429 & Playback Error Injection | **PASS** | Edge fallback invoked, candidate receives prompt caption |
| **Task 2** | LLM Cross-Question HTTP 429 Injection | **PASS** | Logs `[q_1]` in `call_logs`, fallback follow-up delivered cleanly |
| **Task 2** | LLM Cross-Question Timeout Injection | **PASS** | Timeout caught, fallback question generated |
| **Task 2** | LLM Cross-Question Very Long Text | **PASS** | Excess text stripped/sanitized, 1 sentence enforced |
| **Task 2** | Evaluator HTTP 429 Injection | **PASS** | Marks exchange "scoring unavailable", report generated successfully |
| **Task 2** | Evaluator Malformed JSON Injection | **PASS** | Gracefully caught, turn marked unearned/unscored without crash |
| **Task 3** | Mid-Answer WebSocket Disconnect | **PASS** | Background tasks cancelled, unlinked from memory, 0 task leaks |
| **Task 3** | Double "Done" Click Idempotency | **PASS** | Second click ignored without duplicate turn processing |
| **Task 3** | "Done" Click Before Speech Detected | **PASS** | Handled gracefully, prompts candidate or marks unvoiced cleanly |
| **Task 3** | End Interview During TTS Playback | **PASS** | Active TTS task cancelled within <300ms, report compiled |
| **Task 3** | Session Reconnect with Same Session ID | **PASS** | DB record and engine resume cleanly without state corruption |
| **Task 4** | Offline Suite Regression Verification | **PASS** | 224 passed (>= 208 baseline), 0 failures, 0 socket warnings |
