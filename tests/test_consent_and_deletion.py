import os
import sys
import json
import pytest
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.server import app
from backend.db.database import (
    SessionLocal,
    init_db,
    record_asked_question,
    delete_session_data
)
from backend.db.models import (
    InterviewSession,
    InterviewTurn,
    InterviewEvaluation,
    QuestionHistory
)

client = TestClient(app)

def setup_module():
    init_db()

def test_start_session_without_consent_refused_ws():
    """Verify WebSocket server rejects session without consent flag."""
    sess_id = "test_no_consent_ws"
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        _ = json.loads(ws.receive_text()) # initial idle

        # Send start_session without consent (consent=False)
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "consent": False
        }))

        res = json.loads(ws.receive_text())
        assert res.get("type") == "error"
        assert res.get("code") == "CONSENT_REQUIRED"

    # Verify no session record was created in database
    db = SessionLocal()
    try:
        sess = db.query(InterviewSession).filter(InterviewSession.id == sess_id).first()
        assert sess is None, "Session record should not exist when consent was refused"
    finally:
        db.close()

def test_start_session_without_consent_refused_rest():
    """Verify REST API rejects session start without consent flag (HTTP 403)."""
    res = client.post("/api/session/start", json={
        "role": "Software Developer",
        "level": "1-3 years",
        "consent": False
    })
    assert res.status_code == 403
    assert "consent is required" in res.json().get("detail", "").lower()

def test_data_deletion_purges_db_and_disk_files():
    """
    Verify delete-my-data command completely removes session, turns, evaluations,
    questions, and on-disk reports, and confirms what was deleted.
    """
    sess_id = "test_purge_sess_999"
    
    # 1. Populate test data in DB
    db = SessionLocal()
    try:
        db.query(QuestionHistory).filter(QuestionHistory.session_id == sess_id).delete()
        db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == sess_id).delete()
        db.query(InterviewTurn).filter(InterviewTurn.session_id == sess_id).delete()
        db.query(InterviewSession).filter(InterviewSession.id == sess_id).delete()
        db.commit()

        sess = InterviewSession(
            id=sess_id,
            role="Software Developer",
            level="1-3 years",
            language="en",
            status="COMPLETED"
        )
        db.add(sess)

        turn = InterviewTurn(
            session_id=sess_id,
            turn_order=1,
            speaker="candidate",
            text="Polymorphism allows objects to take multiple forms.",
            state="main_question"
        )
        db.add(turn)

        eval_rec = InterviewEvaluation(
            session_id=sess_id,
            scores={"overall": 80.0},
            strengths=["Good clarity"],
            improvements=["Add more examples"],
            rewritten_answer="Polymorphism in OOP allows..."
        )
        db.add(eval_rec)
        db.commit()
    finally:
        db.close()

    # Record question history
    record_asked_question(
        role="Software Developer",
        question_text="Explain polymorphism.",
        category="domain",
        session_id=sess_id
    )

    # Create dummy report file on disk
    reports_dir = os.path.join(BASE_DIR, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    report_file = os.path.join(reports_dir, f"session_{sess_id}.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write("# Dummy Test Report")

    assert os.path.exists(report_file), "Test report file should exist before deletion"

    # 2. Trigger deletion via WebSocket delete-my-data command
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        _ = json.loads(ws.receive_text()) # initial idle
        ws.send_text(json.dumps({"type": "delete-my-data"}))
        resp = json.loads(ws.receive_text())
        assert resp.get("type") == "data_deleted"
        details = resp.get("details", {})
        assert details.get("deleted_session") is True
        assert details.get("deleted_turns_count") == 1
        assert details.get("deleted_evaluations_count") == 1
        assert details.get("deleted_questions_count") == 1
        assert any(sess_id in f for f in details.get("deleted_files", []))

    # 3. Query DB to verify 0 records remain
    db = SessionLocal()
    try:
        assert db.query(InterviewSession).filter(InterviewSession.id == sess_id).first() is None
        assert db.query(InterviewTurn).filter(InterviewTurn.session_id == sess_id).count() == 0
        assert db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == sess_id).count() == 0
        assert db.query(QuestionHistory).filter(QuestionHistory.session_id == sess_id).count() == 0
    finally:
        db.close()

    # 4. Verify on-disk file was removed
    assert not os.path.exists(report_file), "Report file must be removed from disk"

def test_idempotent_double_deletion_is_safe():
    """Verify calling delete twice does not crash or raise errors."""
    sess_id = "test_double_delete_sess"
    res1 = delete_session_data(sess_id)
    assert res1["session_id"] == sess_id

    res2 = delete_session_data(sess_id)
    assert res2["session_id"] == sess_id
    assert res2["deleted_session"] is False
    assert res2["deleted_turns_count"] == 0
    assert res2["deleted_evaluations_count"] == 0
    assert res2["deleted_questions_count"] == 0
