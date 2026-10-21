import os
import json
import pytest
from scripts.golden_set_harness import run_harness, GOLDEN_SET_PATH
from backend.interview.evaluator import PerAnswerEvaluation, ScoreBreakdown

def test_golden_set_structure_and_role_distribution():
    """Verifies that data/golden_set/answers.json contains 30 samples across 5 roles with provisional labels."""
    assert os.path.exists(GOLDEN_SET_PATH), f"Golden set file missing at {GOLDEN_SET_PATH}"

    with open(GOLDEN_SET_PATH, "r", encoding="utf-8") as f:
        samples = json.load(f)

    assert len(samples) == 30, f"Expected 30 samples, found {len(samples)}"

    expected_roles = {
        "Software Developer": 6,
        "Sales Executive": 6,
        "Staff Nurse": 6,
        "Bank PO": 6,
        "Customer Support": 6
    }

    role_counts = {}
    for s in samples:
        r = s["role"]
        role_counts[r] = role_counts.get(r, 0) + 1

        # Check required fields
        assert "question" in s and len(s["question"]) > 5
        assert "answer" in s and len(s["answer"]) > 5
        assert "ideal_points" in s and len(s["ideal_points"]) >= 3

        # Check separation of provisional vs human scores
        assert "provisional_score" in s and 0 <= s["provisional_score"] <= 10
        assert s.get("score_label") == "provisional (not human)", "Provisional score must be clearly labeled"
        assert "human_score" in s, "Human score field must be present"
        assert s["human_score"] is None, "Human score should be None until user fills in real scores"

    assert role_counts == expected_roles, f"Role distribution mismatch: {role_counts} vs {expected_roles}"


def test_golden_set_harness_runs_end_to_end(monkeypatch):
    """Verifies that golden_set_harness runs end-to-end and computes MAE."""
    def mock_evaluate_answer(self, role, level, question, answer, ideal_points=None, restate_first=False):
        return PerAnswerEvaluation(
            scores=ScoreBreakdown(
                relevance=4.0,
                depth_and_evidence=4.0,
                structure_and_clarity=4.0,
                professionalism=4.0,
                overall=7.5
            ),
            evidence={"relevance": "quote"},
            ideal_points_covered=["p1"],
            ideal_points_missed=["p2"],
            latency_s=0.1
        )

    monkeypatch.setattr("backend.interview.evaluator.PerAnswerEvaluator.evaluate_answer", mock_evaluate_answer)

    res = run_harness(limit=5)
    assert res["total"] == 5
    assert "mae" in res
    assert res["has_human_scores"] is False
    assert len(res["results"]) == 5

    for r in res["results"]:
        assert r["evaluator_score"] == 7.5
        assert r["score_label"] == "provisional (not human)"
        assert r["human_score"] is None
        assert abs(r["delta"] - abs(7.5 - r["provisional_score"])) < 1e-4


def test_golden_set_harness_prefers_human_scores_when_available(monkeypatch, tmp_path):
    """Verifies that if human scores are provided, MAE is calculated against human scores."""
    def mock_evaluate_answer(self, role, level, question, answer, ideal_points=None, restate_first=False):
        return PerAnswerEvaluation(
            scores=ScoreBreakdown(
                relevance=4.0,
                depth_and_evidence=4.0,
                structure_and_clarity=4.0,
                professionalism=4.0,
                overall=8.0
            ),
            evidence={},
            ideal_points_covered=[],
            ideal_points_missed=[],
            latency_s=0.1
        )

    monkeypatch.setattr("backend.interview.evaluator.PerAnswerEvaluator.evaluate_answer", mock_evaluate_answer)

    # Temporary answers file with human scores filled
    test_file = tmp_path / "test_answers.json"
    test_data = [
        {
            "id": 1,
            "role": "Software Developer",
            "question": "Q1",
            "answer": "A1",
            "ideal_points": ["p1", "p2", "p3"],
            "provisional_score": 5.0,
            "score_label": "provisional (not human)",
            "human_score": 8.5
        }
    ]
    test_file.write_text(json.dumps(test_data), encoding="utf-8")

    monkeypatch.setattr("scripts.golden_set_harness.GOLDEN_SET_PATH", str(test_file))

    res = run_harness()
    assert res["has_human_scores"] is True
    assert res["results"][0]["human_score"] == 8.5
    # Evaluator is 8.0, human is 8.5 -> delta is 0.5
    assert res["mae"] == 0.5
