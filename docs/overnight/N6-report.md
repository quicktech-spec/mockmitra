# N6 Overnight Report — Human Scoring Pack (Golden Set v2) & Agreement Tooling

## 1. Baseline Test Run
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 269 items / 30 deselected / 239 selected
...
=============== 239 passed, 30 deselected, 2 warnings in 40.13s ===============
```
Baseline: **GREEN** (239 passed, 0 failed).

---

## 2. Task 1: Golden Set v2 Authoring & Calibration Pack
- **36 Hand-Authored Candidate Answers**:
  - Realistic spoken Indian English with authentic conversational fillers ("actually", "basically", "you know", "I mean", "na") and realistic speech-to-text slips (minor punctuation/casing typical of Whisper/Deepgram output).
  - 3 roles: `customer_support` (12), `sales_executive` (12), `software_developer` (12).
  - 4 balanced tiers: `strong` (9), `mediocre` (9), `weak` (9), `off-topic` (9).
  - Exactly 3 answers per role × tier.
  - Every answer is tied to a real question ID and exact question text in `data/questions/*.yaml`.
- **Files Generated**:
  1. `data/golden_set/for_human_scoring_v2.csv`: Deterministically shuffled 36 rows with blank score columns (`relevance_1_5`, `depth_1_5`, `structure_1_5`, `professionalism_1_5`).
  2. `data/golden_set/answer_key_DO_NOT_OPEN.csv`: Blind tier labels mapping `row_id,tier`.
  3. `scripts/generate_golden_v2.py`: Reproducible generation script with input validation against question YAML banks.

---

## 3. Task 2: Agreement Tooling (`scripts/audit/golden_agreement.py`)
- Accepts human scoring CSV, model scores CSV, and blind answer key CSV.
- Computes per-dimension:
  - **Pearson correlation ($r$)**
  - **Spearman rank correlation ($\rho$)** with fractional rank handling for ties
  - **MAE** (Mean Absolute Error)
  - **Mean Bias** ($\text{model} - \text{human}$)
- Evaluates **Tier-Ordering Accuracy**:
  - Validates average tier ordering: $\bar{S}_{\text{strong}} > \bar{S}_{\text{mediocre}} > \bar{S}_{\text{weak}} \ge \bar{S}_{\text{off-topic}}$.
  - Pairwise tier concordant percentage.
- Supports **Partial-Fill**:
  - Works with $\ge 10$ filled human rows.
  - Returns `INSUFFICIENT_DATA` and exits non-zero if $< 10$ rows filled.
- Pass/Fail Gate:
  - Enforces threshold of overall Pearson $r \ge 0.70$ and average tier ordering. Exits non-zero if $r < 0.70$ or ordering fails.

### Synthetic Agreement Check Raw Output
```
================================================================================
AI INTERVIEWER - GOLDEN SET v2 AGREEMENT REPORT
================================================================================
Status:             PASS
Evaluated Pairs:    36 (Minimum required: 10)
Summary:            Overall Pearson r = 1.0000 (threshold >= 0.7) | Tier order holds: True
--------------------------------------------------------------------------------
Dimension          | Pearson r   | Spearman rho   | MAE       | Mean Bias
--------------------------------------------------------------------------------
relevance          | 1.0000      | 1.0000         | 0.0000    | +0.0000
depth              | 1.0000      | 1.0000         | 0.0000    | +0.0000
structure          | 1.0000      | 1.0000         | 0.0000    | +0.0000
professionalism    | 1.0000      | 1.0000         | 0.0000    | +0.0000
overall            | 1.0000      | 1.0000         | 0.0000    | +0.0000
--------------------------------------------------------------------------------
Tier Averages (Model Overall 1-5 scale):
  - Strong      : 4.50/5.0
  - Mediocre    : 3.00/5.0
  - Weak        : 1.80/5.0
  - Off-topic   : 1.00/5.0
Average Order Holds (Strong > Mediocre > Weak >= Off-Topic): True
Pairwise Concordance: 100.0%
================================================================================
```

---

## 4. Task 3: Model Scoring Script (`scripts/audit/score_golden_v2.py`)
- Scores the v2 answers with the pinned evaluator and writes the model-scores CSV.
- **Strict Offline Default**: Defaults to `--dry-run` with zero network calls and zero tokens consumed.
- Live execution requires explicit `--live` argument.

### Dry-Run Raw Output
```
===========================================================================
AI INTERVIEWER - GOLDEN SET v2 MODEL SCORER (DRY RUN)
===========================================================================
Mode:                    DRY RUN (No live calls made, zero tokens consumed)
Input CSV:               C:\Users\shubh\Documents\ai-interviewer\data\golden_set\for_human_scoring_v2.csv
Candidate Answers:       36
Evaluator Model:         qwen/qwen3.8-27b (pinned)
Estimated Calls:         36
Estimated Input Tokens:  ~27,774
Estimated Output Tokens: ~5,400
Estimated Total Tokens:  ~33,174
Estimated Runtime:       ~54.0s (paced @ 1.5s per answer)
---------------------------------------------------------------------------
To execute live evaluation, re-run with explicit '--live' flag.
===========================================================================
```

---

## 5. Offline Tests (`tests/test_golden_set_v2.py`)
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0 -- C:\Users\shubh\Documents\ai-interviewer\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
plugins: anyio-4.15.1, socket-0.8.1
collecting ... collected 6 items

tests/test_golden_set_v2.py::test_golden_set_v2_shape_columns_and_balance PASSED [ 16%]
tests/test_golden_set_v2.py::test_golden_set_v2_questions_exist_in_banks PASSED [ 33%]
tests/test_golden_set_v2.py::test_pearson_and_spearman_math PASSED       [ 50%]
tests/test_golden_set_v2.py::test_golden_agreement_on_synthetic_fixtures PASSED [ 66%]
tests/test_golden_set_v2.py::test_partial_fill_handling PASSED           [ 83%]
tests/test_golden_set_v2.py::test_dry_run_makes_zero_network_calls PASSED [100%]

============================== 6 passed in 0.09s ==============================
```

---

## 6. Final Pytest Regression Run
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 275 items / 30 deselected / 245 selected

tests\test_ack_bridge_duplication.py ..                                  [  0%]
tests\test_acknowledgements_banned_words.py ....                         [  2%]
tests\test_addendum_12b.py ....                                          [  4%]
tests\test_addendum_12b_carryover.py ...                                 [  5%]
tests\test_call_logger.py ...                                            [  6%]
tests\test_config.py ..                                                  [  7%]
tests\test_consent_and_deletion.py ....                                  [  8%]
tests\test_cross_question_streaming.py ..                                [  9%]
tests\test_cs_fixtures_evaluation.py .                                   [ 10%]
tests\test_db.py .                                                       [ 10%]
tests\test_decision_engine.py ........                                   [ 13%]
tests\test_difficulty_modes.py .....                                     [ 15%]
tests\test_evaluator.py .............                                    [ 21%]
tests\test_event_loop_heartbeat.py .                                     [ 21%]
tests\test_event_loop_responsiveness.py .                                [ 22%]
tests\test_failure_exemption.py ...                                      [ 23%]
tests\test_failure_injection.py ...........                              [ 27%]
tests\test_fallback_chain.py ....                                        [ 29%]
tests\test_golden_set.py ...                                             [ 30%]
tests\test_golden_set_v2.py ......                                       [ 33%]
tests\test_hr_bank.py ......                                             [ 35%]
tests\test_interview_engine.py .....                                     [ 37%]
tests\test_key_pool.py ......                                            [ 40%]
tests\test_key_rotation_integration.py ....                              [ 41%]
tests\test_key_security_and_health.py ..                                 [ 42%]
tests\test_kokoro_tts.py ...                                             [ 43%]
tests\test_latency_table.py ......                                       [ 46%]
tests\test_lifecycle.py .....                                            [ 48%]
tests\test_multitenancy.py ...                                           [ 49%]
tests\test_natural_speech.py .......                                     [ 52%]
tests\test_pinned_model_policy.py ....                                   [ 53%]
tests\test_planner.py ....                                               [ 55%]
tests\test_prompt12_task1.py .....                                       [ 57%]
tests\test_prompt12_task2.py ....                                        [ 59%]
tests\test_prompt12_task3.py ....                                        [ 60%]
tests\test_prompt12_task4.py ..                                          [ 61%]
tests\test_prompt12_task5.py ....                                        [ 63%]
tests\test_prompt12b_task1.py .........                                  [ 66%]
tests\test_prompt12b_task2.py ....                                       [ 68%]
tests\test_prompt12b_task4.py ......                                     [ 71%]
tests\test_prompt12c_task2.py ..                                         [ 71%]
tests\test_prompt12c_task3.py ...                                        [ 73%]
tests\test_prompt12c_task5.py ..                                         [ 73%]
tests\test_prompt6_features_regression.py .....                          [ 75%]
tests\test_reasoning_stripper.py ......                                  [ 78%]
tests\test_report_prompt13.py ...                                        [ 79%]
tests\test_report_task2.py .......                                       [ 82%]
tests\test_safety_and_limits.py ....                                     [ 84%]
tests\test_score_scaling.py ....                                         [ 85%]
tests\test_scoring_sanity.py .                                           [ 86%]
tests\test_sentence_splitter.py ...                                      [ 87%]
tests\test_speculative_processing.py ......                              [ 89%]
tests\test_static_sleep_audit.py .                                       [ 90%]
tests\test_stt_quality.py ...                                            [ 91%]
tests\test_stt_safety.py ..                                              [ 92%]
tests\test_vad.py .............                                          [ 97%]
tests\test_voice_bakeoff.py ....                                         [ 99%]
tests\test_websocket.py ..                                               [100%]

=============== 245 passed, 30 deselected, 2 warnings in 40.08s ===============
```

---

## 7. Git Diff Stat
```
 data/golden_set/answer_key_DO_NOT_OPEN.csv |  37 ++++
 data/golden_set/for_human_scoring_v2.csv   |  37 ++++
 docs/overnight/N6-report.md                | 205 ++++++++++++++++++++++
 scripts/audit/golden_agreement.py          | 266 +++++++++++++++++++++++++++++
 scripts/audit/score_golden_v2.py           | 168 ++++++++++++++++++
 scripts/generate_golden_v2.py              | 338 +++++++++++++++++++++++++++++++++++
 tests/test_golden_set_v2.py                | 213 ++++++++++++++++++++++
 7 files changed, 1264 insertions(+)
```

---

## 8. Task Checklist Table

| Task | Status | Details / Evidence |
| :--- | :---: | :--- |
| Golden Set v2 authoring | PASS | 36 realistic spoken-style answers authored in Indian English across 3 roles (`customer_support`, `sales_executive`, `software_developer`) × 4 tiers (`strong`, `mediocre`, `weak`, `off-topic`) × 3 answers. All tied to real question IDs in role banks. |
| Human scoring sheet & blind key | PASS | `data/golden_set/for_human_scoring_v2.csv` (shuffled order, blank score columns) and `data/golden_set/answer_key_DO_NOT_OPEN.csv` (`row_id,tier`) created with exact matching row IDs. |
| Agreement tooling (`golden_agreement.py`) | PASS | Computes Pearson r, Spearman rho, MAE, mean bias, tier-ordering accuracy ($\bar{S}_{\text{strong}} > \bar{S}_{\text{mediocre}} > \bar{S}_{\text{weak}} \ge \bar{S}_{\text{off-topic}}$), pairwise concordance, supports partial fills ($\ge 10$ rows), exits non-zero if $r < 0.70$. |
| Model scoring tool (`score_golden_v2.py`) | PASS | Defaults strictly to `--dry-run` (zero network calls, prints estimated calls and tokens). Requires explicit `--live` flag for live runs. Not run with live flag. |
| Offline unit tests | PASS | `tests/test_golden_set_v2.py` (6 tests covering CSV shapes, bank question verification, Pearson/Spearman math, synthetic agreement pass/fail, partial fills, and dry-run zero-socket execution) all passed. |
| Regression test suite | PASS | Full test suite passed: 245 passed (increased from 239 baseline), 30 deselected, 0 failures. |
| Calibration scoring execution | NEEDS HUMAN | Human scoring sheet is prepared for the owner to evaluate the 36 candidate answers in 20–30 minutes to calibrate the evaluator. |
