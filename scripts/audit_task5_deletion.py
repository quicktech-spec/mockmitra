import os
import sys
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi.testclient import TestClient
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

def run_task5_audit():
    print("=" * 60)
    print("AUDIT: TASK 5 - Consent and Data Deletion Verification")
    print("=" * 60)

    init_db()
    client = TestClient(app)

    # 1. Start without consent refused (WS)
    sess_no_consent = "audit_no_consent_ws"
    with client.websocket_connect(f"/ws/interview/{sess_no_consent}") as ws:
        _ = ws.receive_text()
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Nurse",
            "level": "fresher",
            "consent": False
        }))
        err = json.loads(ws.receive_text())
        assert err.get("type") == "error"
        assert err.get("code") == "CONSENT_REQUIRED"
        print(f"[PASS] WS Start without consent refused: code={err.get('code')}")

    # 2. Start without consent refused (REST)
    res_rest = client.post("/api/session/start", json={
        "role": "Nurse",
        "level": "fresher",
        "consent": False
    })
    assert res_rest.status_code == 403
    print(f"[PASS] REST Start without consent refused: status={res_rest.status_code}, detail='{res_rest.json().get('detail')}'")

    # 3. Create full session and verify complete purge
    sess_purge = "audit_purge_sess_101"
    db = SessionLocal()
    try:
        sess = InterviewSession(id=sess_purge, role="Nurse", level="fresher", language="en")
        db.add(sess)
        turn = InterviewTurn(session_id=sess_purge, turn_order=1, speaker="candidate", text="I check vital signs.")
        db.add(turn)
        ev = InterviewEvaluation(session_id=sess_purge, scores={"overall": 85.0}, strengths=["Good"], improvements=["None"], rewritten_answer="Vitals...")
        db.add(ev)
        db.commit()
    finally:
        db.close()

    record_asked_question(role="Nurse", question_text="What are vital signs?", category="domain", session_id=sess_purge)

    reports_dir = os.path.join(BASE_DIR, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    report_file = os.path.join(reports_dir, f"session_{sess_purge}.md")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write("# Audit Test Report")
    assert os.path.exists(report_file)

    # Call delete-my-data via WS
    with client.websocket_connect(f"/ws/interview/{sess_purge}") as ws:
        _ = ws.receive_text()
        ws.send_text(json.dumps({"type": "delete-my-data"}))
        del_res = json.loads(ws.receive_text())
        assert del_res.get("type") == "data_deleted"
        details = del_res.get("details", {})
        print(f"[PASS] delete-my-data response: {details}")
        assert details.get("deleted_session") is True
        assert details.get("deleted_turns_count") == 1
        assert details.get("deleted_evaluations_count") == 1
        assert details.get("deleted_questions_count") == 1

    # Verify 0 database records remain
    db = SessionLocal()
    try:
        assert db.query(InterviewSession).filter(InterviewSession.id == sess_purge).first() is None
        assert db.query(InterviewTurn).filter(InterviewTurn.session_id == sess_purge).count() == 0
        assert db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == sess_purge).count() == 0
        assert db.query(QuestionHistory).filter(QuestionHistory.session_id == sess_purge).count() == 0
        print("[PASS] DB verification: 0 records remain for session across all tables")
    finally:
        db.close()

    # Verify file deleted from disk
    assert not os.path.exists(report_file)
    print("[PASS] Disk verification: report file removed from disk")

    # 4. Idempotent double delete
    second_del = delete_session_data(sess_purge)
    assert second_del.get("deleted_session") is False
    assert second_del.get("deleted_turns_count") == 0
    print("[PASS] Idempotent double deletion: successfully handled with 0 leftovers")

    print("\nALL TASK 5 AUDIT CHECKS PASSED")
    print("=" * 60)

if __name__ == "__main__":
    run_task5_audit()
