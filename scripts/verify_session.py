import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.db.database import SessionLocal
from backend.db.models import InterviewSession, InterviewTurn, InterviewEvaluation

def main():
    if len(sys.argv) < 2:
        print("Usage: python verify_session.py <session_id> [--check-deleted]")
        sys.exit(1)

    session_id = sys.argv[1]
    check_deleted = "--check-deleted" in sys.argv

    db = SessionLocal()
    try:
        sess = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
        turns = db.query(InterviewTurn).filter(InterviewTurn.session_id == session_id).all()
        eval_rec = db.query(InterviewEvaluation).filter(InterviewEvaluation.session_id == session_id).first()
    finally:
        db.close()

    report_path = os.path.join(BASE_DIR, "reports", f"session_{session_id}.md")
    report_exists = os.path.exists(report_path)

    if not check_deleted:
        print(f"DB_SESSION_EXISTS: {sess is not None}")
        print(f"DB_TURNS_COUNT: {len(turns)}")
        print(f"DB_EVAL_EXISTS: {eval_rec is not None}")
        print(f"REPORT_FILE_EXISTS: {report_exists}")
        if eval_rec:
            print(f"DB_OVERALL_SCORE: {eval_rec.scores.get('overall') if isinstance(eval_rec.scores, dict) else 'N/A'}")
    else:
        print(f"POST_DELETE_SESSION_EXISTS: {sess is not None}")
        print(f"POST_DELETE_TURNS_COUNT: {len(turns)}")
        print(f"POST_DELETE_FILE_EXISTS: {report_exists}")

if __name__ == "__main__":
    main()
