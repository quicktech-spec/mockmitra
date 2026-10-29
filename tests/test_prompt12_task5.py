import pytest
from unittest.mock import MagicMock, patch
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import (
    EvaluationReport,
    ScoreBreakdown,
    PerAnswerEvaluation,
    _finalize_evaluation_report
)
from backend.interview.reporter import format_session_markdown
from backend.db.call_logger import log_call


def test_token_accounting_reasoning_tokens():
    """Verifies that completion_tokens already accounts for output tokens without double-counting reasoning tokens in total_tokens."""
    # When total_tokens is computed, total = input_tokens + output_tokens (no double counting)
    log_id = log_call(
        call_type="llm",
        provider="groq",
        model="qwen/qwen3.8-27b",
        input_tokens=100,
        output_tokens=50,
        reasoning_tokens=30,
        total_tokens=None
    )
    from backend.db.database import SessionLocal
    from backend.db.models import CallLog
    db = SessionLocal()
    try:
        entry = db.query(CallLog).filter(CallLog.id == log_id).first()
        assert entry is not None
        assert entry.input_tokens == 100
        assert entry.output_tokens == 50
        # total_tokens must equal input + output (100 + 50 = 150), never double-counting reasoning tokens
        assert entry.total_tokens == 150
    finally:
        db.close()


def test_report_rendering_4_planned_3_answered_2_scored_1_unscorable():
    """
    Renders report for a session where 4 questions were planned, 3 were answered,
    2 were scored, and 1 answered question is unscorable.
    """
    turns_summary = [
        {
            "question_number": 1,
            "question_text": "Walk me through a difficult customer de-escalation scenario.",
            "status": "Scored",
            "score_10": 8.0,
            "answer": "I listened actively and offered a quick resolution."
        },
        {
            "question_number": 2,
            "question_text": "How do you handle an angry customer threatening a lawsuit?",
            "status": "Scored",
            "score_10": 7.0,
            "answer": "I remained calm and followed official legal protocol."
        },
        {
            "question_number": 3,
            "question_text": "Describe a time you collaborated with tier 2 engineering.",
            "status": "Answer recorded - scoring unavailable",
            "score_10": 0.0,
            "answer": "I created a reproduction script and shared it in the ticket."
        },
        {
            "question_number": 4,
            "question_text": "How do you manage high ticket volume without sacrificing quality?",
            "status": "Not answered",
            "score_10": 0.0,
            "answer": ""
        }
    ]

    sb = ScoreBreakdown(relevance=7.5, depth_and_evidence=7.5, structure_and_clarity=7.5, professionalism=7.5, overall=50.0)
    report = EvaluationReport(
        scores=sb,
        status="completed",
        strengths=["Active listening skills", "Adherence to escalation protocols"],
        improvements=["Provide more quantitative SLA metrics"],
        weakest_question="Describe a time you collaborated with tier 2 engineering.",
        candidate_original_answer="I created a reproduction script and shared it in the ticket.",
        rewritten_better_answer="I isolated the bug, documented the reproduction steps, and coordinated directly with Tier 2.",
        language_coaching=["Maintain confident pace"],
        turns_summary=turns_summary
    )

    finalized = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    md = format_session_markdown(
        session_id="sess_task5_audit_test",
        role="Customer Support",
        level="1-3 years",
        language="English",
        report=finalized,
        turns_summary=turns_summary
    )

    # 1. Headline marked Provisional
    assert "PROVISIONAL" in md.upper()
    # 2. Answered count = 3, Scored count = 2
    assert finalized.answered_count == 3
    assert finalized.scored_turns_count == 2
    assert "3 of 4 answered, 2 scored" in md
    # 3. Unscorable row with 'Answer recorded - scoring unavailable' and score '-'
    assert "| Q3 | Describe a time you collaborated with tier 2 engineering. | Answer recorded - scoring unavailable | - |" in md
    assert "| Q4 | How do you manage high ticket volume without sacrificing quality? | Not answered | 0.0/10 |" in md


def test_report_time_retry_succeeds_on_fallback():
    """
    Unscorable answer retried at report time: pinned model fails, fallback succeeds.
    Resulting row should be Scored (fallback).
    """
    engine = InterviewEngine(session_id="sess_retry_fb", role="Customer Support", level="1-3 years", language="English", total_main_questions=2)
    engine.asked_main_questions = [
        {
            "question_id": "q_1",
            "turn_id": 1,
            "text": "How do you de-escalate?",
            "raw_question": "How do you de-escalate?",
            "q_idx": 0,
            "main_answer": "I listened with empathy and resolved the complaint."
        }
    ]
    # Simulate failed composite future
    fake_fut = MagicMock()
    fake_fut.result.side_effect = Exception("Groq 429 Rate limit exceeded")
    engine._composite_futures[0] = fake_fut

    # Pinned retry also fails
    engine._eval_composite_exchange = MagicMock(side_effect=Exception("Pinned Groq 429"))

    # Fallback retry succeeds
    fb_eval = PerAnswerEvaluation(
        scores=ScoreBreakdown(relevance=4.0, depth_and_evidence=4.0, structure_and_clarity=4.0, professionalism=4.0, overall=None),
        ideal_points_covered=["Empathy"],
        ideal_points_missed=[],
        model_used="gemini-3.5-flash-lite",
        had_fallback=True
    )
    engine.evaluator.evaluate_answer = MagicMock(return_value=fb_eval)

    summary = engine.get_evaluated_turns_summary()
    assert len(summary) >= 1
    q1 = summary[0]
    assert q1["status"] == "Scored"
    assert q1["had_fallback"] is True
    assert q1["model_used"] == "gemini-3.5-flash-lite"
    assert q1["score_10"] == 7.5


def test_report_time_retry_fails_both_becomes_unscorable():
    """
    Unscorable answer retried at report time: pinned fails and fallback fails.
    Resulting row should be 'Answer recorded - scoring unavailable' with score 0.0.
    """
    engine = InterviewEngine(session_id="sess_retry_fb", role="Customer Support", level="1-3 years", language="English", total_main_questions=2)
    engine.asked_main_questions = [
        {
            "question_id": "q_1",
            "turn_id": 1,
            "text": "How do you de-escalate?",
            "raw_question": "How do you de-escalate?",
            "q_idx": 0,
            "main_answer": "I listened with empathy and resolved the complaint."
        }
    ]
    fake_fut = MagicMock()
    fake_fut.result.side_effect = Exception("Groq 429 Rate limit")
    engine._composite_futures[0] = fake_fut

    # Pinned retry fails
    engine._eval_composite_exchange = MagicMock(side_effect=Exception("Pinned retry failed"))

    # Fallback retry also fails
    engine.evaluator.evaluate_answer = MagicMock(side_effect=Exception("Fallback Gemini error"))

    summary = engine.get_evaluated_turns_summary()
    assert len(summary) >= 1
    q1 = summary[0]
    assert q1["status"] == "Answer recorded - scoring unavailable"
    assert q1["score_10"] == 0.0
    assert q1["score"] == 0.0
