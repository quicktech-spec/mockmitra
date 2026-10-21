import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.interview.engine import InterviewEngine

def test_adaptive():
    settings = load_settings()

    print("=" * 60)
    print("AUDIT: ADAPTIVE BEHAVIOUR TEST")
    print("=" * 60)

    # Run 1: 3 weak answers
    engine_weak = InterviewEngine(
        session_id="audit-weak-adaptive",
        role="Software Developer",
        level="1-3 years",
        language="en",
        total_main_questions=6,
        settings=settings
    )
    q0_w = engine_weak.start_interview()
    # Answer warm up with weak
    q1_w, _ = engine_weak.process_candidate_turn("I code python.")
    # Answer q1 with weak
    fu1_w, _ = engine_weak.process_candidate_turn("Fast api.")
    # Answer follow up with weak
    q2_w, _ = engine_weak.process_candidate_turn("Endpoints.")

    print("WEAK PATH QUESTIONS ASKED:")
    for i, t in enumerate(engine_weak.history):
        if t["speaker"] == "interviewer":
            print(f"  [Interviewer Turn {i+1}]: {t['text']}")

    # Run 2: 3 strong answers
    engine_strong = InterviewEngine(
        session_id="audit-strong-adaptive",
        role="Software Developer",
        level="1-3 years",
        language="en",
        total_main_questions=6,
        settings=settings
    )
    q0_s = engine_strong.start_interview()
    # Answer warm up with strong
    q1_s, _ = engine_strong.process_candidate_turn(
        "I am a backend engineer with 2.5 years of experience building high-throughput microservices using Python, FastAPI, PostgreSQL, and Redis."
    )
    # Answer q1 with strong
    q2_s, _ = engine_strong.process_candidate_turn(
        "For scalable REST APIs, I enforce API versioning via URL paths, design idempotent endpoints using idempotency keys for POST requests, enforce request validation with Pydantic, and secure APIs using OAuth2/JWT."
    )
    # Answer q2 with strong
    q3_s, _ = engine_strong.process_candidate_turn(
        "Our analytics query on a 15-million row orders table was timing out at 4.2 seconds. I analyzed the execution plan using EXPLAIN ANALYZE, identified a sequential scan, and created a composite B-tree index on user_id and status, cutting latency to 28ms."
    )

    print("\nSTRONG PATH QUESTIONS ASKED:")
    for i, t in enumerate(engine_strong.history):
        if t["speaker"] == "interviewer":
            print(f"  [Interviewer Turn {i+1}]: {t['text']}")

    print("\n" + "=" * 60)
    print("CODE ANALYSIS (backend/interview/engine.py):")
    print("Does engine adjust difficulty based on performance? NO.")
    print("Evidence: Lines 66 and 224 in backend/interview/engine.py:")
    print("  next_q = self.main_questions[self.current_question_idx]")
    print("Questions are pulled sequentially from the static YAML list without branching or difficulty grading.")

if __name__ == "__main__":
    test_adaptive()
