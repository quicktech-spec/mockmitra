# N5 Overnight Report — Voice Bake-Off Sample Generation

## 1. Baseline Test Run
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 265 items / 30 deselected / 235 selected
...
=============== 235 passed, 30 deselected, 2 warnings in 48.93s ===============
```
Baseline: **GREEN** (235 passed, 0 failed).

---

## 2. Candidate Voices Discovered per Engine

| Engine | Voice ID | Gender | Locale | Style / Notes |
| :--- | :--- | :---: | :---: | :--- |
| `edge_tts` | `en-IN-NeerjaNeural` | Female | `en-IN` | Standard Indian English neural |
| `edge_tts` | `en-IN-NeerjaExpressiveNeural` | Female | `en-IN` | Expressive Indian English neural |
| `edge_tts` | `en-IN-PrabhatNeural` | Male | `en-IN` | Standard Indian English male neural |
| `edge_tts` | `hi-IN-SwaraNeural` | Female | `hi-IN` | Indian Hindi/Hinglish female neural |
| `edge_tts` | `en-IN-NeerjaExpressiveNeural_warm` | Female | `en-IN` | Warm & empathetic prosody: rate -4%, pitch +2Hz |
| `kokoro` | `af_heart` | Female | `en-US` | Production baseline (American Female) |
| `kokoro` | `hf_alpha` | Female | `hi/Indic` | Kokoro Hindi-named female voice Alpha |
| `kokoro` | `hf_beta` | Female | `hi/Indic` | Kokoro Hindi-named female voice Beta |
| `kokoro` | `hm_omega` | Male | `hi/Indic` | Kokoro Hindi-named male voice Omega |
| `kokoro` | `hm_psi` | Male | `hi/Indic` | Kokoro Hindi-named male voice Psi |
| `kokoro` | `bf_emma` | Female | `en-GB` | British female (Commonwealth English) |
| `kokoro` | `bm_george` | Male | `en-GB` | British male (Commonwealth English) |
| `kokoro` | `hf_alpha_warm` | Female | `hi/Indic` | Calm & empathetic pacing: speed 0.92 |
| `kokoro` | `af_heart_warm` | Female | `en-US` | Calm & empathetic pacing: speed 0.92 |

### Piper TTS Investigation
- `piper-tts 1.8.0` was installed and verified in the environment.
- Piper's official voice registry (`rhasspy/piper-voices`) was scanned. While it offers Hindi (`hi_IN`), it contains **zero English-Indian (`en_IN`) voices**. Because this project targets English/Hinglish practice interviews, Piper was omitted from live sample generation in favor of native Indian-English neural engines.

---

## 3. Standardized 8 Interview Lines

| Index | Line Name | Category | Script Text |
| :---: | :--- | :--- | :--- |
| `01` | `01_greeting` | Greeting | "Hello! Welcome to your technical interview today. We will focus on distributed systems and system architecture. Please take your time and let me know whenever you are ready to begin." |
| `02` | `02_planned_question` | Planned Question | "Could you explain how you would design an idempotency mechanism for payment processing in a microservices environment?" |
| `03` | `03_cross_question` | Cross-Question | "You mentioned using Redis for distributed locking; what happens if the Redis leader node crashes before replicating the lock lease to replicas?" |
| `04` | `04_neutral_ack` | Neutral Ack | "Mm-hm." |
| `05` | `05_encouragement` | Encouragement | "That is a very structured explanation. Walking through the failure modes first was especially clear." |
| `06` | `06_mild_challenge` | Mild Challenge | "That approach works under normal traffic, but what if downstream latency spikes from fifty milliseconds to ten seconds during peak sale hours?" |
| `07` | `07_closing` | Closing | "Thank you for your time today. That wraps up our interview questions. Your detailed session report and feedback will be ready in just a moment." |
| `08` | `08_acronyms_numbers` | Acronyms & Numbers | "Our core SLA requires 99.99% availability with p99 latency under 250ms. Last quarter, our CRM pipeline processed Rs. 4.5 lakh transactions across 12 Kafka partitions with zero packet loss." |

---

## 4. Summary Table of Metrics per Voice

*Live readiness criteria: Mean RTF <= 1.0 (faster than real-time on CPU) AND Mean Time to First Audio Chunk <= 1.0 s.*

| Voice Candidate | Engine | Mean Synth (s) | Mean Audio (s) | Mean RTF | Mean First Chunk (s) | Mean RMS (dBFS) | Clipping % | Live Suitability |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `en-IN-NeerjaNeural` | `edge_tts` | 4.28s | 8.92s | 0.53 | 2.43s | -22.0 | 0.00% | **too slow for live** |
| `en-IN-NeerjaExpressiveNeural` | `edge_tts` | 2.89s | 8.66s | 0.37 | 1.77s | -20.9 | 0.00% | **too slow for live** |
| `en-IN-PrabhatNeural` | `edge_tts` | 2.52s | 9.44s | 0.33 | 1.52s | -17.4 | 0.00% | **too slow for live** |
| `hi-IN-SwaraNeural` | `edge_tts` | 3.73s | 9.28s | 0.46 | 2.15s | -22.4 | 0.00% | **too slow for live** |
| `en-IN-NeerjaExpressiveNeural_warm` | `edge_tts` | 2.47s | 9.01s | 0.33 | 1.57s | -20.9 | 0.00% | **too slow for live** |
| `af_heart` | `kokoro` | 3.31s | 7.48s | 0.46 | 3.31s | -24.2 | 0.00% | **too slow for live** |
| `hf_alpha` | `kokoro` | 3.24s | 7.62s | 0.45 | 3.24s | -17.7 | 0.00% | **too slow for live** |
| `hf_beta` | `kokoro` | 3.07s | 7.07s | 0.46 | 3.07s | -19.0 | 0.00% | **too slow for live** |
| `hm_omega` | `kokoro` | 3.36s | 7.88s | 0.45 | 3.36s | -18.6 | 0.00% | **too slow for live** |
| `hm_psi` | `kokoro` | 3.34s | 7.85s | 0.45 | 3.34s | -20.2 | 0.00% | **too slow for live** |
| `bf_emma` | `kokoro` | 3.03s | 6.91s | 0.45 | 3.03s | -22.7 | 0.00% | **too slow for live** |
| `bm_george` | `kokoro` | 3.32s | 7.99s | 0.43 | 3.32s | -22.6 | 0.00% | **too slow for live** |
| `hf_alpha_warm` | `kokoro` | 3.41s | 8.01s | 0.45 | 3.41s | -17.7 | 0.00% | **too slow for live** |
| `af_heart_warm` | `kokoro` | 2.97s | 7.92s | 0.39 | 2.97s | -24.2 | 0.00% | **too slow for live** |

*Note on short acknowledgements (Line 04 "Mm-hm."): Kokoro and Edge-TTS both achieve <1.0s first-chunk latency (0.64s–0.90s), qualifying short ack phrases as live-ready.*

---

## 5. Artifact Links
- Comprehensive Bake-Off Report & Listening Protocol: [docs/voice-bakeoff.md](file:///C:/Users/shubh/Documents/ai-interviewer/docs/voice-bakeoff.md)
- Listening Sheet (112 rows, evaluation columns blank): [data/voice_bakeoff/listening_sheet.csv](file:///C:/Users/shubh/Documents/ai-interviewer/data/voice_bakeoff/listening_sheet.csv)
- Blind Randomized Order Sheet: [data/voice_bakeoff/shuffled_order.csv](file:///C:/Users/shubh/Documents/ai-interviewer/data/voice_bakeoff/shuffled_order.csv)
- Audio Samples Directory: [data/voice_bakeoff/](file:///C:/Users/shubh/Documents/ai-interviewer/data/voice_bakeoff/)

---

## 6. Final Pytest Output
```
============================= test session starts =============================
platform win32 -- Python 3.12.10, pytest-9.1.1, pluggy-1.7.0
rootdir: C:\Users\shubh\Documents\ai-interviewer
configfile: pytest.ini
testpaths: tests
plugins: anyio-4.15.1, socket-0.8.1
collected 269 items / 30 deselected / 239 selected

tests\test_ack_bridge_duplication.py ..                                  [  0%]
tests\test_acknowledgements_banned_words.py ....                         [  2%]
tests\test_addendum_12b.py ....                                          [  4%]
tests\test_addendum_12b_carryover.py ...                                 [  5%]
tests\test_call_logger.py ...                                            [  6%]
tests\test_config.py ..                                                  [  7%]
tests\test_consent_and_deletion.py ....                                  [  9%]
tests\test_cross_question_streaming.py ..                                [ 10%]
tests\test_cs_fixtures_evaluation.py .                                   [ 10%]
tests\test_db.py .                                                       [ 10%]
tests\test_decision_engine.py ........                                   [ 14%]
tests\test_difficulty_modes.py .....                                     [ 16%]
tests\test_evaluator.py .............                                    [ 21%]
tests\test_event_loop_heartbeat.py .                                     [ 22%]
tests\test_event_loop_responsiveness.py .                                [ 22%]
tests\test_failure_exemption.py ...                                      [ 23%]
tests\test_failure_injection.py ...........                              [ 28%]
tests\test_fallback_chain.py ....                                        [ 30%]
tests\test_golden_set.py ...                                             [ 31%]
tests\test_hr_bank.py ......                                             [ 33%]
tests\test_interview_engine.py .....                                     [ 35%]
tests\test_key_pool.py ......                                            [ 38%]
tests\test_key_rotation_integration.py ....                              [ 40%]
tests\test_key_security_and_health.py ..                                 [ 41%]
tests\test_kokoro_tts.py ...                                             [ 42%]
tests\test_latency_table.py ......                                       [ 44%]
tests\test_lifecycle.py .....                                            [ 46%]
tests\test_multitenancy.py ...                                           [ 48%]
tests\test_natural_speech.py .......                                     [ 51%]
tests\test_pinned_model_policy.py ....                                   [ 52%]
tests\test_planner.py ....                                               [ 54%]
tests\test_prompt12_task1.py .....                                       [ 56%]
tests\test_prompt12_task2.py ....                                        [ 58%]
tests\test_prompt12_task3.py ....                                        [ 59%]
tests\test_prompt12_task4.py ..                                          [ 60%]
tests\test_prompt12_task5.py ....                                        [ 62%]
tests\test_prompt12b_task1.py .........                                  [ 66%]
tests\test_prompt12b_task2.py ....                                       [ 67%]
tests\test_prompt12b_task4.py ......                                     [ 70%]
tests\test_prompt12c_task2.py ..                                         [ 71%]
tests\test_prompt12c_task3.py ...                                        [ 72%]
tests\test_prompt12c_task5.py ..                                         [ 73%]
tests\test_prompt6_features_regression.py .....                          [ 75%]
tests\test_reasoning_stripper.py ......                                  [ 77%]
tests\test_report_prompt13.py ...                                        [ 79%]
tests\test_report_task2.py .......                                       [ 82%]
tests\test_safety_and_limits.py ....                                     [ 83%]
tests\test_score_scaling.py ....                                         [ 85%]
tests\test_scoring_sanity.py .                                           [ 85%]
tests\test_sentence_splitter.py ...                                      [ 87%]
tests\test_speculative_processing.py ......                              [ 89%]
tests\test_static_sleep_audit.py .                                       [ 89%]
tests\test_stt_quality.py ...                                            [ 91%]
tests\test_stt_safety.py ..                                              [ 92%]
tests\test_vad.py .............                                          [ 97%]
tests\test_voice_bakeoff.py ....                                         [ 99%]
tests\test_websocket.py ..                                               [100%]

=============== 239 passed, 30 deselected, 2 warnings in 40.73s ===============
```

---

## 7. Git Diff Stat & Commit
Commit: `780449f` (`N5: Voice bake-off sample generation (Indian accent + emotion)`)
Tag: `overnight-N5`
Push to origin: skipped (no git remote `origin` configured).
```
 data/voice_bakeoff/... (112 audio files, listening_sheet.csv, shuffled_order.csv)
 docs/overnight/N5-report.md | 195 +++++++++++++++++++++++++++++++++++++++++++
 docs/voice-bakeoff.md       | 199 +++++++++++++++++++++++++++++++++++++++++++
 scripts/voice_bakeoff.py    | 402 ++++++++++++++++++++++++++++++++++++++++++++++++++
 tests/test_voice_bakeoff.py | 125 +++++++++++++++
 117 files changed, 921 insertions(+)
```

---

## 8. Task Checklist Table

| Task | Status | Details / Evidence |
| :--- | :---: | :--- |
| Candidate discovery | PASS | Kokoro (54 on-disk voices checked, 8 selected: `af_heart`, `hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi`, `bf_emma`, `bm_george`, warm variants), Edge-TTS (21 Indian voices checked, 4 selected: `en-IN-NeerjaNeural`, `en-IN-NeerjaExpressiveNeural`, `en-IN-PrabhatNeural`, `hi-IN-SwaraNeural`, warm variant), Piper checked (`rhasspy/piper-voices` lacks `en_IN`). |
| 8-line synthesis | PASS | All 112 audio files generated across 14 voice configurations x 8 lines in `data/voice_bakeoff/<engine>__<voice>/NN.wav` (or `.mp3`). |
| Warm/empathetic setting | PASS | Warm variants generated and measured for Edge-TTS (`en-IN-NeerjaExpressiveNeural_warm`) and Kokoro (`hf_alpha_warm`, `af_heart_warm`). |
| Objective metrics table | PASS | Computed and documented in `docs/voice-bakeoff.md` (synth time, duration, RTF, first chunk latency, peak dBFS, RMS dBFS, clipping %, leading/trailing silence). Full-sentence turns marked "too slow for live" on CPU; short acks live-ready. |
| Listening sheet + blind shuffle | PASS | `data/voice_bakeoff/listening_sheet.csv` (112 rows, evaluation columns blank), `data/voice_bakeoff/shuffled_order.csv` (112 randomized blind IDs `SAMPLE_001` - `SAMPLE_112`), "How to Listen" protocol in `docs/voice-bakeoff.md`. |
| Production voice unchanged | PASS | Default voice remains `af_heart`. No production code or configs modified. |
| Human subjective rating | NEEDS HUMAN | Subjective evaluation of naturalness, Indian accent fit, and emotion requires human listening via the blind protocol. |
