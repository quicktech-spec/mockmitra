"""
tests/audit_eval/test_eval_quality.py

Offline regression tests for the Evaluation Quality Audit suite:
- Validates 12 base answers data shape, role balance, and tier distribution.
- Verifies dimension scaling and question score arithmetic.
- Tests E11 grounding audit and E12 coverage audit offline without provider calls.
"""

import os
import sys
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from scripts.audit.eval_quality import (
    load_12_base_answers,
    calc_0_10_scores,
    run_e11_grounding,
    run_e12_coverage,
    generate_scorecard_markdown
)
from backend.interview.evaluator import ScoreBreakdown


def test_load_12_base_answers_shape_and_balance():
    base = load_12_base_answers()
    assert len(base) == 12, f"Expected 12 base answers, got {len(base)}"

    roles = [b["role_raw"] for b in base]
    assert roles.count("customer_support") == 4
    assert roles.count("sales_executive") == 4
    assert roles.count("software_developer") == 4

    tiers = [b["tier"] for b in base]
    assert tiers.count("strong") == 3
    assert tiers.count("mediocre") == 3
    assert tiers.count("weak") == 3
    assert tiers.count("off-topic") == 3


def test_calc_0_10_scores_normalization():
    # 1.0 Likert -> 0.0 on 0-10 scale
    sb_min = ScoreBreakdown(relevance=1.0, depth_and_evidence=1.0, structure_and_clarity=1.0, professionalism=1.0)
    rel, dep, st, prf, q_score = calc_0_10_scores(sb_min)
    assert rel == 0.0 and dep == 0.0 and st == 0.0 and prf == 0.0
    assert q_score == 0.0

    # 5.0 Likert -> 10.0 on 0-10 scale
    sb_max = ScoreBreakdown(relevance=5.0, depth_and_evidence=5.0, structure_and_clarity=5.0, professionalism=5.0)
    rel, dep, st, prf, q_score = calc_0_10_scores(sb_max)
    assert rel == 10.0 and dep == 10.0 and st == 10.0 and prf == 10.0
    assert q_score == 10.0

    # Mixed Likert scores: 5.0 (10.0), 3.0 (5.0), 4.0 (7.5), 2.0 (2.5) -> mean = 6.25 -> 6.2
    sb_mix = ScoreBreakdown(relevance=5.0, depth_and_evidence=3.0, structure_and_clarity=4.0, professionalism=2.0)
    rel, dep, st, prf, q_score = calc_0_10_scores(sb_mix)
    assert rel == 10.0
    assert dep == 5.0
    assert st == 7.5
    assert prf == 2.5
    assert q_score == 6.2


def test_e12_coverage_audit_offline():
    res = run_e12_coverage()
    assert res["status"] == "PASS"
    assert len(res["details"]) == 2
    for d in res["details"]:
        assert d["empty_status_ok"] is True
        assert d["unasked_status_ok"] is True
        assert abs(d["headline_reported"] - d["headline_expected"]) <= 0.2


def test_e11_grounding_audit_offline():
    res = run_e11_grounding()
    assert "failures" in res
    assert isinstance(res["failures"], list)
    # Audits real session files in data/audit_runs
    assert res["name"] == "E11 Grounding of Report Text"


def test_generate_scorecard_markdown_structure():
    mock_experiments = [
        {"name": "E1 Repeatability", "threshold": "<= 0.5", "measured": "0.15", "status": "PASS", "model": "qwen"},
        {"name": "E11 Grounding", "threshold": "verbatim", "measured": "3 defects", "status": "FAIL", "model": "gpt-120b"}
    ]
    md = generate_scorecard_markdown(mock_experiments)
    assert "# Evaluation Quality Audit Scorecard" in md
    assert "## Summary Table (E1..E12)" in md
    assert "## Trust Level & Owner Guidance" in md
    assert "### NEEDS HUMAN" in md
    assert "E1 Repeatability" in md
    assert "E11 Grounding" in md
