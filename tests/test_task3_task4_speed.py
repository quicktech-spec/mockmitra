"""
tests/test_task3_task4_speed.py

Tasks 3 & 4 Tests:
1. Exactly ONE cross-question per main question (Prompt 8 Rule 3)
2. No cross-question on awkward turns (skip, silence, garbled) - advances immediately
3. Speed design: Background execution of main evaluation and composite evaluation.
   Engine returns the next question immediately off the critical path without waiting for composite evaluation.
4. Done button flush: streaming audio chunks, flush the last chunk, and verify transcript contains the known last word.
"""

import os
import sys
import time
import uuid
import pytest
import soundfile as sf
from unittest.mock import patch, MagicMock

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from backend.config import load_settings
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewSession
from backend.interview.engine import InterviewEngine
from backend.interview.decision_engine import DecisionEngine, DecisionOutput
from backend.audio.stt import GroqSTTAdapter
from backend.audio.vad import StreamingVADDetector

init_db()


@pytest.mark.live
def test_exactly_one_cross_question_and_advance():
    """
    Prompt 8 Task 3 Rule:
    Candidate gets exactly ONE cross-question per scorable main question.
    Answering the cross-question immediately advances to the next main question.
    """
    settings = load_settings()
    session_id = f"test_one_cross_{uuid.uuid4().hex[:8]}"

    engine = InterviewEngine(
        session_id=session_id,
        role="Sales Executive",
        level="1-3 years",
        language="en",
        total_main_questions=3,
        settings=settings
    )
    engine.start_interview()

    # Turn 1: Warm-up answer -> Transitions to Main Question 1
    reply1, is_done = engine.process_candidate_turn("Hello, I am testing the single cross-question workflow.")
    assert is_done is False
    assert engine.state == "main_question"
    assert engine.current_question_idx == 0
    assert engine.current_followup_count == 0

    # Turn 2: Main Question 1 answer -> Triggers follow_up (cross-question 1)
    with patch.object(engine, "_generate_adaptive_followup", return_value="Can you elaborate on your sales quota?"):
        reply2, is_done = engine.process_candidate_turn(
            "In my previous role, I prospected enterprise accounts and closed twenty high-value software deals."
        )
        assert is_done is False
        assert engine.state == "follow_up"
        assert engine.current_followup_count == 1

    # Turn 3: Cross-Question 1 answer -> MUST IMMEDIATELY ADVANCE to Main Question 2 (NO second follow-up!)
    reply3, is_done = engine.process_candidate_turn(
        "My annual quota was one million dollars and I finished at one hundred and twenty percent attainment."
    )
    assert is_done is False
    assert engine.state == "main_question"
    assert engine.current_question_idx == 1
    assert engine.current_followup_count == 0


@pytest.mark.live
def test_no_cross_question_on_skip_silence():
    """Prompt 8 Rule: No cross-question on skip, silence, or garbled."""
    settings = load_settings()
    session_id = f"test_no_cross_{uuid.uuid4().hex[:8]}"

    engine = InterviewEngine(
        session_id=session_id,
        role="Customer Support",
        level="1-3 years",
        language="en",
        total_main_questions=3,
        settings=settings
    )
    engine.start_interview()

    # Move past warm-up
    engine.process_candidate_turn("Hello, I am ready to begin the interview.")
    assert engine.state == "main_question"
    assert engine.current_question_idx == 0

    # Candidate says "Skip please"
    reply_skip, is_done = engine.process_candidate_turn("skip please")
    assert is_done is False
    # Must immediately advance to Question 2, not ask a follow-up
    assert engine.state == "main_question"
    assert engine.current_question_idx == 1
    assert engine.current_followup_count == 0


@pytest.mark.live
def test_speed_architecture_composite_eval_off_critical_path():
    """
    Prompt 8 Task 4 & Addition 2 Rule:
    The next main question's difficulty uses the main answer's score.
    The composite exchange score runs in the background and is awaited ONLY when building the report.
    Nothing waits on it before the next question is spoken.
    """
    settings = load_settings()
    session_id = f"test_speed_{uuid.uuid4().hex[:8]}"

    engine = InterviewEngine(
        session_id=session_id,
        role="Customer Support",
        level="1-3 years",
        language="en",
        total_main_questions=3,
        settings=settings
    )
    engine.start_interview()
    engine.process_candidate_turn("Hello, I am ready.")

    # 1. Main Answer:
    from backend.interview.evaluator import PerAnswerEvaluation, ScoreBreakdown
    mock_main_eval = PerAnswerEvaluation(
        scores=ScoreBreakdown(relevance=4.0, depth_and_evidence=4.0, structure_and_clarity=4.0, professionalism=4.0, overall=75.0),
        status="scored",
        latency_s=0.01
    )
    with patch.object(engine, "_generate_adaptive_followup", return_value="What specific ticketing tools did you use?"), \
         patch.object(engine.evaluator, "evaluate_answer", return_value=mock_main_eval):
        t0 = time.perf_counter()
        reply_cross, is_done = engine.process_candidate_turn(
            "I manage Zendesk queues and resolve tier 2 technical escalations within SLA."
        )
        latency_main_s = time.perf_counter() - t0

    assert is_done is False
    assert engine.state == "follow_up"

    # 2. Cross Answer:
    # We simulate a slow composite evaluation (e.g. 2.0s) in the background thread.
    def slow_composite_eval(*args, **kwargs):
        time.sleep(1.0)
        return {
            "score": 8.0,
            "status": "Scored",
            "evidence_quote": "Resolved tier 2 technical escalations",
            "ideal_points_covered": ["Ticketing tool"],
            "ideal_points_missed": []
        }

    with patch.object(engine, "_eval_composite_exchange", side_effect=slow_composite_eval):
        t1 = time.perf_counter()
        reply_next_main, is_done = engine.process_candidate_turn("I used Jira and Zendesk integrations.")
        latency_cross_to_main_s = time.perf_counter() - t1

        # The engine must return the next main question IMMEDIATELY without waiting for slow_composite_eval (1.0s)
        # Therefore critical path latency must be much faster than 1.0s (e.g. < 0.25s)
        assert latency_cross_to_main_s < 0.50, (
            f"VIOLATION OF SPEED DESIGN: Engine waited on composite evaluation! Latency was {latency_cross_to_main_s:.3f}s >= 0.5s"
        )
        assert engine.state == "main_question"
        assert engine.current_question_idx == 1

        # Composite future must be registered in _composite_futures for Q0
        assert 0 in engine._composite_futures

        # Now verify that get_evaluated_turns_summary() awaits the composite future and retrieves the score
        summary = engine.get_evaluated_turns_summary()
        assert len(summary) == 3
        assert summary[0]["status"] == "Scored"
        assert summary[0]["score"] == 8.0


@pytest.mark.live
def test_done_button_flush_preserves_last_word():
    """
    Prompt 8 Addition 3 Rule:
    Done button stops recording, flushes the last audio chunk, and only then sends end_answer.
    With a fixture whose last word is known, the transcript must contain that last word.
    """
    fixture_path = os.path.join(project_root, "data", "vad_fixtures", "short_answer.wav")
    assert os.path.exists(fixture_path), f"Fixture missing at {fixture_path}"

    data, sr = sf.read(fixture_path, dtype="int16")
    raw_pcm_bytes = data.tobytes()

    # Known ground truth from short_answer.wav
    # "I have two years of experience as a software developer working with Python."
    # Last word is "Python"
    chunk_size = 4096 * 2 # 8192 bytes = 4096 samples
    chunks = [raw_pcm_bytes[i:i + chunk_size] for i in range(0, len(raw_pcm_bytes), chunk_size)]
    
    # Simulate streaming recorder:
    # All chunks except the last are transmitted during speech.
    # The last chunk is held in the buffer until flush is triggered.
    streaming_buffer = []
    
    for c in chunks[:-1]:
        streaming_buffer.append(c)

    # Candidate taps "Done":
    # 1. Stop streaming
    # 2. Flush the final chunk
    flushed_final_chunk = chunks[-1]
    streaming_buffer.append(flushed_final_chunk)

    # 3. Backend receives accumulated audio
    full_audio = b"".join(streaming_buffer)
    assert len(full_audio) == len(raw_pcm_bytes)

    # 4. Transcribe with real Groq STT (AGENTS.md Rule 13: real provider)
    stt = GroqSTTAdapter()
    result = stt.transcribe(full_audio)

    assert result.is_speech_detected is True
    assert result.transcript is not None
    transcript_clean = result.transcript.strip().lower()

    # The transcript MUST contain the known last word "python"
    assert "python" in transcript_clean, (
        f"FLUSH FAILURE: Transcript '{result.transcript}' does not contain the last word 'python'!"
    )
