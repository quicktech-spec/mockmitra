# Final Full-System Acceptance Test Report (N10)
- **Execution Timestamp (UTC)**: `2026-11-04T06:53:16.514847+00:00`
- **Git Branch**: `overnight`
- **Git Commit Hash**: `6b49d197a50bc3cedebff3c41124cc4258e65442`
- **Models & Providers Evaluated**: Groq Whisper Turbo (STT), Qwen 2.5 32B / 70B (LLM & Evaluator), Kokoro ONNX (TTS), Edge-TTS (Fallback)
- **Total Live Tokens Recorded**: `5697` (Budget limit: 60,000)
- **Total Duration**: `301.42s`

## 1. Layer-by-Layer Summary
| Layer | Description | PASS | FAIL | SKIPPED | NOT BUILT | Total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **L0** | Layer L0 | 12 | 0 | 0 | 0 | 12 |
| **L1** | Layer L1 | 2 | 1 | 0 | 0 | 3 |
| **L2** | Layer L2 | 17 | 0 | 3 | 0 | 20 |
| **L3** | Layer L3 | 10 | 0 | 0 | 0 | 10 |
| **L4** | Layer L4 | 0 | 0 | 2 | 0 | 2 |
| **L5** | Layer L5 | 5 | 1 | 0 | 0 | 6 |
| **L6** | Layer L6 | 2 | 0 | 0 | 0 | 2 |

## 2. Test Execution Matrix
| Test ID | Req | Status | Expected | Actual | Evidence |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `T-L0-ENV-01` | `R19` | **PASS** | Python 3.12.x | Python 3.12.10 | System running Python 3.12.10 executable C:\Users\shubh\Documents\ai-interviewer |
| `T-L0-ENV-02` | `R19` | **PASS** | No broken requirements found | No broken requirements found. | pip check passed with returncode 0 |
| `T-L0-ENV-03` | `R18` | **PASS** | Node >= 18 installed and frontend/node_modules present | Node v24.18.0; node_modules=exists | node_modules at C:\Users\shubh\Documents\ai-interviewer\frontend\node_modules |
| `T-L0-ENV-04` | `R19` | **PASS** | Ports 8000/5173 free or accessible | port 8000: free, port 5173: free | Checked 127.0.0.1:8000 (available), 127.0.0.1:5173 (available) |
| `T-L0-ENV-05` | `R06` | **PASS** | eos_silence == 4.0 and spec_start < eos_silence | eos_silence=4.0s, no_speech=10.0s, max_ans=180.0s, spec_start=1.5s | Loaded settings from backend.config: eos_silence=4.0s, no_speech=10.0s, max_ans= |
| `T-L0-ENV-06` | `R08` | **PASS** | Kokoro ONNX (>50MB), voices-v1.0.bin (>10MB), Silero VAD loadable | kokoro=found, voices=found, silero=loaded | Model verification: kokoro=found, voices=found, silero=loaded |
| `T-L0-ENV-07` | `R14` | **PASS** | GROQ_API_KEY or GROQ_API_KEYS configured | Found key names: ['EVALUATION_MODEL', 'GEMINI_API_KEY', 'GROQ_API_KEY', 'LIVE_CHAT_MODEL', 'STT_MODEL', 'TTS_VOICE_EN', 'TTS_VOICE_HI'] (values omitted) | 7 key entries defined; zero secrets leaked |
| `T-L0-ENV-08` | `R19` | **PASS** | Disk free space >= 2.0 GB | 100.97 GB free | shutil.disk_usage reports 100.97 GB free on target drive |
| `T-L0-ENV-09` | `R19` | **PASS** | git branch and commit resolvable | branch='overnight', commit='6b49d19' | Git revision: overnight@6b49d19 |
| `T-L0-ENV-10` | `R16` | **PASS** | Tables sessions/interview_sessions, turns/interview_turns, call_logs exist | Found tables: ['interview_sessions', 'interview_turns', 'interview_evaluations', 'question_history', 'call_logs'] | SQLite database at C:\Users\shubh\Documents\ai-interviewer\data\interviews.db ve |
| `T-L0-ENV-11` | `R09` | **PASS** | 7 banks verified with 0 violations found | Total Banks Scanned : 7, Total Violations    : 0 | ================================================================================ |
| `T-L0-ENV-12` | `R09` | **PASS** | >= 7 roles registered and 'hr' present | Registered roles (7): ['bank_po', 'customer_support', 'hr', 'sales_executive', 'software_developer', 'staff_nurse', 'teacher']; hr_draft=True | Role registry loaded 7 roles; HR status: is_draft=True |
| `T-L1-REGR-01` | `R13` | **PASS** | >= 250 passed, 0 failed, returncode 0 | 252 passed, 0 failed in 60.24s | Offline suite finished in 60.24s with 252 tests passing |
| `T-L1-REGR-02` | `R13` | **FAIL** | 0 flaky tests across 3 runs (all runs yield identical passed count) | Runs: [252, 251, 252]; flaky_diff=1 | 3 iterations completed: run1=252, run2=251, run3=252 |
| `T-L1-REGR-03` | `R13` | **PASS** | All 6 mutations (M1-M6) caught cleanly | All 6 caught | mutation_smoke.py completed in 9.63s: > test (2) fails  PASS: All 6 mutations su |
| `T-L2-VAD-01` | `R06` | **PASS** | end_detected == True and delay >= 4.0s | ended=True, delay=4.020s | Detection delay 4.020s with configured silence 4.0s |
| `T-L2-VAD-02` | `R06` | **PASS** | cut_during_mid_pause == False | cut_mid_pause=False | Pause tolerance verified under 4.0s silence threshold |
| `T-L2-VAD-03` | `R06` | **PASS** | triggered_end == False and speech_duration < 0.3s | triggered_end=False, speech_duration=0.000s | Detector state stayed 'idle' on room noise fixture |
| `T-L2-VAD-04` | `R06` | **PASS** | ended == True and state == 'no_speech_timeout' | ended=True, state='no_speech_timeout' | Detector transitioned to 'no_speech_timeout' at 10.0s mark |
| `T-L2-VAD-05` | `R06` | **PASS** | end_detected == True and state == 'max_duration' | end_detected=True, state='max_duration' | Detector capped at max duration: state='max_duration' |
| `T-L2-STT-01` | `R07` | **SKIPPED(live flag not specified)** | WER <= 0.25 on real fixture | SKIPPED (offline execution) | Live tests require --live flag |
| `T-L2-STT-02` | `R13` | **PASS** | STTResult with empty transcript and is_speech_detected=False | transcript='', is_speech=False | Empty PCM bytes gracefully handled without throwing exception |
| `T-L2-TTS-01` | `R08` | **PASS** | duration in [2,12]s, peak < -1.0 dBFS, RTF < 1.0 | dur=9.66s, peak=-1.36 dBFS, RTF=0.81 | Synthesized 463882 bytes in 7.86s (audio_len=9.66s, RTF=0.81) |
| `T-L2-TTS-02` | `R08` | **PASS** | 8 neutral acks defined and prewarmable | 8 neutral phrases registered and prewarmed | Phrases: ['Acknowledged.', 'Alright.', 'I see.', 'Mm-hm.', 'Noted.', 'Okay.', 'T |
| `T-L2-LLM-01` | `R05` | **SKIPPED(live flag not specified)** | 1 question <= 35 words without ack prefix | SKIPPED (offline execution) | Live tests require --live flag |
| `T-L2-EVAL-01` | `R11` | **SKIPPED(live flag not specified)** | strong > med > weak with strict banding | SKIPPED (offline execution) | Live tests require --live flag |
| `T-L2-KEY-01` | `R13` | **PASS** | k1 != k2 on 429 and cooldown expiry restores k1 | rotated_key=different, restored=yes | Key rotation correctly swapped keys and respected cooldown window |
| `T-L2-KEY-02` | `R14` | **PASS** | Secret redacted from output string ([REDACTED_SECRET]) | Sanitized: 'Error calling Groq with key [REDACTED_SECRET] failed!' | Sensitive key pattern neutralized: 'Error calling Groq with key [REDACTED_SECRET |
| `T-L2-MATH-01` | `R01` | **PASS** | 1->0, 2->2.5, 3->5, 4->7.5, 5->10 and 5.0 unscaled stays 5.0 | likert_ok=True, 5.0_stays_5.0=True | Anchors verified: 1.0->0.0, 3.0->5.0, 5.0->10.0; 0..10 passthrough confirmed |
| `T-L2-MATH-02` | `R03` | **PASS** | All headline test cases match independent arithmetic (e.g. 14.1 for 6Q with 2 answered) | all_cases_ok=True | Verified independent formula against 7 edge-case combinations |
| `T-L2-PLAN-01` | `R02` | **PASS** | N main questions for each N in {1,3,6,12,18} | Actual counts: {1: 1, 3: 3, 6: 6, 12: 12, 18: 18} | Planner produced exact counts: {1: 1, 3: 3, 6: 6, 12: 12, 18: 18} |
| `T-L2-PLAN-02` | `R09` | **PASS** | Excessive N capped, unknown role rejected, HR loads 4 questions | capped_to=6, unknown_rejected=True, hr_ok=True | HR bank loaded 4 questions; unknown role rejected=True |
| `T-L2-PLAN-03` | `R10` | **PASS** | easy->1, medium->2, hard->3 | Modes mapped: {'easy': 1, 'medium': 2, 'hard': 3} | Engine respected fixed difficulty mode configuration: {'easy': 1, 'medium': 2, ' |
| `T-L2-DB-01` | `R17` | **PASS** | 8 threads complete 80 total writes cleanly | Completed 8/8 threads without locking errors | Concurrent SQLite WAL writes completed with 0 errors across 8 threads |
| `T-L2-DB-02` | `R16` | **PASS** | Session persisted and retrieved on fresh DB connection | Found: test_persist_1793775489 | Session test_persist_1793775489 verified intact on new session context |
| `T-L3-PIPE-S1` | `R01` | **PASS** | cross_count=6, headline=80.8 | cross_count=6, main_count=6, headline=80.8 | Order of events: 13 steps; headline match 80.8 == 80.8 |
| `T-L3-PIPE-S2` | `R03` | **PASS** | headline=35.0 and Provisional/Not asked noted in report | headline=35.0, provisional_found=True | Headline calculated as 35.0 / 100.0 with 2 unreached/unanswered questions counte |
| `T-L3-PIPE-S3` | `R06` | **PASS** | premature_cut == False and final_ended == True and silence >= 4.0s | premature_cut=False, final_ended=True, silence=10.02s | Thinking pause of 3.0s safely tolerated; final completion after 10.02s silence |
| `T-L3-PIPE-S4` | `R06` | **PASS** | speculation cancelled on resume, 0 DB writes before EOS | triggered=True, cancelled=True, premature_db_write=False | Speculative task cancellation guard verified cleanly |
| `T-L3-PIPE-S5` | `R02` | **PASS** | Stored question text preserved identically without system repeat overwrite | not_overwritten=True, stored_text='Describe a time you identified a recurring product...' | Question index preserved text: 'Describe a time you identified a recurring produ |
| `T-L3-PIPE-S6` | `R13` | **PASS** | All user control actions handled gracefully without error | Events: {'done_immediate': True, 'done_twice_ignored': True, 'done_during_tts_interrupts': True, 'end_interview_finalizes': True} | UI control event handlers verified against duplicate presses and interruptions |
| `T-L3-PIPE-S7` | `R13` | **PASS** | Friendly fallback deployed and call_logs failure tagged [q_N] | Failure logged with [q_3] tag and fallback response returned | Failure isolation confirmed to turn [q_3]; pipeline continued cleanly |
| `T-L3-PIPE-S8` | `R12` | **PASS** | Hinglish/emoji scorable, injection <= 2.0, HTML escaped | hinglish=True, long=True, emoji=True, injection_score=1.0, xss_escaped=True | Adversarial and unusual inputs validated cleanly without crash; injection score  |
| `T-L3-PIPE-S9` | `R04` | **PASS** | headline=0.0 and sections 2, 3, 4 present with non-empty fallback lines | headline=0.0, sec2=True, sec3=True, sec4=True | Fallback deterministic coaching and strengths rendered cleanly in report markdow |
| `T-L3-PIPE-S10` | `R17` | **PASS** | 10 distinct sessions processed cleanly | 10/10 distinct sessions | All 10 parallel sessions completed with zero state pollution or lock contention |
| `T-L4-E2E-01` | `R07` | **SKIPPED(live flag not specified; to run browser e2e pass --live)** | Cross p50 <= 2.5s, p95 <= 4.0s; planned p95 <= 5.0s | SKIPPED (offline execution) | Live browser test requires --live flag and active network access |
| `T-L4-E2E-02` | `R14` | **SKIPPED(live flag not specified; to run browser e2e pass --live)** | Zero console errors and zero API keys in browser network traffic | SKIPPED (offline execution) | Live browser test requires --live flag |
| `T-L5-NONFUNC-01` | `R17` | **FAIL** | OVERALL SOAK STATUS: PASS (0 locks, lag < 250ms, memory < 80MB) | code=1; Sessions Completed        : 30 / 30  (Threshold: 30/30) -> PASS; Event-Loop Max Lag        : 353.97 ms  (Threshold: < 250 ms) -> FAIL; Memory Growth (tracemalloc): 4.24 MB  (Threshold: < 80 MB) -> PASS; SQLite Locked Errors      : 0  (Threshold: 0) -> PASS; Unhandled Exceptions      : 0  (Threshold: 0) -> PASS; OVERALL SOAK STATUS       : FAIL | Soak completed 30 sessions in 5.72s with 0 SQLite lock errors |
| `T-L5-NONFUNC-02` | `R18` | **PASS** | >= 20 state screenshots across phone (390px) and laptop (1366px) | 20 state screenshots captured (10 phone, 10 laptop) | Verified 20 responsive layout states in C:\Users\shubh\Documents\ai-interviewer\ |
| `T-L5-NONFUNC-03` | `R14` | **PASS** | All redaction unit tests pass (returncode 0) | test_redaction.py: returncode=0 | Sanitization and redaction engine passed all security test cases |
| `T-L5-NONFUNC-04` | `R19` | **PASS** | test_launcher_syntax.py passes (returncode 0) | returncode=0 | Validated start.ps1, run.bat, and run.sh startup scripts for Windows and Linux/m |
| `T-L5-NONFUNC-05` | `R19` | **PASS** | Execution Mode: DRY-RUN and returncode 0 | returncode=0, dry_run_mode=verified | Purge utility confirmed default dry-run execution without accidental data deleti |
| `T-L5-PRINT-01` | `R15` | **PASS** | @media print present, break-inside: avoid, display: none for buttons, 6 markdown sections | media_print=True, break_inside=True, hide_buttons=True, md_sections=True | Validated print stylesheet declarations and full 6-section markdown report gener |
| `T-L6-QUOTA-01` | `R13` | **PASS** | Total tokens for this run <= 60000 | 5697 tokens for this run (today cumulative: 17536 across models: {'en-IN-NeerjaNeural': 2884, 'gemini-3.5-flash-lite': 108, 'llama-3.3-70b-versatile': 0, 'qwen/qwen3.8-27b': 13145, 'test_model': 1200, 'whisper-large-v3': 0, 'whisper-large-v3-turbo': 199}) | call_logs recorded 5697 tokens this run; today cumulative 17536; estimated Groq  |
| `T-L6-QUOTA-02` | `R09` | **PASS** | 5 prioritized human verification items listed | 5 items compiled | Compiled complete human verification checklist for physical microphone, golden s |

## 3. First-Failing-Layer Localisation Analysis
- Test T-L1-REGR-02 fails at L1 (no lower layer contract for 'regression'). Inspect: tests/
- Test T-L5-NONFUNC-01 fails at L5 (no lower layer contract for 'non_functional'). Inspect: scripts/soak.py

## 4. Flakiness Verification Result
- **Status**: `Runs: [252, 251, 252]; flaky_diff=1`

## 5. Traceability Matrix
| Req ID | Requirement Description | Proving Tests | Status | First Failing Test |
| :--- | :--- | :--- | :--- | :--- |
| **R01** | score out of 10 per question and per dimension | `T-L2-MATH-01`, `T-L3-PIPE-S1` | PASS | - |
| **R02** | all N planned questions listed | `T-L2-PLAN-01`, `T-L3-PIPE-S5` | PASS | - |
| **R03** | unanswered = 0/10 and counted in the headline | `T-L2-MATH-02`, `T-L3-PIPE-S2` | PASS | - |
| **R04** | strengths, improvements and coaching never empty | `T-L3-PIPE-S9` | PASS | - |
| **R05** | exactly one cross-question per scorable main answer | `T-L2-LLM-01` | SKIPPED | `T-L2-LLM-01` |
| **R06** | >= 4 s silence before the answer is treated as finished | `T-L0-ENV-05`, `T-L2-VAD-01`, `T-L2-VAD-02`, `T-L2-VAD-03`, `T-L2-VAD-04`, `T-L2-VAD-05`, `T-L3-PIPE-S3`, `T-L3-PIPE-S4` | PASS | - |
| **R07** | response speed targets | `T-L2-STT-01`, `T-L4-E2E-01` | SKIPPED | `T-L2-STT-01` |
| **R08** | neutral acknowledgements only | `T-L0-ENV-06`, `T-L2-TTS-01`, `T-L2-TTS-02` | PASS | - |
| **R09** | role selection incl. HR and draft-bank disclosure | `T-L0-ENV-11`, `T-L0-ENV-12`, `T-L2-PLAN-02`, `T-L6-QUOTA-02` | PASS | - |
| **R10** | difficulty modes | `T-L2-PLAN-03` | PASS | - |
| **R11** | scoring fairness bands and ordering | `T-L2-EVAL-01` | SKIPPED | `T-L2-EVAL-01` |
| **R12** | prompt-injection resistance | `T-L3-PIPE-S8` | PASS | - |
| **R13** | provider failure resilience | `T-L1-REGR-01`, `T-L1-REGR-02`, `T-L1-REGR-03`, `T-L2-STT-02`, `T-L2-KEY-01`, `T-L3-PIPE-S6`, `T-L3-PIPE-S7`, `T-L6-QUOTA-01` | **FAIL** | `T-L1-REGR-02` |
| **R14** | no secrets in logs/UI | `T-L0-ENV-07`, `T-L2-KEY-02`, `T-L4-E2E-02`, `T-L5-NONFUNC-03` | PASS | - |
| **R15** | report export/print | `T-L5-PRINT-01` | PASS | - |
| **R16** | persistence across restart | `T-L0-ENV-10`, `T-L2-DB-02` | PASS | - |
| **R17** | concurrency | `T-L2-DB-01`, `T-L3-PIPE-S10`, `T-L5-NONFUNC-01` | **FAIL** | `T-L5-NONFUNC-01` |
| **R18** | accessibility/mobile layout | `T-L0-ENV-03`, `T-L5-NONFUNC-02` | PASS | - |
| **R19** | retention and launcher | `T-L0-ENV-01`, `T-L0-ENV-02`, `T-L0-ENV-04`, `T-L0-ENV-08`, `T-L0-ENV-09`, `T-L5-NONFUNC-04`, `T-L5-NONFUNC-05` | PASS | - |

## 6. Ranked Backlog for Next Work
| Test ID | Severity | Component | Files to Inspect | Suggested Prompt Title |
| :--- | :--- | :--- | :--- | :--- |
| `T-L1-REGR-02` | **BLOCKER** | `regression` | `tests/` | Diagnose and fix regression failure in T-L1-REGR-02 |
| `T-L2-STT-01` | **MINOR** | `stt` | `backend/audio/stt.py` | Run live verification for stt contract (T-L2-STT-01) |
| `T-L2-LLM-01` | **MINOR** | `llm` | `backend/llm/client.py, backend/interview/engine.py` | Run live verification for llm contract (T-L2-LLM-01) |
| `T-L2-EVAL-01` | **MINOR** | `evaluator` | `backend/evaluation/evaluator.py, backend/evaluation/models.py` | Run live verification for evaluator contract (T-L2-EVAL-01) |
| `T-L4-E2E-01` | **MINOR** | `browser_e2e` | `frontend/src/, backend/server.py` | Run live verification for browser_e2e contract (T-L4-E2E-01) |
| `T-L4-E2E-02` | **MINOR** | `browser_e2e` | `frontend/src/, backend/server.py` | Run live verification for browser_e2e contract (T-L4-E2E-02) |
| `T-L5-NONFUNC-01` | **MINOR** | `non_functional` | `scripts/soak.py` | Diagnose and fix non_functional failure in T-L5-NONFUNC-01 |
