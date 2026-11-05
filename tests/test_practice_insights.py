"""
tests/test_practice_insights.py

Unit tests for Prompt O2 Task 2: Deterministic Progress Insights:
- 1 attempt wording: zero comparison lines (no "vs previous", no "vs best")
- 2 attempts wording: accurate deltas vs previous and best attempt
- Provisional wording: explicitly states "(provisional)" on affected scores and deltas
- Ties handling: correctly identifies tied best-improved and tied weakest dimensions
"""

import pytest
from backend.interview.insights import compute_progress_insights

def test_insights_single_attempt():
    """Verify wording for a single attempt has zero comparison lines."""
    attempts = [
        {
            "role": "Software Developer",
            "headline": 80.0,
            "provisional": False,
            "relevance": 9.0,
            "depth_and_evidence": 7.0,
            "structure_and_clarity": 8.0,
            "professionalism": 8.0,
            "date": "2026-11-05T10:00:00Z"
        }
    ]

    insights = compute_progress_insights(attempts, role="Software Developer")

    assert insights["total_attempts"] == 1
    assert insights["latest_headline"] == 80.0
    assert insights["is_provisional"] is False
    assert insights["headline_delta_prev"] is None
    assert insights["headline_delta_best"] is None
    assert insights["best_improved_dimensions"] == []
    assert insights["weakest_dimensions"] == ["Depth & Evidence"]
    assert insights["weakest_score"] == 7.0

    summary_text = " ".join(insights["summary_lines"]).lower()
    # Strictly zero comparison lines
    assert "vs previous" not in summary_text
    assert "vs best" not in summary_text
    assert "points vs" not in summary_text
    assert "improved dimension" not in summary_text
    assert "weakest dimension: depth & evidence" in summary_text

def test_insights_two_attempts():
    """Verify 2 attempts compare latest with previous and best attempt."""
    attempts = [
        {
            "role": "Customer Support",
            "headline": 70.0,
            "provisional": False,
            "relevance": 7.0,
            "depth_and_evidence": 6.0,
            "structure_and_clarity": 7.0,
            "professionalism": 8.0,
            "date": "2026-11-04T10:00:00Z"
        },
        {
            "role": "Customer Support",
            "headline": 78.0,
            "provisional": False,
            "relevance": 8.0,
            "depth_and_evidence": 7.5,
            "structure_and_clarity": 7.0,
            "professionalism": 8.5,
            "date": "2026-11-05T10:00:00Z"
        }
    ]

    insights = compute_progress_insights(attempts, role="Customer Support")

    assert insights["total_attempts"] == 2
    assert insights["headline_delta_prev"] == 8.0  # 78 - 70
    assert insights["headline_delta_best"] == 0.0   # 78 is best
    # Deltas: Relevance +1.0, Depth +1.5, Structure 0.0, Professionalism +0.5
    assert insights["best_improved_dimensions"] == ["Depth & Evidence"]
    assert insights["best_improvement_delta"] == 1.5
    # Weakest in latest: Structure & Clarity (7.0)
    assert insights["weakest_dimensions"] == ["Structure & Clarity"]
    assert insights["weakest_score"] == 7.0

    summary_text = "\n".join(insights["summary_lines"])
    assert "+8.0 points vs previous attempt" in summary_text
    assert "Matches personal best" in summary_text
    assert "Best-improved dimension: Depth & Evidence (+1.5 points)" in summary_text
    assert "Weakest dimension: Structure & Clarity (7.0/10)" in summary_text

def test_insights_provisional_wording():
    """Verify that provisional scores and deltas explicitly say '(provisional)'."""
    # 1 attempt provisional
    attempts_1 = [
        {
            "role": "Sales Executive",
            "headline": 65.0,
            "provisional": True,
            "relevance": 6.0,
            "depth_and_evidence": 6.0,
            "structure_and_clarity": 7.0,
            "professionalism": 7.0,
            "date": "2026-11-05T10:00:00Z"
        }
    ]
    res1 = compute_progress_insights(attempts_1)
    text1 = "\n".join(res1["summary_lines"])
    assert "(provisional)" in text1
    assert "Headline score: 65.0/100 (provisional)" in text1

    # 2 attempts with provisional latest
    attempts_2 = [
        {
            "role": "Sales Executive",
            "headline": 60.0,
            "provisional": False,
            "relevance": 6.0,
            "depth_and_evidence": 6.0,
            "structure_and_clarity": 6.0,
            "professionalism": 6.0,
            "date": "2026-11-04T10:00:00Z"
        },
        {
            "role": "Sales Executive",
            "headline": 70.0,
            "provisional": True,
            "relevance": 7.0,
            "depth_and_evidence": 8.0,
            "structure_and_clarity": 6.0,
            "professionalism": 7.0,
            "date": "2026-11-05T10:00:00Z"
        }
    ]
    res2 = compute_progress_insights(attempts_2)
    text2 = "\n".join(res2["summary_lines"])
    assert "(provisional)" in text2
    assert "Headline delta vs previous: +10.0 points vs previous attempt (provisional)" in text2
    assert "Best-improved dimension: Depth & Evidence (+2.0 points) (provisional)" in text2

def test_insights_ties_handling():
    """Verify ties in best-improved and weakest dimensions are cleanly reported."""
    attempts = [
        {
            "role": "Software Developer",
            "headline": 60.0,
            "provisional": False,
            "relevance": 5.0,
            "depth_and_evidence": 5.0,
            "structure_and_clarity": 7.0,
            "professionalism": 7.0,
            "date": "2026-11-04T10:00:00Z"
        },
        {
            "role": "Software Developer",
            "headline": 70.0,
            "provisional": False,
            "relevance": 7.0, # +2.0
            "depth_and_evidence": 7.0, # +2.0 (tied best-improved!)
            "structure_and_clarity": 6.0, # -1.0 (tied weakest!)
            "professionalism": 6.0, # -1.0 (tied weakest!)
            "date": "2026-11-05T10:00:00Z"
        }
    ]

    insights = compute_progress_insights(attempts)

    # Best-improved tie: Relevance and Depth & Evidence both +2.0
    assert set(insights["best_improved_dimensions"]) == {"Relevance", "Depth & Evidence"}
    assert insights["best_improvement_delta"] == 2.0

    # Weakest tie: Structure & Clarity and Professionalism both 6.0
    assert set(insights["weakest_dimensions"]) == {"Structure & Clarity", "Professionalism"}
    assert insights["weakest_score"] == 6.0

    summary_text = "\n".join(insights["summary_lines"])
    assert "Best-improved dimensions: Relevance, Depth & Evidence (each +2.0 points)" in summary_text
    assert "Weakest dimensions: Structure & Clarity, Professionalism (tied at 6.0/10)" in summary_text
