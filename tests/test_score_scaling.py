"""
tests/test_score_scaling.py
Non-live test auditing score scaling formulas and conversions:
- Likert 1, 2, 3, 4, 5 -> 0.0, 2.5, 5.0, 7.5, 10.0
- Values already on 0-10 scale pass through strictly unchanged (no double scaling)
- Exceptions or invalid inputs cannot produce a score (return None)
- Exactly one conversion occurs from Likert to 0-10 scale
"""

import pytest
from backend.interview.evaluator import to_scale_10, InterviewEvaluator
from backend.interview.decision_engine import DecisionEngine

def test_likert_to_scale_10_known_anchors():
    """Likert 1.0, 2.0, 3.0, 4.0, 5.0 must map deterministically to 0.0, 2.5, 5.0, 7.5, 10.0."""
    assert to_scale_10(1.0, is_likert=True) == 0.0
    assert to_scale_10(2.0, is_likert=True) == 2.5
    assert to_scale_10(3.0, is_likert=True) == 5.0
    assert to_scale_10(4.0, is_likert=True) == 7.5
    assert to_scale_10(5.0, is_likert=True) == 10.0

def test_scale_10_passthrough_no_double_scaling():
    """Values already on 0.0-10.0 scale must pass through unchanged without re-scaling."""
    for val in [0.0, 2.5, 5.0, 6.7, 7.5, 8.4, 10.0]:
        assert to_scale_10(val, is_likert=False) == val

def test_exceptions_cannot_produce_score():
    """Corrupted, malformed, or exception-raising inputs must return None, NEVER a valid score."""
    invalid_inputs = [None, "invalid_score", {}, [], object(), "NaN", float("nan")]
    for bad in invalid_inputs:
        res_likert = to_scale_10(bad, is_likert=True)
        res_pass = to_scale_10(bad, is_likert=False)
        assert res_likert is None or res_likert != res_likert, f"Failed for {bad} in likert mode"
        assert res_pass is None or res_pass != res_pass, f"Failed for {bad} in passthrough mode"

def test_decision_engine_single_scaling_formula():
    """DecisionEngine converts Likert 1-5 to 0-10 using ((x - 1) / 4) * 10."""
    de = DecisionEngine()
    
    # All 1s -> 0.0 / 10 and 0.0 / 100
    s10, s100 = de.compute_score({"relevance": 1.0, "depth_and_evidence": 1.0, "structure_and_clarity": 1.0, "professionalism": 1.0})
    assert s10 == 0.0
    assert s100 == 0.0

    # All 3s -> 5.0 / 10 and 50.0 / 100
    s10, s100 = de.compute_score({"relevance": 3.0, "depth_and_evidence": 3.0, "structure_and_clarity": 3.0, "professionalism": 3.0})
    assert s10 == 5.0
    assert s100 == 50.0

    # All 5s -> 10.0 / 10 and 100.0 / 100
    s10, s100 = de.compute_score({"relevance": 5.0, "depth_and_evidence": 5.0, "structure_and_clarity": 5.0, "professionalism": 5.0})
    assert s10 == 10.0
    assert s100 == 100.0
