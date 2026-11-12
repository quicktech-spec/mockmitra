"""
tests/test_auth.py

Unit and integration tests for FEATURE-1 User Login + Dashboard:
1. test_request_otp_valid_phone() — 200, otp stored
2. test_request_otp_invalid_phone() — 400
3. test_verify_otp_correct() — returns JWT
4. test_verify_otp_wrong() — 401
5. test_verify_otp_expired() — 401
6. test_get_me_valid_token() — returns user info
7. test_dashboard_authenticated() — returns dashboard data
8. test_dashboard_unauthenticated() — 401
"""

import os
import sys
import uuid
import random
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.server import app, settings
from backend.db.database import SessionLocal, init_db, save_practice_summary
from backend.db.models import User, OtpSession, PracticeHistory
from backend.auth import decode_access_token

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()

def test_request_otp_valid_phone():
    """Valid phone generates OTP, stores in DB, and returns 200."""
    phone = f"+9198{random.randint(10000000, 99999999)}"
    resp = client.post("/auth/request-otp", json={"phone": phone})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "success"
    assert data["phone"] == phone

    db = SessionLocal()
    try:
        otp_rec = (
            db.query(OtpSession)
            .filter(OtpSession.phone == phone, OtpSession.used == 0)
            .first()
        )
        assert otp_rec is not None
        assert len(otp_rec.otp_code) == 6
        assert otp_rec.otp_code.isdigit()
    finally:
        db.close()

def test_request_otp_invalid_phone():
    """Invalid phone format returns HTTP 400."""
    invalid_phones = ["12345", "invalid", "", "+14155552671", "+9112345"]
    for ph in invalid_phones:
        resp = client.post("/auth/request-otp", json={"phone": ph})
        assert resp.status_code == 400, f"Expected 400 for '{ph}', got {resp.status_code}"

def test_verify_otp_correct():
    """Correct OTP verification marks OTP used, registers user, and returns JWT."""
    phone = f"+9197{random.randint(10000000, 99999999)}"
    # Request OTP
    req_resp = client.post("/auth/request-otp", json={"phone": phone})
    assert req_resp.status_code == 200

    # Fetch generated OTP from DB
    db = SessionLocal()
    try:
        otp_rec = (
            db.query(OtpSession)
            .filter(OtpSession.phone == phone, OtpSession.used == 0)
            .order_by(OtpSession.created_at.desc())
            .first()
        )
        assert otp_rec is not None
        code = otp_rec.otp_code
    finally:
        db.close()

    # Verify OTP
    v_resp = client.post("/auth/verify-otp", json={"phone": phone, "otp": code, "name": "Aarav Sharma"})
    assert v_resp.status_code == 200, v_resp.text
    v_data = v_resp.json()
    assert "token" in v_data
    assert "user_id" in v_data
    assert v_data["name"] == "Aarav Sharma"
    assert v_data["phone"] == phone

    # Verify JWT validity
    decoded = decode_access_token(v_data["token"], secret=settings.jwt_secret)
    assert decoded is not None
    assert decoded["user_id"] == v_data["user_id"]
    assert decoded["phone"] == phone

    # Verify OTP was marked used
    db = SessionLocal()
    try:
        updated_otp = db.query(OtpSession).filter(OtpSession.id == otp_rec.id).first()
        assert updated_otp.used == 1
    finally:
        db.close()

def test_verify_otp_wrong():
    """Wrong OTP code returns HTTP 401."""
    phone = f"+9196{random.randint(10000000, 99999999)}"
    req_resp = client.post("/auth/request-otp", json={"phone": phone})
    assert req_resp.status_code == 200

    v_resp = client.post("/auth/verify-otp", json={"phone": phone, "otp": "000000"})
    assert v_resp.status_code == 401

def test_verify_otp_expired():
    """Expired OTP returns HTTP 401."""
    phone = f"+9195{random.randint(10000000, 99999999)}"
    expired_time = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
    db = SessionLocal()
    try:
        otp_rec = OtpSession(
            id=str(uuid.uuid4()),
            phone=phone,
            otp_code="123456",
            expires_at=expired_time,
            used=0,
            created_at=expired_time
        )
        db.add(otp_rec)
        db.commit()
    finally:
        db.close()

    v_resp = client.post("/auth/verify-otp", json={"phone": phone, "otp": "123456"})
    assert v_resp.status_code == 401

def test_get_me_valid_token():
    """GET /auth/me returns the authenticated user's profile."""
    phone = f"+9194{random.randint(10000000, 99999999)}"
    client.post("/auth/request-otp", json={"phone": phone})

    db = SessionLocal()
    try:
        otp_rec = db.query(OtpSession).filter(OtpSession.phone == phone).first()
        code = otp_rec.otp_code
    finally:
        db.close()

    v_resp = client.post("/auth/verify-otp", json={"phone": phone, "otp": code, "name": "Priya Patel"})
    assert v_resp.status_code == 200
    token = v_resp.json()["token"]
    user_id = v_resp.json()["user_id"]

    me_resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200, me_resp.text
    me_data = me_resp.json()
    assert me_data["user_id"] == user_id
    assert me_data["phone"] == phone
    assert me_data["name"] == "Priya Patel"

def test_dashboard_authenticated():
    """GET /dashboard returns user summary, recent sessions, score trend, and role breakdown."""
    phone = f"+9193{random.randint(10000000, 99999999)}"
    client.post("/auth/request-otp", json={"phone": phone})

    db = SessionLocal()
    try:
        otp_rec = db.query(OtpSession).filter(OtpSession.phone == phone).first()
        code = otp_rec.otp_code
    finally:
        db.close()

    v_resp = client.post("/auth/verify-otp", json={"phone": phone, "otp": code, "name": "Rohan Verma"})
    assert v_resp.status_code == 200
    token = v_resp.json()["token"]
    user_id = v_resp.json()["user_id"]

    # Seed mock interview practice records for this user
    sess_id_1 = f"sess_{uuid.uuid4().hex[:10]}"
    sess_id_2 = f"sess_{uuid.uuid4().hex[:10]}"
    save_practice_summary(
        session_id=sess_id_1,
        device_id="device_rohan",
        role="accountant",
        difficulty_mode="easy",
        n_planned=4,
        n_answered=4,
        headline=75.0,
        provisional=False,
        relevance=8.0,
        depth_and_evidence=7.5,
        structure_and_clarity=7.0,
        professionalism=7.5,
        user_id=user_id,
        date_utc=datetime.now(timezone.utc) - timedelta(days=2)
    )
    save_practice_summary(
        session_id=sess_id_2,
        device_id="device_rohan",
        role="accountant",
        difficulty_mode="easy",
        n_planned=4,
        n_answered=4,
        headline=85.0,
        provisional=False,
        relevance=8.5,
        depth_and_evidence=8.5,
        structure_and_clarity=8.5,
        professionalism=8.5,
        user_id=user_id,
        date_utc=datetime.now(timezone.utc)
    )

    dash_resp = client.get("/dashboard", headers={"Authorization": f"Bearer {token}"})
    assert dash_resp.status_code == 200, dash_resp.text
    data = dash_resp.json()

    # User block
    assert "user" in data
    assert data["user"]["name"] == "Rohan Verma"
    assert data["user"]["phone"] == phone
    assert data["user"]["total_interviews"] >= 2
    assert data["user"]["avg_score"] == 80.0

    # Recent sessions
    assert "recent_sessions" in data
    assert len(data["recent_sessions"]) >= 2
    assert data["recent_sessions"][0]["role"] == "accountant"
    assert "headline_score" in data["recent_sessions"][0]
    assert data["recent_sessions"][0]["status"] == "completed"

    # Score trend
    assert "score_trend" in data
    assert len(data["score_trend"]) >= 2
    assert data["score_trend"][0]["score"] == 75.0
    assert data["score_trend"][1]["score"] == 85.0

    # Role breakdown
    assert "role_breakdown" in data
    assert len(data["role_breakdown"]) >= 1
    acct = [r for r in data["role_breakdown"] if r["role"] == "accountant"][0]
    assert acct["attempts"] >= 2
    assert acct["best_score"] == 85.0
    assert acct["avg_score"] == 80.0

def test_dashboard_unauthenticated():
    """GET /dashboard without token returns HTTP 401."""
    resp = client.get("/dashboard")
    assert resp.status_code == 401

    resp_bad = client.get("/dashboard", headers={"Authorization": "Bearer invalid_token"})
    assert resp_bad.status_code == 401
