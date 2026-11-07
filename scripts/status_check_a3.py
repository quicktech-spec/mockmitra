import subprocess
import os

items = [
    {
        "name": "8E scoring-scale fix",
        "grep_pattern": "Prompt 8E",
        "report_file": "docs/overnight/N1-report.md",
        "key_files": ["backend/interview/evaluator.py", "tests/test_score_scaling.py"],
        "proof_cmd": 'git grep -n "def to_scale_10" backend/interview/evaluator.py'
    },
    {
        "name": "Prompt 11 key pool",
        "grep_pattern": "keypool",
        "report_file": "docs/overnight/N8-report.md",
        "key_files": ["backend/llm/key_pool.py", "tests/test_key_pool.py"],
        "proof_cmd": 'git grep -n "class KeyPool" backend/llm/key_pool.py'
    },
    {
        "name": "12/12B/12C (4 s wait, caption fix, repeat prompt, report fixes)",
        "grep_pattern": "12B",
        "report_file": "docs/overnight/N1-report.md",
        "key_files": ["backend/audio/vad.py", "tests/test_prompt12b_task1.py"],
        "proof_cmd": 'git grep -n "end_of_speech_silence_s" backend/config.py'
    },
    {
        "name": "13 latency + verify_all",
        "grep_pattern": "Prompt 13",
        "report_file": "docs/overnight/N1-report.md",
        "key_files": ["scripts/verify_all.py", "tests/test_report_prompt13.py"],
        "proof_cmd": 'git grep -n "def run_v01" scripts/verify_all.py'
    },
    {
        "name": "speculative processing",
        "grep_pattern": "Speculative processing",
        "report_file": "docs/overnight/N1-report.md",
        "key_files": ["backend/interview/engine.py", "tests/test_speculative_processing.py"],
        "proof_cmd": 'git grep -n "speculative_start_s" backend/config.py'
    },
    {
        "name": "S3-lite (flaky test, soak, rate limiter, countdown)",
        "grep_pattern": "S3-LITE",
        "report_file": "docs/overnight/SUMMARY.md",
        "key_files": ["scripts/soak.py", "tests/test_client_rate_limiter.py"],
        "proof_cmd": 'git grep -n "class ClientSideRateLimiter" backend/llm/rate_limiter.py'
    },
    {
        "name": "R1/R1b routing and quota",
        "grep_pattern": "Prompt R1",
        "report_file": "docs/overnight/SUMMARY2.md",
        "key_files": ["backend/llm/client.py", "tests/test_quota_aware_routing.py"],
        "proof_cmd": 'git grep -n "routing:" config.yaml'
    },
    {
        "name": "E1/O1 evaluator fixes (filler/ASR pre-processing)",
        "grep_pattern": "O1: evaluator",
        "report_file": "docs/overnight/O1-report.md",
        "key_files": ["backend/interview/evaluator.py", "tests/test_evaluator_asr_robustness.py"],
        "proof_cmd": 'git grep -n "def preprocess_for_evaluation" backend/interview/evaluator.py'
    },
    {
        "name": "O2 practice history",
        "grep_pattern": "O2: practice history",
        "report_file": "docs/overnight/O2-report.md",
        "key_files": ["backend/db/database.py", "tests/test_practice_history_backend.py"],
        "proof_cmd": 'git grep -n "def get_practice_history" backend/db/database.py'
    },
    {
        "name": "O3 resume/JD personalisation",
        "grep_pattern": "O3: resume",
        "report_file": "docs/overnight/O3-report.md",
        "key_files": ["backend/interview/planner.py", "tests/test_personalised_interview.py"],
        "proof_cmd": 'git grep -n "def validate_personalised_question" backend/interview/planner.py'
    },
    {
        "name": "X1 delivery analytics",
        "grep_pattern": "X1: delivery analytics",
        "report_file": "docs/overnight/X1-report.md",
        "key_files": ["backend/interview/delivery.py", "tests/test_delivery_analytics.py"],
        "proof_cmd": 'git grep -n "def analyze_delivery_metrics" backend/interview/delivery.py'
    },
    {
        "name": "X2 voice engine selection",
        "grep_pattern": "X2: voice engine selection",
        "report_file": "docs/overnight/X2-report.md",
        "key_files": ["backend/audio/tts.py", "tests/test_voice_engine_config.py"],
        "proof_cmd": 'git grep -n "class EdgeTTSAdapter" backend/audio/tts.py'
    },
    {
        "name": "X3 extra question banks",
        "grep_pattern": "X3: draft question banks",
        "report_file": "docs/overnight/X3-report.md",
        "key_files": ["backend/interview/roles.py", "tests/test_x3_question_banks.py"],
        "proof_cmd": 'git grep -n "data_analyst" backend/interview/roles.py'
    },
    {
        "name": "X4 hardening",
        "grep_pattern": "X4: hardening",
        "report_file": "docs/overnight/X4-report.md",
        "key_files": ["backend/session_tracker.py", "tests/test_x4_hardening.py", "Dockerfile"],
        "proof_cmd": 'git grep -n "def check_ip_rate_limit" backend/session_tracker.py'
    },
    {
        "name": "SV1 Sarvam adapters",
        "grep_pattern": "Sarvam",
        "report_file": "NOT FOUND",
        "key_files": ["backend/audio/sarvam_stt.py", "backend/audio/sarvam_tts.py"],
        "proof_cmd": 'git grep -n -i "sarvam" backend/'
    },
    {
        "name": "HR bank",
        "grep_pattern": "HR bank",
        "report_file": "docs/overnight/N3-report.md",
        "key_files": ["data/questions/hr.yaml", "tests/test_hr_bank.py"],
        "proof_cmd": 'git grep -n "role: \\"HR\\"" data/questions/hr.yaml'
    },
    {
        "name": "difficulty modes",
        "grep_pattern": "Difficulty modes",
        "report_file": "docs/overnight/N4-report.md",
        "key_files": ["backend/interview/engine.py", "tests/test_difficulty_modes.py"],
        "proof_cmd": 'git grep -n "self.difficulty_mode" backend/interview/engine.py'
    },
    {
        "name": "draft-bank tagging",
        "grep_pattern": "draft bank tagging",
        "report_file": "docs/overnight/X3-report.md",
        "key_files": ["data/questions/data_analyst.yaml", "backend/interview/roles.py"],
        "proof_cmd": 'git grep -n "status: draft" data/questions/'
    },
    {
        "name": "golden set v2",
        "grep_pattern": "golden set v2",
        "report_file": "docs/overnight/N6-report.md",
        "key_files": ["data/golden_set/for_human_scoring_v2.csv", "tests/test_golden_set_v2.py"],
        "proof_cmd": 'git grep -n "row_id" data/golden_set/for_human_scoring_v2.csv'
    },
    {
        "name": "voice bake-off",
        "grep_pattern": "Voice bake-off",
        "report_file": "docs/overnight/N5-report.md",
        "key_files": ["scripts/measure_voices.py", "tests/test_voice_bakeoff.py"],
        "proof_cmd": 'git grep -n "run_benchmark" scripts/measure_voices.py'
    },
    {
        "name": "launcher/start.bat",
        "grep_pattern": "launcher",
        "report_file": "docs/overnight/N8-report.md",
        "key_files": ["start.bat", "tests/test_launcher_syntax.py"],
        "proof_cmd": 'git grep -n "powershell" start.bat'
    },
    {
        "name": "retention purge",
        "grep_pattern": "retention",
        "report_file": "docs/overnight/N8-report.md",
        "key_files": ["scripts/purge_audit_audio.py", "tests/test_purge_audit_audio.py"],
        "proof_cmd": 'git grep -n "def purge_audit_audio" scripts/purge_audit_audio.py'
    },
    {
        "name": ".env.example",
        "grep_pattern": "launcher",
        "report_file": "docs/overnight/N8-report.md",
        "key_files": [".env.example"],
        "proof_cmd": 'git grep -n "GROQ_API_KEY" .env.example'
    }
]

print("=== PART A3: PROMPT-BY-PROMPT STATUS TABLE ===")
print("| Item | Commit Hash | Report File | Key Files Evidence | Verdict | Proving Command Output |")
print("|---|---|---|---|---|---|")

for it in items:
    # 1. Commit hash
    cmd = f'git log --grep="{it["grep_pattern"]}" -n 1 --pretty=format:"%h %s"'
    res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    commit = res.stdout.strip() if res.stdout.strip() else "NOT FOUND"
    commit_short = commit[:7] if commit != "NOT FOUND" else "NOT FOUND"

    # 2. Report file
    rf = it["report_file"]
    rf_exists = os.path.exists(rf) if rf != "NOT FOUND" else False
    rf_status = rf if rf_exists else ("NOT FOUND" if rf == "NOT FOUND" else f"MISSING ({rf})")

    # 3. Key files
    existing_kf = [f for f in it["key_files"] if os.path.exists(f)]
    missing_kf = [f for f in it["key_files"] if not os.path.exists(f)]
    
    # 4. Verdict
    if len(existing_kf) == len(it["key_files"]) and commit != "NOT FOUND":
        verdict = "BUILT"
    elif len(existing_kf) > 0 or commit != "NOT FOUND":
        verdict = "PARTIAL"
    else:
        verdict = "NOT BUILT"

    # 5. Proving command
    proof_res = subprocess.run(it["proof_cmd"], shell=True, capture_output=True, text=True)
    proof_out = proof_res.stdout.strip() or proof_res.stderr.strip()
    proof_line = proof_out.splitlines()[0] if proof_out.splitlines() else "NONE"

    kf_summary = ", ".join([os.path.basename(f) for f in existing_kf])
    print(f"| {it['name']} | `{commit_short}` | `{rf_status}` | `{kf_summary}` | **{verdict}** | `{proof_line}` |")
