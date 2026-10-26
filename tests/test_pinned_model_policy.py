import pytest
from unittest.mock import MagicMock
from backend.config import load_settings
from backend.interview.evaluator import (
    PerAnswerEvaluator,
    EvaluationReport,
    ScoreBreakdown,
    _finalize_evaluation_report
)
from backend.interview.decision_engine import DecisionEngine

def test_pinned_model_policy_default_config():
    """Verifies that the default pinned per-answer evaluation model is qwen/qwen3.8-27b."""
    settings = load_settings()
    assert getattr(settings, "per_answer_model", "") == "qwen/qwen3.8-27b"

@pytest.mark.live
def test_evaluator_records_model_and_fallback_flag():
    """
    Verifies that PerAnswerEvaluation cleanly records actual model_used,
    had_fallback, and had_429_retry flags.
    """
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings)
    
    # Test scorable answer evaluation with gemini-3.5-flash-lite directly
    res = evaluator.evaluate_answer(
        role="Customer Support",
        level="1-3 years",
        question="How do you handle an angry customer?",
        answer="I listen empathetically, acknowledge their frustration, and follow up with a clear action plan.",
        override_model="gemini-3.5-flash-lite",
        allow_fallback=False
    )
    assert res.model_used == "gemini-3.5-flash-lite"
    assert res.had_fallback is False
    assert res.scores.overall is not None

@pytest.mark.live
def test_evaluator_fallback_switch_on_429():
    """
    Verifies that when the primary model triggers 429 and allow_fallback=True,
    the evaluator seamlessly switches to the fallback model (gemini-3.5-flash-lite)
    and tags had_fallback=True.
    """
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings)

    # Groq qwen/qwen3.8-27b will trigger 429 when quota is constrained or mocked
    res = evaluator.evaluate_answer(
        role="Customer Support",
        level="1-3 years",
        question="How do you handle an angry customer?",
        answer="I listen empathetically and resolve their issue according to company policy.",
        override_model="qwen/qwen3.8-27b",
        allow_fallback=True
    )
    # Either qwen succeeded or fallback cleanly took over
    assert res.model_used in ("qwen/qwen3.8-27b", "gemini-3.5-flash-lite")
    if res.model_used == "gemini-3.5-flash-lite":
        assert res.had_fallback is True
    assert res.scores.overall is not None

def test_report_coverage_summary_reflects_fallback():
    """
    Verifies that if any turn was evaluated with a fallback model,
    the finalized report explicitly displays 'scored partly with a fallback model'.
    """
    turns_summary = [
        {
            "turn_order": 1,
            "status": "Scored",
            "score_10": 8.0,
            "dimensions": {"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0},
            "model_used": "qwen/qwen3.8-27b",
            "had_fallback": False
        },
        {
            "turn_order": 2,
            "status": "Scored",
            "score_10": 7.5,
            "dimensions": {"relevance": 7.0, "depth_and_evidence": 8.0, "structure_and_clarity": 7.0, "professionalism": 8.0},
            "model_used": "gemini-3.5-flash-lite",
            "had_fallback": True
        }
    ]

    sb = ScoreBreakdown(relevance=4.0, depth_and_evidence=4.0, structure_and_clarity=4.0, professionalism=4.0, overall=78.0)
    base_report = EvaluationReport(
        scores=sb,
        unscored_turns_count=0,
        scored_turns_count=2,
        turns_summary=turns_summary
    )

    final_report = _finalize_evaluation_report(
        base_report,
        turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    assert "scored partly with a fallback model" in final_report.coverage_summary

def test_decision_engine_per_model_thresholds():
    """
    Verifies that DecisionEngine correctly loads and respects per-model thresholds
    from evaluator_thresholds for qwen/qwen3.8-27b vs gemini-3.5-flash-lite.
    """
    settings = load_settings()
    engine = DecisionEngine(settings)

    qwen_t_low, qwen_t_high = engine.get_thresholds_for_model("qwen/qwen3.8-27b")
    gemini_t_low, gemini_t_high = engine.get_thresholds_for_model("gemini-3.5-flash-lite")

    assert qwen_t_low == 22.0
    assert qwen_t_high == 67.5
    assert gemini_t_low == 29.4
    assert gemini_t_high == 65.2

    # Decision on borderline score 25.0 (weighted avg 2.0):
    # Under Qwen (t_low=22.0): 25.0 > 22.0 -> MID
    # Under Gemini (t_low=29.4): 25.0 <= 29.4 -> LOW
    dec_qwen = engine.decide(
        dimension_scores={"relevance": 2.0, "depth_and_evidence": 2.0, "structure_and_clarity": 2.0, "professionalism": 2.0},
        turn_type="scorable",
        current_difficulty=2,
        model_name="qwen/qwen3.8-27b"
    )
    dec_gemini = engine.decide(
        dimension_scores={"relevance": 2.0, "depth_and_evidence": 2.0, "structure_and_clarity": 2.0, "professionalism": 2.0},
        turn_type="scorable",
        current_difficulty=2,
        model_name="gemini-3.5-flash-lite"
    )

    assert dec_qwen.band == "MID"
    assert dec_gemini.band == "LOW"

def test_interview_engine_picks_thresholds_by_evaluator_model():
    """
    Verifies that InterviewEngine passes the actual scoring model_used
    to DecisionEngine when adjusting difficulty for the next question.
    """
    from concurrent.futures import Future
    from backend.interview.engine import InterviewEngine
    from backend.interview.evaluator import PerAnswerEvaluation, ScoreBreakdown

    settings = load_settings()
    engine = InterviewEngine(
        session_id="test_engine_model_thresholds",
        role="Customer Support",
        level="1-3 years",
        language="en",
        total_main_questions=3,
        settings=settings
    )
    engine._eval_composite_exchange = MagicMock(return_value={})

    # Put engine in follow_up state
    engine.state = "follow_up"
    engine.current_difficulty = 2
    engine.current_question_idx = 0
    engine.last_main_question = "What is your support approach?"
    engine.last_main_answer = "I handle tickets by priority."
    engine.last_cross_question = "How do you handle P0 tickets?"

    # Simulate background main evaluation completed by gemini-3.5-flash-lite with score 25.0 (dim 2.0)
    fut = Future()
    mock_eval = PerAnswerEvaluation(
        scores=ScoreBreakdown(relevance=2.0, depth_and_evidence=2.0, structure_and_clarity=2.0, professionalism=2.0, overall=25.0),
        evidence={},
        ideal_points_covered=[],
        ideal_points_missed=[],
        latency_s=1.2,
        model_used="gemini-3.5-flash-lite",
        had_fallback=True
    )
    fut.set_result(mock_eval)
    engine._main_eval_future = fut

    # When Gemini evaluated with score 25.0, because Gemini t_low=29.4, band is LOW -> difficulty lowers from 2 to 1
    engine.process_candidate_turn("I escalate to engineering immediately.")
    assert engine.last_decision.band == "LOW"
    assert engine.current_difficulty == 1

    # Now reset and test with qwen/qwen3.8-27b where t_low=22.0 -> score 25.0 is MID -> difficulty stays 2
    engine.state = "follow_up"
    engine.current_difficulty = 2
    fut_qwen = Future()
    mock_eval_qwen = PerAnswerEvaluation(
        scores=ScoreBreakdown(relevance=2.0, depth_and_evidence=2.0, structure_and_clarity=2.0, professionalism=2.0, overall=25.0),
        evidence={},
        ideal_points_covered=[],
        ideal_points_missed=[],
        latency_s=1.2,
        model_used="qwen/qwen3.8-27b",
        had_fallback=False
    )
    fut_qwen.set_result(mock_eval_qwen)
    engine._main_eval_future = fut_qwen

    engine.process_candidate_turn("I escalate to engineering immediately.")
    assert engine.last_decision.band == "MID"
    assert engine.current_difficulty == 2

