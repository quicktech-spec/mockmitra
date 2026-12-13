import os
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
data_dir = os.path.join(project_root, "data")
os.makedirs(data_dir, exist_ok=True)

DB_PATH = os.environ.get("AI_INTERVIEWER_DB_PATH") or os.path.join(data_dir, "interviews.db")
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30}
)

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    import backend.db.models
    Base.metadata.create_all(bind=engine)
    from backend.db.migrate import run_migrations
    run_migrations(engine)

def record_asked_question(
    role: str,
    question_text: str,
    category: str = "",
    difficulty: int = 1,
    session_id: str = None,
    organization_id: str = "default_org",
    user_id: str = "default_user",
    device_id: Optional[str] = None
) -> None:
    """Stores an asked question into question_history scoped by organization_id / device_id."""
    from backend.db.models import QuestionHistory
    db = SessionLocal()
    try:
        eff_user_id = device_id or user_id
        entry = QuestionHistory(
            organization_id=organization_id,
            user_id=eff_user_id,
            role=role.strip().lower(),
            question_text=question_text.strip(),
            category=category,
            difficulty=difficulty,
            session_id=session_id
        )
        db.add(entry)
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()

def get_recent_questions_for_role(
    role: str,
    limit: int = 30,
    organization_id: Optional[str] = None,
    device_id: Optional[str] = None,
    user_id: Optional[str] = None
) -> list[str]:
    """Retrieves up to `limit` most recent questions asked for a role within an organization or device."""
    from backend.db.models import QuestionHistory, InterviewSession
    from sqlalchemy import or_
    db = SessionLocal()
    try:
        query = db.query(QuestionHistory.question_text).filter(
            QuestionHistory.role == role.strip().lower()
        )
        if device_id:
            query = query.outerjoin(InterviewSession, QuestionHistory.session_id == InterviewSession.id).filter(
                or_(
                    InterviewSession.device_id == device_id,
                    QuestionHistory.user_id == device_id,
                    QuestionHistory.organization_id == device_id
                )
            )
        elif organization_id and organization_id != "default_org":
            query = query.filter(QuestionHistory.organization_id == organization_id)
        elif user_id and user_id != "default_user":
            query = query.filter(QuestionHistory.user_id == user_id)

        entries = query.order_by(QuestionHistory.created_at.desc(), QuestionHistory.id.desc()).limit(limit).all()
        return [e[0] for e in entries]
    except Exception:
        return []
    finally:
        db.close()

def get_session_by_id(session_id: str, organization_id: Optional[str] = None):
    """Retrieves an InterviewSession filtered by id and optional organization_id."""
    from backend.db.models import InterviewSession
    db = SessionLocal()
    try:
        q = db.query(InterviewSession).filter(InterviewSession.id == session_id)
        if organization_id:
            q = q.filter(InterviewSession.organization_id == organization_id)
        sess = q.first()
        if sess:
            db.expunge_all()
        return sess
    finally:
        db.close()

def list_sessions_for_org(organization_id: str, limit: int = 50):
    """Lists recent InterviewSessions belonging to an organization."""
    from backend.db.models import InterviewSession
    db = SessionLocal()
    try:
        res = (
            db.query(InterviewSession)
            .filter(InterviewSession.organization_id == organization_id)
            .order_by(InterviewSession.start_time.desc())
            .limit(limit)
            .all()
        )
        db.expunge_all()
        return res
    finally:
        db.close()

def get_session_turns(session_id: str, organization_id: Optional[str] = None):
    """Retrieves turns for a session, verifying organization ownership."""
    from backend.db.models import InterviewTurn, InterviewSession
    db = SessionLocal()
    try:
        if organization_id:
            sess = db.query(InterviewSession).filter(
                InterviewSession.id == session_id,
                InterviewSession.organization_id == organization_id
            ).first()
            if not sess:
                return []
        turns = (
            db.query(InterviewTurn)
            .filter(InterviewTurn.session_id == session_id)
            .order_by(InterviewTurn.turn_order.asc())
            .all()
        )
        db.expunge_all()
        return turns
    finally:
        db.close()

def get_session_evaluation(session_id: str, organization_id: Optional[str] = None):
    """Retrieves the evaluation for a session, verifying organization ownership."""
    from backend.db.models import InterviewEvaluation, InterviewSession
    db = SessionLocal()
    try:
        if organization_id:
            sess = db.query(InterviewSession).filter(
                InterviewSession.id == session_id,
                InterviewSession.organization_id == organization_id
            ).first()
            if not sess:
                return None
        ev = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session_id).first()
        if ev:
            db.expunge_all()
        return ev
    finally:
        db.close()

def delete_session_data(session_id: str, organization_id: Optional[str] = None) -> dict:
    """
    Purges all database records, turns, evaluations, questions, practice summary, and generated
    markdown report files associated with a session (Consent & Data Deletion).
    If organization_id is provided, cross-organization deletions are rejected.
    Safe to call multiple times (idempotent).
    """
    from backend.db.models import InterviewSession, InterviewTurn, InterviewEvaluation, QuestionHistory, PracticeHistory
    db = SessionLocal()
    deleted_files = []
    deleted_turns = 0
    deleted_evals = 0
    deleted_questions = 0
    deleted_session = False

    try:
        # Check ownership if organization_id is specified
        sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        if organization_id and sess and sess.organization_id != organization_id:
            return {
                "session_id": session_id,
                "error": "Access denied: session belongs to another organization.",
                "deleted_session": False,
                "deleted_turns_count": 0,
                "deleted_evaluations_count": 0,
                "deleted_questions_count": 0,
                "deleted_files": []
            }

        # 1. Delete associated turns
        turns = db.query(InterviewTurn).filter(InterviewTurn.session_id == session_id).all()
        deleted_turns = len(turns)
        for t in turns:
            db.delete(t)

        # 2. Delete evaluations
        evals = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session_id).all()
        deleted_evals = len(evals)
        for ev in evals:
            db.delete(ev)

        # 3. Delete question history
        q_entries = db.query(QuestionHistory).filter(QuestionHistory.session_id == session_id).all()
        deleted_questions = len(q_entries)
        for q in q_entries:
            db.delete(q)

        # 4. Delete practice summary
        ph_entry = db.query(PracticeHistory).filter(PracticeHistory.session_id == session_id).first()
        if ph_entry:
            db.delete(ph_entry)

        # 5. Delete session record
        if sess:
            db.delete(sess)
            deleted_session = True

        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()

    # 6. Delete on-disk markdown report if it exists
    report_path = os.path.join(project_root, "reports", f"session_{session_id}.md")
    if os.path.exists(report_path):
        try:
            os.remove(report_path)
            deleted_files.append(report_path)
        except Exception:
            pass

    # 7. Delete any session audio files matching session_id
    for audio_dir in [os.path.join(data_dir, "voice_session_turns"), os.path.join(data_dir, "audit_runs"), data_dir]:
        if os.path.exists(audio_dir):
            try:
                for fname in os.listdir(audio_dir):
                    if session_id in fname:
                        fpath = os.path.join(audio_dir, fname)
                        if os.path.isfile(fpath):
                            try:
                                os.remove(fpath)
                                deleted_files.append(fpath)
                            except Exception:
                                pass
            except Exception:
                pass

    return {
        "session_id": session_id,
        "deleted_session": deleted_session,
        "deleted_turns_count": deleted_turns,
        "deleted_evaluations_count": deleted_evals,
        "deleted_questions_count": deleted_questions,
        "deleted_files": deleted_files
    }

def save_practice_summary(
    session_id: str,
    device_id: str,
    role: str,
    difficulty_mode: str,
    n_planned: int,
    n_answered: int,
    headline: float,
    provisional: bool,
    relevance: float,
    depth_and_evidence: float,
    structure_and_clarity: float,
    professionalism: float,
    per_question_scores: Optional[List[float]] = None,
    report_markdown: str = "",
    date_utc: Optional[datetime] = None,
    user_id: Optional[str] = None
) -> None:
    """Persists a compact practice summary row for a finished interview session."""
    from backend.db.models import PracticeHistory
    db = SessionLocal()
    try:
        ph = db.query(PracticeHistory).filter(PracticeHistory.session_id == session_id).first()
        if not ph:
            ph = PracticeHistory(session_id=session_id)
            db.add(ph)
        ph.device_id = device_id
        ph.role = role
        ph.difficulty_mode = difficulty_mode
        ph.n_planned = n_planned
        ph.n_answered = n_answered
        ph.headline = headline
        ph.provisional = 1 if provisional else 0
        ph.relevance = relevance
        ph.depth_and_evidence = depth_and_evidence
        ph.structure_and_clarity = structure_and_clarity
        ph.professionalism = professionalism
        ph.per_question_scores = per_question_scores or []
        ph.report_markdown = report_markdown or ""
        if user_id:
            ph.user_id = user_id
        if date_utc:
            ph.date_utc = date_utc
        db.commit()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def get_practice_history(device_id: str, limit: int = 50, offset: int = 0) -> List[Any]:
    """Retrieves practice history items for a device_id ordered newest first with paging."""
    from backend.db.models import PracticeHistory
    db = SessionLocal()
    try:
        limit = min(max(1, limit), 50)
        offset = max(0, offset)
        items = (
            db.query(PracticeHistory)
            .filter(PracticeHistory.device_id == device_id)
            .order_by(PracticeHistory.date_utc.desc(), PracticeHistory.session_id.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        for it in items:
            db.expunge(it)
        return items
    finally:
        db.close()

def get_practice_summary(session_id: str, device_id: Optional[str] = None) -> Optional[Any]:
    """Retrieves a single practice history record, enforcing device_id ownership if provided."""
    from backend.db.models import PracticeHistory
    db = SessionLocal()
    try:
        query = db.query(PracticeHistory).filter(PracticeHistory.session_id == session_id)
        if device_id:
            query = query.filter(PracticeHistory.device_id == device_id)
        ph = query.first()
        if ph:
            db.expunge(ph)
        return ph
    finally:
        db.close()

def delete_practice_session(session_id: str, device_id: str) -> dict:
    """
    Deletes practice session summary, transcript turns, evaluations, questions, report, and audio.
    Strictly enforces device ownership: if session does not belong to device_id, returns error not_found.
    """
    from backend.db.models import PracticeHistory, InterviewSession
    db = SessionLocal()
    try:
        ph = db.query(PracticeHistory).filter(PracticeHistory.session_id == session_id).first()
        sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()

        matched = False
        if ph and ph.device_id == device_id:
            matched = True
        elif sess and getattr(sess, 'device_id', None) == device_id:
            matched = True

        if not matched:
            return {"session_id": session_id, "error": "not_found", "deleted": False}
    finally:
        db.close()

    # Proceed with full purge
    res = delete_session_data(session_id)
    res["deleted"] = True
    return res
