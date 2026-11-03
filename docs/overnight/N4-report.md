# Prompt N4 Overnight Report: Difficulty Modes Easy / Medium / Hard / Adaptive (Offline)

## 1. Summary
- **Branch**: `overnight`
- **Result**: All tasks PASS.
- **Offline Token Usage**: Exactly 0 live tokens used. All validation and testing performed offline with zero live LLM/STT provider calls.
- **Baseline Offline Regression Suite**: 230 passed, 29 deselected, 2 warnings in 47.64s.
- **Final Offline Regression Suite**: 235 passed, 30 deselected, 2 warnings in 48.01s (meets and exceeds baseline by +5 new unit tests, with zero regressions).
- **Playwright Test Suite**: 6 tests passed, verifying 4 chips, default Adaptive, helper text switching, payload transmission, and ?debug=1 visibility guarding.

---

## 2. Git Diff Stat
```
 backend/interview/engine.py                | 58 +++++++++++++++++++++++----
 backend/interview/evaluator.py             | 13 ++++--
 backend/interview/planner.py               | 64 +++++++++++++++++++++++-------
 backend/interview/reporter.py              | 17 ++++++--
 backend/server.py                          | 11 +++++
 backend/ws_handler.py                      | 22 ++++++++--
 frontend/src/App.jsx                       | 47 ++++++++++++++++++++++
 frontend/src/index.css                     | 34 ++++++++++++++++
 frontend/src/services/interviewWsClient.js |  1 +
 9 files changed, 236 insertions(+), 31 deletions(-)
```

---

## 3. Explanations of Modified Files
Zero existing test files were modified or loosened.
Code changes made:
1. `backend/server.py`:
   - Added `difficulty: Optional[str] = Field(default="adaptive")` to `StartSessionRequest`.
   - Validated `difficulty in {"easy", "medium", "hard", "adaptive"}`: returns HTTP 400 Bad Request on invalid values.
   - Forwarded `difficulty` in `/api/session/start` response.
2. `backend/ws_handler.py`:
   - Added `self.difficulty_mode: str = "adaptive"` to `InterviewWebSocketHandler`.
   - Added validation in `handle_start_session`: invalid values send `{"type": "error", "code": "INVALID_DIFFICULTY_MODE", ...}` and transition to state `"error"`.
   - Passed `difficulty_mode=self.difficulty_mode` to `InterviewEngine`, `InterviewEvaluator.evaluate`, and `save_session_report`.
3. `backend/interview/engine.py`:
   - Accepted and validated `difficulty_mode` in `InterviewEngine.__init__`.
   - Computed `self.fixed_difficulty = {"easy": 1, "medium": 2, "hard": 3}.get(self.difficulty_mode)`.
   - Pinned `self.current_difficulty` to `self.fixed_difficulty` in fixed modes, ensuring Decision Engine score calculation runs normally but never alters difficulty.
   - Updated `_load_question_bank` and `_pick_adaptive_main_question`: main questions pulled strictly from that level. If fewer than N questions are available, fills from nearest level and logs warning with `logger.warning(...)`.
   - Adaptive mode remains on the completely unchanged dynamic adaptation code path.
4. `backend/interview/planner.py`:
   - Accepted `difficulty_mode: Optional[str] = "adaptive"` in `plan_interview`.
   - In fixed modes (`easy`=fresher, `medium`=1-3 years, `hard`=senior), pulls main questions from the requested difficulty level, with fallback logging if fewer than N.
   - In adaptive mode, retains the unchanged code path.
5. `backend/interview/evaluator.py`:
   - Added `difficulty_mode: str = Field(default="adaptive")` to `EvaluationReport`.
   - In `_finalize_evaluation_report`, omitted `"Note: Live difficulty band is driven by the light per-answer score..."` when in fixed difficulty modes.
6. `backend/interview/reporter.py`:
   - Updated `format_session_markdown` to add `**Difficulty mode:** {diff_mode_display}  ` to header.
   - Suppressed any difficulty adaptation / live difficulty band text in fixed modes.
7. `frontend/src/App.jsx`:
   - Added `DIFFICULTY_MODES` definition with 4 options: `Adaptive`, `Easy`, `Medium`, `Hard`.
   - Added `difficultyMode` state defaulting to `'adaptive'`.
   - Rendered 4-chip selector and helper text in setup form.
   - Forwarded `difficulty: difficultyMode` in `client.startSession({...})`.
   - Kept debug badge strictly guarded by `isDebugMode` (`?debug=1`).
8. `frontend/src/index.css`:
   - Added styling for `.difficulty-chips-container`, `.difficulty-chip`, `.difficulty-chip.selected`, and `.difficulty-helper-text`.
9. `frontend/src/services/interviewWsClient.js`:
   - Added `difficulty: options.difficulty || 'adaptive'` to `startSession` WebSocket payload.

---

## 4. Raw Outputs of Tests & Checks

### 4.1. Unit Test Suite (tests/test_difficulty_modes.py)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\shubh\Documents\ai-interviewer\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, socket-0.8.1
collecting ... collected 6 items

tests/test_difficulty_modes.py::test_fixed_difficulty_modes_level_pinning PASSED [ 16%]
tests/test_difficulty_modes.py::test_fallback_logging_when_level_has_too_few_questions PASSED [ 33%]
tests/test_difficulty_modes.py::test_adaptive_snapshot PASSED            [ 50%]
tests/test_difficulty_modes.py::test_invalid_difficulty_validation PASSED [ 66%]
tests/test_difficulty_modes.py::test_report_header_and_adaptation_text_suppression PASSED [ 83%]
tests/test_difficulty_modes.py::test_playwright_difficulty_chips PASSED  [100%]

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
======================== 6 passed, 2 warnings in 6.50s ========================
```

### 4.2. Playwright Real Browser Test (frontend/scripts/test_difficulty_chips_playwright.cjs)
```
======================================================================
PROMPT N4 TASK 2 / TEST 6: PLAYWRIGHT DIFFICULTY CHIPS TEST
======================================================================

[Setup] Starting Vite dev server on port 5173...
  [Vite stdout] VITE v8.3.4  ready in 302 ms
  [Vite stdout] ➜  Local:   http://127.0.0.1:5173/
[Setup] Vite server is ready on http://127.0.0.1:5173
[Test 6.1] Navigating to http://127.0.0.1:5173 ...
  PASS: All 4 difficulty chips are visible on the start screen.
  PASS: Adaptive is selected by default with correct helper text.
[Test 6.2] Testing chip selection...
  PASS: Easy chip selected and helper text updated.
  PASS: Hard chip selected and helper text updated.
  PASS: Medium chip selected and helper text updated.
[Test 6.3] Starting interview with Medium difficulty...
  PASS: start_session message correctly sent with difficulty: "medium".
[Test 6.4] Testing debug badge visibility...
  PASS: Difficulty badge is hidden when ?debug=1 is absent.
  PASS: Difficulty badge is visible with ?debug=1 ("Difficulty 2").

======================================================================
ALL PLAYWRIGHT DIFFICULTY CHIP TESTS PASSED (PASS)
======================================================================

[Cleanup] Terminating Vite dev server...
```

### 4.3. Offline Regression Suite (pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 265 items / 30 deselected / 235 selected

tests\test_ack_bridge_duplication.py ..                                  [  0%]
tests\test_acknowledgements_banned_words.py ....                         [  2%]
tests\test_addendum_12b.py ....                                          [  4%]
tests\test_addendum_12b_carryover.py ...                                 [  5%]
tests\test_call_logger.py ...                                            [  6%]
tests\test_config.py ..                                                  [  7%]
tests\test_consent_and_deletion.py ....                                  [  9%]
tests\test_cross_question_streaming.py ..                                [ 10%]
tests\test_cs_fixtures_evaluation.py .                                   [ 10%]
tests\test_db.py .                                                       [ 11%]
tests\test_decision_engine.py ........                                   [ 14%]
tests\test_difficulty_modes.py .....                                     [ 16%]
tests\test_evaluator.py .............                                    [ 22%]
tests\test_event_loop_heartbeat.py .                                     [ 22%]
tests\test_event_loop_responsiveness.py .                                [ 22%]
tests\test_failure_exemption.py ...                                      [ 24%]
tests\test_failure_injection.py ...........                              [ 28%]
tests\test_fallback_chain.py ....                                        [ 30%]
tests\test_golden_set.py ...                                             [ 31%]
tests\test_hr_bank.py ......                                             [ 34%]
tests\test_interview_engine.py .....                                     [ 36%]
tests\test_key_pool.py ......                                            [ 39%]
tests\test_key_rotation_integration.py ....                              [ 40%]
tests\test_key_security_and_health.py ..                                 [ 41%]
tests\test_kokoro_tts.py ...                                             [ 42%]
tests\test_latency_table.py ......                                       [ 45%]
tests\test_lifecycle.py .....                                            [ 47%]
tests\test_multitenancy.py ...                                           [ 48%]
tests\test_natural_speech.py .......                                     [ 51%]
tests\test_pinned_model_policy.py ....                                   [ 53%]
tests\test_planner.py ....                                               [ 55%]
tests\test_prompt12_task1.py .....                                       [ 57%]
tests\test_prompt12_task2.py ....                                        [ 59%]
tests\test_prompt12_task3.py ....                                        [ 60%]
tests\test_prompt12_task4.py ..                                          [ 61%]
tests\test_prompt12_task5.py ....                                        [ 63%]
tests\test_prompt12b_task1.py .........                                  [ 67%]
tests\test_prompt12b_task2.py ....                                       [ 68%]
tests\test_prompt12b_task4.py ......                                     [ 71%]
tests\test_prompt12c_task2.py ..                                         [ 72%]
tests\test_prompt12c_task3.py ...                                        [ 73%]
tests\test_prompt12c_task5.py ..                                         [ 74%]
tests\test_prompt6_features_regression.py .....                          [ 76%]
tests\test_reasoning_stripper.py ......                                  [ 79%]
tests\test_report_prompt13.py ...                                        [ 80%]
tests\test_report_task2.py .......                                       [ 83%]
tests\test_safety_and_limits.py ....                                     [ 85%]
tests\test_score_scaling.py ....                                         [ 86%]
tests\test_scoring_sanity.py .                                           [ 87%]
tests\test_sentence_splitter.py ...                                      [ 88%]
tests\test_speculative_processing.py ......                              [ 91%]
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
=============== 235 passed, 30 deselected, 2 warnings in 48.01s ===============
```

---

## 5. Task & Test Checklist

| Task / Check | Status | Evidence |
| :--- | :---: | :--- |
| **TASK 1 — Backend: start parameter difficulty in {easy, medium, hard, adaptive}** | **PASS** | Validated in REST (`/api/session/start`) and WS (`handle_start_session`), 400 / error event on invalid. Fixed modes pin difficulty and fill from nearest level with warning. Adaptive unchanged. |
| **TASK 2 — Frontend: 4-chip selector (default Adaptive), helper text, start message** | **PASS** | 4 chips rendered, default Adaptive selected with helper text, updates on click, passes difficulty in `client.startSession`, debug badge guarded by `?debug=1`. |
| **TASK 3 — Report: header shows Difficulty mode, fixed modes suppress adaptation text** | **PASS** | `format_session_markdown` renders `**Difficulty mode:** Easy/Medium/Hard/Adaptive`. Fixed modes suppress live difficulty band adaptation notes. |
| **TEST 1 — Fixed easy/medium/hard produce only that level across N=6** | **PASS** | Verified in `test_fixed_difficulty_modes_level_pinning`: difficulty stays strictly pinned across all 6 main turns. |
| **TEST 2 — Fallback logging when level has too few questions** | **PASS** | Verified in `test_fallback_logging_when_level_has_too_few_questions`: warning logged when requesting N=7 on 6-question bank. |
| **TEST 3 — Adaptive snapshot test** | **PASS** | Verified in `test_adaptive_snapshot`: scripted `[HIGH, HIGH, LOW, LOW, MID]` sequence identically matches `tests/fixtures/adaptive_sequence_snapshot.json`. |
| **TEST 4 — Invalid difficulty value => 400** | **PASS** | Verified in `test_invalid_difficulty_validation`: HTTP 400 for invalid REST requests, `ValueError` in engine, error code for WS. |
| **TEST 5 — Report header text** | **PASS** | Verified in `test_report_header_and_adaptation_text_suppression`: header format checked and adaptation text suppression confirmed for fixed modes. |
| **TEST 6 — Playwright test with fake providers** | **PASS** | Verified in `test_difficulty_chips_playwright.cjs` and `test_playwright_difficulty_chips`: chips visible, default Adaptive, selection sent in start message, debug badge guarded. |
| **Regression Suite Gate** | **PASS** | Baseline 230 passed -> Final 235 passed, 30 deselected, 0 failures across offline test suite. |
