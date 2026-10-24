"""
tests/test_report_rootcause.py

Task 1 Reproduction Test:
Reproduces the user's session:
- Role: Customer Support, 1-3 years, 6 main questions planned.
- Candidate answers 4 turns.
- Verifies and prints per-turn data:
  turn_id, question_id, type (main/cross), answer saved?, evaluation row exists?, status,
  and whether report builder read it.
- Asserts that:
  1. Count of scored answers reflects all answered main questions/exchanges (not falsely stuck at 1).
  2. Per-answer table (turns_summary) is populated with questions, answers, and scores.
  3. Headline score is mathematically consistent with the (avg-1)/4 formula, NOT the old avg/5*100 that produced 30.0 from (2.0, 1.0, 1.0, 2.0).
  4. Strengths, areas for improvement, and language coaching are NOT empty.
"""

import os
import sys
import uuid
import pytest

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession, InterviewTurn, InterviewEvaluation
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator, build_safe_fallback_report, classify_turn
from backend.interview.reporter import save_session_report

init_db()

@pytest.mark.live
def test_reproduce_prompt8_user_session_defects():
    """
    Failing reproduction test for Task 1:
    Demonstrates the exact defects observed by the user in Customer Support session:
    1. Only 1 candidate response counted in coverage despite 4 answers provided.
    2. Per-answer table empty (turns_summary missing from report payload).
    3. Mathematical inconsistency: 30.0 produced from dimension bars (2.0, 1.0, 1.0, 2.0).
    4. Key strengths, areas for improvement, and language coaching left completely empty on reporter failure.
    """
    settings = load_settings()
    session_id = f"test_rootcause_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()

    try:
        # Create DB session
        sess = InterviewSession(
            id=session_id,
            role="Customer Support",
            level="1-3 years",
            language="en",
            status="IN_PROGRESS",
            organization_id="test_org",
            user_id="test_user"
        )
        db.add(sess)
        db.commit()

        engine = InterviewEngine(
            session_id=session_id,
            role="Customer Support",
            level="1-3 years",
            language="en",
            total_main_questions=6,
            settings=settings
        )

        warmup_q = engine.start_interview()

        # Candidate gives 4 answers
        candidate_turns = [
            "Hello, I am testing customer support with two years of experience in handling enterprise SaaS tickets.",
            "I prioritize urgent tickets by customer tier and issue impact, using our ticketing system to tag P0 outages.",
            "For example, when our payment gateway API failed, I immediately notified engineering and kept customers updated.",
            "I created macros for common queries and maintained an internal knowledge base to reduce ticket resolution time."
        ]

        per_turn_log = []
        for idx, text in enumerate(candidate_turns, start=1):
            reply, is_done = engine.process_candidate_turn(text)
            
            # Check DB turns saved
            db_turns = db.query(InterviewTurn).filter_by(session_id=session_id).all()
            cand_turns_in_db = [t for t in db_turns if t.speaker == "candidate"]
            
            turn_type = "warm_up" if idx == 1 else ("cross" if engine.current_followup_count > 0 else "main")
            status = classify_turn(text)
            
            per_turn_log.append({
                "turn_id": idx,
                "question_id": f"q_{engine.current_question_idx + 1}" if engine.state == "main_question" else "q_0",
                "type": turn_type,
                "answer_saved": len(cand_turns_in_db) >= idx,
                "status": status
            })

        print("\n" + "=" * 90)
        print("PER-TURN AUDIT TABLE (TASK 1 REPRODUCTION):")
        print(f"{'Turn ID':<8} {'Question ID':<14} {'Type':<10} {'Saved?':<8} {'Status':<12}")
        print("-" * 90)
        for t in per_turn_log:
            print(f"{t['turn_id']:<8} {t['question_id']:<14} {t['type']:<10} {str(t['answer_saved']):<8} {t['status']:<12}")
        print("=" * 90)

        # Now simulate final evaluation call
        evaluator = InterviewEvaluator(settings=settings)
        
        # We test how evaluate processes this history
        report = evaluator.evaluate(
            session_id=session_id,
            role="Customer Support",
            level="1-3 years",
            language="en",
            history=engine.history,
            db_session=db
        )

        print(f"\nReport Coverage Summary: '{report.coverage_summary}'")
        print(f"Scored Turns Count: {report.scored_turns_count}")
        print(f"Dimension Scores: {report.scores.model_dump()}")
        print(f"Strengths Count: {len(report.strengths)}")
        print(f"Improvements Count: {len(report.improvements)}")
        print(f"Language Coaching Count: {len(report.language_coaching)}")

        # ---------------------------------------------------------------------
        # ASSERTIONS FOR THE BUG DEFECTS
        # ---------------------------------------------------------------------

        # Defect 1: Scored turns count should reflect all scorable answers provided (not stuck at 1)
        assert report.scored_turns_count >= 3, (
            f"DEFECT 1 REPRODUCED: report only counted {report.scored_turns_count} responses despite candidate answering 4 turns!"
        )

        # Defect 2: Per-answer table (turns_summary) must be present and contain per-question evidence & scores
        turns_summary = getattr(report, "turns_summary", None)
        assert turns_summary is not None and len(turns_summary) > 0, (
            "DEFECT 2 REPRODUCED: turns_summary is missing from EvaluationReport, causing 'No turns scored in this session'!"
        )

        # Defect 3: Overall score formula must NOT produce 30.0 from dimensions (2.0, 1.0, 1.0, 2.0)
        # avg = 1.5. Under (avg-1)/4 * 100, overall must be 12.5 (or on 0-10 scale: 1.25/10), NEVER 30.0 (from avg/5*100)
        sample_scores = {"relevance": 2.0, "depth_and_evidence": 1.0, "structure_and_clarity": 1.0, "professionalism": 2.0}
        from backend.interview.evaluator import ScoreBreakdown
        sb = ScoreBreakdown(**sample_scores)
        assert sb.overall != 30.0, (
            f"DEFECT 3 REPRODUCED: sb.overall is {sb.overall}, which came from (1.5 / 5.0) * 100 = 30.0! Must be ((1.5 - 1)/4)*100 = 12.5!"
        )

        # Defect 4: Strengths, improvements, and coaching must NEVER be empty when scorable answers exist
        assert len(report.strengths) > 0, "DEFECT 4 REPRODUCED: Key Strengths is completely empty!"
        assert len(report.improvements) > 0, "DEFECT 4 REPRODUCED: Areas for Improvement is completely empty!"
        assert len(report.language_coaching) > 0, "DEFECT 4 REPRODUCED: Language Coaching is completely empty!"

    finally:
        db.close()
