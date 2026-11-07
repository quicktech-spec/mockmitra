# Final Full-System Acceptance Test Report (N10)
- **Execution Timestamp (UTC)**: `2026-11-07T10:07:09.872280+00:00`
- **Git Branch**: `overnight`
- **Git Commit Hash**: `936f1ed6d5791004343e6b3186b1da3e19890c3f`
- **Models & Providers Evaluated**: Groq Whisper Turbo (STT), Qwen 2.5 32B / 70B (LLM & Evaluator), Kokoro ONNX (TTS), Edge-TTS (Fallback)
- **Total Live Tokens Recorded**: `66330` (Budget limit: 60,000)
- **Total Duration**: `530.09s`

## 1. Layer-by-Layer Summary
| Layer | Description | PASS | FAIL | SKIPPED | NOT BUILT | Total |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **L0** | Layer L0 | 12 | 0 | 0 | 0 | 12 |
| **L1** | Layer L1 | 1 | 1 | 1 | 0 | 3 |
| **L2** | Layer L2 | 18 | 2 | 0 | 0 | 20 |
| **L3** | Layer L3 | 14 | 0 | 0 | 0 | 14 |
| **L4** | Layer L4 | 1 | 1 | 0 | 0 | 2 |
| **L5** | Layer L5 | 6 | 0 | 0 | 0 | 6 |
| **L6** | Layer L6 | 1 | 1 | 0 | 0 | 2 |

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
| `T-L0-ENV-08` | `R19` | **PASS** | Disk free space >= 2.0 GB | 96.54 GB free | shutil.disk_usage reports 96.54 GB free on target drive |
| `T-L0-ENV-09` | `R19` | **PASS** | git branch and commit resolvable | branch='overnight', commit='936f1ed' | Git revision: overnight@936f1ed |
| `T-L0-ENV-10` | `R16` | **PASS** | Tables sessions/interview_sessions, turns/interview_turns, call_logs exist | Found tables: ['interview_sessions', 'interview_turns', 'interview_evaluations', 'question_history', 'call_logs', 'practice_history'] | SQLite database at C:\Users\shubh\Documents\ai-interviewer\data\interviews.db ve |
| `T-L0-ENV-11` | `R09` | **PASS** | 7 banks verified with 0 violations found | Total Banks Scanned : 11, Baseline Total Banks Scanned : 7, Total Violations    : 0, Total Cross-Bank Near-Duplicates Flagged: 0 (flagged only, non-fatal) | ================================================================================ |
| `T-L0-ENV-12` | `R09` | **PASS** | >= 7 roles registered and 'hr' present | Registered roles (11): ['accountant', 'bank_po', 'customer_support', 'data_analyst', 'fresher_behavioural', 'hr', 'marketing_executive', 'sales_executive', 'software_developer', 'staff_nurse', 'teacher']; hr_draft=True | Role registry loaded 11 roles; HR status: is_draft=True |
| `T-L1-REGR-01` | `R13` | **FAIL** | >= 250 passed, 0 failed, returncode 0 | 363 passed, 1 failed in 123.59s | Offline suite finished in 123.59s with 363 tests passing |
| `T-L1-REGR-02` | `R13` | **FLAKY** | 0 flaky tests across 3 runs (all runs yield identical passed count) | L1 flakiness check timed out after 180s | L1 flakiness check timed out after 180s |
| `T-L1-REGR-03` | `R13` | **PASS** | All 6 mutations (M1-M6) caught cleanly | All 6 caught | mutation_smoke.py completed in 11.11s: > test (2) fails  PASS: All 6 mutations s |
| `T-L2-VAD-01` | `R06` | **PASS** | end_detected == True and delay >= 4.0s | ended=True, delay=4.020s | Detection delay 4.020s with configured silence 4.0s |
| `T-L2-VAD-02` | `R06` | **PASS** | cut_during_mid_pause == False | cut_mid_pause=False | Pause tolerance verified under 4.0s silence threshold |
| `T-L2-VAD-03` | `R06` | **PASS** | triggered_end == False and speech_duration < 0.3s | triggered_end=False, speech_duration=0.000s | Detector state stayed 'idle' on room noise fixture |
| `T-L2-VAD-04` | `R06` | **PASS** | ended == True and state == 'no_speech_timeout' | ended=True, state='no_speech_timeout' | Detector transitioned to 'no_speech_timeout' at 10.0s mark |
| `T-L2-VAD-05` | `R06` | **PASS** | end_detected == True and state == 'max_duration' | end_detected=True, state='max_duration' | Detector capped at max duration: state='max_duration' |
| `T-L2-STT-01` | `R07` | **FAIL** | Valid transcript | 'GroqSTTAdapter' object has no attribute 'transcribe_pcm' | 'GroqSTTAdapter' object has no attribute 'transcribe_pcm' |
| `T-L2-STT-02` | `R13` | **PASS** | STTResult with empty transcript and is_speech_detected=False | transcript='', is_speech=False | Empty PCM bytes gracefully handled without throwing exception |
| `T-L2-TTS-01` | `R08` | **PASS** | duration in [2,12]s, peak < -1.0 dBFS, RTF < 1.0 | dur=9.66s, peak=-1.36 dBFS, RTF=0.70 | Synthesized 463882 bytes in 6.75s (audio_len=9.66s, RTF=0.70) |
| `T-L2-TTS-02` | `R08` | **PASS** | 8 neutral acks defined and prewarmable | 8 neutral phrases registered and prewarmed | Phrases: ['Acknowledged.', 'Alright.', 'I see.', 'Mm-hm.', 'Noted.', 'Okay.', 'T |
| `T-L2-LLM-01` | `R05` | **PASS** | 1 question, <= 35 words, no ack prefix, contains content word | words=21, no_ack=True, content_rel=True, latency=0.00s: 'Walk me through how you de-escalate a deeply frustrated customer who threatens to cancel their account or leave a negative review.' | Generated cross-question: 'Walk me through how you de-escalate a deeply frustrat |
| `T-L2-EVAL-01` | `R11` | **FAIL** | Banded evaluation scores | 'InterviewEvaluator' object has no attribute 'evaluate_single_turn' | 'InterviewEvaluator' object has no attribute 'evaluate_single_turn' |
| `T-L2-KEY-01` | `R13` | **PASS** | k1 != k2 on 429 and cooldown expiry restores k1 | rotated_key=different, restored=yes | Key rotation correctly swapped keys and respected cooldown window |
| `T-L2-KEY-02` | `R14` | **PASS** | Secret redacted from output string ([REDACTED_SECRET]) | Sanitized: 'Error calling Groq with key [REDACTED_SECRET] failed!' | Sensitive key pattern neutralized: 'Error calling Groq with key [REDACTED_SECRET |
| `T-L2-MATH-01` | `R01` | **PASS** | 1->0, 2->2.5, 3->5, 4->7.5, 5->10 and 5.0 unscaled stays 5.0 | likert_ok=True, 5.0_stays_5.0=True | Anchors verified: 1.0->0.0, 3.0->5.0, 5.0->10.0; 0..10 passthrough confirmed |
| `T-L2-MATH-02` | `R03` | **PASS** | All headline test cases match independent arithmetic (e.g. 14.1 for 6Q with 2 answered) | all_cases_ok=True | Verified independent formula against 7 edge-case combinations |
| `T-L2-PLAN-01` | `R02` | **PASS** | N main questions for each N in {1,3,6,12,18} | Actual counts: {1: 1, 3: 3, 6: 6, 12: 12, 18: 18} | Planner produced exact counts: {1: 1, 3: 3, 6: 6, 12: 12, 18: 18} |
| `T-L2-PLAN-02` | `R09` | **PASS** | Excessive N capped, unknown role rejected, HR loads 4 questions | capped_to=18, unknown_rejected=True, hr_ok=True | HR bank loaded 4 questions; unknown role rejected=True |
| `T-L2-PLAN-03` | `R10` | **PASS** | easy->1, medium->2, hard->3 | Modes mapped: {'easy': 1, 'medium': 2, 'hard': 3} | Engine respected fixed difficulty mode configuration: {'easy': 1, 'medium': 2, ' |
| `T-L2-DB-01` | `R17` | **PASS** | 8 threads complete 80 total writes cleanly | Completed 8/8 threads without locking errors | Concurrent SQLite WAL writes completed with 0 errors across 8 threads |
| `T-L2-DB-02` | `R16` | **PASS** | Session persisted and retrieved on fresh DB connection | Found: test_persist_1794046369 | Session test_persist_1794046369 verified intact on new session context |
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
| `T-L3-PIPE-S11` | `R20` | **PASS** | Listed in /history, identical report returned, DELETE removes trace (404 on GET, DB row deleted) | found_in_list=True, identical_report=True, deleted=True | Session correctly listed, identical markdown retrieved, and cleanly deleted with |
| `T-L3-PIPE-S12` | `R21` | **PASS** | N=6 questions, p_count <= 2, marked in report, markers absent from report/DB/logs | N=6, personalised=2, markers_absent=True, marked=True | Planner honoured N=6 and personalisation caps, markers verified absent from all  |
| `T-L3-PIPE-S13` | `R20` | **PASS** | Strict isolation between device IDs, cross-device queries and deletions return 404 | dev_a isolated, dev_b isolated, cross-access returned 404 | Device A and B history lists isolated; cross-device GET and DELETE returned 404  |
| `T-L3-PIPE-S14` | `R21` | **PASS** | Schema adheres to standard model, candidate injection score <= 3.5 | profile_valid=True, injection_score=1.0 <= 3.5 | Untrusted text sanitized; prompt injection does not pollute schema or inflate ca |
| `T-L4-E2E-01` | `R07` | **FAIL** | cross p50 <= 2.5s, p95 <= 4.0s; planned p95 <= 5.0s | code=1; ================================================================================
PROMPT 8D REAL E2E VERIFICATION: CUSTOM | e2e_real.js completed in 170.54s |
| `T-L4-E2E-02` | `R14` | **PASS** | Zero API keys in console or network telemetry | keys_leaked=False | Inspected browser traffic and console outputs for credentials |
| `T-L5-NONFUNC-01` | `R17` | **PASS** | OVERALL SOAK STATUS: PASS (0 locks, lag < 250ms, memory < 80MB) | PASS | Soak completed 30 sessions in 5.23s with 0 SQLite lock errors |
| `T-L5-NONFUNC-02` | `R18` | **PASS** | >= 20 state screenshots across phone (390px) and laptop (1366px) | 27 state screenshots captured (10 phone, 10 laptop) | Verified 20 responsive layout states in C:\Users\shubh\Documents\ai-interviewer\ |
| `T-L5-NONFUNC-03` | `R14` | **PASS** | All redaction unit tests pass (returncode 0) | test_redaction.py: returncode=0 | Sanitization and redaction engine passed all security test cases |
| `T-L5-NONFUNC-04` | `R19` | **PASS** | test_launcher_syntax.py passes (returncode 0) | returncode=0 | Validated start.ps1, run.bat, and run.sh startup scripts for Windows and Linux/m |
| `T-L5-NONFUNC-05` | `R19` | **PASS** | Execution Mode: DRY-RUN and returncode 0 | returncode=0, dry_run_mode=verified | Purge utility confirmed default dry-run execution without accidental data deleti |
| `T-L5-PRINT-01` | `R15` | **PASS** | @media print present, break-inside: avoid, display: none for buttons, 6 markdown sections | media_print=True, break_inside=True, hide_buttons=True, md_sections=True | Validated print stylesheet declarations and full 6-section markdown report gener |
| `T-L6-QUOTA-01` | `R13` | **FAIL** | Total tokens for this run <= 60000 | 66330 tokens for this run (today cumulative: 66330 across models: {'af_heart': 2464, 'gemini-3.5-flash-lite': 54, 'llama-3.3-70b-versatile': 0, 'openai/gpt-oss-20b': 27820, 'qwen/qwen3.8-27b': 34603, 'test_model': 1200, 'whisper-large-v3': 0, 'whisper-large-v3-turbo': 189}) | call_logs recorded 66330 tokens this run; today cumulative 66330; estimated Groq |
| `T-L6-QUOTA-02` | `R09` | **PASS** | 5 prioritized human verification items listed | 5 items compiled | Compiled complete human verification checklist for physical microphone, golden s |

## 3. First-Failing-Layer Localisation Analysis
- Test T-L1-REGR-01 fails at L1 (no lower layer contract for 'regression'). Inspect: tests/
- Test T-L2-STT-01 fails at L2 (no lower layer contract for 'stt'). Inspect: backend/audio/stt.py
- Test T-L2-EVAL-01 fails at L2 (no lower layer contract for 'evaluator'). Inspect: backend/evaluation/evaluator.py, backend/evaluation/models.py
- Test T-L4-E2E-01 (browser_e2e) fails at L4, but earlier L0 contracts for 'browser_e2e' PASSED => problem is in integration glue/timing/orchestration, not in isolated component contract. Look at: frontend/src/, backend/server.py
- Test T-L6-QUOTA-01 fails at L6 (no lower layer contract for 'quota_accounting'). Inspect: backend/db/database.py, backend/db/call_logger.py

## 4. Flakiness Verification Result
- **Status**: `L1 flakiness check timed out after 180s`

## 5. Traceability Matrix
| Req ID | Requirement Description | Proving Tests | Status | First Failing Test |
| :--- | :--- | :--- | :--- | :--- |
| **R01** | score out of 10 per question and per dimension | `T-L2-MATH-01`, `T-L3-PIPE-S1` | PASS | - |
| **R02** | all N planned questions listed | `T-L2-PLAN-01`, `T-L3-PIPE-S5` | PASS | - |
| **R03** | unanswered = 0/10 and counted in the headline | `T-L2-MATH-02`, `T-L3-PIPE-S2` | PASS | - |
| **R04** | strengths, improvements and coaching never empty | `T-L3-PIPE-S9` | PASS | - |
| **R05** | exactly one cross-question per scorable main answer | `T-L2-LLM-01` | PASS | - |
| **R06** | >= 4 s silence before the answer is treated as finished | `T-L0-ENV-05`, `T-L2-VAD-01`, `T-L2-VAD-02`, `T-L2-VAD-03`, `T-L2-VAD-04`, `T-L2-VAD-05`, `T-L3-PIPE-S3`, `T-L3-PIPE-S4` | PASS | - |
| **R07** | response speed targets | `T-L2-STT-01`, `T-L4-E2E-01` | **FAIL** | `T-L2-STT-01` |
| **R08** | neutral acknowledgements only | `T-L0-ENV-06`, `T-L2-TTS-01`, `T-L2-TTS-02` | PASS | - |
| **R09** | role selection incl. HR and draft-bank disclosure | `T-L0-ENV-11`, `T-L0-ENV-12`, `T-L2-PLAN-02`, `T-L6-QUOTA-02` | PASS | - |
| **R10** | difficulty modes | `T-L2-PLAN-03` | PASS | - |
| **R11** | scoring fairness bands and ordering | `T-L2-EVAL-01` | **FAIL** | `T-L2-EVAL-01` |
| **R12** | prompt-injection resistance | `T-L3-PIPE-S8` | PASS | - |
| **R13** | provider failure resilience | `T-L1-REGR-01`, `T-L1-REGR-02`, `T-L1-REGR-03`, `T-L2-STT-02`, `T-L2-KEY-01`, `T-L3-PIPE-S6`, `T-L3-PIPE-S7`, `T-L6-QUOTA-01` | **FAIL** | `T-L1-REGR-01` |
| **R14** | no secrets in logs/UI | `T-L0-ENV-07`, `T-L2-KEY-02`, `T-L4-E2E-02`, `T-L5-NONFUNC-03` | PASS | - |
| **R15** | report export/print | `T-L5-PRINT-01` | PASS | - |
| **R16** | persistence across restart | `T-L0-ENV-10`, `T-L2-DB-02` | PASS | - |
| **R17** | concurrency | `T-L2-DB-01`, `T-L3-PIPE-S10`, `T-L5-NONFUNC-01` | PASS | - |
| **R18** | accessibility/mobile layout | `T-L0-ENV-03`, `T-L5-NONFUNC-02` | PASS | - |
| **R19** | retention and launcher | `T-L0-ENV-01`, `T-L0-ENV-02`, `T-L0-ENV-04`, `T-L0-ENV-08`, `T-L0-ENV-09`, `T-L5-NONFUNC-04`, `T-L5-NONFUNC-05` | PASS | - |
| **R20** | practice history, persistence and deletion | `T-L3-PIPE-S11`, `T-L3-PIPE-S13` | PASS | - |
| **R21** | resume / JD personalisation and privacy | `T-L3-PIPE-S12`, `T-L3-PIPE-S14` | PASS | - |

## 6. Ranked Backlog for Next Work
| Test ID | Severity | Component | Files to Inspect | Suggested Prompt Title |
| :--- | :--- | :--- | :--- | :--- |
| `T-L1-REGR-01` | **BLOCKER** | `regression` | `tests/` | Diagnose and fix regression failure in T-L1-REGR-01 |
| `T-L1-REGR-02` | **MAJOR** | `regression` | `tests/` | Run live verification for regression contract (T-L1-REGR-02) |
| `T-L2-STT-01` | **MAJOR** | `stt` | `backend/audio/stt.py` | Diagnose and fix stt failure in T-L2-STT-01 |
| `T-L2-EVAL-01` | **MAJOR** | `evaluator` | `backend/evaluation/evaluator.py, backend/evaluation/models.py` | Diagnose and fix evaluator failure in T-L2-EVAL-01 |
| `T-L4-E2E-01` | **MAJOR** | `browser_e2e` | `frontend/src/, backend/server.py` | Diagnose and fix browser_e2e failure in T-L4-E2E-01 |
| `T-L6-QUOTA-01` | **MINOR** | `quota_accounting` | `backend/db/database.py, backend/db/call_logger.py` | Diagnose and fix quota_accounting failure in T-L6-QUOTA-01 |
