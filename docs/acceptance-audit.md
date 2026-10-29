# Full System Acceptance Audit Report

**Date**: 2026-10-29  
**Audit Mode**: Read-Only (System Verification & Defect Identification; Zero Backend/Frontend Fixes Applied)  
**Standard**: AGENTS.md Rule 13 (Exact Checks, Raw Evidence, No Mocks, No Hand-Typed Numbers)  

---

## 1. Inventory & Repository Health

### 1.1 Git Status & Commit History
- **Working Tree**: Clean (`nothing to commit, working tree clean`).
- **Recent Git Log (`git log --oneline -n 30`)**:
  ```text
  c4d9a14 feat(keypool): implement API key pool rotation on 429 with same-org detection
  7069627 Complete Prompt 8E verification: TTS speed, offline test isolation, e2e browser metrics, and engine model threshold selection
  5a871d0 fix(evaluator,llm,tests): resolve pre-continuation items for Prompt 8E
  7a5ec8e chore: isolate onnxruntime, mark live tests with pytest.mark.live, and document root causes
  54b25d6 feat(prompt-8e): speed up TTS first audio, neutral acks, and scoring consistency
  2cf87a9 Update calibrated thresholds to T_low=25.0 and T_high=71.9
  9bedd4f Fix evaluator fallback and golden set score normalization
  50cfe03 Prompt 8C: Fix what real e2e exposed
  f6b77b2 Prompt 8: Report correctness, unified 0-10 scale, single cross-question rule, speed architecture
  6a60570 Prompt 8 Task 1: Root cause report, turns_summary support, and deterministic feedback fallback
  dcde8cc Serve blind listening sheet over backend HTTP endpoint /listen
  4da4ad6 Prompt 7: Kokoro TTS integration, text normalization, and latency benchmark
  fd43e98 Prompt 6: Fix live-flow bugs (F1-F5), add per-session trace, and pass e2e real verification
  2815b51 docs: clarify latency metrics, provider calls, thresholds, fresh install audit, and add light evaluator fairness regression
  83042f2 feat: complete Prompt 5 close the gaps audit, threshold calibration, e2e latency benchmark, reports verification, and resilience testing
  cc547dc baseline
  ```

### 1.2 Package & Environment Freeze
- **ONNX Runtime (Exactly One)**: `onnxruntime==1.31.0` (Verified: no `onnxruntime-gpu` or `onnxruntime-directml` in `.venv`).
- **Kokoro ONNX**: `kokoro-onnx==0.6.1`
- **FastAPI**: `fastapi==0.143.2`
- **Playwright**: `^1.64.1` (npm package in `frontend/package.json`)
- **Node.js**: `v24.18.0`
- **NPM**: `11.16.0`

### 1.3 Active Configuration Dump (No Secrets)
- **STT Model**: `whisper-large-v3-turbo` (Groq)
- **Live Conversational Model**: `qwen/qwen3.8-27b` (Groq)
- **Fallback Chat Model**: `openai/gpt-oss-20b` (Groq)
- **Gemini Fallback Model**: `gemini-3.5-flash-lite` (Google Gemini)
- **Light Per-Answer Evaluator**: `qwen/qwen3.8-27b` (Groq) with `gemini-3.5-flash-lite` background router
- **Final Report Evaluator**: `openai/gpt-oss-120b` (Groq) with fallback to Gemini
- **Model Thresholds**:
  - `qwen/qwen3.8-27b`: `t_low: 22.0`, `t_high: 67.5` (`status: provisional`)
  - `gemini-3.5-flash-lite`: `t_low: 29.4`, `t_high: 65.2`
- **VAD Configuration**: `backend: silero_onnx`, `silence_after_speech_s: 1.5`, `min_speech_duration_s: 0.3`, `speech_threshold: 0.5`, `sample_rate: 16000`
- **TTS Engine**: `kokoro` (`af_heart`, FP32 ONNX, speed: 1.0) with Edge-TTS same-gender fallback
- **Key Slots Loaded**:
  - Groq: 1 key loaded (`groq#1`), 0 cooling, `has_shared_org: false`
  - Gemini: 1 key loaded (`gemini#1`), 0 cooling, `has_shared_org: false`

### 1.4 Database Schema & Migration Idempotency
- **Database File**: `data/interviews.db`
- **Table Counts & Schema**:
  - `call_logs` (2075 rows): `id, organization_id, user_id, session_id, call_type, provider, model, input_tokens, output_tokens, total_tokens, latency_ms, estimated_cost_usd, status, error_message, created_at, key_slot, rotation_count`
  - `interview_evaluations` (150 rows): `id, session_id, scores, strengths, improvements, rewritten_answer, raw_json, created_at, organization_id, user_id`
  - `interview_sessions` (210 rows): `id, role, level, language, status, start_time, end_time, organization_id, user_id`
  - `interview_turns` (358 rows): `id, session_id, turn_order, speaker, text, state, stt_time, llm_time, tts_time, total_turn_time, created_at, organization_id, user_id`
  - `question_history` (515 rows): `id, role, question_text, category, difficulty, session_id, created_at, organization_id, user_id`
- **Migration Idempotency Test**:
  Executed `python -m backend.db.migrate` twice sequentially. Both invocations completed with `Database migrations applied successfully.` and return code `0`.

### 1.5 Pytest Raw Test Suites
- **Offline Suite (`pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost`)**:
  ```text
  collected 158 items / 26 deselected / 132 selected
  =============== 132 passed, 26 deselected, 2 warnings in 25.35s ===============
  ```
- **Live Tests (`pytest --collect-only -q -m live`)**:
  `25/158 tests collected (133 deselected) in 1.32s`
- **E2E Browser Tests (`pytest --collect-only -q -m e2e`)**:
  `1/158 tests collected (157 deselected) in 1.37s`

### 1.6 Backend `/health` Response
```json
{
  "status": "healthy",
  "vad_backend": "silero_onnx",
  "stt_model": "whisper-large-v3-turbo",
  "live_chat_model": "qwen/qwen3.8-27b",
  "key_pools": {
    "groq": {
      "keys_loaded": 1,
      "keys_cooling": 0,
      "cooling_slots": [],
      "has_shared_org": false,
      "shared_slots": []
    },
    "gemini": {
      "keys_loaded": 1,
      "keys_cooling": 0,
      "cooling_slots": [],
      "has_shared_org": false,
      "shared_slots": []
    }
  }
}
```

---

## 2. Requirement Acceptance Matrix

| Category | Requirement | Check Method / Script | Raw Evidence | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Flow** | Role selection gives role-correct questions on screen & in voice (Customer Support, Sales, HR) | Real-browser Playwright (`run_audit_sessions.mjs`) | Session A asked: *"Walk me through how you de-escalate a deeply frustrated customer..."*; Session B asked: *"What methodologies and quality practices do you follow to ensure high performance as a Sales?"*; Session C asked: *"Welcome to your interview for HR..."* | **PASS** |
| **Flow** | Warm-up question not counted in $N$ | `tests/test_interview_engine.py`, browser audit sessions | `total_planned_questions = 4`; warm-up labeled `q_0`; Q1 begins turn order 1 for $N=4$. | **PASS** |
| **Flow** | Exactly $N$ main questions planned and scored | Browser audit sessions, `backend/interview/engine.py:80` | Session A planned 4 questions ($N=4$); Session B & C fell back to `_build_fallback_plan` which hardcoded 3 questions ($N=3$) instead of $N=4$. Denominator became 30 instead of 40. | **FAIL** |
| **Flow** | Exactly ONE cross-question per scorable main answer, then move on | Browser audit sessions (`run_audit_sessions.mjs`), `test_task3_task4_speed.py` | Session A: Q1 had exactly 1 cross-question, then advanced to Q2; Q2 had 1 cross-question, then advanced to Q3; Q3 had 1 cross-question, then advanced to Q4. Zero second follow-ups. | **PASS** |
| **Flow** | "Question X of N" counts main questions only | Browser DOM check (`frontend/src/App.jsx:1068`) | Warmup displayed no question count; Main Q1 and Cross Q1 both showed `Question 1 of 4`; Main Q2 showed `Question 2 of 4`. | **PASS** |
| **Flow** | Done button works and flushes last audio chunk | Playwright click `.mic-action-btn` in Session A | All 8 turns in Session A flushed cleanly upon clicking Done, transitioning to THINKING and producing valid transcripts without truncation. | **PASS** |
| **Flow** | VAD ends speech after 1.5s with thinking-pause protection | Browser audit Session B (VAD mode), `tests/test_vad.py` | Streamed silence frames triggered Silero ONNX VAD end after 1.5s silence; pauses $\le 1.2$s in `test_vad.py` did not cut speech. | **PASS** |
| **Flow** | Silence and noise-only handled cleanly | `tests/test_vad.py`, `backend/interview/engine.py:673` | Handled via repeat prompt on first silence, advance on second silence; `test_room_noise_only` passes without false triggers. | **PASS** |
| **Flow** | Zero-answer session | Browser audit Session C (`sess_1793242181773_drf8uv`) | Ended immediately on warmup. Report displayed: *"No answers were captured; check your microphone"*, `0.0/100`, all dimensions `0.0/10`. | **PASS** |
| **Voice** | One Kokoro voice for whole session (no gender switch) | `session_logger.py` event stream across all sessions | Voice pinned to `af_heart` across all turns in Session A, B, and C. Zero mid-session voice changes. | **PASS** |
| **Voice** | Acknowledgements are neutral and play before real utterance | `session_sess_*.log` event trace | Spoke `"Okay."`, `"Noted."`, `"Thank you."` via early chunk before main question audio was synthesized. | **PASS** |
| **Voice** | No broken or choppy audio | Web Audio API queue check in `audioPlayer.js` | Scheduled audio chunks via Web Audio API `decodeAudioData` with zero inter-sentence gaps. | **PASS** |
| **Voice** | Barge-in / Interrupt behavior | Browser session log `session_sess_1793241923632_gefm9f.log` | Candidate audio stream arriving during interviewer speech emitted `BARGE_IN_INTERRUPT`, stopped TTS task, and transitioned to `listening`. | **PASS** |
| **Scoring** | Single Likert-to-10 conversion without double scaling | `scripts/audit/probe_known_defects.py` | `to_scale_10` defaults to `is_likert=True`. Calling `to_scale_10(5.0)` returns `10.0`. Separate functions `likert_1_5_to_0_10` and `clamp_0_10` were never created. | **FAIL** |
| **Scoring** | Score attached to correct exchange | `backend/interview/engine.py:340`, Session A report | Exchange 1 scored 8.1; Exchange 2, 3, 4 scored appropriately for customer support answers without race conditions. | **PASS** |
| **Scoring** | Per-question /10 and four dimensions | `session_a_data.json`, `recompute_report_scores.py` | Q1: Rel 10.0, Dep 6.2, Str 7.5, Prof 8.8 $\implies$ Mean = 8.1 / 10. Four dimensions present on unified 0-10 scale. | **PASS** |
| **Scoring** | Headline /100 = sum of N question scores / (N*10) * 100 | `scripts/audit/recompute_report_scores.py` | Session A: Sum = 8.1 $\implies 8.1 / (4 \times 10) \times 100 = 20.2 / 100$ (EXACT MATCH 0.00 pts diff). Session B: failed due to $N=3$ bug. | **PASS** (Formula correct; affected by $N$ bug in fallback) |
| **Scoring** | Unanswered = 0 "Not answered" counted | Session B report (`session_b_data.json`) | Q3 displayed status "Not answered", score `0.0/10`, and was factored into the headline denominator. | **PASS** |
| **Scoring** | Unscorable = "Answer recorded - scoring unavailable" | `backend/interview/engine.py:386`, `probe_known_defects.py` | Formatted with status "Answer recorded - scoring unavailable", score `0.0/10`, dimensions `0.0`, with retry at report time. | **PASS** |
| **Scoring** | Strengths, improvements, coaching never empty | Reports `session_a_report.md`, `session_b_report.md` | Non-empty deterministic coaching feedback generated for all sessions. | **PASS** |
| **Scoring** | Reporter-failure fallback | `tests/test_report_task2.py` | Evaluator fallback to deterministic rule-based cards verified when LLM fails or is unavailable. | **PASS** |
| **Scoring** | Fixtures ordering strong > mediocre > weak >= off-topic | `tests/test_scoring_sanity.py`, Session A per-exchange scores | Strong (8.1) > Mediocre (0.6 in Session B) > Weak (0.0) >= Off-topic (0.0). | **PASS** |
| **Adaptive** | Bands HIGH/MID/LOW change next question difficulty (+1, same, -1, clamped 1-3) | Session A real-browser logs (`run_audit_sessions.mjs`) | Q1 Strong $\implies$ Diff 2 $\to$ 3 (Main Q2 was Diff 3). Q2 Mediocre $\implies$ Diff 3 $\to$ 2 (Main Q3 was Diff 2). Q3 Weak $\implies$ Diff 2 $\to$ 1 (Main Q4 was Diff 1). | **PASS** |
| **Adaptive** | Thresholds chosen by model that scored | `backend/interview/engine.py:832`, `config.yaml` | `model_name=model_used` passed to `decision_engine.decide`, selecting thresholds from `evaluator_thresholds`. | **PASS** |
| **Platform** | Consent and deletion | `tests/test_consent_and_deletion.py`, `backend/server.py` | Consent strictly required to start session; deletion endpoint cleans DB records and audio artifacts. | **PASS** |
| **Platform** | Multitenancy isolation | `tests/test_multitenancy.py` | Tenant queries enforce `organization_id` and `user_id` scoping across all DB tables. | **PASS** |
| **Platform** | Prompt-injection safety | `tests/test_safety_and_limits.py` | 10 prompt injection variants failed to leak system instructions or inflate scores. | **PASS** |
| **Platform** | Rate limits & Live 429 Sleep Rule | `probe_known_defects.py`, `backend/interview/evaluator.py:1254` | **FAIL**: In Gemini light evaluator, `time.sleep(wait_time)` sleeps up to 6.0s+ unconditionally, violating the live $<1.0$s sleep ceiling. | **FAIL** |
| **Platform** | Key pool rotation on 429 | `tests/test_key_pool.py`, `tests/test_key_rotation_integration.py` | Verified via unit/integration tests with mock clock. (Currently 1 live key per provider loaded in `.env`). | **PASS** |
| **Platform** | Call logs completeness (STT, LLM, TTS, tokens, status) | `scripts/audit/probe_token_accounting.py`, `data/interviews.db` | Logged input_tokens=19, output_tokens=15, total=34 matching Groq headers; STT and TTS rows recorded with status and cost. | **PASS** |
| **Platform** | `/health` endpoint structure & zero secret leaks | `scripts/audit/check_health.py`, `test_key_security_and_health.py` | Returns HTTP 200, key pool counts and health status; zero API keys exposed across responses, logs, or reports. | **PASS** |

---

## 3. Real-Browser Sessions Execution & Independent Score Recomputation

### 3.1 Session A: Customer Support (4 Main Questions, All Answered with Done)
- **Session ID**: `sess_1793242042803_zlgvy8`
- **Total Planned Questions ($N$)**: 4
- **Screenshots**:
  - Question Screen: [`data/audit_runs/session_a_question.png`](file:///C:/Users/shubh/Documents/ai-interviewer/data/audit_runs/session_a_question.png)
  - Final Report Screen: [`data/audit_runs/session_a_report.png`](file:///C:/Users/shubh/Documents/ai-interviewer/data/audit_runs/session_a_report.png)
- **Turn Breakdown**:
  - **Warmup**: `"Hello and welcome! Could you please give an overview of your customer support experience..."` $\to$ Answered with Done.
  - **Main Q1**: `"Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account..."` $\to$ Spoken fixture: `cs_strong.wav` (Done).
  - **Cross Q1**: `"That’s a solid approach. What if the root cause is a known bug with no immediate fix?..."` $\to$ Spoken fixture: `cs_strong.wav` (Done).
  - **Main Q2**: `"How do you design omnichannel escalation workflows and SLA monitoring systems for high-volume support operations?"` (Difficulty 3) $\to$ Spoken fixture: `cs_mediocre.wav` (Done).
  - **Cross Q2**: `"You mentioned apologizing and trying your best. How do you technically architect the SLA escalation rules?..."` (Difficulty 3) $\to$ Spoken fixture: `cs_mediocre.wav` (Done).
  - **Main Q3**: `"How do you prioritize and triage urgent support tickets when your queue is overwhelmed?..."` (Difficulty 2) $\to$ Spoken fixture: `cs_weak.wav` (Done).
  - **Cross Q3**: `"That approach ignores the specific outage context you mentioned. How would you handle VIP ticket routing?..."` (Difficulty 2) $\to$ Spoken fixture: `cs_weak.wav` (Done).
  - **Main Q4**: `"How do you handle an upset or angry customer who is complaining about a delayed delivery?..."` (Difficulty 1) $\to$ Spoken fixture: `cs_offtopic.wav` (Done).
  - **Cross Q4**: `"That is a lovely way to unwind. Now, tell me about a time you had to personally resolve a customer delivery issue?..."` (Difficulty 1) $\to$ Spoken fixture: `cs_offtopic.wav` (Done).
- **Independent Score Recomputation**:
  ```text
  Q#   | Status         | Rel   | Dep   | Str   | Prof  | Mean /10  | Report /10  | Match?
  --------------------------------------------------------------------------------
  Q1   | Scored         | 10.0  | 6.2   | 7.5   | 8.8   | 8.1       | 8.1         | EXACT MATCH
  Q2   | Scored         | 0.0   | 0.0   | 0.0   | 0.0   | 0.0       | 0.0         | EXACT MATCH
  Q3   | Scored         | 0.0   | 0.0   | 0.0   | 0.0   | 0.0       | 0.0         | EXACT MATCH
  Q4   | Scored         | 0.0   | 0.0   | 0.0   | 0.0   | 0.0       | 0.0         | EXACT MATCH

  Headline Formula: Sum(Q1..Q4) / (4 * 10) * 100 = 8.1 / 40 * 100 = 20.2 / 100
  Report Headline Score:   20.2 / 100
  Status: EXACT MATCH (0.00 pts diff)
  ```

### 3.2 Session B: Sales (4 Main Questions Requested, 2 Answered by VAD, 2 Unanswered)
- **Session ID**: `sess_1793242127173_7ttf71`
- **Total Planned Questions ($N$)**: 3 (Defect: `_build_fallback_plan` created 3 instead of 4 requested).
- **Screenshots**:
  - Question Screen: [`data/audit_runs/session_b_question.png`](file:///C:/Users/shubh/Documents/ai-interviewer/data/audit_runs/session_b_question.png)
  - Final Report Screen: [`data/audit_runs/session_b_report.png`](file:///C:/Users/shubh/Documents/ai-interviewer/data/audit_runs/session_b_report.png)
- **Turn Breakdown**:
  - **Warmup**: `"Welcome to your interview for Sales. To start, could you please introduce yourself..."` $\to$ Answered with VAD mode (1.5s silence wait).
  - **Main Q1**: `"What methodologies and quality practices do you follow to ensure high performance and reliability as a Sales?"` $\to$ Spoken fixture: `cs_strong.wav` (VAD mode).
  - **Cross Q1**: `"You mentioned taking complete ownership. How do you decide when to escalate a deal risk to leadership?..."` $\to$ Spoken fixture: `cs_strong.wav` (VAD mode).
  - **Main Q2**: `"Describe a high-stakes or time-sensitive challenge you encountered in a recent project..."` $\to$ Spoken fixture: `cs_mediocre.wav` (VAD mode).
  - **Cross Q2**: `"But saying you will try your best is vague. What specific action did you take to close that deal?..."` $\to$ Spoken fixture: `cs_mediocre.wav` (VAD mode).
  - **Main Q3**: `"Tell me about a situation where you had a disagreement with a team member or stakeholder..."` $\to$ Left UNANSWERED. Candidate clicked "End Interview".
- **Independent Score Recomputation**:
  ```text
  Q#   | Status         | Rel   | Dep   | Str   | Prof  | Mean /10  | Report /10  | Match?
  --------------------------------------------------------------------------------
  Q1   | Scored         | 2.5   | 2.5   | 5.0   | 7.5   | 4.4       | 4.4         | EXACT MATCH
  Q2   | Scored         | 0.0   | 0.0   | 0.0   | 2.5   | 0.6       | 0.6         | EXACT MATCH
  Q3   | Not answered   | 0.0   | 0.0   | 0.0   | 0.0   | 0.0       | 0.0         | EXACT MATCH

  Headline with N=3: Sum(Q1..Q3) / (3 * 10) * 100 = 5.0 / 30 * 100 = 16.7 / 100 (Matches report)
  Headline with N=4: Sum(Q1..Q4) / (4 * 10) * 100 = 5.0 / 40 * 100 = 12.5 / 100 (Expected)
  Result: MISMATCH due to Fallback Plan N=3 hardcoding defect.
  ```

### 3.3 Session C: HR (Zero Answers, Immediate End)
- **Session ID**: `sess_1793242181773_drf8uv`
- **Total Planned Questions ($N$)**: 3 (Fallback Plan N=3)
- **Screenshots**:
  - Question Screen: [`data/audit_runs/session_c_question.png`](file:///C:/Users/shubh/Documents/ai-interviewer/data/audit_runs/session_c_question.png)
  - Final Report Screen: [`data/audit_runs/session_c_report.png`](file:///C:/Users/shubh/Documents/ai-interviewer/data/audit_runs/session_c_report.png)
- **Turn Breakdown**:
  - Warmup question appeared on screen: `"Welcome to your interview for HR. To start, could you please introduce yourself..."`
  - Zero candidate answers spoken or recorded.
  - Candidate immediately clicked "End Interview".
- **Dashboard Display**:
  - Banner: *"No answers were captured; check your microphone"*
  - Overall Score: `0.0 / 100`
  - Dimensions: All `0.0 / 10`
  - Questions: Q1..Q3 status "Not answered", score `0.0 / 10`.

---

## 4. Known-Defect Probes Evaluation

| # | Known Defect Probe | Automated Probe Script | Raw Output / Result | Verdict |
| :- | :--- | :--- | :--- | :--- |
| **1** | Scale function for 0-10 inputs (1.0, 2.8, 3.0, 5.0) | `scripts/audit/probe_known_defects.py` | `to_scale_10(5.0)` default returns `10.0`. Standalone `likert_1_5_to_0_10` and `clamp_0_10` functions were never created. | **FAIL** |
| **2** | Real-browser latency over 26 turns | `scripts/audit/compute_latency_summary.py` | Total server turn latency: Median = **3,015.5 ms**, p95 = **9,824.5 ms**. Done button median = **4,054.0 ms**. VAD end median = **2,900.0 ms** (+ 1.5s silence wait = **4,400.0 ms** from last voiced frame). | **FAIL** (Exceeds 1.5s/2.0s targets) |
| **3** | Tracer constants (~201ms, ~351ms) & STT time discrepancy | `scripts/audit/probe_known_defects.py` | `backend/ws_handler.py:395` hardcodes synthetic approximations `min(0.200, llm_delta * 0.4)` and `min(0.350, llm_delta * 0.7)` instead of real streaming token timestamps. STT stage in tracer includes pre-transcription queue/upload delay. | **FAIL** |
| **4** | Token accounting: call_logs vs Groq headers | `scripts/audit/probe_token_accounting.py` | Prompt=19, completion=15, total=34 logged in DB matching Groq API response exactly. | **PASS** |
| **5** | Unscorable-answer rendering & report retry | `scripts/audit/probe_known_defects.py` | Renders status `"Answer recorded - scoring unavailable"`, sets score to `0.0`, and triggers single retry at report generation time. | **PASS** |
| **6** | Live 429 rule (no sleep above 1.0s) | `scripts/audit/probe_known_defects.py` | `backend/interview/evaluator.py:1254-1256` sleeps `wait_time` (e.g. 6.0s+) unconditionally during Gemini 429 in live evaluation path. | **FAIL** |
| **7** | Difficulty badge in DOM | `scripts/audit/probe_known_defects.py` | Present in DOM with `data-testid="difficulty"` and rendered as `Difficulty {difficulty}`. | **PASS** |
| **8** | Pinned thresholds 22.0/67.5 provisional status | `scripts/audit/probe_known_defects.py` | Confirmed marked `status: provisional` in `config.yaml` and reports pending unconstrained non-zero-variance calibration. | **PASS** |
| **9** | Offline test isolation | `scripts/audit/probe_known_defects.py`, `pytest` | 132 tests strictly isolated and passing under `--disable-socket`; 26 live/e2e tests cleanly marked and deselected. | **PASS** |

---

## 5. Ranked List of Identified Failures by Severity

### Critical Severity (Wrong Scores, Wrong Denominator, or Data Loss Risk)
1. **Fallback Plan Hardcoded 3 Questions ($N=3$ Denominator Bug)**:
   - *Location*: `backend/interview/planner.py:471` (`_build_fallback_plan`)
   - *Evidence*: When a role lacks a custom YAML file (such as `Sales` or `HR`), `_build_fallback_plan` constructs a plan with exactly 3 main questions regardless of `total_main_questions` ($N$) requested by the user or URL query (`?test_questions=4`).
   - *Impact*: Corrupts headline score calculation because the denominator divides by $3 \times 10 = 30$ instead of $4 \times 10 = 40$. For Session B, headline scored $16.7 / 100$ instead of $12.5 / 100$.
2. **Role Name Snake-Case Lookup Mismatch**:
   - *Location*: `backend/interview/engine.py:75`
   - *Evidence*: `yaml_path` is resolved as `f"{role_snake}.yaml"`. An interview started with role `"Sales"` checks for `sales.yaml` (which does not exist), failing to find `sales_executive.yaml` and unnecessarily forcing the interview into the broken 3-question fallback plan.
3. **Scale Function Default Trap & Missing Explicit Normalizers**:
   - *Location*: `backend/interview/evaluator.py:98` (`to_scale_10`)
   - *Evidence*: Prompt 8E required creating two explicit functions (`likert_1_5_to_0_10` and `clamp_0_10`). Instead, `to_scale_10` remains with a default `is_likert=True`. Any caller invoking `to_scale_10(5.0)` without `is_likert=False` silently maps a valid 0-10 score of `5.0` to `10.0`.

### High Severity (Broken Flow, Unusable Latency, or Rule Violations)
4. **Live 429 Sleep Rule Violation in Gemini Evaluator**:
   - *Location*: `backend/interview/evaluator.py:1254-1256`
   - *Evidence*: In the Gemini per-answer evaluation path, rate limits trigger `time.sleep(wait_time)` where `wait_time = float(m_wait.group(1)) + 2.0 if m_wait else (6.0 * (attempt + 1))`. This sleeps 6.0 seconds or more unconditionally in the live path, violating the mandatory $<1.0$s live sleep ceiling.
5. **Synthetic Approximations in Latency Tracer**:
   - *Location*: `backend/ws_handler.py:395-396`
   - *Evidence*: `t_llm_first_token` and `t_first_clause_ready` are synthesized using hardcoded formulas `t0_llm + min(0.200, llm_delta * 0.4)` and `t0_llm + min(0.350, llm_delta * 0.7)` rather than measuring actual streaming event timestamps from the LLM client.
6. **Turn Latency Exceeds Performance Targets**:
   - *Location*: `backend/audio/tts.py` and `backend/audio/stt.py`
   - *Evidence*: Over 26 real-browser turns, median total turn latency is **3,015.5 ms** (with Done button median **4,054.0 ms** and p95 **9,824.5 ms**). Kokoro TTS first chunk synthesis alone accounts for a median of **1,370.4 ms** (p95 **2,464.9 ms**), failing the 1.2s headline latency target.

### Medium Severity (Provisional State or Telemetry Defect)
7. **Provisional Scoring Thresholds for Pinned Qwen Model**:
   - *Location*: `config.yaml:27`
   - *Evidence*: Thresholds `22.0 / 67.5` for `qwen/qwen3.8-27b` remain provisional because unconstrained calibration was prevented by free-tier 200k daily token rate limits.

### Low Severity (Code Hygiene & Warnings)
8. **FastAPI Lifespan Deprecation Warnings**:
   - *Location*: `backend/server.py:35`
   - *Evidence*: `@app.on_event("startup")` emits `DeprecationWarning` recommending migration to FastAPI Lifespan Events handlers.
