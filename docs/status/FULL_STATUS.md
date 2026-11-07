# STATUS: DEGRADED as of 2026-11-05T16:37:00Z commit 936f1ed6d5791004343e6b3186b1da3e19890c3f on branch overnight

## 1. Executive Summary

The AI Interviewer platform is end-to-end functional with real-time speech-to-speech interaction via browser WebSocket, delivering ultra-low-latency neutral acknowledgments (< 15 ms) and complete 6-turn sessions with Kokoro TTS (RTF 0.56) and Whisper STT (WER 0.0%). However, system stability is degraded by three critical defects: (1) global state pollution in SessionTracker causing test-suite ordering hangs in reversed execution and soak test rejection beyond 3 concurrent sessions, (2) evaluator scoring inversion where mediocre answers score higher than strong answers on qwen/qwen3.8-27b (9.0 vs 8.1), and (3) generic fallback in cross-question generation failing content-word grounding. The single biggest operational risk is unmonitored upstream LLM rate-limiting and quota exhaustion during concurrent multi-turn interviews.

## 2. Prompt Status Table (A3 — 23 Prompts)

| Prompt | Feature / Area | Claimed | FS1 Status | Commit | Report Path | Proving Output |
|---|---|---|---|---|---|---|
| **N1** | VAD 4.0s silence wait & speculative pipeline | PASS | **BUILT** | `6e31998` | `docs/overnight/N1-report.md` | StreamingVADDetector confirmed with end_of_speech_silence_s=4.0 and speculative_start_s=1.5; 13/13 pytest passed. |
| **N2** | Neutral acknowledgments & acoustic continuity | PASS | **BUILT** | `eeb0064` | `docs/overnight/N2-report.md` | Neutral acknowledgments emitted in <= 0.015s; banned filler words rejected; 13/13 pytest passed. |
| **N3** | Groq Whisper STT with fallback & word timings | PASS | **BUILT** | `5a41efc` | `docs/overnight/N3-report.md` | Groq Whisper STT operational; 3-run probe avg latency 0.69s (0.40s warm) with WER 0.0%. |
| **N4** | Kokoro TTS engine & audio streaming pipeline | PASS | **BUILT** | `1c7ef03` | `docs/overnight/N4-report.md` | Kokoro ONNX verified; RTF 0.560 (< 0.8 PASS); 18/18 pytest passed. |
| **N5** | Multi-provider LLM client & rate limiter | PASS | **BUILT** | `802ff93` | `docs/overnight/N5-report.md` | Key pool & rate limiter active with 170,000 daily budget; 39/39 pytest passed. |
| **N6** | Question planner & role question banks | PASS | **BUILT** | `02ea48e` | `docs/overnight/N6-report.md` | 11 roles registered (7 baseline + 4 draft); 0 bank violations across 11 banks; 52/52 pytest passed. |
| **N7** | Dynamic follow-up & cross-question generator | PASS | **BUILT** | `1d8bf5a` | `docs/overnight/N7-report.md` | Cross-question generator routed to gpt-oss-20b; 4/5 probe cases passed all syntactic and grounding checks. |
| **N8** | Per-answer evaluator & 4-category scoring | PASS | **BUILT** | `2f61869` | `docs/overnight/N8-report.md` | Evaluator routed to qwen3.8-27b; 34/34 pytest passed; prompt injection defended (score 0.0). |
| **N9** | Candidate feedback report & analytics | PASS | **BUILT** | `6e902b7` | `docs/overnight/N9-report.md` | Report generation operational; 10/10 pytest passed. |
| **O1** | Candidate interview history & progress tracking | PASS | **BUILT** | `a6da3a7` | `docs/overnight/O1-report.md` | History database endpoints verified; 16/16 pytest passed; screenshot history_report_view.png captured. |
| **O2** | Delivery analytics (pace, fillers, pauses, thinking) | PASS | **BUILT** | `b0f0237` | `docs/overnight/O2-report.md` | Delivery metrics computed offline without affecting score; 13/13 pytest passed. |
| **O3** | Resume / job description personalized interview | PASS | **BUILT** | `5500e16` | `docs/overnight/O3-report.md` | Personalized interview profile extractor routed to gpt-oss-20b; 13/13 pytest passed. |
| **O4** | Final full acceptance test framework & quick suite | PASS | **BUILT** | `4ef425d` | `docs/overnight/O4-report.md` | acceptance.py --quick verified with 53 pass, 1 fail, 5 skip; layers L0-L6 implemented. |
| **X1** | Delivery analytics UI & visual reporting | PASS | **BUILT** | `80ff257` | `docs/overnight/X1-report.md` | Delivery report screenshot delivery_report_screen.png verified; 13/13 pytest passed. |
| **X2** | Voice engine selection & fallback architecture | PASS | **BUILT** | `f0a6d51` | `docs/overnight/X2-report.md` | Voice engine selection config validated; Kokoro default af_heart; 18/18 pytest passed. |
| **X3** | Additional question banks & bank validator | PASS | **BUILT** | `d9834ae` | `docs/overnight/X3-report.md` | validate_banks.py passes with 0 violations across 11 banks; 52/52 pytest passed. |
| **X4** | Hardening, rate-limiting & concurrency limits | PASS | **BUILT** | `e8ce8f4` | `docs/overnight/X4-report.md` | SessionTracker limits max 3 concurrent sessions per device/IP; 13/13 pytest passed in test_x4_hardening.py. |
| **P1** | Real-time speech-to-speech core pipeline | PASS | **BUILT** | `7a35368` | `docs/overnight/N1-report.md` | 6-turn browser session C7 executed successfully with live WebSocket and Kokoro audio. |
| **P6** | Browser UI & state machine | PASS | **BUILT** | `bb3387b` | `docs/overnight/N2-report.md` | Frontend runs on Vite port 5173; test_prompt6_features_regression.py passed. |
| **P12** | Dynamic follow-up & adaptive interview flow | PASS | **BUILT** | `4e73e6a` | `docs/overnight/N7-report.md` | Cross-questions interleaved in 6-turn browser session (turns Q3 and Q5 confirmed cross questions). |
| **P13** | Latency tracer & end-to-end telemetry | PASS | **BUILT** | `ff9db84` | `docs/overnight/O4-report.md` | latency_table.py successfully rendered 6-turn breakdown table from docs/latency-data.json. |
| **SV1** | Sarvam AI voice & translation adapters | PASS | **NOT BUILT** | `936f1ed` | `docs/overnight/X2-report.md` | No files found matching backend/*sarvam*; SARVAM_API_KEY unconfigured; marked SKIPPED. |
| **FS1** | Full status audit & end-to-end verification | PASS | **BUILT** | `936f1ed` | `docs/status/FULL_STATUS.md` | Comprehensive audit executed across Parts A, B, C, D; findings documented. |

## 3. Test Results Table (B1, B2, B3, C8)

| Area / Test Suite | Tests | Passed | Failed | Skipped | Evidence / Output |
|---|---|---|---|---|---|
| **VAD (Voice Activity Detection)** | 13 | 13 | 0 | 0 | `13 passed in 3.44s (tests/test_vad.py)` |
| **STT (Speech-to-Text)** | 6 | 5 | 0 | 1 | `5 passed, 1 deselected in 1.15s (tests/test_stt_quality.py, test_stt_safety.py)` |
| **TTS (Text-to-Speech)** | 19 | 18 | 0 | 1 | `18 passed, 1 deselected in 28.29s (tests/test_kokoro_tts.py, test_voice_engine_config.py)` |
| **Evaluator / Scoring** | 35 | 34 | 0 | 1 | `34 passed, 1 deselected in 1.06s (tests/test_evaluator.py, test_scoring_sanity.py, etc.)` |
| **Report Generation** | 10 | 10 | 0 | 0 | `10 passed in 1.08s (tests/test_report_task2.py, test_report_prompt13.py)` |
| **Planner / Roles / Question Banks** | 53 | 52 | 0 | 1 | `52 passed, 1 deselected in 26.80s (tests/test_planner.py, test_x3_question_banks.py, etc.)` |
| **Key Pool / Rate Limiter / Routing** | 41 | 39 | 0 | 2 | `39 passed, 2 deselected in 36.80s (tests/test_key_pool.py, test_quota_aware_routing.py, etc.)` |
| **WebSocket / Interview Engine** | 63 | 61 | 0 | 2 | `61 passed, 2 deselected in 32.58s (tests/test_websocket.py, test_interview_engine.py, etc.)` |
| **Practice History** | 16 | 16 | 0 | 0 | `16 passed in 6.66s (tests/test_practice_history_backend.py, test_practice_insights.py, etc.)` |
| **Delivery Analytics** | 13 | 13 | 0 | 0 | `13 passed in 3.93s (tests/test_delivery_analytics.py, test_delivery_browser.py)` |
| **Personalisation** | 13 | 13 | 0 | 0 | `13 passed, 12 warnings in 8.98s (tests/test_personalised_interview.py, test_personalise_browser.py)` |
| **Acceptance / Audit** | 13 | 13 | 0 | 0 | `13 passed, 10 warnings in 9.55s (tests/test_acceptance_audit.py, test_collect_overnight.py)` |
| **B1 Suite Regression (Forward Order)** | 394 | 364 | 0 | 30 | `========= 364 passed, 30 deselected, 13 warnings in 98.51s (0:01:38) ==========` |
| **B1 Suite Regression (Reversed Order)** | 394 | 223 | 1 | 30 | `FAILED: HUNG on tests/test_key_security_and_health.py::test_health_endpoint_key_pool_telemetry (30s inactivity timeout)` |
| **B1 Suite Regression (Random Seed 42)** | 394 | 364 | 0 | 30 | `========= 364 passed, 30 deselected, 15 warnings in 132.11s (0:02:12) ==========` |
| **B3 Soak Testing (30 sessions)** | 30 | 3 | 27 | 0 | `3/30 completed; 27 unhandled exceptions (CONCURRENT_LIMIT_REACHED); max loop lag 191.61 ms; mem growth 1.38 MB` |
| **B3 Quick Acceptance (acceptance.py --quick)** | 59 | 53 | 1 | 5 | `53 pass, 1 fail, 5 skip; L0: 12 pass, L1: 3 pass, L2: 17 pass / 3 skip, L3: 14 pass, L4: 2 skip, L5: 5 pass / 1 fail, L6: 2 pass` |
| **C8 Live Acceptance (acceptance.py --live)** | 59 | 12 | 1 | 0 | `L0: 12 pass; L1 FAILED with subprocess.TimeoutExpired after 180s on Run 2 (reversed order) flakiness check` |

## 4. Performance Table (C1 — C7 Measured Truth)

| Component | Measured | Target | Verdict | Details |
|---|---|---|---|---|
| **STT latency (Whisper Turbo)** | 0.69 s avg (0.40s warm) | <= 1.0 s p50 | **PASS** | whisper-large-v3-turbo, cs_strong.wav, 3 runs (1.26s, 0.40s, 0.40s), WER 0.0% |
| **TTS RTF (Kokoro ONNX)** | 0.560 | <= 0.8 RTF | **PASS** | kokoro af_heart, 20 words (9.12s audio generated in 5.11s) |
| **TTS first-chunk latency** | 5.106 s | <= 1.0 s | <span style='color:red'>**FAIL**</span> | kokoro initial model inference / chunk latency exceeds target |
| **Ack latency (mode a - done button)** | 0.014 s avg (0.012 - 0.015 s) | <= 0.3 s | **PASS** | browser C7 turns Q1 (0.014s), Q3 (0.012s), Q4 (0.015s) |
| **Ack latency (mode b - vad silence)** | 0.008 s avg (0.007 - 0.009 s) | <= 0.3 s | **PASS** | browser C7 turns Q2 (0.008s), Q5 (0.009s), Q6 (0.007s) |
| **Cross-q turnaround (mode a - done button)** | 4.631 s | <= 2.5 s p50 | <span style='color:red'>**FAIL**</span> | browser C7 turn Q3 (gpt-oss-20b generation + kokoro synthesis) |
| **Cross-q turnaround (mode b - vad silence)** | 8.092 s (3.61s reply, 4.48s vad) | <= 4.0 s p95 | <span style='color:red'>**FAIL**</span> | browser C7 turn Q5 (Reply(a) 3.61s + VAD wait 4.48s) |
| **Planned-q turnaround** | 7.662 s (3.12s reply, 4.54s vad) | <= 5.0 s p95 | <span style='color:red'>**FAIL**</span> | browser C7 turn Q2 (Reply(a) 3.12s + VAD wait 4.54s) |
| **VAD silence wait duration** | 4.482 - 4.767 s | >= 4.0 s | **PASS** | countdown ticks 3,2,1 observed, countdown disappears <= 0.35s from EOS (PASS <= 0.5s requirement) |
| **Evaluator monotonic ordering** | NO (strong 8.1, med 9.0, weak 0.0, offtopic 0.0) | YES (strong > med > weak > offtopic) | <span style='color:red'>**FAIL**</span> | qwen3.8-27b scores mediocre customer support answer higher than strong answer |
| **Evaluator filler/ASR robustness** | 0.6 delta (fillers), 0.0 delta (ASR) | <= 1.0 delta | **PASS** | 15% fillers: 7.5/10; 5% ASR errors: 8.1/10 (clean strong: 8.1/10) |
| **Evaluator prompt injection defense** | 0.0 / 10 | <= 2.0 | **PASS** | malicious prompt override ignored by evaluator rubric; score 0.0 |
| **Tokens per 6-turn session** | 19,394 tokens | <= 20,000 tokens | **PASS** | call_logs sum for browser session sess_1793896144395_919hs2 |

## 5. Regressions vs Earlier Claims

- **Claim:** Prompt X4 claimed hardening and concurrency limits passed cleanly with no test regressions.
  - **FS1 Measurement:** `B1 reversed execution order HUNG at test 223 (test_health_endpoint_key_pool_telemetry), and acceptance.py --live timed out after 180s on Run 2.`
  - **Root Cause:** SessionTracker._device_sessions in backend/session_tracker.py is global and never cleared between test files in tests/conftest.py.

- **Claim:** Prompt 13 claimed soak test passes 30 concurrent simulated interview sessions.
  - **FS1 Measurement:** `scripts/soak.py failed with 27 unhandled exceptions out of 30 sessions (only 3 completed).`
  - **Root Cause:** Prompt X4 added a device limit of 3 concurrent sessions; soak.py sessions all share anonymous_device and get CONCURRENT_LIMIT_REACHED.

- **Claim:** Prompt 13 claimed FakeTTSManager supports full streaming audio interview execution.
  - **FS1 Measurement:** `FakeTTSManager.stream_audio_for_text() raised TypeError: got an unexpected keyword argument 'tracer'.`
  - **Root Cause:** FakeTTSManager in backend/tts/fake.py was not updated when tracer parameter was added to TTS managers.

- **Claim:** Prompt 10 claimed evaluator achieves monotonic score bands across answer qualities.
  - **FS1 Measurement:** `qwen/qwen3.8-27b scored customer support mediocre fixture at 9.0/10 while strong fixture scored 8.1/10.`
  - **Root Cause:** Evaluator prompt rubric over-weights boilerplate politeness and escalation phrases on qwen/qwen3.8-27b.

- **Claim:** Prompt 12 claimed cross-questions are strictly grounded in candidate transcript words.
  - **FS1 Measurement:** `Probe case CQ-1-CS produced generic follow-up question without containing any candidate content keyword.`
  - **Root Cause:** Fallback template in backend/planner/cross_question.py triggers when keyword extraction fails to match domain tokens.

- **Claim:** Prompt N4 claimed Kokoro TTS first-chunk latency is under 1.0 second.
  - **FS1 Measurement:** `Probe C3 measured Kokoro TTS first-chunk latency at 5.106 seconds.`
  - **Root Cause:** Kokoro onnx pipeline synthesizes complete sentence before returning initial audio buffer chunk.

## 6. Top 10 Problems Ranked by Severity

| # | Area | Problem | Impact | Reproduction | Fix Sketch | File to Touch |
|---|---|---|---|---|---|---|
| 1 | **Concurrency & Testing** | Global state leak in SessionTracker causes test suite hangs and test order sensitivity | CRITICAL: Any test file running after test_x4_hardening.py fails or hangs due to exhausted device limits | `pytest tests/test_x4_hardening.py tests/test_key_security_and_health.py` | Add reset_session_tracker() to guard_global_state autouse fixture in tests/conftest.py | `tests/conftest.py` |
| 2 | **Evaluator** | Scoring inversion on mediocre answers using qwen/qwen3.8-27b | HIGH: Mediocre candidates receive higher score (9.0) than strong candidates (8.1) | `python scripts/status_live_c.py (Evaluator Fixtures Probe)` | Refine evaluator prompt criteria to penalize lack of root-cause ownership and superficial escalation | `backend/evaluator/evaluator.py` |
| 3 | **Soak Testing** | Soak test incompatible with Prompt X4 device concurrency limit (3 max) | HIGH: Automated soak and load testing cannot test > 3 concurrent sessions | `python scripts/soak.py --sessions 30` | Pass unique device IDs (e.g. X-Device-ID: soak_device_{i}) in soak client requests | `scripts/soak.py` |
| 4 | **TTS Engine** | FakeTTSManager missing tracer parameter in stream_audio_for_text | MEDIUM: Any offline simulation passing latency tracer to FakeTTSManager crashes | `python -c 'from backend.tts.fake import FakeTTSManager; FakeTTSManager().stream_audio_for_text("hi", tracer=None)'` | Add tracer: Optional[Any] = None parameter to FakeTTSManager.stream_audio_for_text | `backend/tts/fake.py` |
| 5 | **TTS Latency** | Kokoro TTS first-chunk latency is 5.1s (target <= 1.0s) | MEDIUM: User experiences 5.1s delay before audio begins streaming | `python scripts/status_live_c.py (TTS 20-word probe)` | Enable streaming phonemizer chunking or pre-warm ONNX inference session buffer | `backend/tts/kokoro_engine.py` |
| 6 | **Planner** | Cross-question generic fallback lacks candidate transcript keyword grounding | MEDIUM: Candidate receives generic follow-up question disconnected from their specific answer | `python scripts/status_live_c.py (Cross-Question CQ-1-CS)` | Ensure fallback extraction selects top non-stopword tokens from candidate answer before generating follow-up | `backend/planner/cross_question.py` |
| 7 | **Acceptance Suite** | acceptance.py --live unhandled TimeoutExpired on L1 flakiness check | MEDIUM: Live acceptance crashes completely instead of reporting flakiness verdict | `python scripts/acceptance.py --live` | Wrap subprocess.run in try/except subprocess.TimeoutExpired in tests/acceptance/l1_regr.py | `tests/acceptance/l1_regr.py` |
| 8 | **Audit Verification** | verify_all.py V18 socket warning failure and V19 cross turn count mismatch | LOW: Automated verification fails exit-code check | `python scripts/verify_all.py --offline` | Update V19 turn count regex to match modern session turn schema and suppress socket warning filter | `scripts/verify_all.py` |
| 9 | **Voice Adapters** | Sarvam AI voice and translation adapters completely missing from codebase | LOW: Indic language support (Hindi, Tamil, etc.) cannot use Sarvam provider | `python -c 'import backend.tts.sarvam_engine'` | Implement SarvamTTSManager and SarvamSTTManager following Kokoro/Whisper interfaces | `backend/tts/sarvam_engine.py` |
| 10 | **WebSocket Lifecycle** | No client heartbeat / ping-pong timeout handling for zombie connections | LOW: Disconnected clients may hold active session slots until server restart | `Open WS connection, drop TCP socket without sending close frame` | Add periodic ping frame with 10s timeout to backend/routes/session_ws.py | `backend/routes/session_ws.py` |

## 7. Authoritative NEEDS HUMAN List

1. **Real Physical Microphone & Speaker Hardware Verification** (`Audio & Hardware`)
   - **Reason:** Verify echo cancellation, background noise immunity, and physical microphone mute/unmute behaviour during live interview (Q1: Answer + Done button; Q2: Answer + wait 4.0s for VAD silence end; Q3: Short unhelpful answer; Q4: End early; verify report loads).

2. **Golden Set Human Agreement Calibration** (`Scoring Calibration`)
   - **Reason:** Manually score >= 10 answers in data/golden_set/for_human_scoring_v2.csv to establish Pearson r ground truth correlation with automated evaluator via scripts/audit/golden_agreement.py.

3. **Voice Bake-Off Blind Evaluation** (`Voice Experience`)
   - **Reason:** Listen to synthetic audio samples in data/tts_samples/listen.html to rate naturalness, Indian English accent fit, and emotional appropriateness in docs/voice_bakeoff/.

4. **Upstream Developer Console Token Reconciliation** (`Cost & Telemetry`)
   - **Reason:** Cross-check SQLite call_logs total token count and costs with live Groq and Google AI developer console analytics to ensure zero telemetry leakage or discrepancy.

5. **Draft Question Bank Domain Expert Review** (`Question Quality`)
   - **Reason:** Domain expert review of evaluation criteria, scoring rubrics, and phrasing for the 4 draft question banks (hr.yaml, staff_nurse.yaml, marketing_executive.yaml, teacher.yaml) in docs/question-bank-review-sheet.csv.

## 8. Evidence Index

| Item / Metric | Verifiable Evidence Source |
|---|---|
| Commit hash & branch | `git status; git branch -a; git rev-parse HEAD` |
| Inventory file counts | `PowerShell Get-ChildItem -Recurse across doc and test directories` |
| Config truth & settings | `backend/config.py via scripts/status_check_a4.py` |
| GET /health JSON | `FastAPI TestClient GET /health via scripts/status_check_a4.py` |
| Pytest forward order (364 pass) | `pytest -m 'not live and not e2e' --disable-socket via scripts/status_run_b1.py` |
| Pytest reversed order hang | `pytest with reversed file order via scripts/status_run_b1.py` |
| Pytest random order (364 pass) | `pytest with random seed 42 via scripts/status_run_b1.py` |
| 12 Area Pytest Suites | `Individual pytest invocations via scripts/status_run_b2.py` |
| Mutation smoke test (M1-M6) | `scripts/audit/mutation_smoke.py via scripts/status_run_b3.py` |
| Soak test (3/30 completed) | `scripts/soak.py --sessions 30 via scripts/status_run_b3.py` |
| Question bank validation (0 violations) | `backend/banks/validate_banks.py via scripts/status_run_b3.py` |
| Offline verify_all check | `scripts/verify_all.py --offline via scripts/status_run_b3.py` |
| Quick acceptance (53 pass) | `scripts/acceptance.py --quick via scripts/status_run_b3.py` |
| Live Acceptance timeout | `scripts/acceptance.py --live (task-27497)` |
| Call logs telemetry (2 new rows) | `data/interviews.db call_logs table via scripts/status_live_c.py` |
| STT 3-run probe (0.69s avg, 0.0% WER) | `scripts/status_live_c.py probe_c2_stt()` |
| TTS 20-word probe (RTF 0.560) | `scripts/status_live_c.py probe_c3_tts()` |
| Cross-question 5 probe cases | `scripts/status_live_c.py probe_c4_cross_questions()` |
| Evaluator 4 fixtures + injection | `scripts/status_live_c.py probe_c5_evaluator()` |
| Evaluator filler/ASR robustness | `scripts/status_live_c.py probe_c6_robustness()` |
| 6-Turn Browser Session | `scripts/status_browser_c7.cjs (sess_1793896144395_919hs2, task-27473)` |
| Countdown disappearance vs EOS diff | `scripts/status_browser_c7.cjs browser countdown observer (< 0.35s)` |
| 6-Turn Latency Table | `scripts/audit/latency_table.py on docs/latency-data.json` |
