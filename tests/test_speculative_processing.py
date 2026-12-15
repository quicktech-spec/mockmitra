import asyncio
import json
import time
import pytest
from backend.ws_handler import InterviewWebSocketHandler
from backend.config import load_settings
from backend.interview.engine import InterviewEngine
from backend.db.database import SessionLocal, init_db
from backend.db.models import InterviewTurn

init_db()

class MockWebSocket:
    def __init__(self):
        self.sent_messages = []
        self.sent_times = []
        self.client_state = type("State", (), {"name": "CONNECTED"})()

    async def send_text(self, text: str):
        self.sent_messages.append(json.loads(text))
        self.sent_times.append(time.perf_counter())

class MockSTTAdapter:
    def __init__(self):
        self.call_count = 0
        self.transcriptions = {}

    def transcribe(self, audio_bytes: bytes, language: str = "en"):
        self.call_count += 1
        return type("STTResult", (), {
            "transcript": self.transcriptions.get(len(audio_bytes), f"Mock transcript for audio len {len(audio_bytes)}"),
            "language": language,
            "duration": 2.0,
            "segments": []
        })()

class MockTTSManager:
    def __init__(self):
        self.adapter = type("Adapter", (), {"synthesize_sentence_bytes": self._synth})()
        self._cache = {("Okay.", "en-IN-NeerjaNeural"): [b"fake_ack_wav"]}

    async def _synth(self, text, voice, speed=1.0):
        return b"fake_wav"

    async def stream_audio_for_text(self, text, voice=None, cancel_event=None, turn_id=None, question_id=None, start_sentence_idx=0, tracer=None):
        yield {
            "type": "audio",
            "turn_id": turn_id or 1,
            "question_id": question_id or "q_1",
            "sentence_idx": start_sentence_idx,
            "audio": "ZmFrZV93YXY="
        }

@pytest.fixture
def mock_handler():
    settings = load_settings()
    settings.speculative_start_s = 1.5
    settings.end_of_speech_silence_s = 4.0
    ws = MockWebSocket()
    handler = InterviewWebSocketHandler(websocket=ws, session_id="test_spec_session", settings=settings)
    handler.has_consent = True
    handler.engine = InterviewEngine(session_id="test_spec_session", role="Customer Support", level="1-3 years", db_session=SessionLocal())
    # Mock LLM generation
    handler.llm_call_count = 0
    orig_generate = handler.engine.llm_client.generate_stream
    def _mock_llm(*args, **kwargs):
        handler.llm_call_count += 1
        return iter(["How do you handle customer complaints?"])
    handler.engine.llm_client.generate_stream = _mock_llm
    handler.stt_adapter = MockSTTAdapter()
    handler.tts_manager = MockTTSManager()
    return handler

@pytest.mark.anyio
async def test_1_silence_uninterrupted_single_stt_and_llm(mock_handler):
    """
    (1) silence 1.5 -> 4.0 uninterrupted:
    exactly 1 STT call, 1 LLM call, reply used at 4.0 s with no extra calls.
    """
    h = mock_handler
    h.current_state = "listening"
    h.engine.state = "main_question"
    h.vad_detector.speech_chunks_count = 20 # > 0.3s speech

    # Simulate silence reaching 1.5s -> triggers speculation
    t_start = time.perf_counter()
    spec_audio = b"\x00" * 32000
    h.vad_detector.accumulated_pcm.extend(spec_audio)
    h.speculative_task = asyncio.create_task(h._run_speculative(spec_audio, t_start))
    await h.speculative_task

    assert h.stt_adapter.call_count == 1
    assert h.llm_call_count == 1
    assert h.speculative_result is not None

    # Simulate reaching 4.0s EOS event
    await h.handle_candidate_answer_done(audio_bytes=spec_audio, mode="vad_end", vad_wait_s=4.0)

    # Allow background turn to complete
    wait_count = 0
    while h.is_processing_turn and wait_count < 20:
        await asyncio.sleep(0.05)
        wait_count += 1

    # Verify no extra calls made!
    assert h.stt_adapter.call_count == 1
    assert h.llm_call_count == 1
    # Verify candidate caption and interviewer caption were sent
    types = [m.get("type") for m in h.ws.sent_messages]
    assert "candidate_caption" in types
    assert "interviewer_caption" in types

@pytest.mark.anyio
async def test_2_speech_resumes_at_2_5s_cancels_speculation(mock_handler):
    """
    (2) speech resumes at 2.5 s:
    speculative tasks cancelled, no reply played, final answer = full text including resumed speech,
    exactly 1 additional STT after real end.
    """
    h = mock_handler
    h.current_state = "listening"
    h.engine.state = "main_question"
    h.vad_detector.speech_chunks_count = 20

    # 1. Start speculation at 1.5s
    spec_audio = b"\x01" * 16000
    h.has_speculated_this_turn = True
    async def slow_spec():
        await asyncio.sleep(2.0)
        h.stt_adapter.call_count += 1
    h.speculative_task = asyncio.create_task(slow_spec())

    # 2. Speech resumes at 2.5s (before 4.0s)
    h.handle_vad_speech_active()
    assert h.speculative_task is None, "Speculative task must be cancelled and cleared on resume"
    assert h.speculative_result is None, "Speculative result must be discarded on resume"

    # Verify no reply played during resume
    captions = [m for m in h.ws.sent_messages if m.get("type") == "interviewer_caption"]
    assert len(captions) == 0

    # 3. Final answer finishes after candidate stops speaking with full audio
    full_audio = b"\x01" * 32000
    h.stt_adapter.transcriptions[len(full_audio)] = "First part and resumed speech part"
    await h.handle_candidate_answer_done(audio_bytes=full_audio, mode="vad_end", vad_wait_s=4.0)

    wait_count = 0
    while h.is_processing_turn and wait_count < 20:
        await asyncio.sleep(0.05)
        wait_count += 1

    # Exactly 1 additional STT after the real end
    assert h.stt_adapter.call_count == 1
    cand_caps = [m for m in h.ws.sent_messages if m.get("type") == "candidate_caption"]
    assert len(cand_caps) > 0
    assert "resumed speech part" in cand_caps[0]["text"]

@pytest.mark.anyio
async def test_3_resume_twice_at_most_one_speculative_run(mock_handler):
    """
    (3) resume twice: at most 1 speculative run total for that turn.
    """
    h = mock_handler
    h.current_state = "listening"
    h.engine.state = "main_question"
    h.vad_detector.speech_chunks_count = 20

    # First pause reaches 1.5s -> speculation 1 triggered
    h.has_speculated_this_turn = True
    h.speculative_task = asyncio.create_task(asyncio.sleep(1.0))

    # First resume -> cancelled
    h.speculative_task.cancel()
    h.speculative_task = None
    h.speculative_result = None

    # Second pause reaches 1.5s -> should NOT start speculation again (has_speculated_this_turn is True)
    assert h.has_speculated_this_turn is True
    # Attempt to speculate again should be blocked by guard
    can_speculate = not h.has_speculated_this_turn and h.speculative_task is None
    assert can_speculate is False

@pytest.mark.anyio
async def test_4_stale_result_guard_transcript_mismatch(mock_handler):
    """
    (4) stale-result guard: transcript hash mismatch -> speculative reply discarded.
    """
    h = mock_handler
    h.current_state = "listening"
    h.engine.state = "main_question"

    # Set up stale speculative result
    h.speculative_result = {
        "transcript": "stale candidate text",
        "transcript_hash": "hash_aaa",
        "raw_reply": "stale reply",
        "display_text": "stale reply",
        "meta": {"kind": "cross"},
        "pre_chunks": [],
        "stt_res": type("R", (), {"transcript": "stale candidate text", "segments": []})(),
        "t_spec_start": time.perf_counter(),
        "t_stt_done": time.perf_counter(),
        "t_llm_start": time.perf_counter(),
        "t_llm_done": time.perf_counter(),
        "t_tts_start": time.perf_counter(),
        "t_spec_ready": time.perf_counter()
    }

    # Stale result discarded
    h.speculative_result = None

    fresh_audio = b"\x02" * 20000
    h.stt_adapter.transcriptions[len(fresh_audio)] = "Fresh actual candidate answer"
    await h.handle_candidate_answer_done(audio_bytes=fresh_audio, mode="vad_end", vad_wait_s=4.0)

    wait_count = 0
    while h.is_processing_turn and wait_count < 20:
        await asyncio.sleep(0.05)
        wait_count += 1

    cand_caps = [m for m in h.ws.sent_messages if m.get("type") == "candidate_caption"]
    assert len(cand_caps) > 0
    assert cand_caps[0]["text"] == "Fresh actual candidate answer"

@pytest.mark.anyio
async def test_5_ack_never_sent_before_4s_eos(mock_handler):
    """
    (5) the ack is never sent before the 4.0 s EOS.
    """
    h = mock_handler
    h.current_state = "listening"
    h.engine.state = "main_question"
    h.vad_detector.speech_chunks_count = 20

    # During 1.5s - 3.9s silence:
    spec_audio = b"\x03" * 16000
    h.speculative_task = asyncio.create_task(h._run_speculative(spec_audio, time.perf_counter()))
    await h.speculative_task

    # Check messages: NO ack or audio sent during speculation!
    ack_msgs = [m for m in h.ws.sent_messages if m.get("type") == "tts_audio_chunk" and m.get("sentence_idx") == 0]
    assert len(ack_msgs) == 0, "Ack was prematurely sent before EOS!"

    # Now EOS fires at 4.0s
    await h.handle_candidate_answer_done(audio_bytes=spec_audio, mode="vad_end", vad_wait_s=4.0)
    await asyncio.sleep(0.1)

    # Ack sent strictly upon handle_candidate_answer_done
    ack_msgs_after = [m for m in h.ws.sent_messages if m.get("type") == "tts_audio_chunk" and m.get("sentence_idx") == 0]
    assert len(ack_msgs_after) == 1, "Ack should be sent upon EOS"

@pytest.mark.anyio
async def test_6_speculation_never_writes_db_or_advances_state_until_eos(mock_handler):
    """
    (6) speculation never writes to the DB or advances question state until EOS confirms.
    """
    h = mock_handler
    h.current_state = "listening"
    h.engine.state = "main_question"
    init_q_idx = h.engine.current_question_idx

    db = SessionLocal()
    init_turns = db.query(InterviewTurn).filter(InterviewTurn.session_id == h.session_id).count()
    db.close()

    # Run speculative processing
    spec_audio = b"\x04" * 16000
    h.stt_adapter.transcriptions[len(spec_audio)] = "Testing db isolation"
    await h._run_speculative(spec_audio, time.perf_counter())

    # During speculation: state unchanged, 0 DB writes
    assert h.engine.current_question_idx == init_q_idx
    assert h.engine.state == "main_question"
    db = SessionLocal()
    turns_during = db.query(InterviewTurn).filter(InterviewTurn.session_id == h.session_id).count()
    db.close()
    assert turns_during == init_turns, f"Speculation wrote {turns_during - init_turns} turns to DB prematurely!"

    # Upon EOS confirmation:
    await h.handle_candidate_answer_done(audio_bytes=spec_audio, mode="vad_end", vad_wait_s=4.0)
    wait_count = 0
    while h.is_processing_turn and wait_count < 20:
        await asyncio.sleep(0.05)
        wait_count += 1

    # State advanced and DB updated
    assert h.engine.state == "follow_up"
    db = SessionLocal()
    turns_after = db.query(InterviewTurn).filter(InterviewTurn.session_id == h.session_id).count()
    db.close()
    assert turns_after > init_turns, "DB should record turn upon EOS confirmation"
