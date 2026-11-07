import pytest
from unittest.mock import patch, MagicMock
from backend.config import Settings
from backend.interview.engine import InterviewEngine

@pytest.fixture
def mock_settings():
    return Settings(
        groq_api_key="mock-key-dummy",
        live_chat_model="qwen/qwen3.8-27b"
    )

def test_warm_up_and_question_flow(mock_settings):
    engine = InterviewEngine(
        session_id="test-session-1",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )

    # 1. Warm-up
    warmup_q = engine.start_interview()
    assert "introduce yourself" in warmup_q.lower()
    assert engine.state == "warm_up"

    # 2. Answer warm-up -> Moves to Question 1
    reply1, finished = engine.process_candidate_turn("Hello, my name is Rahul and I am passionate about sales.")
    assert finished is False
    assert engine.state == "main_question"
    assert engine.current_question_idx == 0

    # 3. Answer Question 1 Main -> Triggers exactly ONE cross-question
    reply2, finished = engine.process_candidate_turn(
        "I worked on pitching products during college festivals, giving a concrete example of selling 50 tickets in 2 days."
    )
    assert finished is False
    assert engine.state == "follow_up"
    assert engine.current_followup_count == 1

    # 4. Answer Question 1 Cross-Question -> Immediately advances to Question 2
    reply2_cross, finished = engine.process_candidate_turn(
        "I focused on understanding the buyer objections and offering tailored discounts."
    )
    assert finished is False
    assert engine.state == "main_question"
    assert engine.current_question_idx == 1
    assert engine.current_followup_count == 0

    # 5. Answer Question 2 Main -> Triggers exactly ONE cross-question
    reply3, finished = engine.process_candidate_turn(
        "For rejection, I always listen carefully to customer objections, for example when a client said no to pricing."
    )
    assert finished is False
    assert engine.state == "follow_up"
    assert engine.current_followup_count == 1

    # 6. Answer Question 2 Cross-Question -> Moves to Closing / Completed
    reply3_cross, finished = engine.process_candidate_turn(
        "I restructured the payment schedule into quarterly milestones which they accepted."
    )
    assert finished is True
    assert engine.state == "completed"
    assert "concludes" in reply3_cross.lower() or "best of luck" in reply3_cross.lower()

def test_followup_limit_exactly_one(mock_settings):
    """Prompt 8 Rule: Exactly ONE cross-question per main question, then advance to next question."""
    engine = InterviewEngine(
        session_id="test-session-2",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )
    engine.start_interview()
    # Move to Q1
    engine.process_candidate_turn("I am Rahul.")

    with patch.object(engine, "_generate_llm_response", return_value="Can you give me an example?"):
        # Main Answer -> Follow-up 1 (cross-question)
        reply_fu1, fin = engine.process_candidate_turn("I pitch well.")
        assert fin is False
        assert engine.state == "follow_up"
        assert engine.current_followup_count == 1

        # Follow-up Answer -> Exactly 1 reached! Must immediately advance to next main question (NO 2nd follow-up)
        reply_adv, fin = engine.process_candidate_turn("I just explain features.")
        assert fin is False
        assert engine.state == "main_question"
        assert engine.current_question_idx == 1
        assert engine.current_followup_count == 0

def test_repeat_handling(mock_settings):
    engine = InterviewEngine(
        session_id="test-session-3",
        role="Software Developer",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )
    q0 = engine.start_interview()

    reply, fin = engine.process_candidate_turn("Could you please repeat the question?")
    assert fin is False
    assert "The question is:" in reply
    assert q0 in reply
    assert engine.state == "warm_up"

def test_skip_handling(mock_settings):
    engine = InterviewEngine(
        session_id="test-session-4",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )
    engine.start_interview()
    # Move to Q1
    engine.process_candidate_turn("I am Rahul.")
    assert engine.current_question_idx == 0

    # Skip Q1 -> Advances to Q2
    reply, fin = engine.process_candidate_turn("I want to skip this question.")
    assert fin is False
    assert engine.current_question_idx == 1
    assert "moving to the next question" in reply.lower()

def test_silence_handling_ask_once_then_advance(mock_settings):
    engine = InterviewEngine(
        session_id="test-session-5",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )
    engine.start_interview()
    engine.process_candidate_turn("I am Rahul.")

    # Silence 1 -> asks once to repeat
    reply1, fin = engine.process_candidate_turn("")
    assert fin is False
    assert "didn't catch that" in reply1.lower()
    assert engine.silence_count == 1
    assert engine.current_question_idx == 0

    # Silence 2 (consecutive) -> advances
    reply2, fin = engine.process_candidate_turn("[No speech detected]")
    assert fin is False
    assert "moving on" in reply2.lower()
    assert engine.current_question_idx == 1
    assert engine.silence_count == 0

def test_empty_q1_advances_to_q2_and_completes_all_4(mock_settings):
    """
    Bug 4: Empty or silent answers must NEVER abort the interview early.
    Simulate a 4-question session where candidate provides empty/silence answers to all turns.
    Verify engine advances through Q1, Q2, Q3, Q4 and finishes normally with report having all 4 questions.
    """
    engine = InterviewEngine(
        session_id="test-session-bug4",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=4,
        settings=mock_settings
    )
    engine.start_interview()
    # Warmup answer
    reply, fin = engine.process_candidate_turn("I am candidate.")
    assert fin is False
    assert engine.state == "main_question"
    assert engine.current_question_idx == 0

    # For each of the 4 main questions, candidate stays silent twice
    for q_expected in range(4):
        assert engine.current_question_idx == q_expected
        assert engine.state == "main_question"
        # Silence 1: ask to repeat
        r1, fin1 = engine.process_candidate_turn("")
        assert fin1 is False
        assert engine.silence_count == 1
        # Silence 2: advance
        r2, fin2 = engine.process_candidate_turn("[No speech detected]")
        if q_expected < 3:
            assert fin2 is False
            assert engine.current_question_idx == q_expected + 1
        else:
            # Reached end of interview after Q4
            assert fin2 is True
            assert engine.state == "completed"

    summary = engine.get_evaluated_turns_summary()
    assert len(summary) == 4
    for idx, row in enumerate(summary, start=1):
        assert row["question_number"] == idx
        assert row["status"] == "Not answered"
        assert row["score_10"] == 0.0

    # Ensure no unasked questions (never an early exit)
    assert not any(str(r.get("status", "")).lower() == "not asked" for r in summary)

def test_cross_questions_recorded_in_summary_and_report(mock_settings):
    """
    Bug 5: Cross-questions and candidate responses must be persisted in turns_summary and markdown report.
    """
    from backend.interview.evaluator import EvaluationReport, ScoreBreakdown
    from backend.interview.reporter import format_session_markdown

    engine = InterviewEngine(
        session_id="test-session-bug5",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )
    engine.start_interview()
    # Warmup -> Q1
    engine.process_candidate_turn("Hello, I am ready for the interview.")

    # Q1 Main Answer
    reply_fu, fin = engine.process_candidate_turn("I increased client conversions by 25% through structured discovery calls.")
    assert fin is False
    assert engine.state == "follow_up"
    assert engine.last_cross_question != ""
    q1_cross_text = engine.last_cross_question

    # Q1 Cross Answer
    reply_q2, fin = engine.process_candidate_turn("I mapped customer pain points into a matrix and aligned features to ROI.")
    assert fin is False
    assert engine.state == "main_question"
    assert engine.current_question_idx == 1

    # Q2 Main Answer
    reply_fu2, fin = engine.process_candidate_turn("I manage objections by validating customer concerns before providing pricing justification.")
    assert fin is False
    assert engine.state == "follow_up"
    assert engine.last_cross_question != ""
    q2_cross_text = engine.last_cross_question

    # Q2 Cross Answer - Candidate stays silent (consecutive silences to advance)
    engine.process_candidate_turn("")
    reply_done, fin = engine.process_candidate_turn("[No speech detected]")
    assert fin is True
    assert engine.state == "completed"

    summary = engine.get_evaluated_turns_summary()
    assert len(summary) == 2

    # Q1: Cross-question was asked and answered
    assert summary[0]["cross_question"] is not None
    assert summary[0]["cross_answer"] == "I mapped customer pain points into a matrix and aligned features to ROI."
    assert summary[0]["cross_question_status"] == "Answered"

    # Q2: Cross-question was asked but candidate gave no answer
    assert summary[1]["cross_question"] is not None
    assert summary[1]["cross_answer"] == "Cross-question asked — not answered"

    # Verify Markdown report formatting
    mock_rep = EvaluationReport(
        scores=ScoreBreakdown(overall=70.0),
        status="completed",
        strengths=["Clear discovery process."],
        improvements=["Provide more metrics."],
        weakest_question="",
        candidate_original_answer="",
        rewritten_better_answer="",
        turns_summary=summary
    )
    md = format_session_markdown("sess_test_bug5", "Sales Executive", "1-3 years", "English", mock_rep, summary)
    assert "Follow-up / Cross-Question:" in md
    assert "Your Response to Follow-up:" in md
    assert "Cross-question asked — not answered" in md

def test_planner_and_engine_question_randomness(mock_settings):
    """
    Bug 3: Confirm question sequence randomness across repeated runs.
    """
    from backend.interview.planner import InterviewPlanner
    planner = InterviewPlanner()

    seen_plans = set()
    for _ in range(5):
        plan = planner.plan_interview(
            role="Sales Executive",
            level="1-3 years",
            language="English",
            n_main_questions=4
        )
        q_texts = tuple(q.text for q in plan.questions[1:-1])
        seen_plans.add(q_texts)

    # Across 5 runs of an 8-question pool, there should be multiple distinct question plans
    assert len(seen_plans) >= 2, f"Expected at least 2 distinct question sequences, got {len(seen_plans)}"



def test_cross_question_grace_period_configured(mock_settings):
    """Confirm cross_question_grace_s is present on Settings and InterviewEngine."""
    assert mock_settings.cross_question_grace_s == 5.0
    engine = InterviewEngine(
        session_id="test-session-cross-grace",
        role="Sales Executive",
        level="fresher",
        language="en",
        total_main_questions=2,
        settings=mock_settings
    )
    assert engine.cross_question_grace_s == 5.0
