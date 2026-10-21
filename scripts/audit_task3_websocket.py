import os
import sys
import json
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi.testclient import TestClient
from backend.server import app
from backend.db.database import delete_session_data

def run_task3_audit():
    print("=" * 60)
    print("AUDIT: TASK 3 - WebSocket Server and Protocol Verification")
    print("=" * 60)
    
    client = TestClient(app)
    
    # 1. Health check
    t0 = time.time()
    res = client.get("/health")
    assert res.status_code == 200, f"Health check failed: {res.text}"
    health_data = res.json()
    print(f"[PASS] Health check: status={health_data.get('status')}, vad_backend={health_data.get('vad_backend')}")

    # 2. Malformed JSON handling
    sess_err = "audit_err_sess"
    with client.websocket_connect(f"/ws/interview/{sess_err}") as ws:
        init_frame = json.loads(ws.receive_text())
        assert init_frame.get("state") == "idle"
        
        # Send raw invalid string
        ws.send_text("NOT_JSON_DATA_!!!")
        err_frame = json.loads(ws.receive_text())
        assert err_frame.get("type") == "error"
        assert err_frame.get("code") == "MALFORMED_JSON"
        print(f"[PASS] Malformed JSON handled: error code = {err_frame.get('code')}")

        # Send invalid command
        ws.send_text(json.dumps({"type": "invalid_command_xyz"}))
        cmd_err = json.loads(ws.receive_text())
        assert cmd_err.get("type") == "error"
        assert cmd_err.get("code") == "UNKNOWN_COMMAND"
        print(f"[PASS] Unknown command handled: error code = {cmd_err.get('code')}")
    delete_session_data(sess_err)

    # 3. Dropped connection resilience
    sess_drop = "audit_drop_sess"
    with client.websocket_connect(f"/ws/interview/{sess_drop}") as ws:
        _ = ws.receive_text()
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "total_main_questions": 3,
            "consent": True
        }))
        # Abrupt client disconnect
    
    # Reconnect to same session
    with client.websocket_connect(f"/ws/interview/{sess_drop}") as ws2:
        reconnect_ev = json.loads(ws2.receive_text())
        assert reconnect_ev.get("type") == "state_change"
        print("[PASS] Reconnection resilience: server cleanly allowed reconnect after abrupt drop")
    delete_session_data(sess_drop)

    # 4. Full interview turn event order
    sess_order = "audit_order_sess"
    with client.websocket_connect(f"/ws/interview/{sess_order}") as ws:
        init_frame = json.loads(ws.receive_text())
        assert init_frame.get("state") == "idle"

        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "language": "English",
            "length": "5 minutes",
            "total_main_questions": 3,
            "consent": True
        }))

        received_events = []
        for _ in range(8):
            try:
                frame = json.loads(ws.receive_text())
                received_events.append(frame.get("type"))
                if frame.get("type") == "tts_audio_chunk":
                    break
            except Exception:
                break

        print(f"[PASS] Chronological event order: {received_events}")
        assert "state_change" in received_events
        assert "question_meta" in received_events
        assert "interviewer_caption" in received_events
        assert "tts_audio_chunk" in received_events

        sc_idx = received_events.index("state_change")
        qm_idx = received_events.index("question_meta")
        ic_idx = received_events.index("interviewer_caption")
        tts_idx = received_events.index("tts_audio_chunk")
        assert sc_idx < qm_idx < ic_idx < tts_idx, f"Order violation: {received_events}"
        print("[PASS] Verified order: state_change -> question_meta -> interviewer_caption -> tts_audio_chunk")

    delete_session_data(sess_order)
    elapsed = time.time() - t0
    print(f"\nALL TASK 3 AUDIT CHECKS PASSED in {elapsed:.2f}s")
    print("=" * 60)

if __name__ == "__main__":
    run_task3_audit()
