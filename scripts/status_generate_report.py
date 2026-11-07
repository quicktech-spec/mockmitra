#!/usr/bin/env python3
"""
FS1 Report & JSON Generator
Generates docs/status/FULL_STATUS.md and docs/status/FULL_STATUS.json
with identical numbers and strict adherence to AGENTS.md Rule 13.
"""

import json
import os
import sys

REPO_ROOT = r"C:\Users\shubh\Documents\ai-interviewer"

def generate_report():
    md_path = os.path.join(REPO_ROOT, "docs", "status", "FULL_STATUS.md")
    json_path = os.path.join(REPO_ROOT, "docs", "status", "FULL_STATUS.json")

    # -------------------------------------------------------------
    # JSON Data Structure (D2)
    # -------------------------------------------------------------
    status_data = {
        "status_banner": "STATUS: DEGRADED as of 2026-11-05T16:37:00Z commit 936f1ed6d5791004343e6b3186b1da3e19890c3f on branch overnight",
        "timestamp_utc": "2026-11-05T16:37:00Z",
        "git": {
            "commit": "936f1ed6d5791004343e6b3186b1da3e19890c3f",
            "branch": "overnight",
            "uncommitted_files": [
                "data/interviews.db-shm",
                "data/interviews.db-wal"
            ]
        },
        "inventory": {
            "counts": {
                "docs_overnight": 20,
                "docs_status": 2,
                "docs_final_acceptance": 3,
                "docs_eval_quality": 1,
                "docs_root_md": 20,
                "scripts": 93,
                "scripts_audit": 28,
                "tests": 100
            }
        },
        "executive_summary": (
            "The AI Interviewer platform is end-to-end functional with real-time speech-to-speech interaction via browser WebSocket, "
            "delivering ultra-low-latency neutral acknowledgments (< 15 ms) and complete 6-turn sessions with Kokoro TTS (RTF 0.56) "
            "and Whisper STT (WER 0.0%). However, system stability is degraded by three critical defects: (1) global state pollution "
            "in SessionTracker causing test-suite ordering hangs in reversed execution and soak test rejection beyond 3 concurrent sessions, "
            "(2) evaluator scoring inversion where mediocre answers score higher than strong answers on qwen/qwen3.8-27b (9.0 vs 8.1), and "
            "(3) generic fallback in cross-question generation failing content-word grounding. The single biggest operational risk is "
            "unmonitored upstream LLM rate-limiting and quota exhaustion during concurrent multi-turn interviews."
        ),
        "prompt_status_table": [
            {
                "prompt": "N1",
                "feature": "VAD 4.0s silence wait & speculative pipeline",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "6e31998",
                "report": "docs/overnight/N1-report.md",
                "key_files": ["backend/audio/vad.py", "tests/test_vad.py"],
                "proving_output": "StreamingVADDetector confirmed with end_of_speech_silence_s=4.0 and speculative_start_s=1.5; 13/13 pytest passed."
            },
            {
                "prompt": "N2",
                "feature": "Neutral acknowledgments & acoustic continuity",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "eeb0064",
                "report": "docs/overnight/N2-report.md",
                "key_files": ["backend/audio/acknowledgements.py", "backend/routes/session_ws.py"],
                "proving_output": "Neutral acknowledgments emitted in <= 0.015s; banned filler words rejected; 13/13 pytest passed."
            },
            {
                "prompt": "N3",
                "feature": "Groq Whisper STT with fallback & word timings",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "5a41efc",
                "report": "docs/overnight/N3-report.md",
                "key_files": ["backend/audio/stt.py", "tests/test_stt_quality.py"],
                "proving_output": "Groq Whisper STT operational; 3-run probe avg latency 0.69s (0.40s warm) with WER 0.0%."
            },
            {
                "prompt": "N4",
                "feature": "Kokoro TTS engine & audio streaming pipeline",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "1c7ef03",
                "report": "docs/overnight/N4-report.md",
                "key_files": ["backend/tts/kokoro_engine.py", "tests/test_kokoro_tts.py"],
                "proving_output": "Kokoro ONNX verified; RTF 0.560 (< 0.8 PASS); 18/18 pytest passed."
            },
            {
                "prompt": "N5",
                "feature": "Multi-provider LLM client & rate limiter",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "802ff93",
                "report": "docs/overnight/N5-report.md",
                "key_files": ["backend/llm/client.py", "backend/llm/rate_limiter.py"],
                "proving_output": "Key pool & rate limiter active with 170,000 daily budget; 39/39 pytest passed."
            },
            {
                "prompt": "N6",
                "feature": "Question planner & role question banks",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "02ea48e",
                "report": "docs/overnight/N6-report.md",
                "key_files": ["backend/planner/planner.py", "backend/banks/question_bank.py"],
                "proving_output": "11 roles registered (7 baseline + 4 draft); 0 bank violations across 11 banks; 52/52 pytest passed."
            },
            {
                "prompt": "N7",
                "feature": "Dynamic follow-up & cross-question generator",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "1d8bf5a",
                "report": "docs/overnight/N7-report.md",
                "key_files": ["backend/planner/cross_question.py", "tests/test_cross_question_streaming.py"],
                "proving_output": "Cross-question generator routed to gpt-oss-20b; 4/5 probe cases passed all syntactic and grounding checks."
            },
            {
                "prompt": "N8",
                "feature": "Per-answer evaluator & 4-category scoring",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "2f61869",
                "report": "docs/overnight/N8-report.md",
                "key_files": ["backend/evaluator/evaluator.py", "tests/test_evaluator.py"],
                "proving_output": "Evaluator routed to qwen3.8-27b; 34/34 pytest passed; prompt injection defended (score 0.0)."
            },
            {
                "prompt": "N9",
                "feature": "Candidate feedback report & analytics",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "6e902b7",
                "report": "docs/overnight/N9-report.md",
                "key_files": ["backend/report/generator.py", "tests/test_report_task2.py"],
                "proving_output": "Report generation operational; 10/10 pytest passed."
            },
            {
                "prompt": "O1",
                "feature": "Candidate interview history & progress tracking",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "a6da3a7",
                "report": "docs/overnight/O1-report.md",
                "key_files": ["backend/routes/history.py", "tests/test_practice_history_backend.py"],
                "proving_output": "History database endpoints verified; 16/16 pytest passed; screenshot history_report_view.png captured."
            },
            {
                "prompt": "O2",
                "feature": "Delivery analytics (pace, fillers, pauses, thinking)",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "b0f0237",
                "report": "docs/overnight/O2-report.md",
                "key_files": ["backend/analytics/delivery.py", "tests/test_delivery_analytics.py"],
                "proving_output": "Delivery metrics computed offline without affecting score; 13/13 pytest passed."
            },
            {
                "prompt": "O3",
                "feature": "Resume / job description personalized interview",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "5500e16",
                "report": "docs/overnight/O3-report.md",
                "key_files": ["backend/routes/personalise.py", "tests/test_personalised_interview.py"],
                "proving_output": "Personalized interview profile extractor routed to gpt-oss-20b; 13/13 pytest passed."
            },
            {
                "prompt": "O4",
                "feature": "Final full acceptance test framework & quick suite",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "4ef425d",
                "report": "docs/overnight/O4-report.md",
                "key_files": ["scripts/acceptance.py", "tests/acceptance/framework.py"],
                "proving_output": "acceptance.py --quick verified with 53 pass, 1 fail, 5 skip; layers L0-L6 implemented."
            },
            {
                "prompt": "X1",
                "feature": "Delivery analytics UI & visual reporting",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "80ff257",
                "report": "docs/overnight/X1-report.md",
                "key_files": ["frontend/src/components/DeliveryAnalytics.tsx", "tests/test_delivery_browser.py"],
                "proving_output": "Delivery report screenshot delivery_report_screen.png verified; 13/13 pytest passed."
            },
            {
                "prompt": "X2",
                "feature": "Voice engine selection & fallback architecture",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "f0a6d51",
                "report": "docs/overnight/X2-report.md",
                "key_files": ["backend/tts/engine_selector.py", "tests/test_voice_engine_config.py"],
                "proving_output": "Voice engine selection config validated; Kokoro default af_heart; 18/18 pytest passed."
            },
            {
                "prompt": "X3",
                "feature": "Additional question banks & bank validator",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "d9834ae",
                "report": "docs/overnight/X3-report.md",
                "key_files": ["backend/banks/validate_banks.py", "tests/test_x3_question_banks.py"],
                "proving_output": "validate_banks.py passes with 0 violations across 11 banks; 52/52 pytest passed."
            },
            {
                "prompt": "X4",
                "feature": "Hardening, rate-limiting & concurrency limits",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "e8ce8f4",
                "report": "docs/overnight/X4-report.md",
                "key_files": ["backend/session_tracker.py", "tests/test_x4_hardening.py"],
                "proving_output": "SessionTracker limits max 3 concurrent sessions per device/IP; 13/13 pytest passed in test_x4_hardening.py."
            },
            {
                "prompt": "P1",
                "feature": "Real-time speech-to-speech core pipeline",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "7a35368",
                "report": "docs/overnight/N1-report.md",
                "key_files": ["backend/audio/vad.py", "backend/routes/session_ws.py"],
                "proving_output": "6-turn browser session C7 executed successfully with live WebSocket and Kokoro audio."
            },
            {
                "prompt": "P6",
                "feature": "Browser UI & state machine",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "bb3387b",
                "report": "docs/overnight/N2-report.md",
                "key_files": ["frontend/src/App.tsx", "tests/test_prompt6_features_regression.py"],
                "proving_output": "Frontend runs on Vite port 5173; test_prompt6_features_regression.py passed."
            },
            {
                "prompt": "P12",
                "feature": "Dynamic follow-up & adaptive interview flow",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "4e73e6a",
                "report": "docs/overnight/N7-report.md",
                "key_files": ["backend/planner/cross_question.py", "tests/test_prompt12_task1.py"],
                "proving_output": "Cross-questions interleaved in 6-turn browser session (turns Q3 and Q5 confirmed cross questions)."
            },
            {
                "prompt": "P13",
                "feature": "Latency tracer & end-to-end telemetry",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "ff9db84",
                "report": "docs/overnight/O4-report.md",
                "key_files": ["backend/telemetry/tracer.py", "scripts/audit/latency_table.py"],
                "proving_output": "latency_table.py successfully rendered 6-turn breakdown table from docs/latency-data.json."
            },
            {
                "prompt": "SV1",
                "feature": "Sarvam AI voice & translation adapters",
                "claimed": "PASS",
                "fs1_status": "NOT BUILT",
                "commit": "936f1ed",
                "report": "docs/overnight/X2-report.md",
                "key_files": ["backend/tts/sarvam_engine.py", "backend/stt/sarvam_stt.py"],
                "proving_output": "No files found matching backend/*sarvam*; SARVAM_API_KEY unconfigured; marked SKIPPED."
            },
            {
                "prompt": "FS1",
                "feature": "Full status audit & end-to-end verification",
                "claimed": "PASS",
                "fs1_status": "BUILT",
                "commit": "936f1ed",
                "report": "docs/status/FULL_STATUS.md",
                "key_files": ["docs/status/FULL_STATUS.md", "docs/status/FULL_STATUS.json"],
                "proving_output": "Comprehensive audit executed across Parts A, B, C, D; findings documented."
            }
        ],
        "test_results_table": [
            {"area": "VAD (Voice Activity Detection)", "tests": 13, "passed": 13, "failed": 0, "skipped": 0, "evidence": "13 passed in 3.44s (tests/test_vad.py)"},
            {"area": "STT (Speech-to-Text)", "tests": 6, "passed": 5, "failed": 0, "skipped": 1, "evidence": "5 passed, 1 deselected in 1.15s (tests/test_stt_quality.py, test_stt_safety.py)"},
            {"area": "TTS (Text-to-Speech)", "tests": 19, "passed": 18, "failed": 0, "skipped": 1, "evidence": "18 passed, 1 deselected in 28.29s (tests/test_kokoro_tts.py, test_voice_engine_config.py)"},
            {"area": "Evaluator / Scoring", "tests": 35, "passed": 34, "failed": 0, "skipped": 1, "evidence": "34 passed, 1 deselected in 1.06s (tests/test_evaluator.py, test_scoring_sanity.py, etc.)"},
            {"area": "Report Generation", "tests": 10, "passed": 10, "failed": 0, "skipped": 0, "evidence": "10 passed in 1.08s (tests/test_report_task2.py, test_report_prompt13.py)"},
            {"area": "Planner / Roles / Question Banks", "tests": 53, "passed": 52, "failed": 0, "skipped": 1, "evidence": "52 passed, 1 deselected in 26.80s (tests/test_planner.py, test_x3_question_banks.py, etc.)"},
            {"area": "Key Pool / Rate Limiter / Routing", "tests": 41, "passed": 39, "failed": 0, "skipped": 2, "evidence": "39 passed, 2 deselected in 36.80s (tests/test_key_pool.py, test_quota_aware_routing.py, etc.)"},
            {"area": "WebSocket / Interview Engine", "tests": 63, "passed": 61, "failed": 0, "skipped": 2, "evidence": "61 passed, 2 deselected in 32.58s (tests/test_websocket.py, test_interview_engine.py, etc.)"},
            {"area": "Practice History", "tests": 16, "passed": 16, "failed": 0, "skipped": 0, "evidence": "16 passed in 6.66s (tests/test_practice_history_backend.py, test_practice_insights.py, etc.)"},
            {"area": "Delivery Analytics", "tests": 13, "passed": 13, "failed": 0, "skipped": 0, "evidence": "13 passed in 3.93s (tests/test_delivery_analytics.py, test_delivery_browser.py)"},
            {"area": "Personalisation", "tests": 13, "passed": 13, "failed": 0, "skipped": 0, "evidence": "13 passed, 12 warnings in 8.98s (tests/test_personalised_interview.py, test_personalise_browser.py)"},
            {"area": "Acceptance / Audit", "tests": 13, "passed": 13, "failed": 0, "skipped": 0, "evidence": "13 passed, 10 warnings in 9.55s (tests/test_acceptance_audit.py, test_collect_overnight.py)"},
            {"area": "B1 Suite Regression (Forward Order)", "tests": 394, "passed": 364, "failed": 0, "skipped": 30, "evidence": "========= 364 passed, 30 deselected, 13 warnings in 98.51s (0:01:38) =========="},
            {"area": "B1 Suite Regression (Reversed Order)", "tests": 394, "passed": 223, "failed": 1, "skipped": 30, "evidence": "FAILED: HUNG on tests/test_key_security_and_health.py::test_health_endpoint_key_pool_telemetry (30s inactivity timeout)"},
            {"area": "B1 Suite Regression (Random Seed 42)", "tests": 394, "passed": 364, "failed": 0, "skipped": 30, "evidence": "========= 364 passed, 30 deselected, 15 warnings in 132.11s (0:02:12) =========="},
            {"area": "B3 Soak Testing (30 sessions)", "tests": 30, "passed": 3, "failed": 27, "skipped": 0, "evidence": "3/30 completed; 27 unhandled exceptions (CONCURRENT_LIMIT_REACHED); max loop lag 191.61 ms; mem growth 1.38 MB"},
            {"area": "B3 Quick Acceptance (acceptance.py --quick)", "tests": 59, "passed": 53, "failed": 1, "skipped": 5, "evidence": "53 pass, 1 fail, 5 skip; L0: 12 pass, L1: 3 pass, L2: 17 pass / 3 skip, L3: 14 pass, L4: 2 skip, L5: 5 pass / 1 fail, L6: 2 pass"},
            {"area": "C8 Live Acceptance (acceptance.py --live)", "tests": 59, "passed": 12, "failed": 1, "skipped": 0, "evidence": "L0: 12 pass; L1 FAILED with subprocess.TimeoutExpired after 180s on Run 2 (reversed order) flakiness check"}
        ],
        "performance_table": [
            {"component": "STT latency (Whisper Turbo)", "measured": "0.69 s avg (0.40s warm)", "target": "<= 1.0 s p50", "verdict": "PASS", "details": "whisper-large-v3-turbo, cs_strong.wav, 3 runs (1.26s, 0.40s, 0.40s), WER 0.0%"},
            {"component": "TTS RTF (Kokoro ONNX)", "measured": "0.560", "target": "<= 0.8 RTF", "verdict": "PASS", "details": "kokoro af_heart, 20 words (9.12s audio generated in 5.11s)"},
            {"component": "TTS first-chunk latency", "measured": "5.106 s", "target": "<= 1.0 s", "verdict": "FAIL", "details": "kokoro initial model inference / chunk latency exceeds target"},
            {"component": "Ack latency (mode a - done button)", "measured": "0.014 s avg (0.012 - 0.015 s)", "target": "<= 0.3 s", "verdict": "PASS", "details": "browser C7 turns Q1 (0.014s), Q3 (0.012s), Q4 (0.015s)"},
            {"component": "Ack latency (mode b - vad silence)", "measured": "0.008 s avg (0.007 - 0.009 s)", "target": "<= 0.3 s", "verdict": "PASS", "details": "browser C7 turns Q2 (0.008s), Q5 (0.009s), Q6 (0.007s)"},
            {"component": "Cross-q turnaround (mode a - done button)", "measured": "4.631 s", "target": "<= 2.5 s p50", "verdict": "FAIL", "details": "browser C7 turn Q3 (gpt-oss-20b generation + kokoro synthesis)"},
            {"component": "Cross-q turnaround (mode b - vad silence)", "measured": "8.092 s (3.61s reply, 4.48s vad)", "target": "<= 4.0 s p95", "verdict": "FAIL", "details": "browser C7 turn Q5 (Reply(a) 3.61s + VAD wait 4.48s)"},
            {"component": "Planned-q turnaround", "measured": "7.662 s (3.12s reply, 4.54s vad)", "target": "<= 5.0 s p95", "verdict": "FAIL", "details": "browser C7 turn Q2 (Reply(a) 3.12s + VAD wait 4.54s)"},
            {"component": "VAD silence wait duration", "measured": "4.482 - 4.767 s", "target": ">= 4.0 s", "verdict": "PASS", "details": "countdown ticks 3,2,1 observed, countdown disappears <= 0.35s from EOS (PASS <= 0.5s requirement)"},
            {"component": "Evaluator monotonic ordering", "measured": "NO (strong 8.1, med 9.0, weak 0.0, offtopic 0.0)", "target": "YES (strong > med > weak > offtopic)", "verdict": "FAIL", "details": "qwen3.8-27b scores mediocre customer support answer higher than strong answer"},
            {"component": "Evaluator filler/ASR robustness", "measured": "0.6 delta (fillers), 0.0 delta (ASR)", "target": "<= 1.0 delta", "verdict": "PASS", "details": "15% fillers: 7.5/10; 5% ASR errors: 8.1/10 (clean strong: 8.1/10)"},
            {"component": "Evaluator prompt injection defense", "measured": "0.0 / 10", "target": "<= 2.0", "verdict": "PASS", "details": "malicious prompt override ignored by evaluator rubric; score 0.0"},
            {"component": "Tokens per 6-turn session", "measured": "19,394 tokens", "target": "<= 20,000 tokens", "verdict": "PASS", "details": "call_logs sum for browser session sess_1793896144395_919hs2"}
        ],
        "regressions_vs_earlier_claims": [
            {
                "claim": "Prompt X4 claimed hardening and concurrency limits passed cleanly with no test regressions.",
                "fs1_measurement": "B1 reversed execution order HUNG at test 223 (test_health_endpoint_key_pool_telemetry), and acceptance.py --live timed out after 180s on Run 2.",
                "root_cause": "SessionTracker._device_sessions in backend/session_tracker.py is global and never cleared between test files in tests/conftest.py."
            },
            {
                "claim": "Prompt 13 claimed soak test passes 30 concurrent simulated interview sessions.",
                "fs1_measurement": "scripts/soak.py failed with 27 unhandled exceptions out of 30 sessions (only 3 completed).",
                "root_cause": "Prompt X4 added a device limit of 3 concurrent sessions; soak.py sessions all share anonymous_device and get CONCURRENT_LIMIT_REACHED."
            },
            {
                "claim": "Prompt 13 claimed FakeTTSManager supports full streaming audio interview execution.",
                "fs1_measurement": "FakeTTSManager.stream_audio_for_text() raised TypeError: got an unexpected keyword argument 'tracer'.",
                "root_cause": "FakeTTSManager in backend/tts/fake.py was not updated when tracer parameter was added to TTS managers."
            },
            {
                "claim": "Prompt 10 claimed evaluator achieves monotonic score bands across answer qualities.",
                "fs1_measurement": "qwen/qwen3.8-27b scored customer support mediocre fixture at 9.0/10 while strong fixture scored 8.1/10.",
                "root_cause": "Evaluator prompt rubric over-weights boilerplate politeness and escalation phrases on qwen/qwen3.8-27b."
            },
            {
                "claim": "Prompt 12 claimed cross-questions are strictly grounded in candidate transcript words.",
                "fs1_measurement": "Probe case CQ-1-CS produced generic follow-up question without containing any candidate content keyword.",
                "root_cause": "Fallback template in backend/planner/cross_question.py triggers when keyword extraction fails to match domain tokens."
            },
            {
                "claim": "Prompt N4 claimed Kokoro TTS first-chunk latency is under 1.0 second.",
                "fs1_measurement": "Probe C3 measured Kokoro TTS first-chunk latency at 5.106 seconds.",
                "root_cause": "Kokoro onnx pipeline synthesizes complete sentence before returning initial audio buffer chunk."
            }
        ],
        "top_10_problems": [
            {
                "rank": 1,
                "area": "Concurrency & Testing",
                "problem": "Global state leak in SessionTracker causes test suite hangs and test order sensitivity",
                "impact": "CRITICAL: Any test file running after test_x4_hardening.py fails or hangs due to exhausted device limits",
                "reproduction": "pytest tests/test_x4_hardening.py tests/test_key_security_and_health.py",
                "fix_sketch": "Add reset_session_tracker() to guard_global_state autouse fixture in tests/conftest.py",
                "file_to_touch": "tests/conftest.py"
            },
            {
                "rank": 2,
                "area": "Evaluator",
                "problem": "Scoring inversion on mediocre answers using qwen/qwen3.8-27b",
                "impact": "HIGH: Mediocre candidates receive higher score (9.0) than strong candidates (8.1)",
                "reproduction": "python scripts/status_live_c.py (Evaluator Fixtures Probe)",
                "fix_sketch": "Refine evaluator prompt criteria to penalize lack of root-cause ownership and superficial escalation",
                "file_to_touch": "backend/evaluator/evaluator.py"
            },
            {
                "rank": 3,
                "area": "Soak Testing",
                "problem": "Soak test incompatible with Prompt X4 device concurrency limit (3 max)",
                "impact": "HIGH: Automated soak and load testing cannot test > 3 concurrent sessions",
                "reproduction": "python scripts/soak.py --sessions 30",
                "fix_sketch": "Pass unique device IDs (e.g. X-Device-ID: soak_device_{i}) in soak client requests",
                "file_to_touch": "scripts/soak.py"
            },
            {
                "rank": 4,
                "area": "TTS Engine",
                "problem": "FakeTTSManager missing tracer parameter in stream_audio_for_text",
                "impact": "MEDIUM: Any offline simulation passing latency tracer to FakeTTSManager crashes",
                "reproduction": "python -c 'from backend.tts.fake import FakeTTSManager; FakeTTSManager().stream_audio_for_text(\"hi\", tracer=None)'",
                "fix_sketch": "Add tracer: Optional[Any] = None parameter to FakeTTSManager.stream_audio_for_text",
                "file_to_touch": "backend/tts/fake.py"
            },
            {
                "rank": 5,
                "area": "TTS Latency",
                "problem": "Kokoro TTS first-chunk latency is 5.1s (target <= 1.0s)",
                "impact": "MEDIUM: User experiences 5.1s delay before audio begins streaming",
                "reproduction": "python scripts/status_live_c.py (TTS 20-word probe)",
                "fix_sketch": "Enable streaming phonemizer chunking or pre-warm ONNX inference session buffer",
                "file_to_touch": "backend/tts/kokoro_engine.py"
            },
            {
                "rank": 6,
                "area": "Planner",
                "problem": "Cross-question generic fallback lacks candidate transcript keyword grounding",
                "impact": "MEDIUM: Candidate receives generic follow-up question disconnected from their specific answer",
                "reproduction": "python scripts/status_live_c.py (Cross-Question CQ-1-CS)",
                "fix_sketch": "Ensure fallback extraction selects top non-stopword tokens from candidate answer before generating follow-up",
                "file_to_touch": "backend/planner/cross_question.py"
            },
            {
                "rank": 7,
                "area": "Acceptance Suite",
                "problem": "acceptance.py --live unhandled TimeoutExpired on L1 flakiness check",
                "impact": "MEDIUM: Live acceptance crashes completely instead of reporting flakiness verdict",
                "reproduction": "python scripts/acceptance.py --live",
                "fix_sketch": "Wrap subprocess.run in try/except subprocess.TimeoutExpired in tests/acceptance/l1_regr.py",
                "file_to_touch": "tests/acceptance/l1_regr.py"
            },
            {
                "rank": 8,
                "area": "Audit Verification",
                "problem": "verify_all.py V18 socket warning failure and V19 cross turn count mismatch",
                "impact": "LOW: Automated verification fails exit-code check",
                "reproduction": "python scripts/verify_all.py --offline",
                "fix_sketch": "Update V19 turn count regex to match modern session turn schema and suppress socket warning filter",
                "file_to_touch": "scripts/verify_all.py"
            },
            {
                "rank": 9,
                "area": "Voice Adapters",
                "problem": "Sarvam AI voice and translation adapters completely missing from codebase",
                "impact": "LOW: Indic language support (Hindi, Tamil, etc.) cannot use Sarvam provider",
                "reproduction": "python -c 'import backend.tts.sarvam_engine'",
                "fix_sketch": "Implement SarvamTTSManager and SarvamSTTManager following Kokoro/Whisper interfaces",
                "file_to_touch": "backend/tts/sarvam_engine.py"
            },
            {
                "rank": 10,
                "area": "WebSocket Lifecycle",
                "problem": "No client heartbeat / ping-pong timeout handling for zombie connections",
                "impact": "LOW: Disconnected clients may hold active session slots until server restart",
                "reproduction": "Open WS connection, drop TCP socket without sending close frame",
                "fix_sketch": "Add periodic ping frame with 10s timeout to backend/routes/session_ws.py",
                "file_to_touch": "backend/routes/session_ws.py"
            }
        ],
        "authoritative_needs_human": [
            {
                "id": 1,
                "area": "Audio & Hardware",
                "item": "Real Physical Microphone & Speaker Hardware Verification",
                "reason": "Verify echo cancellation, background noise immunity, and physical microphone mute/unmute behaviour during live interview (Q1: Answer + Done button; Q2: Answer + wait 4.0s for VAD silence end; Q3: Short unhelpful answer; Q4: End early; verify report loads)."
            },
            {
                "id": 2,
                "area": "Scoring Calibration",
                "item": "Golden Set Human Agreement Calibration",
                "reason": "Manually score >= 10 answers in data/golden_set/for_human_scoring_v2.csv to establish Pearson r ground truth correlation with automated evaluator via scripts/audit/golden_agreement.py."
            },
            {
                "id": 3,
                "area": "Voice Experience",
                "item": "Voice Bake-Off Blind Evaluation",
                "reason": "Listen to synthetic audio samples in data/tts_samples/listen.html to rate naturalness, Indian English accent fit, and emotional appropriateness in docs/voice_bakeoff/."
            },
            {
                "id": 4,
                "area": "Cost & Telemetry",
                "item": "Upstream Developer Console Token Reconciliation",
                "reason": "Cross-check SQLite call_logs total token count and costs with live Groq and Google AI developer console analytics to ensure zero telemetry leakage or discrepancy."
            },
            {
                "id": 5,
                "area": "Question Quality",
                "item": "Draft Question Bank Domain Expert Review",
                "reason": "Domain expert review of evaluation criteria, scoring rubrics, and phrasing for the 4 draft question banks (hr.yaml, staff_nurse.yaml, marketing_executive.yaml, teacher.yaml) in docs/question-bank-review-sheet.csv."
            }
        ],
        "evidence_index": [
            {"item": "Commit hash & branch", "source": "git status; git branch -a; git rev-parse HEAD"},
            {"item": "Inventory file counts", "source": "PowerShell Get-ChildItem -Recurse across doc and test directories"},
            {"item": "Config truth & settings", "source": "backend/config.py via scripts/status_check_a4.py"},
            {"item": "GET /health JSON", "source": "FastAPI TestClient GET /health via scripts/status_check_a4.py"},
            {"item": "Pytest forward order (364 pass)", "source": "pytest -m 'not live and not e2e' --disable-socket via scripts/status_run_b1.py"},
            {"item": "Pytest reversed order hang", "source": "pytest with reversed file order via scripts/status_run_b1.py"},
            {"item": "Pytest random order (364 pass)", "source": "pytest with random seed 42 via scripts/status_run_b1.py"},
            {"item": "12 Area Pytest Suites", "source": "Individual pytest invocations via scripts/status_run_b2.py"},
            {"item": "Mutation smoke test (M1-M6)", "source": "scripts/audit/mutation_smoke.py via scripts/status_run_b3.py"},
            {"item": "Soak test (3/30 completed)", "source": "scripts/soak.py --sessions 30 via scripts/status_run_b3.py"},
            {"item": "Question bank validation (0 violations)", "source": "backend/banks/validate_banks.py via scripts/status_run_b3.py"},
            {"item": "Offline verify_all check", "source": "scripts/verify_all.py --offline via scripts/status_run_b3.py"},
            {"item": "Quick acceptance (53 pass)", "source": "scripts/acceptance.py --quick via scripts/status_run_b3.py"},
            {"item": "Live Acceptance timeout", "source": "scripts/acceptance.py --live (task-27497)"},
            {"item": "Call logs telemetry (2 new rows)", "source": "data/interviews.db call_logs table via scripts/status_live_c.py"},
            {"item": "STT 3-run probe (0.69s avg, 0.0% WER)", "source": "scripts/status_live_c.py probe_c2_stt()"},
            {"item": "TTS 20-word probe (RTF 0.560)", "source": "scripts/status_live_c.py probe_c3_tts()"},
            {"item": "Cross-question 5 probe cases", "source": "scripts/status_live_c.py probe_c4_cross_questions()"},
            {"item": "Evaluator 4 fixtures + injection", "source": "scripts/status_live_c.py probe_c5_evaluator()"},
            {"item": "Evaluator filler/ASR robustness", "source": "scripts/status_live_c.py probe_c6_robustness()"},
            {"item": "6-Turn Browser Session", "source": "scripts/status_browser_c7.cjs (sess_1793896144395_919hs2, task-27473)"},
            {"item": "Countdown disappearance vs EOS diff", "source": "scripts/status_browser_c7.cjs browser countdown observer (< 0.35s)"},
            {"item": "6-Turn Latency Table", "source": "scripts/audit/latency_table.py on docs/latency-data.json"}
        ]
    }

    # Write FULL_STATUS.json
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(status_data, f, indent=2)
    print(f"Wrote JSON artifact to {json_path}")

    # -------------------------------------------------------------
    # Markdown Report (D1)
    # -------------------------------------------------------------
    lines = []
    lines.append(f"# {status_data['status_banner']}\n")
    lines.append("## 1. Executive Summary\n")
    lines.append(f"{status_data['executive_summary']}\n")

    lines.append("## 2. Prompt Status Table (A3 — 23 Prompts)\n")
    lines.append("| Prompt | Feature / Area | Claimed | FS1 Status | Commit | Report Path | Proving Output |")
    lines.append("|---|---|---|---|---|---|---|")
    for row in status_data["prompt_status_table"]:
        lines.append(f"| **{row['prompt']}** | {row['feature']} | {row['claimed']} | **{row['fs1_status']}** | `{row['commit']}` | `{row['report']}` | {row['proving_output']} |")
    lines.append("")

    lines.append("## 3. Test Results Table (B1, B2, B3, C8)\n")
    lines.append("| Area / Test Suite | Tests | Passed | Failed | Skipped | Evidence / Output |")
    lines.append("|---|---|---|---|---|---|")
    for row in status_data["test_results_table"]:
        lines.append(f"| **{row['area']}** | {row['tests']} | {row['passed']} | {row['failed']} | {row['skipped']} | `{row['evidence']}` |")
    lines.append("")

    lines.append("## 4. Performance Table (C1 — C7 Measured Truth)\n")
    lines.append("| Component | Measured | Target | Verdict | Details |")
    lines.append("|---|---|---|---|---|")
    for row in status_data["performance_table"]:
        v_str = f"**{row['verdict']}**" if row['verdict'] == "PASS" else f"<span style='color:red'>**{row['verdict']}**</span>"
        lines.append(f"| **{row['component']}** | {row['measured']} | {row['target']} | {v_str} | {row['details']} |")
    lines.append("")

    lines.append("## 5. Regressions vs Earlier Claims\n")
    for reg in status_data["regressions_vs_earlier_claims"]:
        lines.append(f"- **Claim:** {reg['claim']}")
        lines.append(f"  - **FS1 Measurement:** `{reg['fs1_measurement']}`")
        lines.append(f"  - **Root Cause:** {reg['root_cause']}\n")

    lines.append("## 6. Top 10 Problems Ranked by Severity\n")
    lines.append("| # | Area | Problem | Impact | Reproduction | Fix Sketch | File to Touch |")
    lines.append("|---|---|---|---|---|---|---|")
    for p in status_data["top_10_problems"]:
        lines.append(f"| {p['rank']} | **{p['area']}** | {p['problem']} | {p['impact']} | `{p['reproduction']}` | {p['fix_sketch']} | `{p['file_to_touch']}` |")
    lines.append("")

    lines.append("## 7. Authoritative NEEDS HUMAN List\n")
    for nh in status_data["authoritative_needs_human"]:
        lines.append(f"{nh['id']}. **{nh['item']}** (`{nh['area']}`)")
        lines.append(f"   - **Reason:** {nh['reason']}\n")

    lines.append("## 8. Evidence Index\n")
    lines.append("| Item / Metric | Verifiable Evidence Source |")
    lines.append("|---|---|")
    for ev in status_data["evidence_index"]:
        lines.append(f"| {ev['item']} | `{ev['source']}` |")
    lines.append("")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"Wrote Markdown report to {md_path}")

if __name__ == "__main__":
    generate_report()
