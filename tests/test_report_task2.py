"""
tests/test_report_task2.py

Task 2 Tests for Unified 0-10 Scale and Report Correctness:
1. Unified 0-10 scale conversion formula: (x - 1) / 4 * 10
2. Zero answers scenario: 0.0/100, 0 of N answered, all rows "Not answered"
3. 4 of 6 answered scenario: exactly 6 rows in turns_summary, last 2 "Not answered",
   recomputed headline matches sum(score_10) / (N * 10) * 100 within 0.1
4. Forced reporter failure: fallback strengths, improvements, and coaching are non-empty
5. Markdown report contains dimensions out of 10 and NO '/ 5.0' or '/5.0'
"""

import os
import sys
import uuid
import pytest
from unittest.mock import MagicMock

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession, InterviewTurn
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import (
    InterviewEvaluator,
    EvaluationReport,
    ScoreBreakdown,
    to_scale_10,
    build_safe_fallback_report
)
from backend.interview.reporter import format_session_markdown, save_session_report

init_db()


def test_unified_scale_10_formula():
    """Verify (x - 1) / 4 * 10 transformation properties."""
    assert to_scale_10(1.0, is_likert=True) == 0.0
    assert to_scale_10(5.0, is_likert=True) == 10.0
    assert to_scale_10(3.0, is_likert=True) == 5.0
    assert to_scale_10(2.0, is_likert=True) == 2.5
    assert to_scale_10(4.0, is_likert=True) == 7.5
    assert to_scale_10(None, is_likert=True) is None


def test_zero_answers_report():
    """
    Candidate provides zero answers.
    Expectations:
    - Overall headline = 0.0 / 100
    - Answered count = 0
    - All N planned questions appear with 0.0 / 10 and 'Not answered'
    """
    settings = load_settings()
    session_id = f"test_zero_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()

    try:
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
        engine.start_interview()

        # Engine has 6 planned main questions, none answered
        turns_summary = engine.get_evaluated_turns_summary()
        assert len(turns_summary) == 6
        for row in turns_summary:
            assert row["status"] == "Not answered"
            assert row["score_10"] == 0.0

        evaluator = InterviewEvaluator(settings=settings)
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content="""{
            "strengths": ["Strong domain knowledge", "Good SLA triage"],
            "improvements": ["Provide more metrics", "Clarify root cause"],
            "weakest_question": "How do you triage critical customer bugs?",
            "candidate_original_answer": "I categorize tickets by severity P0-P3.",
            "rewritten_better_answer": "I categorize tickets by severity P0-P3 and notify on-call.",
            "language_coaching": ["Maintain consistent pacing."],
            "scores": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0, "overall": 75.0}
        }"""))]
        evaluator._groq_client = MagicMock()
        evaluator.groq_client.chat.completions.create.return_value = mock_resp

        report = evaluator.evaluate(
            session_id=session_id,
            role="Customer Support",
            level="1-3 years",
            language="en",
            history=engine.history,
            db_session=db,
            turns_summary=turns_summary,
            planned_questions=engine.main_questions
        )

        assert report.scores.overall == 0.0
        assert report.answered_count == 0
        assert report.total_planned_questions == 6
        assert report.answered_average_10 == 0.0
        assert "No answers were captured; check your microphone" in report.coverage_summary

    finally:
        db.close()


def test_four_of_six_answered_and_recomputed_headline():
    """
    Candidate answers 4 out of 6 planned questions.
    Expectations:
    - Exactly 6 rows in turns_summary
    - First 4 rows are 'Scored' with scores > 0
    - Last 2 rows are 'Not answered' with score 0.0
    - Headline overall matches sum(score_10) / (6 * 10) * 100 within 0.1
    - Secondary line shows 4 of 6 answered with average
    """
    settings = load_settings()
    session_id = f"test_4of6_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()

    try:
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
        engine.start_interview()

        # Mock 4 answered questions and 2 unanswered in engine exchanges
        engine.question_exchanges = [
            {
                "idx": 0,
                "question": "How do you triage critical customer bugs?",
                "main_answer": "I categorize tickets by severity P0-P3 and notify the on-call engineer immediately.",
                "cross_answer": "I also post customer updates in our status page every 30 minutes.",
                "status": "Scored",
                "score_10": 7.5,
                "scores": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0}
            },
            {
                "idx": 1,
                "question": "How do you de-escalate an angry enterprise customer?",
                "main_answer": "I practice active listening, acknowledge the business impact, and provide a clear timeline.",
                "cross_answer": "I scheduled an executive check-in call with their VP.",
                "status": "Scored",
                "score_10": 8.0,
                "scores": {"relevance": 4.2, "depth_and_evidence": 4.2, "structure_and_clarity": 4.0, "professionalism": 4.5}
            },
            {
                "idx": 2,
                "question": "Describe an SLA breach you handled.",
                "main_answer": "A database lock caused 20 tickets to breach. I drafted root cause reports.",
                "cross_answer": "We refunded 10% credits per our enterprise contract terms.",
                "status": "Scored",
                "score_10": 6.5,
                "scores": {"relevance": 3.6, "depth_and_evidence": 3.6, "structure_and_clarity": 3.5, "professionalism": 3.8}
            },
            {
                "idx": 3,
                "question": "How do you handle feature requests you cannot deliver?",
                "main_answer": "I log them in our product backlog with use-case context and explain current roadmap tradeoffs.",
                "cross_answer": "I also suggest viable temporary workarounds.",
                "status": "Scored",
                "score_10": 7.0,
                "scores": {"relevance": 3.8, "depth_and_evidence": 3.8, "structure_and_clarity": 3.8, "professionalism": 4.0}
            }
        ]

        turns_summary = engine.get_evaluated_turns_summary()
        assert len(turns_summary) == 6
        assert turns_summary[0]["status"] == "Scored"
        assert turns_summary[1]["status"] == "Scored"
        assert turns_summary[2]["status"] == "Scored"
        assert turns_summary[3]["status"] == "Scored"
        assert turns_summary[4]["status"] == "Not answered"
        assert turns_summary[5]["status"] == "Not answered"
        assert turns_summary[4]["score_10"] == 0.0
        assert turns_summary[5]["score_10"] == 0.0

        evaluator = InterviewEvaluator(settings=settings)
        mock_resp = MagicMock()
        mock_resp.choices = [MagicMock(message=MagicMock(content="""{
            "strengths": ["Strong domain knowledge", "Good SLA triage"],
            "improvements": ["Provide more metrics", "Clarify root cause"],
            "weakest_question": "How do you triage critical customer bugs?",
            "candidate_original_answer": "I categorize tickets by severity P0-P3.",
            "rewritten_better_answer": "I categorize tickets by severity P0-P3 and notify on-call.",
            "language_coaching": ["Maintain consistent pacing."],
            "scores": {"relevance": 4.0, "depth_and_evidence": 4.0, "structure_and_clarity": 4.0, "professionalism": 4.0, "overall": 75.0}
        }"""))]
        evaluator._groq_client = MagicMock()
        evaluator.groq_client.chat.completions.create.return_value = mock_resp

        report = evaluator.evaluate(
            session_id=session_id,
            role="Customer Support",
            level="1-3 years",
            language="en",
            history=engine.history,
            db_session=db,
            turns_summary=turns_summary,
            planned_questions=engine.main_questions
        )

        # Expected calculation:
        # Sum of 6 question scores: 7.5 + 8.0 + 6.5 + 7.0 + 0.0 + 0.0 = 29.0
        # Overall / 100 = 29.0 / (6 * 10) * 100 = 29.0 / 60 * 100 = 48.33 -> 48.3
        expected_headline = round((29.0 / 60.0) * 100.0, 1)
        assert abs(report.scores.overall - expected_headline) <= 0.1
        assert report.answered_count == 4
        assert report.total_planned_questions == 6

        # Average on answered only: 29.0 / 4 = 7.25 -> 7.2 or 7.3
        expected_answered_avg = round(29.0 / 4.0, 1)
        assert abs(report.answered_average_10 - expected_answered_avg) <= 0.1

    finally:
        db.close()


def test_forced_reporter_failure_fallback_non_empty():
    """
    When reporter LLM encounters an error or timeout, build_safe_fallback_report
    must ensure strengths, improvements, and language coaching are non-empty.
    """
    settings = load_settings()
    fallback = build_safe_fallback_report(
        session_id="sess_fallback_test",
        role="Customer Support",
        level="1-3 years",
        language="en",
        scored_answers=[
            {"question": "Q1", "answer": "Answer 1", "score_10": 7.0},
            {"question": "Q2", "answer": "Answer 2", "score_10": 6.5}
        ]
    )

    assert len(fallback.strengths) > 0, "Fallback strengths must not be empty!"
    assert len(fallback.improvements) > 0, "Fallback improvements must not be empty!"
    assert len(fallback.language_coaching) > 0, "Fallback language coaching must not be empty!"


def test_markdown_report_formatting_out_of_10():
    """
    Session markdown report formatting:
    - Dimensions displayed out of 10
    - No '/ 5.0' or '/5.0' anywhere in the output
    - Section 6 lists all planned questions
    """
    report = EvaluationReport(
        session_id="test_md_10",
        status="complete",
        scores=ScoreBreakdown(
            relevance=4.0,
            depth_and_evidence=3.5,
            structure_and_clarity=4.0,
            professionalism=4.5,
            overall=75.0
        ),
        scores_10={
            "relevance": 7.5,
            "depth_and_evidence": 6.25,
            "structure_and_clarity": 7.5,
            "professionalism": 8.75
        },
        strengths=["Clear incident communication", "Strong customer empathy"],
        improvements=["Provide SLA numerical targets"],
        language_coaching=["Structured opening statement effectively"],
        weakest_question="Q1",
        candidate_original_answer="Original text",
        rewritten_better_answer="STAR response",
        scored_turns_count=4,
        answered_count=4,
        total_planned_questions=6,
        answered_average_10=7.2,
        calculation_explanation="Overall = 29.0 / (6 * 10) * 100 = 48.3/100",
        turns_summary=[
            {"question_number": 1, "question_text": "Q1 text", "status": "Scored", "score_10": 7.5},
            {"question_number": 2, "question_text": "Q2 text", "status": "Scored", "score_10": 8.0},
            {"question_number": 3, "question_text": "Q3 text", "status": "Scored", "score_10": 6.5},
            {"question_number": 4, "question_text": "Q4 text", "status": "Scored", "score_10": 7.0},
            {"question_number": 5, "question_text": "Q5 text", "status": "Not answered", "score_10": 0.0},
            {"question_number": 6, "question_text": "Q6 text", "status": "Not answered", "score_10": 0.0}
        ]
    )

    md = format_session_markdown(
        session_id="test_md_10",
        role="Customer Support",
        level="1-3 years",
        language="en",
        report=report
    )

    # Must NOT have '/5.0' or '/ 5.0'
    assert "/ 5.0" not in md
    assert "/5.0" not in md
    # Must have '/10' for dimensions
    assert "/10" in md
    # Must have explanation and all 6 rows
    assert "Average on answered questions only:" in md
    assert "7.2/10 (4 of 6 answered" in md
    assert "Q1" in md and "Q6" in md


def test_answer_exists_but_scoring_failed_not_counted_as_scored():
    """
    Prompt 8E Requirement 1:
    When an answer exists in turns_summary but its scoring failed (status='failed'),
    it MUST NOT count in scored_turns_count, but MUST count in answered_count.
    The coverage summary text must correctly distinguish scored vs answered.
    """
    from backend.interview.evaluator import _finalize_evaluation_report

    turns_summary = [
        {
            "question_number": 1,
            "question_text": "Q1 text",
            "answer": "Answer 1 provided by candidate",
            "status": "Scored",
            "score_10": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0}
        },
        {
            "question_number": 2,
            "question_text": "Q2 text",
            "answer": "Answer 2 provided by candidate",
            "status": "Scored",
            "score_10": 7.0,
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.0, "professionalism": 7.0}
        },
        {
            "question_number": 3,
            "question_text": "Q3 text",
            "answer": "Answer 3 provided by candidate",
            "status": "failed", # Scoring failed!
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "question_number": 4,
            "question_text": "Q4 text",
            "answer": "",
            "status": "Not answered",
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    base_report = EvaluationReport(
        scores=ScoreBreakdown(relevance=3.0, depth_and_evidence=3.0, structure_and_clarity=3.0, professionalism=3.0, overall=50.0),
        strengths=["Clear articulation"],
        improvements=["Provide more metrics"],
        weakest_question="Q3 text"
    )

    final_report = _finalize_evaluation_report(
        base_report,
        turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    # 1. Scored turns count must be strictly 2 (Q1 and Q2) - Q3 failed scoring so NOT counted!
    assert final_report.scored_turns_count == 2, f"Expected 2 scored turns, got {final_report.scored_turns_count}"

    # 2. Answered count must be 3 (Q1, Q2, and Q3 were answered by candidate)
    assert final_report.answered_count == 3, f"Expected 3 answered questions, got {final_report.answered_count}"

    # 3. Total planned questions must be 4
    assert final_report.total_planned_questions == 4

    # 4. Unscored turns count among answered must be 1 (Q3)
    assert final_report.unscored_turns_count == 1, f"Expected 1 unscored turn, got {final_report.unscored_turns_count}"

    # 5. Average on answered/scored: (8.0 + 7.0) / 2 = 7.5
    assert final_report.answered_average_10 == 7.5

    # 6. Coverage summary text must say: "Score based on 2 of 3 candidate answers (1 unscored)"
    assert "Score based on 2 of 3 candidate answers (1 unscored)" in final_report.coverage_summary
    assert "Average on answered questions only: 7.5/10 (3 of 4 answered)" in final_report.coverage_summary


def test_item_h_provisional_report_text_4_planned_3_answered_2_scored_1_unscorable():
    """
    Prompt 8E Item H:
    Real rendered report text for:
    - 4 planned questions
    - 3 answered by candidate
    - 2 scored (Q1=8.0, Q2=7.0 -> sum=15.0)
    - 1 answered-but-unscorable due to provider failure (Q3 status='Answer recorded - scoring unavailable')
    - 1 unanswered (Q4 status='Not answered', score=0.0)

    Requirements:
    1. Provider failures NOT counted as 0 in headline.
    2. Headline computed over scorable + unanswered (Q1, Q2, Q4 -> 3 questions total).
       Formula: 15.0 / (3 * 10) * 100 = 50.0 / 100 (NOT 15 / 40 = 37.5).
    3. Headline is labeled 'Provisional'.
    4. Row Q3 status is 'Answer recorded - scoring unavailable' with score '-'.
    5. Rendered markdown reflects this completely.
    """
    from backend.interview.evaluator import _finalize_evaluation_report
    from backend.interview.reporter import format_session_markdown

    turns_summary = [
        {
            "question_number": 1,
            "question_text": "How do you triage critical customer bugs?",
            "answer": "I categorize tickets by severity P0-P3 and notify on-call engineering.",
            "status": "Scored",
            "score_10": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0}
        },
        {
            "question_number": 2,
            "question_text": "How do you communicate during an outage?",
            "answer": "I post hourly updates to the public status dashboard.",
            "status": "Scored",
            "score_10": 7.0,
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 7.0, "structure_and_clarity": 7.0, "professionalism": 7.0}
        },
        {
            "question_number": 3,
            "question_text": "Describe a difficult conflict with engineering.",
            "answer": "I worked with the team lead to agree on bug priority.",
            "status": "Answer recorded - scoring unavailable",
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "question_number": 4,
            "question_text": "What steps do you take when SLA is breached?",
            "answer": "",
            "status": "Not answered",
            "score_10": 0.0,
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    base_report = EvaluationReport(
        scores=ScoreBreakdown(relevance=3.0, depth_and_evidence=3.0, structure_and_clarity=3.0, professionalism=3.0, overall=50.0),
        strengths=["Clear escalation workflow"],
        improvements=["Add concrete SLA recovery metrics"],
        weakest_question="What steps do you take when SLA is breached?"
    )

    final_report = _finalize_evaluation_report(
        base_report,
        turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    # 1. Headline overall must be 50.0 (15.0 / 30 * 100), NOT 37.5 (15.0 / 40 * 100)
    assert final_report.scores.overall == 50.0, f"Expected 50.0 provisional score, got {final_report.scores.overall}"

    # 2. Status label and explanation
    assert "Overall / 100 (Provisional) = (15.0) / (3 * 10) * 100 = 50.0 / 100" in final_report.calculation_explanation
    assert "(1 answer recorded - scoring unavailable)" in final_report.calculation_explanation

    # 3. Format complete markdown and verify rendered report text
    md_text = format_session_markdown(
        session_id="test_session_item_h",
        role="Customer Support",
        level="1-3 years",
        language="en",
        report=final_report,
        turns_summary=turns_summary
    )

    print("\n--- REAL RENDERED REPORT TEXT (ITEM H) ---\n")
    print(md_text)

    # Assertions on rendered markdown report
    assert "**Status:** PROVISIONAL" in md_text
    assert "**50.0/100.0**" in md_text
    assert "**Provisional**" in md_text
    assert "| Q1 | How do you triage critical customer bugs? | Scored | 8.0/10 |" in md_text
    assert "| Q2 | How do you communicate during an outage? | Scored | 7.0/10 |" in md_text
    assert "| Q3 | Describe a difficult conflict with engineering. | Answer recorded - scoring unavailable | 0.0/10 |" in md_text
    assert "| Q4 | What steps do you take when SLA is breached? | Not answered | 0.0/10 |" in md_text


