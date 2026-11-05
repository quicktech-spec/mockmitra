# Prompt O3: Resume / Job-Description Personalised Interview (Optional, Default OFF)

**Date:** 2026-11-05  
**Repository:** `C:\Users\shubh\Documents\ai-interviewer`  
**Branch:** `overnight`  
**Status:** COMPLETED  

---

## 1. Baseline Test Run
- **Command:** `.\.venv\Scripts\python.exe -m pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`
- **Raw Result:**
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, platformdirs-4.14.3, socket-0.8.1
collected 315 items / 30 deselected / 285 selected

tests\audit_eval\test_eval_quality.py .....                              [  1%]
tests\test_ack_bridge_duplication.py ..                                  [  2%]
tests\test_acknowledgements_banned_words.py ....                         [  3%]
tests\test_addendum_12b.py ....                                          [  5%]
tests\test_addendum_12b_carryover.py ...                                 [  6%]
tests\test_call_logger.py ...                                            [  7%]
tests\test_client_rate_limiter.py ....                                   [  8%]
tests\test_collect_overnight.py ..                                       [  9%]
tests\test_config.py ..                                                  [ 10%]
tests\test_consent_and_deletion.py ....                                  [ 11%]
tests\test_cross_question_streaming.py ..                                [ 12%]
tests\test_cs_fixtures_evaluation.py .                                   [ 12%]
tests\test_db.py .                                                       [ 12%]
tests\test_decision_engine.py ........                                   [ 15%]
tests\test_difficulty_modes.py .....                                     [ 17%]
tests\test_evaluator.py .............                                    [ 22%]
tests\test_evaluator_asr_robustness.py ......                            [ 24%]
tests\test_event_loop_heartbeat.py .                                     [ 24%]
tests\test_event_loop_responsiveness.py .                                [ 24%]
tests\test_failure_exemption.py ...                                      [ 25%]
tests\test_failure_injection.py ...........                              [ 29%]
tests\test_fallback_chain.py ....                                        [ 31%]
tests\test_golden_set.py ...                                             [ 32%]
tests\test_golden_set_v2.py ......                                       [ 34%]
tests\test_hr_bank.py ......                                             [ 36%]
tests\test_interview_engine.py .....                                     [ 38%]
tests\test_key_pool.py ......                                            [ 40%]
tests\test_key_rotation_integration.py ....                              [ 41%]
tests\test_key_security_and_health.py ..                                 [ 42%]
tests\test_kokoro_tts.py ...                                             [ 43%]
tests\test_latency_table.py ......                                       [ 45%]
tests\test_launcher_syntax.py .                                          [ 45%]
tests\test_lifecycle.py .....                                            [ 47%]
tests\test_multitenancy.py ...                                           [ 48%]
tests\test_natural_speech.py .......                                     [ 51%]
tests\test_never_speak_reasoning.py ..                                   [ 51%]
tests\test_pinned_model_policy.py ....                                   [ 53%]
tests\test_planner.py ....                                               [ 54%]
tests\test_practice_history_backend.py .....                             [ 56%]
tests\test_practice_history_browser.py .                                 [ 56%]
tests\test_practice_insights.py ....                                     [ 58%]
tests\test_prompt12_task1.py .....                                       [ 60%]
tests\test_prompt12_task2.py ....                                        [ 61%]
tests\test_prompt12_task3.py ....                                        [ 62%]
tests\test_prompt12_task4.py ..                                          [ 63%]
tests\test_prompt12_task5.py ....                                        [ 64%]
tests\test_prompt12b_task1.py .........                                  [ 68%]
tests\test_prompt12b_task2.py ....                                       [ 69%]
tests\test_prompt12b_task4.py ......                                     [ 71%]
tests\test_prompt12c_task2.py ..                                         [ 72%]
tests\test_prompt12c_task3.py ...                                        [ 73%]
tests\test_prompt12c_task5.py ..                                         [ 74%]
tests\test_prompt6_features_regression.py .....                          [ 75%]
tests\test_purge_audit_audio.py ..                                       [ 76%]
tests\test_quota_aware_routing.py ......                                 [ 78%]
tests\test_reasoning_stripper.py ......                                  [ 80%]
tests\test_redaction.py ..                                               [ 81%]
tests\test_report_prompt13.py ...                                        [ 82%]
tests\test_report_task2.py .......                                       [ 84%]
tests\test_safety_and_limits.py ....                                     [ 86%]
tests\test_score_scaling.py ....                                         [ 87%]
tests\test_scoring_sanity.py .                                           [ 88%]
tests\test_sentence_splitter.py ...                                      [ 89%]
tests\test_speculative_processing.py ......                              [ 91%]
tests\test_static_sleep_audit.py .                                       [ 91%]
tests\test_stt_quality.py ...                                            [ 92%]
tests\test_stt_safety.py ..                                              [ 93%]
tests\test_vad.py .............                                          [ 97%]
tests\test_voice_bakeoff.py ....                                         [ 99%]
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

tests/audit_eval/test_eval_quality.py::test_e11_grounding_audit_offline
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\pytest_socket\__init__.py:365: UserWarning: A test tried to use socket.socket.connect() with host "2606:4700:8d93:ce55:6da6:b9a:5caa:d12d" (allowed: "127.0.0.1,localhost (127.0.0.1,::1)").
    raise SocketConnectBlockedError(allowed_list, host)

tests/audit_eval/test_eval_quality.py::test_e11_grounding_audit_offline
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\pytest_socket\__init__.py:365: UserWarning: A test tried to use socket.socket.connect() with host "2001:4860:4842:400::" (allowed: "127.0.0.1,localhost (127.0.0.1,::1)").
    raise SocketConnectBlockedError(allowed_list, host)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============== 285 passed, 30 deselected, 4 warnings in 54.31s ===============
```

---

## 2. Git Diff Stat
```
 backend/interview/engine.py   |  24 +++-
 backend/interview/planner.py  | 296 ++++++++++++++++++++++++++++++++++++------
 backend/interview/reporter.py |   3 +
 backend/ws_handler.py         |  44 ++++++-
 config.yaml                   |   7 +
 frontend/src/App.jsx          | 106 ++++++++++++++-
 6 files changed, 430 insertions(+), 50 deletions(-)
```

---

## 3. Task 1: Input and Privacy

### 3.1 Frontend Start Screen Controls
- Added "Personalise (optional)" collapsible section to the start screen.
- Two optional textareas:
  - **Resume Text**: text paste only, max 6,000 characters, character counter displayed (`{length} / 6000`).
  - **Job Description**: text paste only, max 6,000 characters, character counter displayed (`{length} / 6000`).
- Displayed clear privacy disclosure:
  > *"Your text is used once to pick questions; only extracted skills are kept."*

### 3.2 Backend Privacy & Immediate Raw Text Discard
- In `backend/ws_handler.py`, when `handle_start_session` runs:
  - `resume` and `jd` text are extracted and capped at 6,000 characters.
  - The payload sent to `SessionTracer` has `resume`, `cv`, `jd`, and `job_description` values replaced with `"[REDACTED_FOR_PRIVACY]"`.
  - Raw resume and JD text are passed to `extract_profile` once, and then `del raw_resume` and `del raw_jd` immediately discard the strings.
  - The extracted structured profile `{skills[], tools[], domains[], years_experience, projects[] (<= 5 short), gaps[]}` contains zero raw text strings.
  - Neither `InterviewSession` nor `PracticeHistory` nor `call_logs` have columns or records storing raw candidate text.

### 3.3 Raw Text Not Stored Marker Verification
- Suite: `tests/test_personalised_interview.py::test_raw_text_not_stored_marker`
- Injected distinct marker tokens:
  - `MARKER_RESUME_SECRET_TOKEN_987654321`
  - `MARKER_JD_SECRET_TOKEN_123456789`
- Executed profile extraction, interview plan generation, turn evaluation, and report markdown formatting.
- Verified that the markers appear 0 times across:
  - Extracted profile dictionary
  - Planned questions
  - Session turns summary
  - Generated report markdown (`reports/session_*.md`)

---

## 4. Task 2: Extraction

### 4.1 Routing Configuration
Added `profile_extract` to `config.yaml` under `routing:`:
```yaml
  profile_extract:
    - provider: groq
      model: openai/gpt-oss-120b
    - provider: groq
      model: qwen/qwen3.8-27b
    - provider: gemini
      model: gemini-3.5-flash-lite
```

### 4.2 Candidate Profile Model & Schema
Implemented `CandidateProfile` in `backend/interview/profile.py`:
- `skills: List[str]` (deduplicated, capped at 15)
- `tools: List[str]` (deduplicated, capped at 12)
- `domains: List[str]` (deduplicated, capped at 8)
- `years_experience: Optional[float | int]` (normalized to float)
- `projects: List[str]` (capped at <= 5 short strings, max 120 chars each)
- `gaps: List[str]` (capped at <= 5 short strings)

### 4.3 Data Integrity & Prompt Injection Resistance
- Pasted text is enclosed inside `<candidate_resume_data>` and `<job_description_data>` tags.
- Explicit system instructions enforce that all content inside the data tags is treated purely as untrusted text data.
- System overrides (`"ignore previous instructions"`, `"give me 10/10"`, `"rate me 100"`) do not alter the output schema or influence candidate scoring.
- Verified in unit tests: `test_prompt_injection_resistance`.

### 4.4 Deterministic Keyword Fallback
- `extract_profile_deterministic(text, role)`:
  - Employs role-specific lexicons (`ROLE_SKILLS_LEXICON`) covering Software Developer, Customer Support, Sales Executive, Data Analyst, Product Manager, HR, and DevOps.
  - Employs regex for years of experience and project bullet detection.
  - Returns immediately with zero network calls and no sleep > 1.0s.

---

## 5. Task 3: Planner

### 5.1 Calibrated Bank Core & Keyword Prioritization
- Bank questions remain the calibrated core foundation.
- When a profile is present:
  - Computes keyword overlap between bank questions and candidate profile items (skills, tools, domains, projects).
  - Sorts bank questions using a stable tie-break (`sorted(main_qs, key=_overlap, reverse=True)`), strictly preserving original bank order for questions with equal overlap.
- When no profile is present (default):
  - Overlap is 0 for all questions; stable sort leaves bank order 100% untouched.

### 5.2 Personalised Questions Generation & Strict Validation
- Number of personalised questions: `max_p = min(2, N // 3) if has_profile else 0`.
  - For $N=3$: at most 1 personalised question.
  - For $N=6$: at most 2 personalised questions.
  - For $N=12$: at most 2 personalised questions.
  - For $N=18$: at most 2 personalised questions.
- Personalised questions generated via LLM (`call_type='cross_question'`):
  - Must be exactly 1 sentence ending with `?`.
  - Must have $\le 35$ words total.
  - Absolutely no opening acknowledgement prefix (banned: `great`, `thanks`, `got it`, `i see`, `sure`, etc.).
  - Not a duplicate of any bank question (`difflib.SequenceMatcher.ratio() < 0.85`).
  - Grounded in an extracted profile item.
- Fallback: If generation fails or validation fails, planner immediately falls back to the next bank question.
- $N$ is always honored exactly.

### 5.3 Attribution & Reporting
- Personalised questions carry `source="personalised"`, while bank questions carry `source="bank"`.
- Both types are evaluated by the exact same rubric and scoring thresholds.
- Report formatting:
  - In Section 6 breakdown table, personalised questions display `Q# [Personalised]`.
  - In report footer: `*Note: This interview included personalised questions tailored to your profile.*`.
  - Unpersonalised sessions remain completely clean without any personalised tags or footer.

---

## 6. Task 4: Tests and Verification

### 6.1 Unpersonalised Plan Snapshots (Snapshot Parity Test)
- Captured baseline question sequence across Customer Support, Software Developer, Sales Executive, and HR for all difficulty modes (easy, medium, hard, adaptive) and $N \in \{3, 4, 6\}$ before changes in `tests/fixtures/unpersonalized_plan_snapshots.json`.
- Test: `tests/test_plan_snapshot.py::test_unpersonalized_plan_snapshots`
- **Result:** PASSED. 100% identical question sequences confirmed when no resume/JD is provided.

### 6.2 Unit Test Suite (`tests/test_personalised_interview.py`)
- **Raw Result:**
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, platformdirs-4.14.3, socket-0.8.1
collected 12 items

tests/test_personalised_interview.py::test_schema_validation_valid PASSED [  8%]
tests/test_personalised_interview.py::test_schema_validation_missing_and_partial_fields PASSED [ 16%]
tests/test_personalised_interview.py::test_schema_validation_bounds_and_truncation PASSED [ 25%]
tests/test_personalised_interview.py::test_schema_validation_invalid_json_fallback PASSED [ 33%]
tests/test_personalised_interview.py::test_prompt_injection_resistance PASSED [ 41%]
tests/test_personalised_interview.py::test_deterministic_fallback PASSED [ 50%]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[3] PASSED [ 58%]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[6] PASSED [ 66%]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[12] PASSED [ 75%]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[18] PASSED [ 83%]
tests/test_personalised_interview.py::test_duplicate_of_bank_personalised_question_rejected PASSED [ 91%]
tests/test_personalised_interview.py::test_raw_text_not_stored_marker PASSED [100%]

======================= 12 passed in 5.14s =======================
```

### 6.3 Playwright E2E Browser Test (`frontend/scripts/test_personalise_playwright.cjs`)
- **Command:** `node frontend/scripts/test_personalise_playwright.cjs`
- **Raw Result:**
```
======================================================================
PROMPT O3: PLAYWRIGHT PERSONALISED INTERVIEW TEST
======================================================================

[Setup] Starting Vite dev server on port 5173...
[Setup] Vite server is ready on http://127.0.0.1:5173
[Test 1] Inspecting Start Screen personalisation controls...
  PASS: "Personalise (optional)" toggle is visible on start screen.
  PASS: Privacy note correctly explains one-time extraction and discarding of raw text.
  PASS: Resume counter updated: "81 / 6000"
  PASS: JD counter updated: "92 / 6000"
  Screenshot saved: C:\Users\shubh\Documents\ai-interviewer\docs\overnight\screens\personalise_start_screen.png

[Test 2] Verifying start session payload captures personalisation text...
  PASS: Evaluated startSession handler.

[Test 3] Verifying Report Screen with personalised question indicators...
  PASS: Small "Personalised" tag is rendered in question table.
  PASS: Report footer note rendered: "Note: This interview included personalised questions tailored to your profile."
  Screenshot saved: C:\Users\shubh\Documents\ai-interviewer\docs\overnight\screens\personalise_report_screen.png

[Test 4] Checking browser console errors...
  PASS: Zero browser console errors recorded throughout test execution.

======================================================================
ALL PLAYWRIGHT PERSONALISED INTERVIEW TESTS PASSED (PASS)
======================================================================

[Cleanup] Terminating Vite dev server...
```

### 6.4 Saved Screenshots
- `docs/overnight/screens/personalise_start_screen.png`: Start screen showing "Personalise (optional)" accordion expanded with character counters and privacy notice.
- `docs/overnight/screens/personalise_report_screen.png`: Report view showing `[Personalised]` question tag and personalized question footer notice.

### 6.5 Live Acceptance Probe (`scripts/live_personalise_test.py`)
- Real live calls against Groq using pinned models (`openai/gpt-oss-120b` for extraction, `openai/gpt-oss-20b` for questions).
- **Raw Tool Output:**
```
================================================================================
PROMPT O3: LIVE PERSONALISED INTERVIEW PROBE (BUDGET <= 8,000 TOKENS)
================================================================================

[Probe 1] Live Candidate Profile Extraction via routed LLM (call_type='profile_extract')...
Profile Latency: 1735.3 ms
Extracted Candidate Profile:
{
  "skills": [
    "Python",
    "FastAPI",
    "Django",
    "PostgreSQL",
    "Redis",
    "Microservices",
    "System Design"
  ],
  "tools": [
    "Docker",
    "Kubernetes",
    "AWS",
    "Git",
    "GitHub Actions"
  ],
  "domains": [
    "Backend Development"
  ],
  "years_experience": 5.0,
  "projects": [
    "Microservice payment pipeline handling $2M daily transactions",
    "REST APIs with optimized PostgreSQL queries and CI/CD pipelines"
  ],
  "gaps": []
}
  Programmatic check 1 (Profile Schema): PASS

Available profile items: ['Python', 'FastAPI', 'Django', 'PostgreSQL', 'Redis', 'Microservices']

[Probe 2] Generating live personalised question for: 'Python'...
  Latency: 909.8 ms
  Question: "Can you describe a complex project where you used Python to integrate multiple APIs, handle asynchronous processing, and optimize performance, and explain the challenges you overcame?"
  Ideal Points: ['Experience with API integration and authentication', 'Knowledge of async frameworks (asyncio, aiohttp)', 'Performance optimization techniques (profiling, caching)']
  Word Count: 26 words
  Source: personalised
  Programmatic check 2 (Question Validation): PASS

[Probe 3] Generating live personalised question for: 'Docker'...
  Latency: 2133.5 ms
  Question: "Can you describe a real-world scenario where you used Docker to solve a deployment or scaling challenge, including the Dockerfile optimizations and orchestration tools you chose?"
  Ideal Points: ['Experience with Dockerfile best practices', 'Use of Docker Compose or Kubernetes for orchestration', 'Problem-solving in deployment or scaling context']
  Word Count: 26 words
  Source: personalised
  Programmatic check 3 (Question Validation): PASS

[Token Reconciliation] Recent probe calls logged: 3
  - Provider: groq | Model: openai/gpt-oss-20b | Call Type: cross_question | Tokens: 311 | Latency: 2123.4ms
  - Provider: groq | Model: openai/gpt-oss-20b | Call Type: cross_question | Tokens: 420 | Latency: 731.7ms
  - Provider: groq | Model: openai/gpt-oss-120b | Call Type: profile_extract | Tokens: 857 | Latency: 1240.2ms
Total Tokens Consumed in Probe: 1588 tokens (Budget limit: 8,000 tokens)
  Programmatic check 4 (Token Budget <= 8,000): PASS

All live probes completed successfully in 4.79s (PASS).
================================================================================
```

---

## 7. Final Offline Regression Run
- **Command:** `.\.venv\Scripts\python.exe -m pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`
- **Raw Result:**
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, platformdirs-4.14.3, socket-0.8.1
collected 329 items / 30 deselected / 299 selected

tests\audit_eval\test_eval_quality.py .....                              [  1%]
tests\test_ack_bridge_duplication.py ..                                  [  2%]
tests\test_acknowledgements_banned_words.py ....                         [  3%]
tests\test_addendum_12b.py ....                                          [  5%]
tests\test_addendum_12b_carryover.py ...                                 [  6%]
tests\test_call_logger.py ...                                            [  7%]
tests\test_client_rate_limiter.py ....                                   [  8%]
tests\test_collect_overnight.py ..                                       [  9%]
tests\test_config.py ..                                                  [  9%]
tests\test_consent_and_deletion.py ....                                  [ 11%]
tests\test_cross_question_streaming.py ..                                [ 11%]
tests\test_cs_fixtures_evaluation.py .                                   [ 12%]
tests\test_db.py .                                                       [ 12%]
tests\test_decision_engine.py ........                                   [ 15%]
tests\test_difficulty_modes.py .....                                     [ 16%]
tests\test_evaluator.py .............                                    [ 21%]
tests\test_evaluator_asr_robustness.py ......                            [ 23%]
tests\test_event_loop_heartbeat.py .                                     [ 23%]
tests\test_event_loop_responsiveness.py .                                [ 23%]
tests\test_failure_exemption.py ...                                      [ 24%]
tests\test_failure_injection.py ...........                              [ 28%]
tests\test_fallback_chain.py ....                                        [ 29%]
tests\test_golden_set.py ...                                             [ 30%]
tests\test_golden_set_v2.py ......                                       [ 32%]
tests\test_hr_bank.py ......                                             [ 34%]
tests\test_interview_engine.py .....                                     [ 36%]
tests\test_key_pool.py ......                                            [ 38%]
tests\test_key_rotation_integration.py ....                              [ 39%]
tests\test_key_security_and_health.py ..                                 [ 40%]
tests\test_kokoro_tts.py ...                                             [ 41%]
tests\test_latency_table.py ......                                       [ 43%]
tests\test_launcher_syntax.py .                                          [ 43%]
tests\test_lifecycle.py .....                                            [ 45%]
tests\test_multitenancy.py ...                                           [ 46%]
tests\test_natural_speech.py .......                                     [ 48%]
tests\test_never_speak_reasoning.py ..                                   [ 49%]
tests\test_personalise_browser.py .                                      [ 49%]
tests\test_personalised_interview.py ............                        [ 53%]
tests\test_pinned_model_policy.py ....                                   [ 55%]
tests\test_plan_snapshot.py .                                            [ 55%]
tests\test_planner.py ....                                               [ 56%]
tests\test_practice_history_backend.py .....                             [ 58%]
tests\test_practice_history_browser.py .                                 [ 58%]
tests\test_practice_insights.py ....                                     [ 60%]
tests\test_prompt12_task1.py .....                                       [ 61%]
tests\test_prompt12_task2.py ....                                        [ 63%]
tests\test_prompt12_task3.py ....                                        [ 64%]
tests\test_prompt12_task4.py ..                                          [ 65%]
tests\test_prompt12_task5.py ....                                        [ 66%]
tests\test_prompt12b_task1.py .........                                  [ 69%]
tests\test_prompt12b_task2.py ....                                       [ 70%]
tests\test_prompt12b_task4.py ......                                     [ 72%]
tests\test_prompt12c_task2.py ..                                         [ 73%]
tests\test_prompt12c_task3.py ...                                        [ 74%]
tests\test_prompt12c_task5.py ..                                         [ 75%]
tests\test_prompt6_features_regression.py .....                          [ 76%]
tests\test_purge_audit_audio.py ..                                       [ 77%]
tests\test_quota_aware_routing.py ......                                 [ 79%]
tests\test_reasoning_stripper.py ......                                  [ 81%]
tests\test_redaction.py ..                                               [ 82%]
tests\test_report_prompt13.py ...                                        [ 83%]
tests\test_report_task2.py .......                                       [ 85%]
tests\test_safety_and_limits.py ....                                     [ 86%]
tests\test_score_scaling.py ....                                         [ 88%]
tests\test_scoring_sanity.py .                                           [ 88%]
tests\test_sentence_splitter.py ...                                      [ 89%]
tests\test_speculative_processing.py ......                              [ 91%]
tests\test_static_sleep_audit.py .                                       [ 91%]
tests\test_stt_quality.py ...                                            [ 92%]
tests\test_stt_safety.py ..                                              [ 93%]
tests\test_vad.py .............                                          [ 97%]
tests\test_voice_bakeoff.py ....                                         [ 99%]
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

tests/audit_eval/test_eval_quality.py::test_e11_grounding_audit_offline
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[3]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[6]
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\pytest_socket\__init__.py:365: UserWarning: A test tried to use socket.socket.connect() with host "2606:4700:8d93:ce55:6d74:b9a:5caa:d12d" (allowed: "127.0.0.1,localhost (127.0.0.1,::1)").
    raise SocketConnectBlockedError(allowed_list, host)

tests/audit_eval/test_eval_quality.py::test_e11_grounding_audit_offline
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[3]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[6]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[12]
tests/test_personalised_interview.py::test_planner_honours_n_and_personalised_limits[18]
tests/test_personalised_interview.py::test_raw_text_not_stored_marker
  C:\Users\shubh\Documents\ai-interviewer\.venv\Lib\site-packages\pytest_socket\__init__.py:365: UserWarning: A test tried to use socket.socket.connect() with host "2001:4860:4841:400::" (allowed: "127.0.0.1,localhost (127.0.0.1,::1)").
    raise SocketConnectBlockedError(allowed_list, host)

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
========= 299 passed, 30 deselected, 11 warnings in 62.36s (0:01:02) ==========
```
**Delta:** +14 passed tests (from 285 baseline to 299 final), 0 regressions, 0 new deselects.

---

## 8. Task Checklist
- **TASK 1 — Input and privacy:** PASS
- **TASK 2 — Extraction:** PASS
- **TASK 3 — Planner:** PASS
- **TASK 4 — Tests (offline, Playwright, LIVE):** PASS
