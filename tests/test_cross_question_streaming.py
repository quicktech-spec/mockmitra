import time
import pytest
from unittest.mock import MagicMock
from backend.interview.engine import InterviewEngine, DecisionOutput
from backend.config import load_settings

def test_streaming_cross_question_records_real_timestamps():
    settings = load_settings()
    engine = InterviewEngine(session_id="test_sess_stream", role="Customer Support", level="1-3 years", settings=settings)

    # Mock llm_client.generate_stream to yield tokens with realistic delays
    def fake_stream(messages, temperature=0.3, max_tokens=45):
        tokens = ["How ", "did ", "you ", "handle ", "the ", "escalation, ", "and ", "what ", "was ", "the ", "outcome?"]
        for t in tokens:
            time.sleep(0.01) # 10ms per token
            yield t

    engine.llm_client.generate_stream = fake_stream
    engine.last_interviewer_question = "How do you handle difficult customer escalations?"

    fu = engine._generate_adaptive_followup(
        candidate_input="I listened actively and checked logs to resolve the issue.",
        decision=DecisionOutput(
            score_10=5.0, score_100=50.0, band="MID", action="push_deeper",
            current_difficulty=2, followup_count=1, should_followup=True, reason="Push deeper"
        )
    )

    # Check generated question
    assert "escalation" in fu.lower()
    # Check no ack phrase prefix
    assert not fu.startswith(("Got it", "Okay", "Alright", "Understood", "Noted"))

    # Check real timestamps recorded on engine
    timings = engine.last_llm_timings
    assert timings is not None
    assert timings["t_llm_request_sent"] is not None
    assert timings["t_llm_first_token"] is not None
    assert timings["t_first_clause_ready"] is not None
    assert timings["t_llm_done"] is not None

    # Check strict ordering
    assert timings["t_llm_request_sent"] <= timings["t_llm_first_token"]
    assert timings["t_llm_first_token"] <= timings["t_first_clause_ready"]
    assert timings["t_first_clause_ready"] <= timings["t_llm_done"]

def test_planned_turn_has_null_llm_timestamps():
    settings = load_settings()
    engine = InterviewEngine(session_id="test_sess_planned", role="Customer Support", level="1-3 years", settings=settings)
    engine.main_questions = ["Planned Q1", "Planned Q2"]
    engine.state = "warm_up"

    # Advancing from warm-up to Q1 (planned turn)
    reply, is_done = engine.process_candidate_turn("I am a customer support lead with 3 years experience.")
    
    # On planned turns, last_llm_timings is None
    assert engine.last_llm_timings is None
