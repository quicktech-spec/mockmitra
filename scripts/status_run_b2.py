import subprocess
import glob

groups = {
    "vad": ["tests/test_vad.py"],
    "stt": ["tests/test_stt_quality.py", "tests/test_stt_safety.py"],
    "tts": ["tests/test_kokoro_tts.py", "tests/test_voice_bakeoff.py", "tests/test_voice_engine_config.py"],
    "evaluator/scoring": [
        "tests/test_evaluator.py",
        "tests/test_evaluator_asr_robustness.py",
        "tests/test_score_scaling.py",
        "tests/test_scoring_sanity.py",
        "tests/test_golden_set.py",
        "tests/test_golden_set_v2.py",
        "tests/test_cs_fixtures_evaluation.py"
    ],
    "report": [
        "tests/test_report_prompt13.py",
        "tests/test_report_task2.py"
    ],
    "planner/roles/banks": [
        "tests/test_planner.py",
        "tests/test_plan_snapshot.py",
        "tests/test_hr_bank.py",
        "tests/test_x3_question_banks.py",
        "tests/test_difficulty_modes.py",
        "tests/test_ack_bridge_duplication.py",
        "tests/test_acknowledgements_banned_words.py",
        "tests/test_natural_speech.py"
    ],
    "key pool/rate limiter/routing": [
        "tests/test_key_pool.py",
        "tests/test_key_rotation_integration.py",
        "tests/test_key_security_and_health.py",
        "tests/test_client_rate_limiter.py",
        "tests/test_quota_aware_routing.py",
        "tests/test_never_speak_reasoning.py",
        "tests/test_pinned_model_policy.py",
        "tests/test_reasoning_stripper.py",
        "tests/test_redaction.py",
        "tests/test_call_logger.py"
    ],
    "websocket/engine": [
        "tests/test_websocket.py",
        "tests/test_interview_engine.py",
        "tests/test_decision_engine.py",
        "tests/test_speculative_processing.py",
        "tests/test_cross_question_streaming.py",
        "tests/test_lifecycle.py",
        "tests/test_failure_exemption.py",
        "tests/test_failure_injection.py",
        "tests/test_fallback_chain.py",
        "tests/test_event_loop_heartbeat.py",
        "tests/test_event_loop_responsiveness.py",
        "tests/test_multitenancy.py",
        "tests/test_x4_hardening.py"
    ],
    "history": [
        "tests/test_practice_history_backend.py",
        "tests/test_practice_history_browser.py",
        "tests/test_practice_insights.py",
        "tests/test_consent_and_deletion.py",
        "tests/test_purge_audit_audio.py"
    ],
    "delivery": [
        "tests/test_delivery_analytics.py",
        "tests/test_delivery_browser.py"
    ],
    "personalisation": [
        "tests/test_personalised_interview.py",
        "tests/test_personalise_browser.py"
    ],
    "acceptance/audit": glob.glob("tests/acceptance/*.py") + glob.glob("tests/audit_eval/*.py")
}

print("=== PART B2: PER-AREA PYTEST RUNS ===", flush=True)
for area, flist in groups.items():
    existing = [f for f in flist if glob.glob(f)]
    if not existing:
        print(f"| {area} | 0 files | SKIPPED/NOT_FOUND |", flush=True)
        continue
    cmd = [
        r".venv\Scripts\pytest.exe",
        "-m", "not live and not e2e",
        "--disable-socket",
        "--allow-hosts=127.0.0.1,localhost",
    ] + existing
    p = subprocess.run(cmd, capture_output=True, text=True)
    lines = [l.strip() for l in p.stdout.strip().splitlines() if l.strip()]
    last_line = lines[-1] if lines else "NO OUTPUT"
    print(f"Area: {area}", flush=True)
    print(f"  Files: {len(existing)}", flush=True)
    print(f"  Exit code: {p.returncode}", flush=True)
    print(f"  Raw last line: {last_line}", flush=True)
