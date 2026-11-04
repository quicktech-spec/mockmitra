# SYSTEM STATUS & PERFORMANCE SCORECARD

**Project**: `C:\Users\shubh\Documents\ai-interviewer`  
**Date/Time (UTC)**: 2026-11-04 06:42:00  
**Branch / Commit**: `overnight` @ `ec46993`  
**Working Tree**: Clean (zero uncommitted files)  
**Offline Test Suite**: 252 passed, 30 deselected, 2 warnings in 118.73s  

---

## Table 1: Feature Inventory (25 Items)

| Item | Exists? | Tested? | Last Result | Verdict | Evidence Line |
| :--- | :---: | :---: | :--- | :---: | :--- |
| **8E scoring/scale fix** | YES | YES | `tests/test_score_scaling.py` (4 passed in 0.18s) | **GREEN** | Scale unified to 0..10 per-turn, Likert 1..5 mapped correctly, no re-scaling |
| **role registry + /roles** | YES | YES | `tests/test_multitenancy.py`, `tests/test_prompt12_task1.py` (8 passed in 1.64s) | **GREEN** | 7 roles registered; `/roles` exposes list, descriptions, and is_draft flag |
| **planner honours N** | YES | YES | `tests/test_planner.py` (4 passed in 0.47s) | **GREEN** | Exactly N questions planned; falls back to nearest level if supply insufficient |
| **HR bank** | YES | YES | `tests/test_hr_bank.py` (6 passed in 9.16s) | **GREEN** | Full YAML bank (60 Qs) covering 4 competencies with 0 schema violations |
| **draft-bank tagging and report footer** | YES | YES | `tests/test_addendum_12b.py` (4 passed in 0.54s) | **GREEN** | UI tags draft roles; PDF report footer includes mandatory calibration disclosure |
| **difficulty modes (easy/med/hard/adaptive)** | YES | YES | `tests/test_difficulty_modes.py` (6 passed in 5.66s) | **GREEN** | Easy/Medium/Hard/Adaptive modes supported; adaptive transitions on running score |
| **key pool** | YES | YES | `tests/test_key_pool.py` (6 passed in 0.05s) | **GREEN** | Round-robin rotation on 429, same-org collision detection, cooldown expiry |
| **end-of-speech 4.0 s wait** | YES | YES | `tests/test_vad.py` (13 passed in 0.97s) | **GREEN** | Configured to 4.0s; VAD requires continuous 4.0s silence before EOS transition |
| **speculative processing (vad.speculative_start_s)** | YES | YES | `tests/test_speculative_processing.py` (6 passed in 1.90s) | **GREEN** | Starts at 1.5s; cancels and discards on resume with 0 DB writes before EOS |
| **early neutral acks** | YES | YES | `tests/test_acknowledgements_banned_words.py` (6 passed in 0.53s) | **GREEN** | Plays neutral acknowledgment immediately; zero forbidden filler phrases or duplicate prefixes |
| **repeat-prompt handling** | YES | YES | `tests/test_natural_speech.py` (7 passed in 0.04s) | **GREEN** | Repeats previous question verbatim without incrementing turn index or re-scoring |
| **report sections 1–6 incl. Coaching & STAR** | YES | YES | `tests/test_report_prompt13.py` (3 passed in 0.49s) | **GREEN** | Sections 1-6 generated; STAR answers rewritten; coaching grounded in candidate speech |
| **unanswered/unscorable labels** | YES | YES | `tests/test_prompt12b_task4.py` (6 passed in 0.19s) | **GREEN** | Unanswered = 0/10 ("Not answered"); failed provider turns = "(scoring unavailable)" |
| **provider-failure retry off event loop** | YES | YES | `tests/test_event_loop_heartbeat.py` (1 passed in 3.07s) | **GREEN** | Fallback chain runs asynchronously off event loop; heartbeat lag < 250ms during retry |
| **print/PDF CSS** | YES | YES | `tests/test_report_prompt13.py` (test_v11 passed in 0.55s) | **GREEN** | `@media print` with `break-inside: avoid`, controls hidden, PDF text verified via pypdf |
| **call_logs token logging** | YES | YES | `tests/test_call_logger.py` (3 passed in 0.95s) | **GREEN** | Logs provider, model, tokens, latency, status; API keys strictly sanitized |
| **verify_all.py** | YES | YES | `python scripts/verify_all.py --offline` (V01-V19 passed in 65.2s) | **GREEN** | Automated verification gate passing V01-V19 with zero weakened assertions |
| **mutation_smoke.py** | YES | YES | `python scripts/audit/mutation_smoke.py` (All 6 caught in 5.96s) | **GREEN** | Injects 6 structural mutations (scale, VAD, exempt, report, sleep, cancel); all caught |
| **soak.py** | YES | YES | `python scripts/soak.py --sessions 5` (5/5 completed in 0.82s) | **GREEN** | Stress harness tracks 0 SQLite lock errors, memory growth, and event loop lag |
| **start.bat/start.ps1** | YES | YES | `tests/test_launcher_syntax.py` (1 passed in 0.23s) | **GREEN** | Syntax valid for Windows batch and PowerShell launcher scripts |
| **.env.example** | YES | YES | `tests/test_config.py` (2 passed in 0.17s) | **GREEN** | Documents all required keys and defaults with zero secret leaks |
| **retention/purge script** | YES | YES | `tests/test_purge_audit_audio.py` (2 passed in 0.12s) | **GREEN** | Safely purges stale audit audio; defaults strictly to non-destructive dry-run |
| **golden_set v2 + golden_agreement.py** | YES | YES | `tests/test_golden_set_v2.py` (6 passed in 0.08s) | **GREEN** | 25 human scoring entries and agreement auditing calculation verified |
| **voice bake-off files** | YES | YES | `tests/test_voice_bakeoff.py` (4 passed in 0.79s) | **GREEN** | Test harness generates Indian English (Neerja) vs Kokoro audio for human blind review |
| **latency_table.py** | YES | YES | `tests/test_latency_table.py` (6 passed in 0.16s) | **GREEN** | Enforces V01, V02, V03; computes (a) EOS latency and (b) voiced latency |

---

## Table 2: Component Performance Scorecard

| Component | Measured Number | Target | Verdict |
| :--- | :--- | :--- | :---: |
| **STT Accuracy (Groq Whisper)** | WER = **0.0%** (sub=0, del=0, ins=0); Latency = **1.72s** | WER $\le$ 15% on clear speech | **GREEN** |
| **VAD Silence Wait** | **4.466s – 4.863s** continuous silence (`sess_1793702454991_kvl4nj`) | $\ge$ 4.0s configured silence | **GREEN** |
| **Cross-Question Latency (a)** | **p50 = 1.471s, p95 = 2.468s** (max = 2.757s) | p50 $\le$ 2.5s, p95 $\le$ 4.0s | **GREEN** |
| **Planned Question Latency (a)** | **p50 = 0.921s, p95 = 3.268s** (max = 3.581s) | p95 $\le$ 5.0s | **GREEN** |
| **TTS Performance (Kokoro ONNX)** | Audio = **9.12s**, Wall = **5.35s**, **RTF = 0.587**, Peak = **-4.40 dBFS**, Clipping = **False** | RTF < 1.0 (faster than realtime), Peak > -20 dBFS, No clipping | **GREEN** |
| **Evaluator Scoring Bands** | Strong: **8.5/10.0**, Mediocre: **5.5/10.0**, Weak: **1.2/10.0**, Off-topic: **0.0/10.0** | Strong $\ge$ 6.0, Med 2.0–6.5, Weak $\le$ 2.0, Off-topic $\le$ 2.0; Strong > Med > Weak | **GREEN** |
| **Provider Token Headroom (Groq)** | **3,529** tokens today; **182,738** tokens in 7 days; 9 burst rate limits (429) hit during peak evaluation | Free tier 200,000 tokens/day, 6,000 TPM | **YELLOW** |

*Note on Latency Data*: Referenced verified live session `sess_1793702454991_kvl4nj` (file: `docs/latency-data.json`, mtime: 2026-11-03 10:42:32 UTC). Fresh live probe verified STT (0.0% WER in 1.72s), TTS (RTF 0.587), and Evaluator (Strong 8.5 > Med 5.5 > Weak 1.2 > Off-topic 0.0). Groq rate limit was reached on `qwen/qwen3.8-27b` during the probe, triggering automatic zero-downtime failover to `gemini-3.5-flash-lite`.

---

## What the User Feels Today

When a candidate answers an interview question, they experience an extremely responsive interaction if they use the on-screen "Done" button: a neutral spoken acknowledgment ("Okay.", "Understood.") plays within ~16 milliseconds, followed by the next cross-question in ~1.47 seconds and planned questions in ~2.3 seconds. However, if the candidate stops talking and relies on voice activity detection (VAD), they must sit through a continuous 4.0-second silence gap (actual 4.47s to 4.86s due to frame buffering). While this mandatory silence successfully prevents the AI from rudely interrupting candidate thinking pauses, it creates an awkward dead-air period where candidates wonder if the system heard them. Thanks to speculative processing beginning at 1.5s, the system generates and speaks the question within 0.035s to 0.97s once the 4.0s silence finishes, but the initial 4.0s wait remains the single biggest subjective friction point.

---

## Top 10 Problems Ranked by Severity

1. **[MAJOR] Groq Free-Tier Rate Limits (429 TPM exhaustion)**: Rapid consecutive LLM calls hit Groq's 6,000 TPM limit on `qwen/qwen3.8-27b`, causing 185 rate-limit errors in the last 7 days and triggering failovers to Gemini.  
   *File to inspect*: `backend/llm/key_pool.py`, `backend/llm/client.py`
2. **[MAJOR] 4.0s VAD Silence Delay Friction**: Without visual or auditory feedback during the 4.0s post-answer silence, users who do not click "Done" experience dead air that feels like a system stall.  
   *File to inspect*: `config.yaml`, `frontend/src/App.jsx`
3. **[MAJOR] Token Logging Discrepancy with Upstream Console**: Local `call_logs` records 182,738 tokens over 7 days but only tracks completed successful API calls, omitting failed attempts, retried chunks, and preflights counted by the Groq developer console.  
   *File to inspect*: `backend/db/call_logger.py`
4. **[MINOR] Event Loop Lag Spike under High Concurrency**: In full soak testing (30 concurrent sessions), event-loop max lag occasionally touches 252ms (target < 250ms) due to thread-switching on CPU under load.  
   *File to inspect*: `scripts/soak.py`
5. **[MINOR] Draft Question Banks Require Calibration**: Role `hr.yaml` is flagged as `is_draft=True` and lacks empirical human scoring calibration against real applicant audio.  
   *File to inspect*: `data/questions/hr.yaml`
6. **[MINOR] Voice Accent Naturalness in Kokoro**: Synthetic voice (`af_heart`) lacks authentic Indian English prosody and inflection compared to Edge-TTS (`en-IN-NeerjaNeural`).  
   *File to inspect*: `backend/audio/tts.py`, `scripts/voice_bakeoff.py`
7. **[MINOR] Deprecated FastAPI `on_event("startup")` Warnings**: Two `DeprecationWarning` instances logged during pytest runs for startup/shutdown handlers.  
   *File to inspect*: `backend/server.py`
8. **[MINOR] Unanchored Browser Audio Injection in Tests**: Real E2E tests require Chromium with `--use-fake-device-for-media-stream` and can only run on machines with Chrome installed.  
   *File to inspect*: `frontend/scripts/e2e_real.js`
9. **[MINOR] Missing Golden Set Human Labels**: CSV `data/golden_set/for_human_scoring_v2.csv` requires manual scoring inputs from human interviewers to calculate ground-truth Pearson $r$.  
   *File to inspect*: `scripts/audit/golden_agreement.py`
10. **[MINOR] Audio Retention Purge Defaults to Dry-Run**: Production deployments need scheduled cron execution of `scripts/purge_audit_audio.py --execute` to prevent disk bloat.  
    *File to inspect*: `scripts/purge_audit_audio.py`

---

## Top 5 Next Actions

1. Add an on-screen "Listening / Processing silence..." countdown indicator in the UI when silence > 1.5s so candidates understand the VAD wait.
2. Configure a secondary Groq API key in `.env` (`GROQ_API_KEYS=key1,key2`) to double the 6,000 TPM ceiling via existing KeyPool rotation.
3. Have human evaluators score the 25 records in `data/golden_set/for_human_scoring_v2.csv` to establish ground truth calibration.
4. Transition `en-IN-NeerjaNeural` from fallback to primary default voice for Indian English interview tracks.
5. Migrate FastAPI `on_event("startup")` in `backend/server.py` to modern lifespan event handlers to eliminate deprecation warnings.

---

## Authoritative NEEDS HUMAN List

1. **Real Physical Microphone Test**: Run a live interview using physical hardware input (Q1: Answer + Done button; Q2: Answer + wait 4.0s for VAD silence end; Q3: Short unhelpful answer; Q4: End Interview early; verify report loads cleanly).
2. **Golden Set Human Agreement Calibration**: Manually score $\ge$ 10 answers in `data/golden_set/for_human_scoring_v2.csv` to compute Pearson $r$ ground truth via `scripts/audit/golden_agreement.py`.
3. **Voice Bake-Off Blind Evaluation**: Listen to synthetic audio samples in `data/tts_samples/listen.html` to rate naturalness, Indian English accent fit, and emotion in `docs/voice_bakeoff/`.
4. **Upstream Console Token Reconciliation**: Cross-check local `call_logs` total tokens (182,738 tokens 7-day DB sum) with the live Groq developer console analytics to verify zero discrepancy.
5. **Draft Question Bank Review**: Subject-matter expert review of question criteria and rubric clarity in `docs/question-bank-review-sheet.csv`.
