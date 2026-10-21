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
from backend.db.models import InterviewSession
from backend.interview.engine import InterviewEngine

CANDIDATE_HINGLISH_ANSWERS = [
    # Warm-up answer
    "Namaste sir, mera naam Rahul hai. Maine Delhi University se graduation kiya hai. College fest mein sponsorship lead tha aur mujhe clients se baat karke convince karna bohot pasand hai, isliye sales mein aana chahta hoon.",
    # Q1: Pitching to cold client
    "Pehle main prospective client ka business background research karunga. Unhe phone karke generic features batane ke bajaye directly yeh samjhaunga ki hamara tool unka time aur cost kaise reduce karega.",
    # Q2: Handling rejection
    "Agar koi client turant na bol deta hai, toh main bilkul argue nahi karta. Main humbly poochta hoon ki kya timing sahi nahi hai ya budget ka issue hai, taaki ek polite relationship bani rahe aur baad mein follow-up kar sakun."
]

def run_hinglish_test_interview():
    settings = load_settings()
    init_db()
    db = SessionLocal()

    session_record = InterviewSession(
        role="Sales Executive",
        level="fresher",
        language="hi",
        status="COMPLETED (TEST DATA)",
        start_time=datetime.now(timezone.utc)
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)
    session_id = session_record.id

    engine = InterviewEngine(
        session_id=session_id,
        role="Sales Executive",
        level="fresher",
        language="hi",
        total_main_questions=2,
        settings=settings,
        db_session=db
    )

    print("\n" + "=" * 70)
    print("RUNNING SHORT FULL HINGLISH INTERVIEW (TEXT MODE - TEST DATA)")
    print("=" * 70)
    print(f"Session ID: {session_id}")
    print(f"Role: Sales Executive | Level: Fresher | Language: Hinglish (hi)")

    # 1. Warm-up
    interviewer_reply = engine.start_interview()
    print(f"\n[Interviewer]: {interviewer_reply}")

    ans_idx = 0
    is_finished = False

    while not is_finished and ans_idx < len(CANDIDATE_HINGLISH_ANSWERS):
        cand_text = CANDIDATE_HINGLISH_ANSWERS[ans_idx]
        ans_idx += 1
        print(f"\n[Candidate]: {cand_text}")

        t0_llm = time.perf_counter()
        reply, is_finished = engine.process_candidate_turn(cand_text, timings={"llm_time": 0.4})
        llm_time = time.perf_counter() - t0_llm
        print(f"\n[Interviewer]: {reply} (latency: {llm_time:.2f}s)")

    session_record.end_time = datetime.now(timezone.utc)
    db.commit()

    print("\n" + "=" * 70)
    print("FULL HINGLISH INTERVIEW TRANSCRIPT COMPLETE")
    print("=" * 70)

    db.close()
    return session_id

if __name__ == "__main__":
    run_hinglish_test_interview()
