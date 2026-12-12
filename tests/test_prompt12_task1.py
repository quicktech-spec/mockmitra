import pytest
from backend.config import load_settings
from backend.interview.roles import get_supported_roles, resolve_role, get_role_or_raise
from backend.interview.planner import InterviewPlanner, InterviewPlan
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import _finalize_evaluation_report, EvaluationReport, ScoreBreakdown

def test_roles_registry_and_aliases():
    """Verifies that all roles in /roles exist and aliases resolve correctly."""
    roles = get_supported_roles()
    assert len(roles) == 16
    role_ids = {r["id"] for r in roles}
    assert role_ids == {
        "software_developer", "sales_executive", "customer_support",
        "bank_po", "staff_nurse", "teacher", "hr",
        "accountant", "data_analyst", "marketing_executive", "fresher_behavioural",
        "business_analyst", "digital_marketing", "financial_analyst",
        "full_stack_developer", "operations_manager"
    }

    # Alias "Sales" maps to sales_executive.yaml
    resolved_sales = resolve_role("Sales")
    assert resolved_sales is not None
    assert resolved_sales.bank_file == "sales_executive.yaml"
    assert resolved_sales.display_name == "Sales Executive"

    # Alias "support" maps to customer_support.yaml
    resolved_support = resolve_role("support")
    assert resolved_support is not None
    assert resolved_support.bank_file == "customer_support.yaml"

    # HR role maps to hr.yaml
    resolved_hr = resolve_role("HR")
    assert resolved_hr is not None
    assert resolved_hr.bank_file == "hr.yaml"
    assert resolved_hr.is_draft is True

    # Unknown role is rejected
    assert resolve_role("Astronaut") is None
    assert resolve_role("Delivery Manager") is None
    with pytest.raises(ValueError, match="Unknown role 'Delivery Manager'"):
        get_role_or_raise("Delivery Manager")

def test_plan_interview_honors_n_for_all_roles():
    """For every role in /roles, N = 3, 4, 5: exactly N main questions, all from bank, no duplicates."""
    settings = load_settings()
    planner = InterviewPlanner(settings=settings)
    roles = get_supported_roles()

    for role_entry in roles:
        role_name = role_entry["display_name"]
        bank_file = role_entry["bank_file"]

        for n in [3, 4, 5]:
            plan = planner.plan_interview(
                role=role_name,
                level="1-3 years",
                n_main_questions=n,
                session_id=f"test_plan_{role_entry['id']}_{n}"
            )
            assert isinstance(plan, InterviewPlan)
            assert plan.bank_source == bank_file
            
            # Exactly N main questions
            main_qs = plan.main_questions
            assert len(main_qs) == n, f"Role {role_name} requested N={n}, got {len(main_qs)}"
            
            # No duplicates
            q_texts = [q.text for q in main_qs]
            assert len(set(q_texts)) == n, f"Duplicates found in role {role_name} for N={n}: {q_texts}"

            # 1 warm-up and 1 closing
            assert plan.questions[0].category == "warm_up"
            assert plan.questions[-1].category == "closing"
            assert len(plan.questions) == n + 2

def test_unknown_role_rejected_in_plan_interview():
    """Unknown role is rejected with a clear error; never silently uses generic template."""
    settings = load_settings()
    planner = InterviewPlanner(settings=settings)
    with pytest.raises(ValueError, match="Unknown role 'Astronaut'"):
        planner.plan_interview(role="Astronaut", level="1-3 years")

    with pytest.raises(ValueError, match="Unknown role 'Product Manager'"):
        planner.plan_interview(role="Product Manager", level="1-3 years")

def test_engine_honors_n_and_maps_aliases():
    """InterviewEngine maps alias 'Sales' to sales_executive.yaml and honors N."""
    settings = load_settings()
    engine = InterviewEngine(
        session_id="test_engine_sales",
        role="Sales",
        level="1-3 years",
        total_main_questions=4,
        settings=settings
    )
    assert engine.bank_source == "sales_executive.yaml"
    assert len(engine.main_questions) == 4
    assert len(set(engine.main_questions)) == 4

def test_report_headline_for_4_planned_2_answered():
    """Report headline for 4 planned, 2 answered with scores 5.0 and 0.0 is 12.5/100 (not 16.7)."""
    turns_summary = [
        {
            "turn_order": 1,
            "question_number": 1,
            "question_text": "Q1",
            "answer": "Answer 1",
            "score_10": 5.0,
            "status": "Scored",
            "dimensions": {"relevance": 5.0, "depth_and_evidence": 5.0, "structure_and_clarity": 5.0, "professionalism": 5.0}
        },
        {
            "turn_order": 2,
            "question_number": 2,
            "question_text": "Q2",
            "answer": "Answer 2",
            "score_10": 0.0,
            "status": "Scored",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 3,
            "question_number": 3,
            "question_text": "Q3",
            "answer": "",
            "score_10": 0.0,
            "status": "Not answered",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        },
        {
            "turn_order": 4,
            "question_number": 4,
            "question_text": "Q4",
            "answer": "",
            "score_10": 0.0,
            "status": "Not asked",
            "dimensions": {"relevance": 0.0, "depth_and_evidence": 0.0, "structure_and_clarity": 0.0, "professionalism": 0.0}
        }
    ]

    report = EvaluationReport(
        scores=ScoreBreakdown(overall=0.0),
        status="completed"
    )

    final_report = _finalize_evaluation_report(
        report=report,
        turns_summary=turns_summary,
        role="Sales Executive",
        scored_turns_count=2
    )

    # Denominator must strictly be 4 planned main questions (40.0):
    # Overall = (5.0 + 0.0 + 0.0 + 0.0) / (4 * 10) * 100 = 12.5 / 100
    assert final_report.total_planned_questions == 4
    assert final_report.scores.overall == 12.5
    assert final_report.scores.overall != 16.7
