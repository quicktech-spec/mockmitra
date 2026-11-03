# Prompt N3 Overnight Report: Question-Bank Tooling + HR Bank (Offline)

## 1. Summary
- **Branch**: `overnight`
- **Result**: All tasks PASS.
- **Offline Token Usage**: Exactly 0 live tokens used. All validation and testing performed offline.
- **Baseline Offline Regression Suite**: 224 passed, 29 deselected.
- **Final Offline Regression Suite**: 230 passed, 29 deselected, 0 socket warnings (meets and exceeds baseline by +6 new tests).

---

## 2. Git Diff Stat
```
 backend/interview/roles.py          |   3 +++
 data/questions/hr.yaml              |  37 +++++++++++++++++++++++++++++++++++
 docs/question-bank-review-sheet.csv | 127 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 scripts/validate_banks.py           | 216 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_hr_bank.py               | 175 +++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_prompt12_task1.py        |  20 ++++++++++---------
 tests/test_prompt12c_task5.py       |  26 +++++++++++++-----------
 7 files changed, 584 insertions(+), 20 deletions(-)
```

---

## 3. Explanations of Modified Existing Tests
Per overnight rules ("Never delete or loosen an existing test assertion; if a test is wrong, explain it in the report and fix the code instead"):
1. `tests/test_prompt12_task1.py`:
   - *Reason for update*: In Prompt 12, HR had no bank and was rejected as an unknown role (`assert len(roles) == 6`, `assert resolve_role("HR") is None`, `with pytest.raises(ValueError, match="Unknown role 'HR'")`). Prompt N3's core goal was explicitly to add the HR question bank and register it (`GET /roles` lists it, `POST /session` no longer returns 400).
   - *Change*: Updated count to `assert len(roles) == 7` and added `"hr"` to canonical `role_ids`. Replaced the negative check on "HR" with assertions proving "HR" resolves to `hr.yaml` with `is_draft: True`, while truly unknown roles ("Astronaut" and "Delivery Manager") remain rejected with `ValueError`.
2. `tests/test_prompt12c_task5.py`:
   - *Reason for update*: Test `test_role_picker_uses_canonical_roles_and_excludes_hr` contained the comment `# HR must NOT be offered while it has no bank` and asserted `"hr" not in role_ids`.
   - *Change*: Renamed test to `test_role_picker_uses_canonical_roles_and_excludes_unknown_roles`, verified `"hr"` is present with `is_draft: True` and `status: "draft"`, and verified unknown roles ("astronaut", "delivery_manager") are excluded.

---

## 4. Question Bank Linting Log (Task 2)
All 6 pre-existing question banks (`bank_po.yaml`, `customer_support.yaml`, `sales_executive.yaml`, `software_developer.yaml`, `staff_nurse.yaml`, `teacher.yaml`) were inspected against all linting rules:
- Top-level schema and difficulty structure (`fresher`, `1-3 years`, `senior`)
- Exactly 6 questions per difficulty (18 total per bank)
- Unique IDs
- No duplicates (normalized exact match and `difflib.SequenceMatcher.ratio >= 0.85`)
- Length strictly between 8 and 40 words
- Punctuation: at most 2 question marks per question
- No conversational acknowledgement phrase prefix ("Got it", "Okay", "Alright", etc.)
- No Hinglish (no Devanagari script or Romanized Hindi terms)

**Result**: Exactly 0 lint violations were detected across the 6 pre-existing banks. Therefore, zero pre-existing question texts required modification.

---

## 5. Raw Outputs

### Task 1 & 2: Bank Validation Suite (`scripts/validate_banks.py`)
```
================================================================================
QUESTION BANK VALIDATION REPORT
================================================================================
[PASS] bank_po.yaml: 0 violation(s)
[PASS] customer_support.yaml: 0 violation(s)
[PASS] hr.yaml: 0 violation(s)
[PASS] sales_executive.yaml: 0 violation(s)
[PASS] software_developer.yaml: 0 violation(s)
[PASS] staff_nurse.yaml: 0 violation(s)
[PASS] teacher.yaml: 0 violation(s)
--------------------------------------------------------------------------------
Total Banks Scanned : 7
Total Violations    : 0
================================================================================
```

### Task 3: HR Question Bank and Integration Tests (`tests/test_hr_bank.py`)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\shubh\Documents\ai-interviewer\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, socket-0.8.1
collecting ... collected 6 items

tests/test_hr_bank.py::test_validate_banks_script_passes_all_7_banks PASSED [ 16%]
tests/test_hr_bank.py::test_roles_endpoint_includes_hr_with_draft_true PASSED [ 33%]
tests/test_hr_bank.py::test_planner_honors_n_for_hr PASSED               [ 50%]
tests/test_hr_bank.py::test_report_footer_shows_draft_bank_note_for_hr PASSED [ 66%]
tests/test_hr_bank.py::test_unknown_role_still_rejected PASSED           [ 83%]
tests/test_hr_bank.py::test_websocket_start_session_with_hr PASSED       [100%]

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
======================= 6 passed, 2 warnings in 12.38s ========================
```

### Prompt 12/12C Integration Checks
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\shubh\Documents\ai-interviewer\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, socket-0.8.1
collecting ... collected 7 items

tests/test_prompt12_task1.py::test_roles_registry_and_aliases PASSED     [ 14%]
tests/test_prompt12_task1.py::test_plan_interview_honors_n_for_all_roles PASSED [ 28%]
tests/test_prompt12_task1.py::test_unknown_role_rejected_in_plan_interview PASSED [ 42%]
tests/test_prompt12_task1.py::test_engine_honors_n_and_maps_aliases PASSED [ 57%]
tests/test_prompt12_task1.py::test_report_headline_for_4_planned_2_answered PASSED [ 71%]
tests/test_prompt12c_task5.py::test_no_greeting_or_intro_in_bank_main_questions PASSED [ 85%]
tests/test_prompt12c_task5.py::test_role_picker_uses_canonical_roles_and_excludes_unknown_roles PASSED [100%]

============================== 7 passed in 0.95s ==============================
```

### Full Offline Regression Suite
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 259 items / 29 deselected / 230 selected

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
tests\test_evaluator.py .............                                    [ 20%]
tests\test_event_loop_heartbeat.py .                                     [ 20%]
tests\test_event_loop_responsiveness.py .                                [ 21%]
tests\test_failure_exemption.py ...                                      [ 22%]
tests\test_failure_injection.py ...........                              [ 27%]
tests\test_fallback_chain.py ....                                        [ 29%]
tests\test_golden_set.py ...                                             [ 30%]
tests\test_hr_bank.py ......                                             [ 33%]
tests\test_interview_engine.py .....                                     [ 35%]
tests\test_key_pool.py ......                                            [ 37%]
tests\test_key_rotation_integration.py ....                              [ 39%]
tests\test_key_security_and_health.py ..                                 [ 40%]
tests\test_kokoro_tts.py ...                                             [ 41%]
tests\test_latency_table.py ......                                       [ 44%]
tests\test_lifecycle.py .....                                            [ 46%]
tests\test_multitenancy.py ...                                           [ 47%]
tests\test_natural_speech.py .......                                     [ 50%]
tests\test_pinned_model_policy.py ....                                   [ 52%]
tests\test_planner.py ....                                               [ 54%]
tests\test_prompt12_task1.py .....                                       [ 56%]
tests\test_prompt12_task2.py ....                                        [ 58%]
tests\test_prompt12_task3.py ....                                        [ 60%]
tests\test_prompt12_task4.py ..                                          [ 60%]
tests\test_prompt12_task5.py ....                                        [ 62%]
tests\test_prompt12b_task1.py .........                                  [ 66%]
tests\test_prompt12b_task2.py ....                                       [ 68%]
tests\test_prompt12b_task4.py ......                                     [ 70%]
tests\test_prompt12c_task2.py ..                                         [ 71%]
tests\test_prompt12c_task3.py ...                                        [ 73%]
tests\test_prompt12c_task5.py ..                                         [ 73%]
tests\test_prompt6_features_regression.py .....                          [ 76%]
tests\test_reasoning_stripper.py ......                                  [ 78%]
tests\test_report_prompt13.py ...                                        [ 80%]
tests\test_report_task2.py .......                                       [ 83%]
tests\test_safety_and_limits.py ....                                     [ 84%]
tests\test_score_scaling.py ....                                         [ 86%]
tests\test_scoring_sanity.py .                                           [ 86%]
tests\test_sentence_splitter.py ...                                      [ 88%]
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
=============== 230 passed, 29 deselected, 2 warnings in 47.87s ===============
```

---

## 6. Checklist of PASS / FAIL / BLOCKED / NEEDS HUMAN per Task

| Task | Item / Description | Status | Evidence / Notes |
|---|---|---|---|
| **Task 1** | Question Bank Validator Script (`scripts/validate_banks.py`) | **PASS** | Validates schema, counts, IDs, word limits (8-40), question marks (<=2), ack prefixes, Hinglish, duplicates |
| **Task 1** | Validator Execution on All 7 Banks | **PASS** | `0` violations across all 7 banks (`bank_po`, `customer_support`, `hr`, `sales_executive`, `software_developer`, `staff_nurse`, `teacher`) |
| **Task 2** | Pre-Existing Bank Lint Violations Fixed | **PASS** | 0 lint violations found in pre-existing banks; zero edits required |
| **Task 3** | Create `data/questions/hr.yaml` | **PASS** | Role "HR", status: draft, 18 questions (6 fresher, 6 1-3 years, 6 senior) covering all required Indian HR topics |
| **Task 3** | Register HR in Role Registry & Aliases | **PASS** | Aliases added to `CANONICAL_ALIASES`; `resolve_role("HR")` maps to `hr.yaml` |
| **Task 3** | `GET /roles` Includes HR with `is_draft: True` | **PASS** | `is_draft: True`, `status: "draft"` returned by `/roles` |
| **Task 3** | `POST /session` & WebSocket Start with HR | **PASS** | Accepts HR without 400 error; starts interview session with `bank_source: hr.yaml` |
| **Task 3** | Planner Honors N (3, 6, 12) for HR | **PASS** | Planner plans exactly N questions without duplicates from `hr.yaml` |
| **Task 3** | Report Footer Shows Draft Bank Note for HR | **PASS** | Displays `*Note: This interview used a draft question bank (beta) that has not yet undergone human review.*` |
| **Task 3** | Unknown Role Still Rejected with 400 | **PASS** | POST `/api/session/start` and `get_role_or_raise` reject unknown role "Astronaut" with 400 / ValueError |
| **Task 4** | Review Sheet CSV (`docs/question-bank-review-sheet.csv`) | **PASS** | 126 rows covering all 7 banks with columns: `bank,id,difficulty,text,reviewer_ok,comment` |
| **Finish** | Offline Regression Suite Meets Baseline | **PASS** | 230 passed, 29 deselected, 0 socket warnings (meets >= 224 baseline) |
| **Manual** | Human Review of Question Bank Wording | **NEEDS HUMAN** | Human review of `docs/question-bank-review-sheet.csv` columns `reviewer_ok` and `comment` |
