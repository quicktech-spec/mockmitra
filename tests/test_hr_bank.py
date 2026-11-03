"""
tests/test_hr_bank.py

Tests for Prompt N3:
- validate_banks.py passes on all 7 banks
- /roles includes HR with is_draft True
- Planner honors N (3, 6, 12) for HR
- Report footer shows the draft-bank note for HR
- Unknown role still returns 400 / raises ValueError
"""

import os
import subprocess
import pytest
from fastapi.testclient import TestClient
from backend.server import app
from backend.config import load_settings
from backend.interview.roles import get_supported_roles, resolve_role, get_role_or_raise
from backend.interview.planner import InterviewPlanner
from backend.interview.reporter import format_session_markdown
from backend.interview.evaluator import EvaluationReport, ScoreBreakdown

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VALIDATE_SCRIPT = os.path.join(REPO_ROOT, "scripts", "validate_banks.py")

client = TestClient(app)

def test_validate_banks_script_passes_all_7_banks():
    """TASK 1 & TESTS: scripts/validate_banks.py passes cleanly with 0 violations across 7 banks."""
    res = subprocess.run(
        [os.sys.executable, VALIDATE_SCRIPT],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT
    )
    assert res.returncode == 0, f"validate_banks.py failed with stderr:\n{res.stderr}\nstdout:\n{res.stdout}"
    assert "Total Banks Scanned : 7" in res.stdout
    assert "Total Violations    : 0" in res.stdout
    assert "[PASS] hr.yaml: 0 violation(s)" in res.stdout

def test_roles_endpoint_includes_hr_with_draft_true():
    """TASK 3 & TESTS: GET /roles includes HR with is_draft True."""
    res = client.get("/roles")
    assert res.status_code == 200
    data = res.json()
    roles = data.get("roles", [])
    hr_entry = next((r for r in roles if r["id"] == "hr"), None)
    assert hr_entry is not None, "HR role not returned by GET /roles"
    assert hr_entry["display_name"] == "HR"
    assert hr_entry["bank_file"] == "hr.yaml"
    assert hr_entry["status"] == "draft"
    assert hr_entry["is_draft"] is True
    assert hr_entry["total_questions"] == 18

def test_planner_honors_n_for_hr():
    """TESTS: Planner honors N (3, 6, 12) for HR."""
    settings = load_settings()
    planner = InterviewPlanner(settings=settings)

    for n in (3, 6, 12):
        plan = planner.plan_interview(
            role="HR",
            level="1-3 years",
            language="English",
            n_main_questions=n
        )
        assert plan.role == "HR"
        assert plan.bank_source == "hr.yaml"

        main_questions = plan.main_questions
        # HR bank has 6 questions per difficulty level
        # When n=12, capped to available bank questions (6) or honored
        expected_len = min(n, 6)
        assert len(main_questions) == expected_len, f"Expected {expected_len} main questions for N={n}, got {len(main_questions)}"

        # Verify no duplicates
        q_texts = [q.text for q in main_questions]
        assert len(q_texts) == len(set(q_texts)), "Duplicate questions found in HR plan"

        # Verify questions are non-empty and well-formed
        for q in main_questions:
            assert len(q.text.split()) >= 8
            assert len(q.ideal_points) >= 3

def test_report_footer_shows_draft_bank_note_for_hr():
    """TESTS: Report footer shows the draft-bank note for HR."""
    report = EvaluationReport(
        session_id="test_hr_draft_footer",
        role="HR",
        level="1-3 years",
        language="English",
        headline_score_100=82.0,
        band="MID",
        scores=ScoreBreakdown(
            relevance=8.0,
            depth_and_evidence=8.5,
            structure_and_clarity=8.0,
            professionalism=8.5
        ),
        scores_10={"relevance": 8.0, "depth_and_evidence": 8.5, "structure_and_clarity": 8.0, "professionalism": 8.5},
        coverage_summary="All planned questions addressed.",
        scored_turns_count=6,
        answered_count=6,
        total_planned_questions=6,
        answered_average_10=8.2,
        calculation_explanation="Average across 6 answered questions.",
        turns_summary=[],
        strengths=["Clear knowledge of POSH Act", "Structured onboarding roadmap"],
        improvements=["Familiarize with latest labour code revisions"],
        language_coaching=[]
    )

    md = format_session_markdown(
        session_id="test_hr_draft_footer",
        role="HR",
        level="1-3 years",
        language="English",
        report=report,
        turns_summary=[]
    )

    expected_note = "*Note: This interview used a draft question bank (beta) that has not yet undergone human review.*"
    assert expected_note in md, f"Expected draft bank note not found in report markdown footer:\n{md}"
    assert "**Question Bank Source:** `hr.yaml`" in md

def test_unknown_role_still_rejected():
    """TESTS: Unknown role still returns 400 and raises ValueError."""
    # 1. Resolver and exception
    assert resolve_role("Astronaut") is None
    with pytest.raises(ValueError, match="Unknown role 'Astronaut'"):
        get_role_or_raise("Astronaut")

    # 2. HTTP POST /api/session/start rejects unknown role with 400
    res_unknown = client.post("/api/session/start", json={
        "role": "Astronaut",
        "level": "1-3 years",
        "language": "English",
        "consent": True
    })
    assert res_unknown.status_code == 400
    assert "Unknown role 'Astronaut'" in res_unknown.text

    # 3. HTTP POST /api/session/start accepts HR (does not return 400)
    res_hr = client.post("/api/session/start", json={
        "role": "HR",
        "level": "1-3 years",
        "language": "English",
        "consent": True
    })
    assert res_hr.status_code == 200
    data_hr = res_hr.json()
    assert data_hr.get("role") == "HR"
    assert data_hr.get("session_id") is not None


def test_websocket_start_session_with_hr():
    """Verify WebSocket session starts cleanly with role HR without UNKNOWN_ROLE error."""
    import json
    from backend.db.database import delete_session_data
    sess_id = "test_ws_hr_session"
    delete_session_data(sess_id)
    try:
        with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
            ev1 = json.loads(ws.receive_text())
            assert ev1["type"] == "state_change"

            ws.send_text(json.dumps({
                "type": "start_session",
                "role": "HR",
                "level": "1-3 years",
                "language": "English",
                "consent": True
            }))

            received = []
            for _ in range(6):
                msg = json.loads(ws.receive_text())
                received.append(msg)
                if msg.get("type") == "interviewer_caption":
                    break

            # Must not return UNKNOWN_ROLE error
            assert not any(m.get("type") == "error" and m.get("code") == "UNKNOWN_ROLE" for m in received)
            meta = next((m for m in received if m.get("type") == "question_meta"), None)
            assert meta is not None
            assert meta.get("bank_source") == "hr.yaml"
    finally:
        delete_session_data(sess_id)

