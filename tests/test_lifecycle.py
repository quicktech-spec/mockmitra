import asyncio
import json
import pytest
from unittest.mock import MagicMock
from backend.ws_handler import InterviewWebSocketHandler
from backend.config import load_settings
from backend.interview.engine import InterviewEngine
from backend.db.database import SessionLocal, init_db, delete_session_data
from backend.db.models import InterviewSession
from backend.audio.stt import STTResult

init_db()

class MockAsyncWebSocket:
    def __init__(self, incoming_messages=None):
        self.incoming = asyncio.Queue()
        if incoming_messages:
            for msg in incoming_messages:
                self.incoming.put_nowait(msg)
        self.sent_messages = []
        self.client_state = type("State", (), {"name": "CONNECTED"})()

    async def send_text(self, text: str):
        self.sent_messages.append(json.loads(text))

    async def receive(self):
        try:
            return await self.incoming.get()
        except asyncio.CancelledError:
            return {"type": "websocket.disconnect"}

@pytest.fixture
def lifecycle_handler():
    sess_id = "test_lifecycle_session"
    delete_session_data(sess_id)
    settings = load_settings()
    ws = MockAsyncWebSocket()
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
    handler.stt_adapter.transcribe = MagicMock(return_value=STTResult(
        transcript="I am an experienced engineer.",
        language="en",
        requested_language="en",
        is_speech_detected=True,
        latency_ms=10.0
    ))
    handler.engine.llm_client.generate_stream = MagicMock(return_value=iter(["What technologies do you use?"]))
    handler.engine.llm_client.generate = MagicMock(return_value=type("Resp", (), {"content": "What technologies do you use?"})())
    yield handler
    delete_session_data(sess_id)

@pytest.mark.anyio
async def test_lifecycle_disconnect_mid_answer(lifecycle_handler):
    """WebSocket disconnect mid-answer cancels background tasks and leaks zero tasks."""
    h = lifecycle_handler
    h.current_state = "listening"

    # Start long running background task
    async def dummy_bg_task():
        await asyncio.sleep(5.0)

    task = h.track_task(dummy_bg_task())
    h.speculative_task = asyncio.create_task(asyncio.sleep(5.0))

    # Trigger disconnect
    h.ws.incoming.put_nowait({"type": "websocket.disconnect"})
    await h.run()
    await asyncio.sleep(0.05)

    # Assert background tasks were cleanly cancelled
    assert task.cancelled() or task.done()
    assert h.speculative_task.cancelled() or h.speculative_task.done()
    assert len(h.background_tasks) == 0

@pytest.mark.anyio
async def test_lifecycle_double_done_click(lifecycle_handler):
    """Rapid double-click on Done button ignores the duplicate click."""
    h = lifecycle_handler
    h.current_state = "listening"
    h.is_processing_turn = False
    initial_turn_id = h.turn_id

    # Queue two end_answer commands back-to-back, then disconnect
    h.ws.incoming.put_nowait({"type": "text", "text": json.dumps({"type": "end_answer"})})
    h.ws.incoming.put_nowait({"type": "text", "text": json.dumps({"type": "end_answer"})})
    h.ws.incoming.put_nowait({"type": "websocket.disconnect"})

    await h.run()

    # Turn should only be advanced once
    assert h.turn_id <= initial_turn_id + 1

@pytest.mark.anyio
async def test_lifecycle_done_before_any_speech(lifecycle_handler):
    """Clicking Done before speaking handles empty buffer gracefully without crash."""
    h = lifecycle_handler
    h.current_state = "listening"

    # Send end_answer with 0 audio
    h.ws.incoming.put_nowait({"type": "text", "text": json.dumps({"type": "end_answer"})})
    h.ws.incoming.put_nowait({"type": "websocket.disconnect"})

    await h.run()
    # No unhandled error sent
    error_msgs = [m for m in h.ws.sent_messages if m.get("type") == "error"]
    assert len(error_msgs) == 0

@pytest.mark.anyio
async def test_lifecycle_end_interview_during_tts_playback(lifecycle_handler):
    """Ending interview while TTS is speaking cancels TTS immediately and generates report."""
    h = lifecycle_handler
    h.current_state = "speaking"
    h.tts_cancel_event = asyncio.Event()

    async def fake_tts_playback():
        while not h.tts_cancel_event.is_set():
            await asyncio.sleep(0.05)

    h.current_tts_task = asyncio.create_task(fake_tts_playback())

    # Send end_interview
    await h.handle_end_interview()

    # TTS must be cancelled
    assert h.tts_cancel_event.is_set()
    assert h.current_tts_task.cancelled() or h.current_tts_task.done()

    # Final report must be generated and sent
    reports = [m for m in h.ws.sent_messages if m.get("type") == "report_ready"]
    assert len(reports) == 1

@pytest.mark.anyio
async def test_lifecycle_reconnect_same_session_id(lifecycle_handler):
    """Reconnecting with the same session id succeeds cleanly without database lock or crash."""
    h1 = lifecycle_handler
    sess_id = h1.session_id

    # 1. First connection starts session
    payload = {
        "type": "start_session",
        "consent": True,
        "role": "Software Developer",
        "level": "1-3 years",
        "language": "English"
    }
    await h1.handle_start_session(payload)

    # 2. Second connection connects to same session_id
    ws2 = MockAsyncWebSocket()
    h2 = InterviewWebSocketHandler(websocket=ws2, session_id=sess_id, settings=h1.settings)
    await h2.handle_start_session(payload)

    # Session in DB is valid
    db = SessionLocal()
    try:
        sess = db.query(InterviewSession).filter(InterviewSession.id == sess_id).first()
        assert sess is not None
        assert sess.id == sess_id
    finally:
        db.close()
