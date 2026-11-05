"""
tests/test_practice_history_backend.py

Backend integration tests for Prompt O2 Practice History & Progress Tracking:
- Strict isolation between two device_ids (device A cannot see or delete device B's sessions)
- Unknown session_id or wrong device_id returns HTTP 404 (never 403)
- Delete removes every trace: summary row, turns, evaluation, markdown report, audit audio files
- Paging (limit <= 50, offset, newest first ordering)
- Report round-trip equals the stored markdown
- No secret keys in responses or errors
"""

import os
import sys
import uuid
import tempfile
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from backend.server import app
from backend.db.database import (
    SessionLocal,
    init_db,
    save_practice_summary,
    get_practice_history,
    get_practice_summary,
    delete_practice_session
)
from backend.db.models import (
    InterviewSession,
    InterviewTurn,
    InterviewEvaluation,
    PracticeHistory
)

client = TestClient(app)

@pytest.fixture(autouse=True)
def ensure_db():
    init_db()

def test_device_isolation_and_paging():
    """Verify device A cannot see device B's sessions and paging works."""
    dev_a = f"dev_a_{uuid.uuid4().hex[:8]}"
    dev_b = f"dev_b_{uuid.uuid4().hex[:8]}"

    from datetime import datetime, timezone, timedelta
    base_time = datetime(2026, 11, 5, 10, 0, 0, tzinfo=timezone.utc)

    # Insert 3 sessions for dev_a
    for i in range(3):
        save_practice_summary(
            session_id=f"sess_a_{i}_{uuid.uuid4().hex[:6]}",
            device_id=dev_a,
            role="Software Developer",
            difficulty_mode="adaptive",
            n_planned=5,
            n_answered=5,
            headline=70.0 + i * 5,
            provisional=False,
            relevance=7.0,
            depth_and_evidence=7.0,
            structure_and_clarity=7.0,
            professionalism=7.0,
            per_question_scores=[7.0, 7.5, 8.0, 7.0, 7.5],
            report_markdown=f"# Report for dev_a_{i}",
            date_utc=base_time + timedelta(minutes=i * 10)
        )

    # Insert 2 sessions for dev_b
    for i in range(2):
        save_practice_summary(
            session_id=f"sess_b_{i}_{uuid.uuid4().hex[:6]}",
            device_id=dev_b,
            role="Sales Executive",
            difficulty_mode="medium",
            n_planned=5,
            n_answered=5,
            headline=80.0,
            provisional=False,
            relevance=8.0,
            depth_and_evidence=8.0,
            structure_and_clarity=8.0,
            professionalism=8.0,
            per_question_scores=[8.0, 8.0, 8.0, 8.0, 8.0],
            report_markdown=f"# Report for dev_b_{i}"
        )

    # 1. Device A query returns exactly 3 items, newest first
    res_a = client.get(f"/history?device_id={dev_a}")
    assert res_a.status_code == 200
    data_a = res_a.json()
    assert isinstance(data_a, list)
    assert len(data_a) == 3
    # Check all belong to dev_a
    assert all(item["device_id"] == dev_a for item in data_a)
    # Check no dev_b data
    assert not any(item["device_id"] == dev_b for item in data_a)
    # Check headline ordering (newest first)
    assert data_a[0]["headline"] == 80.0
    assert data_a[2]["headline"] == 70.0

    # 2. Device B query returns exactly 2 items
    res_b = client.get(f"/history?device_id={dev_b}")
    assert res_b.status_code == 200
    data_b = res_b.json()
    assert len(data_b) == 2
    assert all(item["device_id"] == dev_b for item in data_b)

    # 3. Paging: limit=2, offset=0 returns 2 items; offset=2 returns 1 item
    res_page1 = client.get(f"/history?device_id={dev_a}&limit=2&offset=0")
    assert len(res_page1.json()) == 2
    res_page2 = client.get(f"/history?device_id={dev_a}&limit=2&offset=2")
    assert len(res_page2.json()) == 1

def test_unknown_id_and_cross_device_404():
    """Verify wrong device_id or unknown session_id returns 404 (never 403)."""
    dev_owner = f"owner_{uuid.uuid4().hex[:6]}"
    dev_attacker = f"attacker_{uuid.uuid4().hex[:6]}"
    sess_id = f"sess_secret_{uuid.uuid4().hex[:8]}"

    save_practice_summary(
        session_id=sess_id,
        device_id=dev_owner,
        role="Customer Support",
        difficulty_mode="adaptive",
        n_planned=5,
        n_answered=5,
        headline=85.0,
        provisional=False,
        relevance=8.5,
        depth_and_evidence=8.5,
        structure_and_clarity=8.5,
        professionalism=8.5,
        per_question_scores=[8.5, 8.5, 8.5, 8.5, 8.5],
        report_markdown="# Confidential Owner Report"
    )

    # Attacker tries to GET owner's report
    res_attack_get = client.get(f"/history/{sess_id}?device_id={dev_attacker}")
    assert res_attack_get.status_code == 404, "Cross-device access must return 404, not 403"
    assert "not found" in res_attack_get.json()["detail"].lower()

    # Attacker tries to DELETE owner's report
    res_attack_del = client.delete(f"/history/{sess_id}?device_id={dev_attacker}")
    assert res_attack_del.status_code == 404, "Cross-device delete must return 404, not 403"

    # Non-existent session_id returns 404
    res_nonexist = client.get(f"/history/sess_does_not_exist_xyz?device_id={dev_owner}")
    assert res_nonexist.status_code == 404

def test_report_roundtrip_equals_stored_markdown():
    """Verify GET /history/{session_id} returns exact stored report markdown."""
    dev_id = f"dev_rt_{uuid.uuid4().hex[:6]}"
    sess_id = f"sess_rt_{uuid.uuid4().hex[:8]}"
    sample_markdown = (
        f"# Assessment Report: {sess_id}\n\n"
        "**Overall Score:** 92.5/100\n\n"
        "## Key Strengths\n- Outstanding structured answers with STAR framework.\n\n"
        "## Targeted Improvement\n- Include more metric-driven operational figures.\n"
    )

    save_practice_summary(
        session_id=sess_id,
        device_id=dev_id,
        role="Software Developer",
        difficulty_mode="hard",
        n_planned=6,
        n_answered=6,
        headline=92.5,
        provisional=False,
        relevance=9.0,
        depth_and_evidence=9.5,
        structure_and_clarity=9.0,
        professionalism=9.5,
        per_question_scores=[9.0, 9.5, 9.0, 9.5, 9.0, 9.5],
        report_markdown=sample_markdown
    )

    res = client.get(f"/history/{sess_id}?device_id={dev_id}")
    assert res.status_code == 200
    body = res.json()
    assert body["session_id"] == sess_id
    assert body["report_markdown"] == sample_markdown
    assert body["report"] == sample_markdown

def test_delete_removes_every_trace_including_audio():
    """Verify DELETE /history/{session_id} deletes summary, turns, report and audio files."""
    dev_id = f"dev_del_{uuid.uuid4().hex[:6]}"
    sess_id = f"sess_del_{uuid.uuid4().hex[:8]}"
    rep_content = f"# Delete Me Report {sess_id}"

    # 1. Create DB records
    db = SessionLocal()
    try:
        sess = InterviewSession(
            id=sess_id,
            device_id=dev_id,
            role="Software Developer",
            status="COMPLETED"
        )
        db.add(sess)
        turn = InterviewTurn(
            session_id=sess_id,
            turn_order=1,
            speaker="candidate",
            text="Test turn text",
            state="main_question"
        )
        db.add(turn)
        ev = InterviewEvaluation(
            session_id=sess_id,
            scores={"overall": 80.0},
            strengths=["Good"],
            improvements=["Better"],
            rewritten_answer="Exemplary answer"
        )
        db.add(ev)
        db.commit()
    finally:
        db.close()

    save_practice_summary(
        session_id=sess_id,
        device_id=dev_id,
        role="Software Developer",
        difficulty_mode="adaptive",
        n_planned=5,
        n_answered=5,
        headline=80.0,
        provisional=False,
        relevance=8.0,
        depth_and_evidence=8.0,
        structure_and_clarity=8.0,
        professionalism=8.0,
        per_question_scores=[8.0],
        report_markdown=rep_content
    )

    # 2. Create on-disk report and audio files
    reports_dir = os.path.join(REPO_ROOT, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    report_file = os.path.join(reports_dir, f"session_{sess_id}.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(rep_content)

    audit_dir = os.path.join(REPO_ROOT, "data", "audit_runs")
    os.makedirs(audit_dir, exist_ok=True)
    audio_file_1 = os.path.join(audit_dir, f"turn_{sess_id}_1.wav")
    with open(audio_file_1, "wb") as f:
        f.write(b"RIFFmockwav1")

    turns_dir = os.path.join(REPO_ROOT, "data", "voice_session_turns")
    os.makedirs(turns_dir, exist_ok=True)
    audio_file_2 = os.path.join(turns_dir, f"{sess_id}_turn_1.wav")
    with open(audio_file_2, "wb") as f:
        f.write(b"RIFFmockwav2")

    assert os.path.exists(report_file)
    assert os.path.exists(audio_file_1)
    assert os.path.exists(audio_file_2)

    # 3. Perform DELETE request
    res = client.delete(f"/history/{sess_id}?device_id={dev_id}")
    assert res.status_code == 200
    assert res.json()["status"] == "success"

    # 4. Verify DB records completely purged
    db = SessionLocal()
    try:
        assert db.query(PracticeHistory).filter(PracticeHistory.session_id == sess_id).first() is None
        assert db.query(InterviewSession).filter(InterviewSession.id == sess_id).first() is None
        assert db.query(InterviewTurn).filter(InterviewTurn.session_id == sess_id).count() == 0
        assert db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == sess_id).count() == 0
    finally:
        db.close()

    # 5. Verify on-disk files deleted
    assert not os.path.exists(report_file), "Markdown report file was not deleted"
    assert not os.path.exists(audio_file_1), "Audit run audio file 1 was not deleted"
    assert not os.path.exists(audio_file_2), "Session turn audio file 2 was not deleted"

def test_no_api_keys_in_history_responses():
    """Verify responses do not leak any provider keys or internal secrets."""
    dev_id = f"dev_sec_{uuid.uuid4().hex[:6]}"
    sess_id = f"sess_sec_{uuid.uuid4().hex[:8]}"

    save_practice_summary(
        session_id=sess_id,
        device_id=dev_id,
        role="Teacher",
        difficulty_mode="adaptive",
        n_planned=5,
        n_answered=5,
        headline=75.0,
        provisional=False,
        relevance=7.5,
        depth_and_evidence=7.5,
        structure_and_clarity=7.5,
        professionalism=7.5,
        per_question_scores=[7.5, 7.5],
        report_markdown="# Safe Report"
    )

    res_list = client.get(f"/history?device_id={dev_id}")
    res_detail = client.get(f"/history/{sess_id}?device_id={dev_id}")
    res_insights = client.get(f"/history/insights?device_id={dev_id}&role=Teacher")

    for resp in [res_list, res_detail, res_insights]:
        text = resp.text.lower()
        for forbidden in ["gsk_", "ai_studio", "api_key", "groq_api_key", "gemini_api_key"]:
            assert forbidden not in text, f"Response leaked forbidden key pattern: {forbidden}"
