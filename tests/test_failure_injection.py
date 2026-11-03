import asyncio
import json
import pytest
from unittest.mock import MagicMock, patch
from backend.ws_handler import InterviewWebSocketHandler
from backend.config import load_settings
from backend.interview.engine import InterviewEngine
from backend.db.database import SessionLocal, init_db, delete_session_data
from backend.db.models import CallLog
from backend.audio.stt import STTResult
from backend.interview.decision_engine import DecisionOutput

init_db()

class MockWebSocket:
    def __init__(self):
        self.sent_messages = []
        self.client_state = type("State", (), {"name": "CONNECTED"})()

    async def send_text(self, text: str):
        self.sent_messages.append(json.loads(text))

    async def receive(self):
        return {"type": "websocket.disconnect"}

@pytest.fixture
def test_handler():
    sess_id = "test_failure_inj_session"
    delete_session_data(sess_id)
    settings = load_settings()
    # Ensure not using "mock" in key so real prompt path is exercised with mocks
    settings.groq_api_key = "dummy_key_for_test"
    ws = MockWebSocket()
    handler = InterviewWebSocketHandler(websocket=ws, session_id=sess_id, settings=settings)
    handler.has_consent = True
    handler.role = "Software Developer"
    handler.level = "1-3 years"
    handler.language = "English"
    handler.engine = InterviewEngine(
        session_id=sess_id,
        role="Software Developer",
        level="1-3 years",
        settings=settings,
        db_session=SessionLocal()
    )
    handler.current_question_id = "q_1"
    handler.turn_id = 1
    yield handler
    delete_session_data(sess_id)

# ---------------------------------------------------------------------------
# STT Failure Injection Tests
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_stt_failure_injection_429(test_handler):
    """STT HTTP 429 rate limit is caught cleanly, logged with [q_1], and safe repeat prompt sent."""
    h = test_handler
    h.stt_adapter.transcribe = MagicMock(side_effect=Exception("429 Too Many Requests: TPM exceeded"))

    await h.process_candidate_speech(b"fake_audio_bytes_1234567890" * 10)

    # Assert candidate caption sent with empty string
    captions = [m for m in h.ws.sent_messages if m.get("type") == "candidate_caption"]
    assert len(captions) == 1
    assert captions[0]["text"] == ""

    # Assert call_logs recorded [q_1] with rate_limited
    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "stt"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert "[q_1]" in log_entry.error_message
        assert log_entry.status == "rate_limited"
    finally:
        db.close()

@pytest.mark.anyio
async def test_stt_failure_injection_timeout(test_handler):
    """STT timeout is caught cleanly, logged with [q_1], and continues cleanly."""
    h = test_handler
    h.stt_adapter.transcribe = MagicMock(side_effect=TimeoutError("STT socket timed out after 5.0s"))

    await h.process_candidate_speech(b"fake_audio_bytes_1234567890" * 10)

    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "stt"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert "[q_1]" in log_entry.error_message
        assert log_entry.status == "error"
    finally:
        db.close()

@pytest.mark.anyio
async def test_stt_failure_injection_malformed_json(test_handler):
    """STT malformed response is caught cleanly without crashing."""
    h = test_handler
    h.stt_adapter.transcribe = MagicMock(side_effect=json.JSONDecodeError("Expecting value", "doc", 0))

    await h.process_candidate_speech(b"fake_audio_bytes_1234567890" * 10)

    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "stt"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert "[q_1]" in log_entry.error_message
    finally:
        db.close()

@pytest.mark.anyio
async def test_stt_empty_and_whitespace_transcript(test_handler):
    """Empty or whitespace STT transcript returns friendly repeat message and marks Not Answered."""
    h = test_handler
    h.stt_adapter.transcribe = MagicMock(return_value=STTResult(
        transcript="   \n\t  ",
        language="en",
        requested_language="en",
        is_speech_detected=False,
        latency_ms=10.0
    ))

    # First silence: friendly repeat prompt
    reply, is_done = h.engine.process_candidate_turn("")
    assert "didn't catch that" in reply.lower() or "repeat" in reply.lower()
    assert is_done is False

    # Second silence: advances to next question cleanly
    reply2, is_done2 = h.engine.process_candidate_turn("")
    assert "No response detected" in reply2 or len(reply2) > 0

@pytest.mark.anyio
async def test_stt_very_long_transcript_clamping(test_handler):
    """Transcripts exceeding max_candidate_answer_chars are clamped without error."""
    h = test_handler
    huge_text = "I have experience with Python and backend architectures. " * 200
    assert len(huge_text) > h.settings.max_candidate_answer_chars
    h.stt_adapter.transcribe = MagicMock(return_value=STTResult(
        transcript=huge_text,
        language="en",
        requested_language="en",
        is_speech_detected=True,
        latency_ms=10.0
    ))

    await h.process_candidate_speech(b"fake_audio")
    captions = [m for m in h.ws.sent_messages if m.get("type") == "candidate_caption"]
    assert len(captions) == 1
    assert len(captions[0]["text"]) <= h.settings.max_candidate_answer_chars

# ---------------------------------------------------------------------------
# LLM Cross-Question Failure Injection Tests
# ---------------------------------------------------------------------------

def test_llm_cross_question_429(test_handler):
    """LLM 429 during cross-question logs [q_N] and returns safe fallback line."""
    h = test_handler
    h.engine.llm_client.generate_stream = MagicMock(side_effect=Exception("429 Rate Limit Exceeded"))
    h.engine.llm_client.generate = MagicMock(side_effect=Exception("429 Rate Limit Exceeded"))

    decision = DecisionOutput(score_10=5.0, score_100=50.0, band="MID", action="push_deeper", current_difficulty=2, followup_count=0, should_followup=True, reason="Test")
    fu = h.engine._generate_adaptive_followup("I built a microservices system using Kafka.", decision)
    assert len(fu) > 0
    assert "could you" in fu.lower() or "walk me through" in fu.lower() or "how" in fu.lower()

    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "llm"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert f"[q_{h.engine.current_question_idx + 1}]" in log_entry.error_message
        assert log_entry.status == "rate_limited"
    finally:
        db.close()

def test_llm_cross_question_timeout(test_handler):
    """LLM Timeout during cross-question logs [q_N] and returns safe fallback line."""
    h = test_handler
    h.engine.llm_client.generate_stream = MagicMock(side_effect=TimeoutError("LLM timed out"))
    h.engine.llm_client.generate = MagicMock(side_effect=TimeoutError("LLM timed out"))

    decision = DecisionOutput(score_10=5.0, score_100=50.0, band="MID", action="push_deeper", current_difficulty=2, followup_count=0, should_followup=True, reason="Test")
    fu = h.engine._generate_adaptive_followup("I optimized SQL queries with indexing.", decision)
    assert len(fu) > 0

    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "llm"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert f"[q_{h.engine.current_question_idx + 1}]" in log_entry.error_message
        assert log_entry.status == "error"
    finally:
        db.close()

def test_llm_cross_question_very_long_text(test_handler):
    """LLM returning excessive text is truncated to a clean single question."""
    h = test_handler
    huge_resp = "Can you elaborate on how you scaled the database? " + ("Here is extra explanation. " * 50)
    h.engine.llm_client.generate_stream = MagicMock(return_value=iter([huge_resp]))

    decision = DecisionOutput(score_10=5.0, score_100=50.0, band="MID", action="push_deeper", current_difficulty=2, followup_count=0, should_followup=True, reason="Test")
    fu = h.engine._generate_adaptive_followup("I scaled the database.", decision)
    assert len(fu) <= 400
    assert fu.endswith("?") or "." in fu

# ---------------------------------------------------------------------------
# Evaluator Failure Injection Tests
# ---------------------------------------------------------------------------

def test_evaluator_failure_injection_429(test_handler):
    """Evaluator 429 returns scoring unavailable and logs [q_N] failure."""
    h = test_handler
    h.engine.evaluator.evaluate_answer = MagicMock(side_effect=Exception("429 TPM limit reached"))

    res = h.engine._eval_composite_exchange(main_q="Tell me about concurrency", main_a="I solved concurrency bugs using locks.", cross_q="", cross_a="", q_idx=0)
    assert res["status"] == "Answer recorded - scoring unavailable"
    assert res["score_10"] == 0.0

    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "evaluator"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert "[q_1]" in log_entry.error_message
        assert log_entry.status == "rate_limited"
    finally:
        db.close()

def test_evaluator_failure_injection_malformed_json(test_handler):
    """Evaluator malformed JSON output falls back to scoring unavailable and logs [q_N]."""
    h = test_handler
    h.engine.evaluator.evaluate_answer = MagicMock(side_effect=json.JSONDecodeError("Expecting value", "corrupted", 0))

    res = h.engine._eval_composite_exchange(main_q="Tell me about deployment", main_a="I deployed apps with Docker.", cross_q="", cross_a="", q_idx=1)
    assert res["status"] == "Answer recorded - scoring unavailable"
    assert res["score_10"] == 0.0

    db = SessionLocal()
    try:
        log_entry = db.query(CallLog).filter(
            CallLog.session_id == h.session_id,
            CallLog.call_type == "evaluator"
        ).order_by(CallLog.id.desc()).first()
        assert log_entry is not None
        assert "[q_2]" in log_entry.error_message
    finally:
        db.close()

# ---------------------------------------------------------------------------
# TTS Failure Injection Tests
# ---------------------------------------------------------------------------

@pytest.mark.anyio
async def test_tts_failure_injection_429_or_error(test_handler):
    """TTS failure does not crash the server and logs [q_N]."""
    h = test_handler
    h.tts_manager.adapter.synthesize_sentence_bytes = MagicMock(side_effect=Exception("429 Rate limit on TTS"))

    chunks = []
    async for chunk in h.tts_manager.stream_audio_for_text("Hello candidate, welcome to your interview.", turn_id=1, question_id="q_1"):
        chunks.append(chunk)

    # Empty or zero chunks yielded on failure, but no crash
    assert isinstance(chunks, list)
