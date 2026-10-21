import os
import tempfile
import pytest
from sqlalchemy import create_engine, text
from fastapi.testclient import TestClient

from backend.db.database import (
    Base,
    SessionLocal,
    record_asked_question,
    get_recent_questions_for_role,
    delete_session_data,
    get_session_by_id,
    list_sessions_for_org
)
from backend.db.models import InterviewSession, InterviewTurn, InterviewEvaluation, QuestionHistory
from backend.db.migrate import run_migrations, TABLES_TO_MIGRATE
from backend.server import app

client = TestClient(app)

def test_migration_keeps_old_data_and_adds_columns():
    """Verifies that running migrations on a pre-existing database with old columns preserves all records."""
    temp_dir = tempfile.mkdtemp()
    temp_db_path = os.path.join(temp_dir, "legacy_interviews.db")
    legacy_engine = create_engine(f"sqlite:///{temp_db_path}")

    # Create tables WITHOUT organization_id and user_id (mimicking legacy schema)
    with legacy_engine.connect() as conn:
        conn.exec_driver_sql("""
            CREATE TABLE interview_sessions (
                id VARCHAR(36) PRIMARY KEY,
                role VARCHAR(50) NOT NULL,
                level VARCHAR(20) NOT NULL,
                language VARCHAR(20) NOT NULL,
                status VARCHAR(20) NOT NULL,
                start_time DATETIME,
                end_time DATETIME
            );
        """)
        conn.exec_driver_sql("""
            CREATE TABLE interview_turns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id VARCHAR(36) NOT NULL,
                turn_order INTEGER NOT NULL,
                speaker VARCHAR(20) NOT NULL,
                text TEXT NOT NULL,
                state VARCHAR(30) NOT NULL,
                stt_time FLOAT DEFAULT 0.0,
                llm_time FLOAT DEFAULT 0.0,
                tts_time FLOAT DEFAULT 0.0,
                total_turn_time FLOAT DEFAULT 0.0,
                created_at DATETIME
            );
        """)
        conn.exec_driver_sql("""
            CREATE TABLE question_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role VARCHAR(100) NOT NULL,
                question_text TEXT NOT NULL,
                category VARCHAR(50),
                difficulty INTEGER DEFAULT 1,
                session_id VARCHAR(36),
                created_at DATETIME
            );
        """)

        # Insert legacy seed data
        conn.exec_driver_sql("""
            INSERT INTO interview_sessions (id, role, level, language, status)
            VALUES ('legacy_sess_001', 'Bank PO', 'fresher', 'en', 'COMPLETED');
        """)
        conn.exec_driver_sql("""
            INSERT INTO interview_turns (session_id, turn_order, speaker, text, state)
            VALUES ('legacy_sess_001', 1, 'interviewer', 'Tell me about yourself.', 'warm_up');
        """)
        conn.exec_driver_sql("""
            INSERT INTO question_history (role, question_text)
            VALUES ('bank po', 'How do you prioritize high value client loans?');
        """)
        conn.commit()

    # Verify columns do NOT yet exist
    with legacy_engine.connect() as conn:
        cols_before = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(interview_sessions);").fetchall()]
        assert "organization_id" not in cols_before
        assert "user_id" not in cols_before

    # Run safe migration
    run_migrations(legacy_engine)

    # Verify columns were added and old data preserved
    with legacy_engine.connect() as conn:
        cols_after = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(interview_sessions);").fetchall()]
        assert "organization_id" in cols_after
        assert "user_id" in cols_after

        # Verify old session record data is intact
        sess = conn.exec_driver_sql("SELECT id, role, organization_id, user_id FROM interview_sessions WHERE id='legacy_sess_001';").fetchone()
        assert sess is not None
        assert sess[0] == "legacy_sess_001"
        assert sess[1] == "Bank PO"
        assert sess[2] == "default_org"
        assert sess[3] == "default_user"

        # Verify old turn record data is intact
        turn = conn.exec_driver_sql("SELECT session_id, text, organization_id FROM interview_turns WHERE session_id='legacy_sess_001';").fetchone()
        assert turn is not None
        assert turn[1] == "Tell me about yourself."
        assert turn[2] == "default_org"

        # Verify question history intact
        q = conn.exec_driver_sql("SELECT role, question_text, organization_id FROM question_history WHERE role='bank po';").fetchone()
        assert q is not None
        assert q[1] == "How do you prioritize high value client loans?"
        assert q[2] == "default_org"

    legacy_engine.dispose()
    try:
        os.remove(temp_db_path)
    except Exception:
        pass


def test_cross_organization_isolation_sessions_and_reports():
    """Verifies two organizations cannot see, query, or delete each other's sessions or reports."""
    db = SessionLocal()

    sess_alpha_id = "test_sess_org_alpha_999"
    sess_beta_id = "test_sess_org_beta_888"

    # Clean up prior artifacts if any
    delete_session_data(sess_alpha_id)
    delete_session_data(sess_beta_id)

    try:
        # Create Session Alpha for Org Alpha
        sess_alpha = InterviewSession(
            id=sess_alpha_id,
            organization_id="org_alpha",
            user_id="user_alpha_1",
            role="Staff Nurse",
            level="1-3 years",
            language="en",
            status="COMPLETED"
        )
        db.add(sess_alpha)

        # Create Session Beta for Org Beta
        sess_beta = InterviewSession(
            id=sess_beta_id,
            organization_id="org_beta",
            user_id="user_beta_1",
            role="Delivery Manager",
            level="senior",
            language="en",
            status="COMPLETED"
        )
        db.add(sess_beta)

        # Add turns
        t_alpha = InterviewTurn(
            session_id=sess_alpha_id,
            organization_id="org_alpha",
            user_id="user_alpha_1",
            turn_order=1,
            speaker="candidate",
            text="I managed patient triage during the night shift.",
            state="main_question"
        )
        t_beta = InterviewTurn(
            session_id=sess_beta_id,
            organization_id="org_beta",
            user_id="user_beta_1",
            turn_order=1,
            speaker="candidate",
            text="I optimized fleet routes and reduced SLA breaches.",
            state="main_question"
        )
        db.add_all([t_alpha, t_beta])
        db.commit()

        # Create dummy report for Alpha
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        report_dir = os.path.join(project_root, "reports")
        os.makedirs(report_dir, exist_ok=True)
        report_alpha_path = os.path.join(report_dir, f"session_{sess_alpha_id}.md")
        with open(report_alpha_path, "w", encoding="utf-8") as f:
            f.write("# Candidate Evaluation: Staff Nurse\n\nConfidential Hospital Data.")

        # 1. Test listing sessions: Org Alpha sees only Alpha
        res_alpha = client.get("/api/sessions?org_id=org_alpha")
        assert res_alpha.status_code == 200
        alpha_ids = [s["id"] for s in res_alpha.json()["sessions"]]
        assert sess_alpha_id in alpha_ids
        assert sess_beta_id not in alpha_ids

        # Org Beta sees only Beta
        res_beta = client.get("/api/sessions?org_id=org_beta")
        assert res_beta.status_code == 200
        beta_ids = [s["id"] for s in res_beta.json()["sessions"]]
        assert sess_beta_id in beta_ids
        assert sess_alpha_id not in beta_ids

        # 2. Test accessing Session Alpha with Org Beta credentials -> 404
        forbidden_detail = client.get(f"/api/session/{sess_alpha_id}?org_id=org_beta")
        assert forbidden_detail.status_code == 404

        # Accessing Session Alpha with Org Alpha credentials -> 200
        allowed_detail = client.get(f"/api/session/{sess_alpha_id}?org_id=org_alpha")
        assert allowed_detail.status_code == 200
        assert allowed_detail.json()["role"] == "Staff Nurse"

        # 3. Test accessing Session Alpha's report with Org Beta credentials -> 404
        forbidden_report = client.get(f"/api/session/{sess_alpha_id}/report?org_id=org_beta")
        assert forbidden_report.status_code == 404

        # Accessing with Org Alpha -> 200
        allowed_report = client.get(f"/api/session/{sess_alpha_id}/report?org_id=org_alpha")
        assert allowed_report.status_code == 200
        assert "Confidential Hospital Data" in allowed_report.json()["report_markdown"]

        # 4. Test deleting Session Alpha using Org Beta -> 403 Forbidden
        delete_attempt = client.delete(f"/api/session/{sess_alpha_id}?org_id=org_beta")
        assert delete_attempt.status_code == 403

        # Verify Session Alpha was NOT deleted
        check_sess = db.query(InterviewSession).filter_by(id=sess_alpha_id).first()
        assert check_sess is not None

        # 5. Delete Session Alpha using Org Alpha -> Success
        delete_success = client.delete(f"/api/session/{sess_alpha_id}?org_id=org_alpha")
        assert delete_success.status_code == 200
        assert delete_success.json()["status"] == "success"

        # Verify Session Alpha is deleted from DB and report deleted from disk
        check_sess_gone = db.query(InterviewSession).filter_by(id=sess_alpha_id).first()
        assert check_sess_gone is None
        assert not os.path.exists(report_alpha_path)

        # Verify Session Beta is untouched
        check_beta = db.query(InterviewSession).filter_by(id=sess_beta_id).first()
        assert check_beta is not None

    finally:
        db.close()
        delete_session_data(sess_alpha_id)
        delete_session_data(sess_beta_id)


def test_question_history_isolation():
    """Verifies question bank history is scoped by organization."""
    # Record questions for different orgs
    record_asked_question(
        role="Teacher",
        question_text="How do you handle disruptive classroom behavior?",
        organization_id="school_district_1"
    )
    record_asked_question(
        role="Teacher",
        question_text="Explain your approach to individualized education plans (IEP).",
        organization_id="school_district_2"
    )

    # Query for school_district_1
    questions_dist1 = get_recent_questions_for_role(role="Teacher", limit=10, organization_id="school_district_1")
    assert "How do you handle disruptive classroom behavior?" in questions_dist1
    assert "Explain your approach to individualized education plans (IEP)." not in questions_dist1

    # Query for school_district_2
    questions_dist2 = get_recent_questions_for_role(role="Teacher", limit=10, organization_id="school_district_2")
    assert "Explain your approach to individualized education plans (IEP)." in questions_dist2
    assert "How do you handle disruptive classroom behavior?" not in questions_dist2
