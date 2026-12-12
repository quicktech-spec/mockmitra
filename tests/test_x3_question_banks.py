"""
tests/test_x3_question_banks.py

Tests for Prompt X3:
- scripts/validate_banks.py passes on all 11 banks with 0 violations
- /roles endpoint returns all 4 new roles (Accountant, Data Analyst, Marketing Executive, Fresher Behavioural) with is_draft=True
- Planner honors N in {3, 6, 12, 18} for each new role
- Unknown role is rejected with 400 and ValueError
- Report footer shows draft bank note for new roles
"""

import os
import subprocess
import pytest
from fastapi.testclient import TestClient
from backend.server import app
from backend.config import load_settings
from backend.interview.roles import reload_role_registry, get_supported_roles, resolve_role, get_role_or_raise
from backend.interview.planner import InterviewPlanner
from backend.interview.reporter import format_session_markdown, EvaluationReport
from backend.interview.evaluator import ScoreBreakdown

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDATE_SCRIPT = os.path.join(REPO_ROOT, "scripts", "validate_banks.py")

client = TestClient(app)

NEW_ROLES = [
    {
        "id": "accountant",
        "display_name": "Accountant / Finance Executive",
        "bank_file": "accountant.yaml",
        "query_aliases": ["accountant", "Accountant / Finance Executive", "finance executive"]
    },
    {
        "id": "data_analyst",
        "display_name": "Data Analyst",
        "bank_file": "data_analyst.yaml",
        "query_aliases": ["data analyst", "Data Analyst", "bi analyst"]
    },
    {
        "id": "marketing_executive",
        "display_name": "Marketing Executive",
        "bank_file": "marketing_executive.yaml",
        "query_aliases": ["marketing executive", "Marketing Executive", "digital marketer"]
    },
    {
        "id": "fresher_behavioural",
        "display_name": "General / Fresher Behavioural",
        "bank_file": "fresher_behavioural.yaml",
        "query_aliases": ["fresher_behavioural", "General / Fresher Behavioural", "fresher behavioural", "behavioural"]
    }
]

def test_validate_banks_script_passes_all_11_banks():
    """TASK 1, 3 & TESTS: scripts/validate_banks.py passes with 0 violations across all 11 banks."""
    res = subprocess.run(
        [os.sys.executable, VALIDATE_SCRIPT],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT
    )
    assert res.returncode == 0, f"validate_banks.py failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "Total Banks Scanned : 11" in res.stdout
    assert "Total Violations    : 0" in res.stdout
    assert "[PASS] accountant.yaml: 0 violation(s)" in res.stdout
    assert "[PASS] data_analyst.yaml: 0 violation(s)" in res.stdout
    assert "[PASS] marketing_executive.yaml: 0 violation(s)" in res.stdout
    assert "[PASS] fresher_behavioural.yaml: 0 violation(s)" in res.stdout
    assert "CROSS-BANK NEAR-DUPLICATE REPORT" in res.stdout

def test_roles_endpoint_includes_all_four_new_roles_as_draft():
    """TASK 2 & TESTS: GET /roles includes all 4 new roles with is_draft True and status draft."""
    reload_role_registry()
    res = client.get("/roles")
    assert res.status_code == 200
    data = res.json()
    roles = data.get("roles", [])

    for nr in NEW_ROLES:
        entry = next((r for r in roles if r["id"] == nr["id"]), None)
        assert entry is not None, f"Role {nr['id']} not found in GET /roles response"
        assert entry["display_name"] == nr["display_name"]
        assert entry["bank_file"] == nr["bank_file"]
        assert entry["status"] == "draft"
        assert entry["is_draft"] is True
        assert entry["total_questions"] in (18, 45)
        if entry["total_questions"] == 45:
            assert entry["question_counts_by_difficulty"] == {"1": 15, "2": 15, "3": 15}
        else:
            assert entry["question_counts_by_difficulty"] == {"1": 6, "2": 6, "3": 6}

@pytest.mark.parametrize("role_meta", NEW_ROLES)
@pytest.mark.parametrize("n_target", [3, 6, 12, 18])
def test_planner_honors_n_for_new_roles(role_meta, n_target):
    """TASK 2 & TESTS: Planner honors N in {3, 6, 12, 18} for each new role without duplicates."""
    settings = load_settings()
    planner = InterviewPlanner(settings=settings)

    plan = planner.plan_interview(
        role=role_meta["id"],
        level="1-3 years",
        language="English",
        n_main_questions=n_target
    )

    assert plan.role == role_meta["display_name"]
    assert plan.bank_source == role_meta["bank_file"]

    main_questions = plan.main_questions
    assert len(main_questions) == n_target, f"Role {role_meta['id']}: expected {n_target} questions, got {len(main_questions)}"

    # Check for no duplicate questions
    q_texts = [q.text for q in main_questions]
    assert len(q_texts) == len(set(q_texts)), f"Role {role_meta['id']} N={n_target} returned duplicate questions!"

    # Validate length and ideal points
    for q in main_questions:
        word_count = len(q.text.split())
        assert 8 <= word_count <= 40, f"Question length {word_count} outside 8-40 words: {q.text}"
        assert len(q.ideal_points) >= 3

@pytest.mark.parametrize("role_meta", NEW_ROLES)
def test_report_footer_shows_draft_bank_note_for_new_roles(role_meta):
    """TASK 2 & TESTS: Report footer shows the draft-bank note for each new role."""
    report = EvaluationReport(
        session_id=f"test_{role_meta['id']}_draft",
        role=role_meta["display_name"],
        level="1-3 years",
        language="English",
        headline_score_100=80.0,
        band="MID",
        scores=ScoreBreakdown(
            relevance=8.0,
            depth_and_evidence=8.0,
            structure_and_clarity=8.0,
            professionalism=8.0
        ),
        scores_10={"relevance": 8.0, "depth_and_evidence": 8.0, "structure_and_clarity": 8.0, "professionalism": 8.0},
        coverage_summary="All planned questions addressed.",
        scored_turns_count=6,
        answered_count=6,
        total_planned_questions=6,
        answered_average_10=8.0,
        calculation_explanation="Average across 6 answered questions.",
        turns_summary=[],
        strengths=["Clear domain understanding"],
        improvements=["Continue practical problem solving"],
        language_coaching=[]
    )

    md = format_session_markdown(
        session_id=f"test_{role_meta['id']}_draft",
        role=role_meta["display_name"],
        level="1-3 years",
        language="English",
        report=report,
        turns_summary=[]
    )

    expected_note = "*Note: This interview used a draft question bank (beta) that has not yet undergone human review.*"
    assert expected_note in md, f"Draft note missing from report for {role_meta['id']}:\n{md}"
    assert f"**Question Bank Source:** `{role_meta['bank_file']}`" in md

def test_unknown_role_rejection():
    """TESTS: Unknown role still returns 400 and raises ValueError."""
    assert resolve_role("Cybersecurity Quantum Hacker") is None
    with pytest.raises(ValueError, match="Unknown role 'Cybersecurity Quantum Hacker'"):
        get_role_or_raise("Cybersecurity Quantum Hacker")

    res_unknown = client.post("/api/session/start", json={
        "role": "Cybersecurity Quantum Hacker",
        "level": "1-3 years",
        "language": "English",
        "consent": True
    })
    assert res_unknown.status_code == 400
    assert "Unknown role" in res_unknown.text
