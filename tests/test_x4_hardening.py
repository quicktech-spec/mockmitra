"""
tests/test_x4_hardening.py

Unit and integration tests for Prompt X4: Hardening & Safety:
1. Lifespan startup and shutdown execution
2. Oversize WebSocket message (>10MB) and audio chunk (>512KB) rejection
3. 4th concurrent session per device_id rejected cleanly (HTTP 429 / WS error)
4. Per-IP rate limiting (10 starts/min max; 11th rejected with HTTP 429)
5. Default CORS behavior restricted to configured origins
6. Security headers presence on REST responses
7. /health fields (app_version, git_commit, uptime, per_model_budget_usage) with zero secrets
8. Automated route consistency assertion against docs/api.md
"""

import os
import sys
import json
import base64
import asyncio
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock

from backend.server import app, lifespan, settings
from backend.session_tracker import reset_session_tracker, register_active_session, unregister_active_session, _ACTIVE_DEVICE_SESSIONS

client = TestClient(app)

@pytest.fixture(autouse=True)
def clean_tracker():
    reset_session_tracker()
    yield
    reset_session_tracker()

def test_lifespan_startup_and_shutdown():
    """TASK 1: Lifespan context manager initializes components and cleanly disposes resources."""
    async def _test():
        async with lifespan(app):
            from backend.db.database import engine
            assert engine is not None
    asyncio.run(_test())

def test_security_headers_present_on_rest():
    """TASK 2: Security headers are present on REST responses."""
    resp = client.get("/health")
    assert resp.status_code == 200
    headers = resp.headers
    assert headers.get("X-Content-Type-Options") == "nosniff"
    assert headers.get("X-Frame-Options") == "DENY"
    assert headers.get("X-XSS-Protection") == "1; mode=block"
    assert headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert "default-src 'self'" in headers.get("Content-Security-Policy", "")
    assert headers.get("X-Request-ID") is not None

def test_cors_default_behavior():
    """TASK 2: Allowed origins receive CORS headers; unauthorized origins do not."""
    # Allowed origin: http://localhost:5173
    resp_ok = client.options("/api/roles", headers={
        "Origin": "http://localhost:5173",
        "Access-Control-Request-Method": "GET"
    })
    assert resp_ok.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # Unauthorized origin: http://evil-third-party.example.com
    resp_blocked = client.options("/api/roles", headers={
        "Origin": "http://evil-third-party.example.com",
        "Access-Control-Request-Method": "GET"
    })
    assert resp_blocked.headers.get("access-control-allow-origin") != "http://evil-third-party.example.com"

def test_fourth_concurrent_session_rejected_rest():
    """TASK 2: 4th concurrent session for one device_id is rejected cleanly with HTTP 429."""
    dev_id = "test_device_concurrent_limit"
    
    # Start 3 sessions successfully
    for i in range(3):
        resp = client.post("/api/session/start", json={
            "role": "Customer Support",
            "consent": True,
            "device_id": dev_id
        })
        assert resp.status_code == 200, f"Session {i+1} failed: {resp.text}"
    
    # 4th concurrent session must be rejected with 429
    resp_4 = client.post("/api/session/start", json={
        "role": "Customer Support",
        "consent": True,
        "device_id": dev_id
    })
    assert resp_4.status_code == 429
    detail = resp_4.json().get("detail", "")
    assert "Too many concurrent sessions" in detail
    assert "maximum 3" in detail

def test_per_ip_session_start_rate_limit():
    """TASK 2: Max 10 session starts per minute per IP; 11th request is rejected with HTTP 429."""
    test_ip = "198.51.100.99"
    # Send 10 session starts with distinct device_ids to avoid device concurrency cap
    for i in range(10):
        resp = client.post("/api/session/start", json={
            "role": "Customer Support",
            "consent": True,
            "device_id": f"device_ip_rate_{i}"
        }, headers={"X-Forwarded-For": test_ip})
        assert resp.status_code == 200, f"Request {i+1} failed: {resp.text}"

    # 11th start from same test client IP must hit 429
    resp_11 = client.post("/api/session/start", json={
        "role": "Customer Support",
        "consent": True,
        "device_id": "device_ip_rate_11"
    }, headers={"X-Forwarded-For": test_ip})
    assert resp_11.status_code == 429
    detail = resp_11.json().get("detail", "")
    assert "Rate limit exceeded" in detail
    assert "maximum 10" in detail
    reset_session_tracker()

def test_oversized_text_inputs_rejected_rest():
    """TASK 2: Resume or JD > 6000 chars rejected with HTTP 400."""
    oversized = "A" * 6001
    resp_jd = client.post("/api/session/start", json={
        "role": "Customer Support",
        "consent": True,
        "jd": oversized,
        "device_id": "dev_oversize_test_1"
    })
    assert resp_jd.status_code == 400
    assert "Job description exceeds maximum allowed length" in resp_jd.json().get("detail", "")

    resp_cv = client.post("/api/session/start", json={
        "role": "Customer Support",
        "consent": True,
        "resume": oversized,
        "device_id": "dev_oversize_test_2"
    })
    assert resp_cv.status_code == 400
    assert "Resume exceeds maximum allowed length" in resp_cv.json().get("detail", "")

def test_websocket_oversize_and_concurrency_checks():
    """TASK 2: Oversize WS message, oversize audio chunk, and 4th concurrent session rejected cleanly."""
    sess_id = "sess_ws_hardening_test"
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        # 1. Initial idle state change
        init_ev = ws.receive_json()
        assert init_ev.get("type") == "state_change"
        assert init_ev.get("state") == "idle"

        # 2. Oversize audio chunk (binary bytes > 512KB)
        huge_chunk = b"\x00" * (512 * 1024 + 10)
        ws.send_bytes(huge_chunk)
        err1 = ws.receive_json()
        assert err1.get("type") == "error"
        assert err1.get("code") == "CHUNK_TOO_LARGE"

        # 3. Oversize audio_chunk in base64 JSON (> 512KB decoded)
        b64_huge = base64.b64encode(huge_chunk).decode("ascii")
        ws.send_text(json.dumps({
            "type": "audio_chunk",
            "data": b64_huge
        }))
        err2 = ws.receive_json()
        assert err2.get("type") == "error"
        assert err2.get("code") == "CHUNK_TOO_LARGE"

        # 4. Oversize JSON text message (> 10MB)
        huge_text_payload = json.dumps({"type": "ping", "padding": "x" * (10 * 1024 * 1024 + 100)})
        ws.send_text(huge_text_payload)
        err3 = ws.receive_json()
        assert err3.get("type") == "error"
        assert err3.get("code") == "MESSAGE_TOO_LARGE"

def test_websocket_4th_concurrent_session_rejected():
    """TASK 2: 4th concurrent session for one device on WebSocket is rejected cleanly."""
    dev_id = "ws_device_concurrent_check"
    # Pre-register 3 active sessions
    register_active_session(dev_id, "sess_active_1")
    register_active_session(dev_id, "sess_active_2")
    register_active_session(dev_id, "sess_active_3")

    with client.websocket_connect("/ws/interview/sess_attempt_4") as ws:
        # Consume initial idle frame
        init_ev = ws.receive_json()
        assert init_ev.get("type") == "state_change" and init_ev.get("state") == "idle"

        # Send start_session
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Customer Support",
            "consent": True,
            "device_id": dev_id
        }))
        err = ws.receive_json()
        assert err.get("type") == "error"
        assert err.get("code") == "CONCURRENT_LIMIT_REACHED"
        assert "Too many concurrent sessions" in err.get("message", "")

def test_health_endpoint_expanded_fields():
    """TASK 3: /health returns app_version, git_commit, uptime, per_model_budget_usage, without secrets."""
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()

    assert data.get("status") == "healthy"
    assert data.get("app_version") == "2.1.0"
    assert isinstance(data.get("git_commit"), str) and len(data.get("git_commit")) > 0
    assert isinstance(data.get("uptime"), (int, float)) and data.get("uptime") >= 0
    assert "per_model_budget_usage" in data
    assert "daily_budgets" in data
    assert "key_pools" in data

    # Assert no secret patterns anywhere in the response text
    raw_text = resp.text
    assert "gsk_" not in raw_text
    assert "AIzaSy" not in raw_text
    assert "Bearer" not in raw_text

def test_api_documentation_coverage_against_fastapi_routes():
    """TASK 4: Asserts that all registered FastAPI routes are documented in docs/api.md."""
    api_doc_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "api.md")
    assert os.path.exists(api_doc_path), "docs/api.md does not exist!"

    with open(api_doc_path, "r", encoding="utf-8") as f:
        doc_content = f.read()

    ignored_routes = {"/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc", "/samples"}

    missing_routes = []
    for route in app.routes:
        path = getattr(route, "path", None)
        if not path or path in ignored_routes:
            continue
        # Ensure path appears in doc_content
        if path not in doc_content:
            missing_routes.append(path)

    assert len(missing_routes) == 0, f"The following FastAPI routes are missing from docs/api.md: {missing_routes}"
