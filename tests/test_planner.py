import pytest
from backend.interview.planner import (
    PlannedQuestion,
    InterviewPlan,
    detect_vague_role,
    InterviewPlanner
)

def test_planned_question_validation():
    # Valid question
    q = PlannedQuestion(
        text="Can you describe a time you handled a difficult client in sales?",
        category="behavioral_star",
        difficulty=2,
        ideal_points=["Context and situation", "Personal action taken", "Satisfied client outcome"]
    )
    assert q.difficulty == 2
    assert len(q.ideal_points) == 3

    # Invalid category
    with pytest.raises(Exception):
        PlannedQuestion(
            text="Invalid category test question?",
            category="unsupported_category",
            difficulty=1,
            ideal_points=["p1", "p2", "p3"]
        )

    # Invalid difficulty (< 1 or > 3)
    with pytest.raises(Exception):
        PlannedQuestion(
            text="Invalid difficulty test question?",
            category="role_domain",
            difficulty=4,
            ideal_points=["p1", "p2", "p3"]
        )

def test_interview_plan_validation():
    questions = [
        PlannedQuestion(
            text="Welcome to the interview. Please introduce yourself.",
            category="warm_up",
            difficulty=1,
            ideal_points=["intro", "background", "motivation"]
        ),
        PlannedQuestion(
            text="How do you handle pediatric patient triage in the ICU?",
            category="role_domain",
            difficulty=2,
            ideal_points=["triage protocol", "vital checks", "escalation"]
        ),
        PlannedQuestion(
            text="Tell me about a high stress code blue situation you navigated.",
            category="behavioral_star",
            difficulty=3,
            ideal_points=["calm demeanor", "team CPR coordination", "post-code review"]
        ),
        PlannedQuestion(
            text="Thank you. That concludes our interview today.",
            category="closing",
            difficulty=1,
            ideal_points=["closing statement", "questions for team", "follow up"]
        )
    ]

    plan = InterviewPlan(
        role="Staff Nurse",
        level="1-3 years",
        language="English",
        length="5 minutes",
        questions=questions
    )
    assert plan.role == "Staff Nurse"
    assert len(plan.questions) == 4
    assert plan.questions[0].category == "warm_up"
    assert plan.questions[-1].category == "closing"

def test_vague_role_detection():
    # Vague roles
    assert detect_vague_role("job") is True
    assert detect_vague_role("intern") is True
    assert detect_vague_role("staff") is True
    assert detect_vague_role("manager") is True
    assert detect_vague_role("anything") is True
    assert detect_vague_role("ab") is True # too short

    # Specific valid roles
    assert detect_vague_role("Staff Nurse") is False
    assert detect_vague_role("Bank PO") is False
    assert detect_vague_role("Delivery Manager") is False
    assert detect_vague_role("Customer Support Associate") is False
    assert detect_vague_role("Accountant") is False

def test_planner_fallback_mechanism():
    # Test that fallback generates valid InterviewPlan even with invalid model
    planner = InterviewPlanner()
    fallback_plan = planner._build_fallback_plan(
        role="NonExistentRole123",
        level="fresher",
        language="English",
        length="5 minutes",
        is_vague=False,
        vague_notice=None
    )
    assert isinstance(fallback_plan, InterviewPlan)
    assert len(fallback_plan.questions) >= 4
    assert fallback_plan.questions[0].category == "warm_up"
    assert fallback_plan.questions[-1].category == "closing"
