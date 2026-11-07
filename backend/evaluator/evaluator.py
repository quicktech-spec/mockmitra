"""
backend/evaluator/evaluator.py
Shim module redirecting to canonical backend.interview.evaluator.
"""
from backend.interview.evaluator import (
    PerAnswerEvaluator,
    PerAnswerEvaluation,
    ScoreBreakdown,
    EvaluationReport,
    likert_1_5_to_0_10,
    clamp_0_10,
    to_scale_10,
    verify_evidence_snippet,
    preprocess_for_evaluation,
    classify_turn
)

__all__ = [
    "PerAnswerEvaluator",
    "PerAnswerEvaluation",
    "ScoreBreakdown",
    "EvaluationReport",
    "likert_1_5_to_0_10",
    "clamp_0_10",
    "to_scale_10",
    "verify_evidence_snippet",
    "preprocess_for_evaluation",
    "classify_turn"
]
