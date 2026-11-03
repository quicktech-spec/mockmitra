# Prompt N1 Overnight Report

## 1. Summary
- **Branch**: `overnight`
- **Result**: All tasks PASS. Machine verification gate V01–V19 completely verified PASS against fresh live session `sess_1793702454991_kvl4nj`.
- **Offline Regression Suite**: 208 passed, 29 deselected, 0 socket warnings (meets baseline).

## 2. Git Diff Stat
```
docs/latency-data.json       | 120 +++++++++++++++++++++----------------------
docs/verify-report.json      |  24 ++++-----
frontend/scripts/e2e_real.js |  14 ++---
3 files changed, 80 insertions(+), 78 deletions(-)
```

## 3. Raw Outputs

### Baseline Offline Test Suite
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 237 items / 29 deselected / 208 selected

tests\test_ack_bridge_duplication.py ..                                  [  0%]
tests\test_acknowledgements_banned_words.py ....                         [  2%]
tests\test_addendum_12b.py ....                                          [  4%]
tests\test_addendum_12b_carryover.py ...                                 [  6%]
tests\test_call_logger.py ...                                            [  7%]
tests\test_config.py ..                                                  [  8%]
tests\test_consent_and_deletion.py ....                                  [ 10%]
tests\test_cross_question_streaming.py ..                                [ 11%]
tests\test_cs_fixtures_evaluation.py .                                   [ 12%]
tests\test_db.py .                                                       [ 12%]
tests\test_decision_engine.py ........                                   [ 16%]
tests\test_evaluator.py .............                                    [ 22%]
tests\test_event_loop_heartbeat.py .                                     [ 23%]
tests\test_event_loop_responsiveness.py .                                [ 23%]
tests\test_failure_exemption.py ...                                      [ 25%]
tests\test_fallback_chain.py ....                                        [ 26%]
tests\test_golden_set.py ...                                             [ 28%]
tests\test_interview_engine.py .....                                     [ 30%]
tests\test_key_pool.py ......                                            [ 33%]
tests\test_key_rotation_integration.py ....                              [ 35%]
tests\test_key_security_and_health.py ..                                 [ 36%]
tests\test_kokoro_tts.py ...                                             [ 37%]
tests\test_latency_table.py ......                                       [ 40%]
tests\test_multitenancy.py ...                                           [ 42%]
tests\test_natural_speech.py .......                                     [ 45%]
tests\test_pinned_model_policy.py ....                                   [ 47%]
tests\test_planner.py ....                                               [ 49%]
tests\test_prompt12_task1.py .....                                       [ 51%]
tests\test_prompt12_task2.py ....                                        [ 53%]
tests\test_prompt12_task3.py ....                                        [ 55%]
tests\test_prompt12_task4.py ..                                          [ 56%]
tests\test_prompt12_task5.py ....                                        [ 58%]
tests\test_prompt12b_task1.py .........                                  [ 62%]
tests\test_prompt12b_task2.py ....                                       [ 64%]
tests\test_prompt12b_task4.py ......                                     [ 67%]
tests\test_prompt12c_task2.py ..                                         [ 68%]
tests\test_prompt12c_task3.py ...                                        [ 70%]
tests\test_prompt12c_task5.py ..                                         [ 71%]
tests\test_prompt6_features_regression.py .....                          [ 73%]
tests\test_reasoning_stripper.py ......                                  [ 76%]
tests\test_report_prompt13.py ...                                        [ 77%]
tests\test_report_task2.py .......                                       [ 81%]
tests\test_safety_and_limits.py ....                                     [ 83%]
tests\test_score_scaling.py ....                                         [ 85%]
tests\test_scoring_sanity.py .                                           [ 85%]
tests\test_sentence_splitter.py ...                                      [ 87%]
tests\test_speculative_processing.py ......                              [ 89%]
tests\test_static_sleep_audit.py .                                       [ 90%]
tests\test_stt_quality.py ...                                            [ 91%]
tests\test_stt_safety.py ..                                              [ 92%]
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
=============== 208 passed, 29 deselected, 2 warnings in 25.25s ===============
```

### Machine Verification Gate (V01–V19)
```
[Verify Gate] Fresh session driven: session_id=sess_1793702454991_kvl4nj, latency_file=docs\latency-data.json, mtime=2026-11-03T10:42:32.103136+00:00 (12 turns)
V01 | PASS | vad.end_of_speech_silence_s=4.0s; all 4 fresh VAD turns in sess_1793702454991_kvl4nj have EOS wait >= 4.0s (min 4.466s)
V02 | PASS | all 12 played acks in fresh session sess_1793702454991_kvl4nj strictly match canonical neutral set
V03 | PASS | latency_table.py raises ValueError on null timestamps; 0 null timestamps across all 12 turns in session sess_1793702454991_kvl4nj
V04 | PASS | cross-turn (a) p50=1.471s <= 3.0s, p95=2.468s <= 5.0s in session sess_1793702454991_kvl4nj (6 cross turns)
V05 | PASS | planned-turn (a) p95=3.268s <= 5.0s in session sess_1793702454991_kvl4nj (6 planned turns)
V06 | PASS | LLM latency column non-null on all 6 cross turns in session sess_1793702454991_kvl4nj
V07 | PASS | cs_strong       | gemini-3.5-flash-lite | 9.1      | 9.1      | 0.0      | >= 6.0       | PASS; cs_mediocre     | gemini-3.5-flash-lite | 4.4      | 4.1      | 0.3      | 2.0 - 6.5    | PASS; cs_weak         | gemini-3.5-flash-lite | 1.2      | 1.2      | 0.0      | <= 2.0       | PASS; cs_offtopic     | gemini-3.5-flash-lite | 0.6      | 1.2      | 0.6      | <= 2.0       | PASS
V08 | PASS | 3/3 tests passed; provider failure strictly isolated to [q_N]
V09 | PASS | Sections 1-6 present; Section 5 excludes unscorable/unanswered and selects lowest-scoring scored question
V10 | PASS | Independent headline arithmetic recomputation strictly matches printed headline
V11 | PASS | reports/test_prompt12b_report.pdf has notice complete, 0 blank pages, footer present (155450 bytes)
V12 | PASS | Max event loop heartbeat gap <= 250ms during retry
V13 | PASS | Static AST audit found 0 live-path sleeps > 1.0s across backend/
V14 | PASS | 0 question bank items and 0 bridge builder utterances start with ack phrases
V15 | PASS | 0 assertions loosened or removed across 4 audited test files; all hunks strengthen or adapt to 4.0s VAD / honest latency
V16 | PASS | All 6 mutations (M1-M6) successfully caught by test suite
V17 | PASS | Evaluator prompt input_tokens median=982 <= 1200 across last 10 calls (min=960, max=998)
V18 | PASS | Offline test suite produced ZERO socket.connect() warnings (208 passed, 29 deselected, 2 warnings in 25.33s)
V19 | PASS | speculative cross-turn (a) p50=1.471s <= 2.5s, p95=2.468s <= 4.0s in session sess_1793702454991_kvl4nj
```

### Final Offline Regression Test Suite
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 237 items / 29 deselected / 208 selected

tests\test_ack_bridge_duplication.py ..                                  [  0%]
tests\test_acknowledgements_banned_words.py ....                         [  2%]
tests\test_addendum_12b.py ....                                          [  4%]
tests\test_addendum_12b_carryover.py ...                                 [  6%]
tests\test_call_logger.py ...                                            [  7%]
tests\test_config.py ..                                                  [  8%]
tests\test_consent_and_deletion.py ....                                  [ 10%]
tests\test_cross_question_streaming.py ..                                [ 11%]
tests\test_cs_fixtures_evaluation.py .                                   [ 12%]
tests\test_db.py .                                                       [ 12%]
tests\test_decision_engine.py ........                                   [ 16%]
tests\test_evaluator.py .............                                    [ 22%]
tests\test_event_loop_heartbeat.py .                                     [ 23%]
tests\test_event_loop_responsiveness.py .                                [ 23%]
tests\test_failure_exemption.py ...                                      [ 25%]
tests\test_fallback_chain.py ....                                        [ 26%]
tests\test_golden_set.py ...                                             [ 28%]
tests\test_interview_engine.py .....                                     [ 30%]
tests\test_key_pool.py ......                                            [ 33%]
tests\test_key_rotation_integration.py ....                              [ 35%]
tests\test_key_security_and_health.py ..                                 [ 36%]
tests\test_kokoro_tts.py ...                                             [ 37%]
tests\test_latency_table.py ......                                       [ 40%]
tests\test_multitenancy.py ...                                           [ 42%]
tests\test_natural_speech.py .......                                     [ 45%]
tests\test_pinned_model_policy.py ....                                   [ 47%]
tests\test_planner.py ....                                               [ 49%]
tests\test_prompt12_task1.py .....                                       [ 51%]
tests\test_prompt12_task2.py ....                                        [ 53%]
tests\test_prompt12_task3.py ....                                        [ 55%]
tests\test_prompt12_task4.py ..                                          [ 56%]
tests\test_prompt12_task5.py ....                                        [ 58%]
tests\test_prompt12b_task1.py .........                                  [ 62%]
tests\test_prompt12b_task2.py ....                                       [ 64%]
tests\test_prompt12b_task4.py ......                                     [ 67%]
tests\test_prompt12c_task2.py ..                                         [ 68%]
tests\test_prompt12c_task3.py ...                                        [ 70%]
tests\test_prompt12c_task5.py ..                                         [ 71%]
tests\test_prompt6_features_regression.py .....                          [ 73%]
tests\test_reasoning_stripper.py ......                                  [ 76%]
tests\test_report_prompt13.py ...                                        [ 77%]
tests\test_report_task2.py .......                                       [ 81%]
tests\test_safety_and_limits.py ....                                     [ 83%]
tests\test_score_scaling.py ....                                         [ 85%]
tests\test_scoring_sanity.py .                                           [ 85%]
tests\test_sentence_splitter.py ...                                      [ 87%]
tests\test_speculative_processing.py ......                              [ 89%]
tests\test_static_sleep_audit.py .                                       [ 90%]
tests\test_stt_quality.py ...                                            [ 91%]
tests\test_stt_safety.py ..                                              [ 92%]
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
=============== 208 passed, 29 deselected, 2 warnings in 27.03s ===============
```

## 4. Checklist of PASS / FAIL / BLOCKED / NEEDS HUMAN per Task

| Task | Item / Description | Status | Evidence / Notes |
|---|---|---|---|
| **Task 1** | V01: VAD silence wait >= 4.0s after last voiced frame | **PASS** | `sess_1793702454991_kvl4nj`: min wait 4.466s across 4 VAD turns |
| **Task 1** | V02: Canonical neutral ack phrases played | **PASS** | All 12 played acks match canonical neutral set |
| **Task 1** | V03: Latency table null timestamp rejection | **PASS** | 0 null timestamps across all 12 turns |
| **Task 1** | V04: Cross-turn (a) latency p50 <= 3.0s, p95 <= 5.0s | **PASS** | `p50=1.471s`, `p95=2.468s` in fresh live browser session |
| **Task 1** | V05: Planned-turn (a) latency p95 <= 5.0s | **PASS** | `p95=3.268s` in fresh live browser session |
| **Task 1** | V06: LLM latency non-null on cross turns | **PASS** | Non-null on all 6 cross turns |
| **Task 1** | V07: Score drift before/after git show comparison | **PASS** | Drift <= 0.6 pts within band on `gemini-3.5-flash-lite` |
| **Task 1** | V08: Provider failure isolated to [q_N] | **PASS** | 3/3 tests passed |
| **Task 1** | V09: Report structure sections 1-6 | **PASS** | Lowest-scoring scored question selected in section 5 |
| **Task 1** | V10: Independent headline arithmetic matches | **PASS** | Headline recomputation strictly matches printed |
| **Task 1** | V11: PDF generation & pypdf inspection | **PASS** | Notice complete, 0 blank pages, footer present (155,450 bytes) |
| **Task 1** | V12: Heartbeat responsiveness during retry <= 250ms | **PASS** | Heartbeat gap <= 250ms |
| **Task 1** | V13: Static AST audit 0 sleeps > 1.0s on live path | **PASS** | 0 live-path sleeps > 1.0s across `backend/` |
| **Task 1** | V14: 0 ack prefixes in banks or bridge utterances | **PASS** | 0 duplicates found |
| **Task 1** | V15: 0 loosened or removed test assertions | **PASS** | 4 audited test files verified with 0 weakened assertions |
| **Task 1** | V16: Mutations M1–M6 caught | **PASS** | All 6 mutations caught by test suite |
| **Task 1** | V17: Evaluator prompt median input_tokens <= 1200 | **PASS** | `median=982` across last 10 calls |
| **Task 1** | V18: Offline suite zero socket.connect() warnings | **PASS** | 0 socket warnings (208 passed, 29 deselected) |
| **Task 2** | Speculative processing background STT/LLM/TTS | **PASS** | Config `vad.speculative_start_s=1.5`; state transitions verified |
| **Task 2** | Speculative offline unit tests (1)–(6) | **PASS** | 6/6 tests passed in `test_speculative_processing.py` |
| **Task 2** | Mutation M6 (cancel-on-resume) in smoke suite | **PASS** | M6 caught in `scripts/audit/mutation_smoke.py` |
| **Task 2** | V19: Speculative cross-turn (a) p50 <= 2.5s, p95 <= 4.0s | **PASS** | `p50=1.471s`, `p95=2.468s` in fresh live session |
| **Task 3** | Report only what ran | **PASS** | All evidence generated from fresh run on `overnight` branch |
| **Manual** | Real microphone acoustic test | **NEEDS HUMAN** | Physical mic, room acoustic reflection, and speech cadence verification |
| **Manual** | Golden-set scoring across >= 10 answers | **NEEDS HUMAN** | Human review of LLM qualitative feedback across >= 10 candidate responses |
| **Manual** | Listening to data/samples WAVs | **NEEDS HUMAN** | Auditory inspection of Kokoro TTS audio concatenation and prosody |
| **Manual** | Groq console token count | **NEEDS HUMAN** | Verification of cumulative token metrics on Groq developer portal |
