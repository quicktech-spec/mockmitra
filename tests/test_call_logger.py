import os
import subprocess
import json
import uuid
import pytest
from backend.db.database import SessionLocal, init_db
from backend.db.models import CallLog
from backend.db.call_logger import log_call, get_usage_summary, get_today_cost, sanitize_text

# Ensure tables are initialized
init_db()

def test_log_call_and_usage_report_totals_match():
    """Verifies that call logger persists telemetry and totals from usage_report match the database exactly."""
    org_test = f"test_usage_org_{uuid.uuid4().hex[:8]}"

    # Insert 3 simulated calls of different types
    log_call(
        call_type="llm",
        provider="groq",
        model="qwen/qwen3.8-27b",
        input_tokens=500,
        output_tokens=150,
        latency_ms=420.5,
        status="success",
        organization_id=org_test
    )
    log_call(
        call_type="stt",
        provider="groq",
        model="whisper-large-v3-turbo",
        input_tokens=15, # 15 seconds
        output_tokens=0,
        latency_ms=310.2,
        status="success",
        organization_id=org_test
    )
    log_call(
        call_type="tts",
        provider="edge_tts",
        model="en-IN-NeerjaNeural",
        input_tokens=0,
        output_tokens=180, # 180 chars
        latency_ms=515.0,
        status="success",
        organization_id=org_test
    )

    # Query DB directly
    db = SessionLocal()
    try:
        entries = db.query(CallLog).filter(CallLog.organization_id == org_test).all()
        assert len(entries) >= 3
        db_total_tokens = sum(e.total_tokens for e in entries)
        db_total_cost = sum(e.estimated_cost_usd for e in entries)
        db_total_calls = len(entries)
    finally:
        db.close()

    # Query via usage summary helper
    summary = get_usage_summary(organization_id=org_test, days=1)
    report_calls = sum(r["total_calls"] for r in summary)
    report_tokens = sum(r["total_tokens"] for r in summary)
    report_cost = sum(r["total_cost_usd"] for r in summary)

    assert report_calls == db_total_calls
    assert report_tokens == db_total_tokens
    assert abs(report_cost - db_total_cost) < 1e-5

    # Run usage_report.py CLI with --json and --org
    python_exe = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".venv", "Scripts", "python.exe")
    script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "usage_report.py")

    cmd = [python_exe, script_path, "--org", org_test, "--json"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
    cli_data = json.loads(proc.stdout)

    cli_calls = sum(r["total_calls"] for r in cli_data["breakdown"])
    cli_tokens = sum(r["total_tokens"] for r in cli_data["breakdown"])
    cli_cost = sum(r["total_cost_usd"] for r in cli_data["breakdown"])

    assert cli_calls == db_total_calls
    assert cli_tokens == db_total_tokens
    assert abs(cli_cost - db_total_cost) < 1e-5


def test_no_secrets_appear_in_log_table():
    """Verifies that API keys and secrets are thoroughly redacted and never stored in call_logs."""
    fake_groq_key = "gsk_" + "abcd1234efgh5678ijkl9012mnop3456"
    fake_gemini_key = "AIza" + "SyD-fakeKeyExample1234567890abcdef"
    fake_bearer = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.secret"

    error_with_secrets = f"Failed call: Authorization failed with {fake_groq_key} and {fake_gemini_key} using {fake_bearer}"

    # Log call with leaked keys in error message
    log_id = log_call(
        call_type="llm",
        provider="groq",
        model="qwen/qwen3.8-27b",
        input_tokens=100,
        output_tokens=0,
        latency_ms=150.0,
        status="error",
        error_message=error_with_secrets,
        organization_id="org_secret_test"
    )

    db = SessionLocal()
    try:
        entry = db.query(CallLog).filter(CallLog.id == log_id).first()
        assert entry is not None
        assert fake_groq_key not in entry.error_message
        assert fake_gemini_key not in entry.error_message
        assert fake_bearer not in entry.error_message
        assert "[REDACTED_SECRET]" in entry.error_message

        # Scan ALL records in call_logs table for potential leaked secrets
        all_logs = db.query(CallLog).all()
        for l in all_logs:
            err = l.error_message or ""
            assert "gsk_" not in err
            assert "AIza" not in err
    finally:
        db.close()


def test_no_candidate_full_answers_in_log_table():
    """Verifies that candidate transcripts or full answer texts are never stored in the call_logs table."""
    candidate_secret_answer = "My proprietary design used Redis clusters and 1000 Kafka partitions."

    # Verify CallLog table schema has NO text/content column for full answers
    column_names = [c.name for c in CallLog.__table__.columns]
    assert "content" not in column_names
    assert "transcript" not in column_names
    assert "prompt" not in column_names
    assert "answer" not in column_names

    db = SessionLocal()
    try:
        # Check every row in call_logs to ensure candidate text never appears anywhere
        all_logs = db.query(CallLog).all()
        for l in all_logs:
            for col in ["error_message", "provider", "model"]:
                val = getattr(l, col) or ""
                assert candidate_secret_answer not in str(val)
    finally:
        db.close()
