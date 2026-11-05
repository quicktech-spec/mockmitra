import json
import pytest
from backend.interview.planner import InterviewPlanner

def test_unpersonalized_plan_snapshots():
    """
    Verifies that when no resume/JD is provided, the planned question sequence
    is 100% IDENTICAL to the snapshot recorded before the changes.
    """
    with open("tests/fixtures/unpersonalized_plan_snapshots.json", "r", encoding="utf-8") as f:
        snapshots = json.load(f)

    planner = InterviewPlanner()
    for role_name, diff_dict in snapshots.items():
        for diff, n_dict in diff_dict.items():
            for n_str, expected_qs in n_dict.items():
                plan = planner.plan_interview(role=role_name, difficulty_mode=diff, n_main_questions=int(n_str))
                actual_qs = [q.text for q in plan.questions]
                assert actual_qs == expected_qs, f"Mismatch for {role_name} {diff} N={n_str}"
                # Verify source is 'bank' for all questions
                for q in plan.questions:
                    assert q.source == "bank"
