import sys
import os
import json
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.server import app
from backend.db.database import delete_session_data

client = TestClient(app)

sess_id = "debug_sess_1"
print("Connecting WS...")
with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
    msg0 = ws.receive_text()
    print("Received msg0:", msg0)
    
    print("Sending start_session...")
    ws.send_text(json.dumps({
        "type": "start_session",
        "role": "Software Developer",
        "level": "1-3 years",
        "total_main_questions": 3,
        "consent": True
    }))
    
    for i in range(10):
        print(f"Waiting for frame {i}...")
        try:
            raw = ws.receive_text()
            frame = json.loads(raw)
            print(f"Frame {i}: type={frame.get('type')}, keys={list(frame.keys())}")
            if frame.get("type") == "tts_audio_chunk":
                print("Got tts_audio_chunk successfully!")
                break
        except Exception as e:
            print(f"Exception receiving frame {i}: {e}")
            break

delete_session_data(sess_id)
print("Finished debug script!")
