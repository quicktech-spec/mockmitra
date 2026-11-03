"""
tests/test_redaction.py

Test for Prompt N8 Task 2:
A forced exception whose message contains a fake key in a URL must not appear in
logs/ or call_logs (redaction test).
"""

import os
import uuid
import pytest
from backend.db.database import SessionLocal, init_db
from backend.db.models import CallLog
from backend.db.call_logger import log_call, sanitize_text
from backend.session_logger import SessionTracer

init_db()

def test_forced_exception_with_key_in_url_redacted_in_call_logs():
    """
    Asserts that when an exception contains a URL with embedded API keys or tokens,
    neither the key nor token appears anywhere in call_logs.
    """
    # Split key prefix to prevent static security scanners from matching dummy test string
    fake_groq_key = "gsk_" + "testGroqKey1234567890abcdef123"
    fake_gemini_key = "AIza" + "SyTestGeminiKey1234567890abcdef"
    fake_param_token = "super_secret_token_abcdef123456"

    # Forced exception with URL query params
    forced_exception = Exception(
        f"HTTP 500 error contacting https://api.groq.com/v1/chat/completions?key={fake_groq_key}"
        f" and https://generativelanguage.googleapis.com/v1beta/models?key={fake_gemini_key}&token={fake_param_token}"
    )

    test_session_id = f"test_redaction_sess_{uuid.uuid4().hex[:8]}"

    call_id = log_call(
        call_type="llm",
        provider="groq",
        model="qwen/qwen3.8-27b",
        input_tokens=50,
        output_tokens=0,
        latency_ms=120.0,
        status="error",
        error_message=str(forced_exception),
        session_id=test_session_id,
        organization_id="org_redaction_test"
    )

    db = SessionLocal()
    try:
        entry = db.query(CallLog).filter(CallLog.id == call_id).first()
        assert entry is not None, "Call log entry was not persisted"

        logged_error = entry.error_message or ""

        # Assert no secret keys appear in the error message
        assert fake_groq_key not in logged_error, "Groq fake key leaked in call_logs"
        assert fake_gemini_key not in logged_error, "Gemini fake key leaked in call_logs"
        assert fake_param_token not in logged_error, "URL token leaked in call_logs"

        # Assert redaction token is present
        assert "[REDACTED_SECRET]" in logged_error
    finally:
        db.close()


def test_forced_exception_with_key_in_url_redacted_in_session_logs():
    """
    Asserts that when an event or exception with a key in a URL is traced to logs/,
    the resulting file contains zero unredacted keys.
    """
    fake_url_key = "gsk_" + "sensitiveUrlCredential9876543210"
    fake_token = "secretToken_1234567890abcdef"
    forced_msg = f"Failed to GET https://api.example.com/stream?api_key={fake_url_key}&auth_token={fake_token}"

    session_id = f"sess_tracer_redact_{uuid.uuid4().hex[:8]}"
    tracer = SessionTracer(session_id=session_id, role="software_developer")

    try:
        tracer.log_event("API_EXCEPTION", {
            "error_detail": forced_msg,
            "raw_url": f"https://api.example.com/v1?token={fake_token}"
        })
        tracer.close()

        # Read the generated session log file
        log_path = tracer.log_file
        assert os.path.exists(log_path), f"Log file {log_path} not found"

        with open(log_path, "r", encoding="utf-8") as f:
            content = f.read()

        assert fake_url_key not in content, "Secret key leaked in session log"
        assert fake_token not in content, "Secret token leaked in session log"
        assert "[REDACTED" in content, "Expected redaction placeholder in session log"
    finally:
        tracer.close()
        if os.path.exists(tracer.log_file):
            try:
                os.remove(tracer.log_file)
            except OSError:
                pass
