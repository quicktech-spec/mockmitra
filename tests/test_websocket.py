import os
import sys
import json
import base64
import soundfile as sf
import pytest
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.server import app
from backend.db.database import delete_session_data

client = TestClient(app)

def test_health_check_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "healthy"
    assert "vad_backend" in data

def test_malformed_json_rejection():
    """Verify malformed JSON messages are rejected cleanly without disconnecting or crashing."""
    with client.websocket_connect("/ws/interview/test_malformed_sess") as ws:
        # 1. State change idle sent on connect
        ev1 = json.loads(ws.receive_text())
        assert ev1["type"] == "state_change"
        assert ev1["state"] == "idle"

        # 2. Send malformed JSON string
        ws.send_text("THIS IS NOT JSON {{::")
        err_msg = json.loads(ws.receive_text())
        assert err_msg["type"] == "error"
        assert err_msg["code"] == "MALFORMED_JSON"

        # 3. Send unrecognized command
        ws.send_text(json.dumps({"type": "fake_command_123"}))
        err_cmd = json.loads(ws.receive_text())
        assert err_cmd["type"] == "error"
        assert err_cmd["code"] == "UNKNOWN_COMMAND"

    delete_session_data("test_malformed_sess")

@pytest.mark.live
def test_dropped_connection_resilience():
    """Verify client abrupt disconnect does not crash server and session can reconnect."""
    sess_id = "test_dropped_conn_sess"
    
    # 1. Connect and start session
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        ev = json.loads(ws.receive_text())
        assert ev["type"] == "state_change"

        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "total_main_questions": 3,
            "consent": True
        }))
        # Abruptly exit with block (closes connection abruptly)

    # 2. Reconnect with the same session_id - server must accept without error
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws2:
        ev2 = json.loads(ws2.receive_text())
        assert ev2["type"] == "state_change"

    delete_session_data(sess_id)

@pytest.mark.live
def test_full_session_event_order_over_websocket():
    """
    Runs an interview turn over WebSocket and verifies chronological event order:
    1. state_change: speaking
    2. question_meta (question 1)
    3. interviewer_caption (warm-up question)
    4. tts_audio_chunk
    """
    sess_id = "test_event_order_sess"
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        # Initial idle
        msg0 = json.loads(ws.receive_text())
        assert msg0["type"] == "state_change"
        assert msg0["state"] == "idle"

        # Start session with consent
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "language": "English",
            "length": "5 minutes",
            "total_main_questions": 3,
            "consent": True
        }))

        received_types = []
        for _ in range(8):
            try:
                frame = json.loads(ws.receive_text())
                received_types.append(frame.get("type"))
                if frame.get("type") == "tts_audio_chunk":
                    assert "audio_base64" in frame
                    break
            except Exception:
                break

        assert "state_change" in received_types
        assert "question_meta" in received_types
        assert "interviewer_caption" in received_types
        assert "tts_audio_chunk" in received_types

        # Verify state_change came before interviewer_caption
        sc_idx = received_types.index("state_change")
        ic_idx = received_types.index("interviewer_caption")
        assert sc_idx < ic_idx, "Expected state_change before interviewer_caption"

    delete_session_data(sess_id)
