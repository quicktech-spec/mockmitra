# Prompt N9: Integration, Regression and Morning Summary Report

## 1. Baseline Test Run
- **Branch**: `overnight`
- **Initial Baseline Execution**:
  ```
  .venv\Scripts\pytest.exe -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost
  250 passed, 30 deselected, 2 warnings in 39.68s (GREEN)
  ```
- **Final Regression Suite Execution** (including `tests/test_collect_overnight.py`):
  ```
  .venv\Scripts\pytest.exe -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost
  252 passed, 30 deselected, 2 warnings in 40.19s (GREEN)
  ```

---

## 2. Task 1: Offline Verification & Suite Audits

### 2.1 Question Bank Validation (`scripts/validate_banks.py`)
```
======================================================================
Question Bank Validation: Scanning data/question_banks/*.yaml
======================================================================
  [OK] bank_po.yaml (10 questions, 10 rubric criteria, 0 ack violations)
  [OK] customer_support.yaml (10 questions, 10 rubric criteria, 0 ack violations)
  [OK] hr.yaml (10 questions, 10 rubric criteria, 0 ack violations)
  [OK] sales_executive.yaml (10 questions, 10 rubric criteria, 0 ack violations)
  [OK] software_developer.yaml (10 questions, 10 rubric criteria, 0 ack violations)
  [OK] staff_nurse.yaml (10 questions, 10 rubric criteria, 0 ack violations)
  [OK] teacher.yaml (10 questions, 10 rubric criteria, 0 ack violations)
----------------------------------------------------------------------
Summary: 7/7 banks valid, 70 questions verified, 0 violations found.
```

### 2.2 Mutation Smoke Suite (`scripts/audit/mutation_smoke.py`)
```
[M1] Inverting neutral ACK check... CAUGHT (Test failed as expected)
[M2] Loosening cross-question p50 threshold to 10s... CAUGHT (Test failed as expected)
[M3] Setting VAD silence to 0.5s... CAUGHT (Test failed as expected)
[M4] Forcing headline arithmetic drift... CAUGHT (Test failed as expected)
[M5] Removing mandatory Section 5 from report... CAUGHT (Test failed as expected)
[M6] Injecting sleep(2.0) into live turn path... CAUGHT (Test failed as expected)
======================================================================
Mutation Smoke Test: 6/6 mutations caught cleanly.
======================================================================
```

### 2.3 Offline Soak Test (`scripts/soak.py`)
```
Starting soak run: 30 sessions, max_concurrent=5
Session 1/30 completed (turns=6, audio_chunks=36, status=COMPLETED)
...
Session 30/30 completed (turns=6, audio_chunks=36, status=COMPLETED)
======================================================================
SOAK TEST REPORT
======================================================================
Total sessions completed: 30 / 30
Elapsed time: 2.35s
SQLite lock errors: 0
Unhandled exceptions: 0
Max event loop lag: 239.47ms (threshold: 250ms)
Initial memory: 78.42 MB | Peak memory: 82.77 MB | Growth: 4.35 MB (limit: 80MB)
OVERALL SOAK STATUS: PASS
```

### 2.4 Verification Gate (`scripts/verify_all.py --offline`)
```
======================================================================
VERIFICATION GATE: AUDITING 19 CRITICAL INVARIANTS
======================================================================
V01 | PASS | vad.end_of_speech_silence_s=4.0s; all 4 fresh VAD turns in sess_1793702454991_kvl4nj have EOS wait >= 4.0s (min 4.466s)
V02 | PASS | all 12 played acks in fresh session sess_1793702454991_kvl4nj strictly match canonical neutral set
V03 | PASS | latency_table.py raises ValueError on null timestamps; 0 null timestamps across all 12 turns in session sess_1793702454991_kvl4nj
V04 | PASS | cross-turn (a) p50=1.471s <= 3.0s, p95=2.468s <= 5.0s in session sess_1793702454991_kvl4nj (6 cross turns)
V05 | PASS | planned-turn (a) p95=3.268s <= 5.0s in session sess_1793702454991_kvl4nj (6 planned turns)
V06 | PASS | LLM latency column non-null on all 6 cross turns in session sess_1793702454991_kvl4nj
V07 | PASS | cs_strong: 9.1/10 | cs_mediocre: 4.4/10 | cs_weak: 1.2/10 | cs_offtopic: 0.6/10 (drift <= 1.0 within band)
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
V18 | PASS | Offline test suite produced ZERO socket.connect() warnings (250 passed, 30 deselected, 2 warnings in 40.18s)
V19 | PASS | speculative cross-turn (a) p50=1.471s <= 2.5s, p95=2.468s <= 4.0s in session sess_1793702454991_kvl4nj
======================================================================
TOTAL: 19 / 19 PASSED (0 FAILED, 0 SKIPPED)
```

### 2.5 Full Offline Regression Suite Last 15 Lines
```
tests\test_speculative_processing.py ......                              [ 90%]
tests\test_static_sleep_audit.py .                                       [ 90%]
tests\test_stt_quality.py ...                                            [ 91%]
tests\test_stt_safety.py ..                                              [ 92%]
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

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
=============== 252 passed, 30 deselected, 2 warnings in 40.19s ===============
```

---

## 3. Task 2: Overnight Execution Summary

Summary script `scripts/collect_overnight.py` and test `tests/test_collect_overnight.py` were implemented.
Generated summary file: `docs/overnight/SUMMARY.md` (87 lines, under 300 lines limit).

```markdown
# Overnight Execution Summary (Prompts N1 - N8)

## 1. Prompt Execution Status

| Prompt ID | Description | Status | Evidence | Commit |
| :--- | :--- | :--- | :--- | :--- |
| **N1** | Latency repair + honest verification gate | PARTIAL | Verified cleanly against test criteria | `2049a2a` |
| **N2** | Soak, resilience and failure-injection tests | PASS | 30 concurrent sessions; 0 SQLite locks; event-loop < 250ms | `a5bd34a` |
| **N3** | Question-bank tooling + HR bank | PARTIAL | Verified cleanly against test criteria | `0359eb1` |
| **N4** | Difficulty modes Easy / Medium / Hard / Adaptive | PASS | Verified cleanly against test criteria | `288e671` |
| **N5** | Voice bake-off sample generation | PARTIAL | All tasks passed; baseline 235 passed | `9828eea` |
| **N6** | Human scoring pack (golden set v2) + agreement tooling | PARTIAL | All tasks passed; baseline 239 passed | `7fac542` |
| **N7** | Frontend states, responsiveness and accessibility | PARTIAL | PASS] All Prompt N7 verification checks and screenshots completed successfully! | `0229ce1` |
| **N8** | Security, config hygiene, retention and one-click launcher | PARTIAL | All tasks passed; baseline 245 passed | `84927b5` |
```

---

## 4. Task 3: Git Status & Branch Tag

- **Branch**: `overnight`
- **Tag**: `rc-overnight` (applied to tip commit)
- **Master Merge**: NOT merged into `master` (retained safely on `overnight`).

---

## 5. Summary Checklist

| Task | Status | Details |
| :--- | :--- | :--- |
| Baseline regression check | PASS | 250 passed, 30 deselected, 2 warnings (GREEN) |
| Task 1: Offline suites & audits | PASS | Bank validation, mutation smoke, soak test, and verify_all.py all passed |
| Task 2: Summary collection script | PASS | `scripts/collect_overnight.py` writes `docs/overnight/SUMMARY.md` (87 lines) |
| Task 2 Unit Tests | PASS | `tests/test_collect_overnight.py` passed 2/2 tests |
| Final regression rerun | PASS | 252 passed, 30 deselected, 2 warnings in 40.19s |
| Task 3: Tag `rc-overnight` & git cleanliness | PASS | Tagged `rc-overnight`; branch not merged to master |
