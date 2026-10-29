import pytest
import math
from backend.interview.evaluator import (
    likert_1_5_to_0_10,
    clamp_0_10,
    to_scale_10,
    ScoreBreakdown,
    EvaluationReport,
    _finalize_evaluation_report,
    PerAnswerEvaluator,
    InterviewEvaluator
)
from unittest.mock import MagicMock

def test_scale_functions_exact_mappings():
    """
    TEST:
    - 0-10 inputs 0, 1.0, 2.8, 3.0, 5.0, 7.0 stay unchanged
    - Likert 1..5 map to 0, 2.5, 5, 7.5, 10
    - Out of range values are rejected (return None), NOT guessed
    - Exception paths cannot produce a score
    """
    # 0-10 clamp inputs
    assert clamp_0_10(0) == 0.0
    assert clamp_0_10(0.0) == 0.0
    assert clamp_0_10(1.0) == 1.0
    assert clamp_0_10(2.8) == 2.8
    assert clamp_0_10(3.0) == 3.0
    assert clamp_0_10(5.0) == 5.0
    assert clamp_0_10(7.0) == 7.0
    assert clamp_0_10(10.0) == 10.0

    # Likert 1..5 mapping
    assert likert_1_5_to_0_10(1) == 0.0
    assert likert_1_5_to_0_10(1.0) == 0.0
    assert likert_1_5_to_0_10(2) == 2.5
    assert likert_1_5_to_0_10(2.0) == 2.5
    assert likert_1_5_to_0_10(3) == 5.0
    assert likert_1_5_to_0_10(3.0) == 5.0
    assert likert_1_5_to_0_10(4) == 7.5
    assert likert_1_5_to_0_10(4.0) == 7.5
    assert likert_1_5_to_0_10(5) == 10.0
    assert likert_1_5_to_0_10(5.0) == 10.0

    # Out-of-range rejection (NOT guessed)
    assert likert_1_5_to_0_10(0.5) is None
    assert likert_1_5_to_0_10(0.0) is None
    assert likert_1_5_to_0_10(5.1) is None
    assert likert_1_5_to_0_10(10.0) is None
    assert clamp_0_10(-0.5) is None
    assert clamp_0_10(10.5) is None

    # Exception paths cannot produce a score
    assert likert_1_5_to_0_10(None) is None
    assert likert_1_5_to_0_10("invalid") is None
    assert likert_1_5_to_0_10(float("nan")) is None
    assert likert_1_5_to_0_10(float("inf")) is None
    assert clamp_0_10(None) is None
    assert clamp_0_10("error") is None
    assert clamp_0_10(float("nan")) is None

def test_sample_raw_llm_json_light_evaluator():
    """Tests sample raw LLM JSON for light evaluator parsed end to end."""
    raw_light_json = {
        "scores": {
            "relevance": 4.0,              # Likert 1-5 -> 7.5/10
            "depth_and_evidence": 3.0,     # Likert 1-5 -> 5.0/10
            "structure_and_clarity": 4.0,  # Likert 1-5 -> 7.5/10
            "professionalism": 5.0,        # Likert 1-5 -> 10.0/10
            "overall": 7.5                 # 0-10 scale
        },
        "evidence": {
            "relevance": "Direct answer",
            "depth_and_evidence": "Concrete metric",
            "structure_and_clarity": "Logical steps",
            "professionalism": "Calm tone"
        },
        "ideal_points_covered": ["Covered SLA triage"],
        "ideal_points_missed": []
    }
    sb = ScoreBreakdown(**raw_light_json["scores"])
    assert sb.relevance == 4.0
    assert sb.depth_and_evidence == 3.0
    assert sb.structure_and_clarity == 4.0
    assert sb.professionalism == 5.0

    # Normalized via likert_1_5_to_0_10
    d_rel = likert_1_5_to_0_10(sb.relevance)
    d_dep = likert_1_5_to_0_10(sb.depth_and_evidence)
    d_st = likert_1_5_to_0_10(sb.structure_and_clarity)
    d_pr = likert_1_5_to_0_10(sb.professionalism)

    assert d_rel == 7.5
    assert d_dep == 5.0
    assert d_st == 7.5
    assert d_pr == 10.0
    assert round((d_rel + d_dep + d_st + d_pr) / 4.0, 1) == 7.5

def test_sample_raw_llm_json_composite_evaluator():
    """Tests sample raw LLM JSON for composite exchange evaluator parsed end to end."""
    raw_composite_json = {
        "scores": {
            "relevance": 3.0,              # Likert 1-5 -> 5.0/10
            "depth_and_evidence": 2.0,     # Likert 1-5 -> 2.5/10
            "structure_and_clarity": 3.0,  # Likert 1-5 -> 5.0/10
            "professionalism": 4.0,        # Likert 1-5 -> 7.5/10
            "overall": 5.0                 # 0-10 scale
        },
        "evidence": {
            "relevance": "Addressed enterprise ticket",
            "depth_and_evidence": "General outline",
            "structure_and_clarity": "Two step reasoning",
            "professionalism": "Polite resolution"
        },
        "ideal_points_covered": ["Acknowledged priority escalation"],
        "ideal_points_missed": ["Root cause telemetry"]
    }
    sb = ScoreBreakdown(**raw_composite_json["scores"])
    d_rel = likert_1_5_to_0_10(sb.relevance)
    d_dep = likert_1_5_to_0_10(sb.depth_and_evidence)
    d_st = likert_1_5_to_0_10(sb.structure_and_clarity)
    d_pr = likert_1_5_to_0_10(sb.professionalism)

    assert d_rel == 5.0
    assert d_dep == 2.5
    assert d_st == 5.0
    assert d_pr == 7.5
    mean_exchange = round((d_rel + d_dep + d_st + d_pr) / 4.0, 1)
    assert mean_exchange == 5.0

def test_sample_raw_llm_json_final_report_evaluator():
    """Tests sample raw LLM JSON for final report evaluator parsed end to end."""
    raw_final_json = {
        "scores": {
            "relevance": 4.0,              # Likert 1-5 -> 7.5/10
            "depth_and_evidence": 3.0,     # Likert 1-5 -> 5.0/10
            "structure_and_clarity": 4.0,  # Likert 1-5 -> 7.5/10
            "professionalism": 4.0,        # Likert 1-5 -> 7.5/10
            "overall": 68.8                # 0-100 scale
        },
        "strengths": ["Clear communication", "Structured de-escalation", "Strong ownership"],
        "improvements": ["Add quantitative SLA metrics", "Specify ticketing systems", "Deepen root cause troubleshooting"],
        "weakest_question": "How do you triage tickets?",
        "candidate_original_answer": "I check them one by one.",
        "rewritten_better_answer": "In our support environment, I triage tickets by impact and urgency under P1/P2 rubrics.",
        "language_coaching": ["Maintain consistent pacing throughout multi-step troubleshooting explanations."]
    }

    report = EvaluationReport(**raw_final_json)
    assert report.scores.overall == 68.8
    assert report.scores.relevance == 4.0
    assert report.scores.depth_and_evidence == 3.0

    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_text": "Walk me through how you de-escalate an upset customer.",
            "answer": "I listen carefully and provide a step by step solution.",
            "score_10": 7.5,
            "status": "Scored",
            "dimensions": {"relevance": 7.5, "depth_and_evidence": 5.0, "structure_and_clarity": 7.5, "professionalism": 10.0}
        },
        {
            "turn_order": 2,
            "question_number": 2,
            "question_text": "How do you prioritize urgent tickets?",
            "answer": "I triage based on enterprise SLA and customer impact.",
            "score_10": 7.5,
            "status": "Scored",
            "dimensions": {"relevance": 7.5, "depth_and_evidence": 5.0, "structure_and_clarity": 7.5, "professionalism": 10.0}
        }
    ]

    finalized = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Customer Support",
        scored_turns_count=2
    )

    # Denominator: 2 planned questions -> 2 * 10 = 20. Sum = 7.5 + 7.5 = 15.0 -> 75.0/100
    assert finalized.scores.overall == 75.0
    assert finalized.scores_10["relevance"] == 7.5
    assert finalized.scores_10["depth_and_evidence"] == 5.0
