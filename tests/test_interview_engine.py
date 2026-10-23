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
