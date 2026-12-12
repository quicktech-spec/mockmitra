"""
tests/test_new_role_banks.py

Tests for registering the 5 new role banks:
business_analyst, digital_marketing, financial_analyst,
full_stack_developer, operations_manager.
"""

import os
import glob
import logging
import pytest
from fastapi.testclient import TestClient

from backend.server import app
from backend.config import load_settings
from backend.interview.roles import (
    CANONICAL_ALIASES,
    reload_role_registry,
    get_supported_roles,
    resolve_role,
)
from backend.interview.planner import InterviewPlanner
from backend.interview.reporter import format_session_markdown
from backend.interview.evaluator import EvaluationReport, ScoreBreakdown

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUESTIONS_DIR = os.path.join(REPO_ROOT, "data", "questions")
NEW_ROLE_IDS = [
    "business_analyst",
    "digital_marketing",
    "financial_analyst",
    "full_stack_developer",
    "operations_manager",
]
client = TestClient(app)


def test_all_16_yamls_and_roles_match_bijectively():
    reload_role_registry()
    yaml_ids = {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(QUESTIONS_DIR, "*.yaml"))}
    roles = get_supported_roles()
    reg_ids = {r["id"] for r in roles}
    assert len(yaml_ids) == 16
    assert yaml_ids == reg_ids


def test_no_alias_collisions():
    seen = {}
    for role_id, aliases in CANONICAL_ALIASES.items():
        for a in aliases:
            key = a.strip().lower()
            assert key not in seen, f"Alias collision on '{key}': {seen[key]} vs {role_id}"
            seen[key] = role_id


def test_roles_endpoint_flags_new_and_draft_roles():
    reload_role_registry()
    res = client.get("/roles")
    assert res.status_code == 200
    roles = res.json()["roles"]
    assert len(roles) == 16
    by_id = {r["id"]: r for r in roles}
    for rid in NEW_ROLE_IDS + ["hr", "staff_nurse", "marketing_executive", "teacher"]:
        assert by_id[rid]["is_draft"] is True
        assert by_id[rid]["status"] == "draft"
    for rid in NEW_ROLE_IDS:
        assert by_id[rid]["total_questions"] == 45


@pytest.mark.parametrize("role_id", NEW_ROLE_IDS)
def test_planner_n_values_and_fallback_for_new_roles(role_id, caplog):
    settings = load_settings()
    planner = InterviewPlanner(settings=settings)
    for n in (1, 3, 6, 12, 15):
        plan = planner.plan_interview(role=role_id, level="fresher", language="English", n_main_questions=n)
        assert len(plan.main_questions) == n
        texts = [q.text for q in plan.main_questions]
        assert len(texts) == len(set(texts))

    caplog.clear()
    with caplog.at_level(logging.WARNING):
        plan_16 = planner.plan_interview(role=role_id, level="fresher", language="English", n_main_questions=16)
    assert len(plan_16.main_questions) == 16
    assert any("fewer than requested" in r.message or "filling from nearest level" in r.message for r in caplog.records)


def test_aliases_resolve_and_unknown_role_returns_400():
    reload_role_registry()
    assert resolve_role("BA").id == "business_analyst"
    assert resolve_role("SEO").id == "digital_marketing"
    assert resolve_role("FP&A").id == "financial_analyst"
    assert resolve_role("MERN developer").id == "full_stack_developer"
    assert resolve_role("ops manager").id == "operations_manager"
    res = client.post("/api/session/start", json={"role": "Astronaut", "level": "fresher", "language": "English", "consent": True})
    assert res.status_code == 400


@pytest.mark.parametrize("role_id", NEW_ROLE_IDS)
def test_report_includes_draft_bank_note_for_new_roles(role_id):
    role_info = resolve_role(role_id)
    assert role_info is not None and role_info.is_draft is True
    report = EvaluationReport(
        session_id=f"test-{role_id}",
        role=role_info.display_name,
        level="fresher",
        language="English",
        scores=ScoreBreakdown(relevance=7.0, depth_and_evidence=7.0, structure_and_clarity=7.0, professionalism=7.0),
        overall_score=7.0,
        answered_average_10=7.0,
        strengths=["Clear"],
        improvements=["More detail"],
        coaching_tip="Keep practicing",
        question_summaries=[],
    )
    md = format_session_markdown(
        session_id=f"test-{role_id}",
        role=role_info.display_name,
        level="fresher",
        language="English",
        report=report,
        turns_summary=[],
    )
    assert "draft" in md.lower()
