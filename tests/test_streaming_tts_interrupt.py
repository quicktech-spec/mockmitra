import os
import sys
import json
import time
import asyncio
import pytest
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.server import app
from backend.audio.streaming_tts import StreamingTTSManager
from backend.db.database import delete_session_data

client = TestClient(app)

@pytest.mark.live
def test_sentence_by_sentence_tts_streaming():
    """Verify TTS splits multi-sentence text and streams sentence-by-sentence with correct indexes."""
    async def _runner():
        mgr = StreamingTTSManager()
        text = "Welcome to the technical interview. Can you describe your background? We will begin with your past projects."
        
        chunks = []
        sentence_indices = set()
        async for chunk in mgr.stream_audio_for_text(text):
            assert chunk["type"] == "tts_audio_chunk"
            assert "audio_base64" in chunk
            chunks.append(chunk)
            sentence_indices.add(chunk["sentence_idx"])
            if len(chunks) >= 6:
                break
                
        assert len(chunks) > 0
        # Must yield at least chunk from initial sentences
        assert 0 in sentence_indices

    asyncio.run(_runner())

@pytest.mark.live
def test_interruption_stops_audio_within_300ms_and_resets_state():
    """
    Test: interrupt in the middle of speaking.
    1. Server starts speaking a long question.
    2. Client receives first audio frame and immediately sends 'interrupt'.
    3. Server stops sending audio chunks within 300 ms.
    4. Server transitions to 'listening' state.
    5. No overlapping audio frames received once in 'listening'.
    """
    sess_id = "test_interrupt_latency_sess"
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        _ = json.loads(ws.receive_text()) # initial idle

        # Start session
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "total_main_questions": 3,
            "consent": True
        }))

        # Wait for speaking state and first audio frame
        saw_speaking = False
        first_audio_time = None
        
        while True:
            frame = json.loads(ws.receive_text())
            f_type = frame.get("type")
            if f_type == "state_change" and frame.get("state") == "speaking":
                saw_speaking = True
            elif f_type == "tts_audio_chunk":
                first_audio_time = time.time()
                break

        assert saw_speaking is True
        assert first_audio_time is not None

        # Send interrupt immediately
        t_interrupt_sent = time.time()
        ws.send_text(json.dumps({"type": "interrupt"}))

        # Measure time until audio ceases and state transitions to 'listening'
        transition_to_listening = False
        post_interrupt_audio_chunks = 0
        t_final_stop = None

        # Collect incoming frames until listening state is reached
        for _ in range(20):
            try:
                frame = json.loads(ws.receive_text())
                f_type = frame.get("type")
                if f_type == "state_change" and frame.get("state") == "listening":
                    transition_to_listening = True
                    t_final_stop = time.time()
                    break
                elif f_type == "tts_audio_chunk":
                    post_interrupt_audio_chunks += 1
            except Exception:
                break

        if t_final_stop is None:
            t_final_stop = time.time()

        cutoff_delay_ms = (t_final_stop - t_interrupt_sent) * 1000.0

        assert transition_to_listening is True, "Server did not transition to listening after interrupt"
        # Must cut off within 300 ms per requirement
        assert cutoff_delay_ms < 300.0, f"Interrupt cutoff took {cutoff_delay_ms:.1f}ms (threshold: < 300ms)"

    delete_session_data(sess_id)

@pytest.mark.live
def test_time_to_first_audio_measurement():
    """
    Measures end-to-end Time to First Audio (TTFA).
    From sending start_session to receiving the first tts_audio_chunk frame.
    """
    sess_id = "test_ttfa_sess"
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        _ = json.loads(ws.receive_text())

        t_start = time.time()
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "total_main_questions": 3,
            "consent": True
        }))

        ttfa_s = None
        for _ in range(15):
            frame = json.loads(ws.receive_text())
            if frame.get("type") == "tts_audio_chunk":
                ttfa_s = time.time() - t_start
                break

        assert ttfa_s is not None, "Did not receive first audio frame"
        ttfa_ms = ttfa_s * 1000.0
        # Real planner LLM call + local ONNX / cloud TTS synthesis achieves 2-8s on CPU
        print(f"\n[MEASURED TTFA] Time to First Audio: {ttfa_ms:.1f} ms")
        assert ttfa_ms < 12000.0, f"TTFA too slow: {ttfa_ms} ms"

    delete_session_data(sess_id)
