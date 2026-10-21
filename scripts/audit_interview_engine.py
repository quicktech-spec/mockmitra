import os
import sys
import time
from datetime import datetime, timezone

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession, InterviewTurn, InterviewEvaluation
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator

def run_engine_audit():
    settings = load_settings()
    init_db()
    db = SessionLocal()

    session_record = InterviewSession(
        role="Software Developer",
        level="1-3 years",
        language="en",
        status="IN_PROGRESS (AUDIT)"
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)
    session_id = session_record.id

    engine = InterviewEngine(
        session_id=session_id,
        role="Software Developer",
        level="1-3 years",
        language="en",
        total_main_questions=3, # short full interview for audit
        settings=settings,
        db_session=db
    )

    print("=" * 60)
    print("AUDIT: INTERVIEW ENGINE FULL RUN & AWKWARD CASES")
    print("=" * 60)
    print(f"Session ID: {session_id}")

    # Start
    intro = engine.start_interview()
    print(f"[Turn 1] Interviewer Intro: {intro}")

    # Turn 2: candidate gives a normal answer to warm-up
    ans2 = "I am a backend developer with 2 years of experience in Python and FastAPI."
    print(f"\n[Turn 2] Candidate: {ans2}")
    rep2, fin2 = engine.process_candidate_turn(ans2)
    print(f"[Turn 3] Interviewer (Main Q1): {rep2}")

    # Turn 4: test 'repeat that'
    ans_rep = "Could you please repeat that?"
    print(f"\n[Turn 4] Candidate: {ans_rep}")
    rep_out, _ = engine.process_candidate_turn(ans_rep)
    print(f"[Turn 5] Interviewer (Repeat Handler): {rep_out}")

    # Turn 6: test 'skip'
    ans_skip = "I would like to skip this question."
    print(f"\n[Turn 6] Candidate: {ans_skip}")
    skip_out, _ = engine.process_candidate_turn(ans_skip)
    print(f"[Turn 7] Interviewer (Skip Handler -> Main Q2): {skip_out}")

    # Turn 8: test 'I don't know'
    ans_idk = "I don't know."
    print(f"\n[Turn 8] Candidate: {ans_idk}")
    idk_out, _ = engine.process_candidate_turn(ans_idk)
    print(f"[Turn 9] Interviewer (Follow-up 1 on Q2): {idk_out}")

    # Turn 10: test empty answer (silence)
    ans_empty = ""
    print(f"\n[Turn 10] Candidate: '' (Empty String / Silence)")
    empty_out, _ = engine.process_candidate_turn(ans_empty)
    print(f"[Turn 11] Interviewer (Silence Handler): {empty_out}")

    # Turn 12: test second silence (auto-advance)
    print(f"\n[Turn 12] Candidate: '' (Second Silence)")
    empty_out2, fin_empty = engine.process_candidate_turn("")
    print(f"[Turn 13] Interviewer (Auto-advance -> Main Q3): {empty_out2}")

    # Turn 14: Answer Main Q3
    ans_q3 = "We use modular monolithic architecture to simplify deployments and avoid microservice network latency."
    print(f"\n[Turn 14] Candidate: {ans_q3}")
    rep_q3, fin_q3 = engine.process_candidate_turn(ans_q3)
    print(f"[Turn 15] Interviewer (Follow-up 1 on Q3): {rep_q3}")

    # Turn 16: Answer follow-up
    ans_fu1 = "For example, in our billing module we encapsulated logic within domain services with 90% test coverage."
    print(f"\n[Turn 16] Candidate: {ans_fu1}")
    rep_fu1, is_done = engine.process_candidate_turn(ans_fu1)
    print(f"[Turn 17] Interviewer (Closing): {rep_fu1} | Finished: {is_done}")

    # Run evaluator
    print("\n" + "=" * 60)
    print("RUNNING EVALUATION ON AUDIT SESSION...")
    print("=" * 60)
    evaluator = InterviewEvaluator(settings=settings)
    eval_rep = evaluator.evaluate(
        session_id=session_id,
        role="Software Developer",
        level="1-3 years",
        language="en",
        history=engine.history,
        db_session=db
    )
    print(f"Overall Score: {eval_rep.scores.overall}/10")

    # Verify DB persistence
    saved_session = db.query(InterviewSession).filter_by(id=session_id).first()
    saved_turns = db.query(InterviewTurn).filter_by(session_id=session_id).count()
    saved_eval = db.query(InterviewEvaluation).filter_by(session_id=session_id).first()

    print("\n" + "=" * 60)
    print("DATABASE PERSISTENCE VERIFICATION")
    print("=" * 60)
    print(f"Session Saved in DB: {saved_session is not None} (Status: {saved_session.status if saved_session else 'N/A'})")
    print(f"Turns Saved in DB: {saved_turns} turns")
    print(f"Evaluation Saved in DB: {saved_eval is not None} (Scores Overall: {saved_eval.scores.get('overall') if saved_eval else 'N/A'})")

    db.close()

if __name__ == "__main__":
    run_engine_audit()
