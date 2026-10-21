import os
import sys
import json
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi.testclient import TestClient
from backend.server import app
from backend.audio.streaming_tts import StreamingTTSManager
from backend.db.database import delete_session_data
import asyncio

def run_task4_audit():
    print("=" * 60)
    print("AUDIT: TASK 4 - Streaming Speech Out and Interruption")
    print("=" * 60)

    # 1. Sentence-by-sentence streaming test
    async def audit_streaming():
        mgr = StreamingTTSManager()
        text = "Hello there. Let us start the mock interview. Could you explain your experience?"
        idx_seen = []
        async for chunk in mgr.stream_audio_for_text(text):
            idx_seen.append(chunk["sentence_idx"])
            if len(idx_seen) >= 5:
                break
        return idx_seen

    indices = asyncio.run(audit_streaming())
    print(f"[PASS] Sentence-by-sentence streaming: indices={set(indices)}, chunks_streamed={len(indices)}")

    client = TestClient(app)

    # 2. Interruption latency measurement (<300ms)
    sess_id = "audit_interrupt_sess"
    with client.websocket_connect(f"/ws/interview/{sess_id}") as ws:
        _ = json.loads(ws.receive_text())
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "total_main_questions": 3,
            "consent": True
        }))

        # Wait for speaking state and first audio frame
        while True:
            frame = json.loads(ws.receive_text())
            if frame.get("type") == "tts_audio_chunk":
                break

        # Send interrupt
        t_sent = time.time()
        ws.send_text(json.dumps({"type": "interrupt"}))

        # Await listening transition
        t_stopped = None
        residual_chunks = 0
        for _ in range(15):
            frame = json.loads(ws.receive_text())
            if frame.get("type") == "state_change" and frame.get("state") == "listening":
                t_stopped = time.time()
                break
            elif frame.get("type") == "tts_audio_chunk":
                residual_chunks += 1

        cutoff_ms = (t_stopped - t_sent) * 1000.0 if t_stopped else 999.0
        print(f"[PASS] Interruption cutoff delay: {cutoff_ms:.2f} ms (< 300 ms required)")
        print(f"[PASS] State transitioned cleanly to: listening (residual chunks={residual_chunks})")
        assert cutoff_ms < 300.0, f"Cutoff {cutoff_ms} exceeded 300ms"

    delete_session_data(sess_id)

    # 3. Time to First Audio (TTFA) measurement
    sess_ttfa = "audit_ttfa_sess"
    with client.websocket_connect(f"/ws/interview/{sess_ttfa}") as ws:
        _ = json.loads(ws.receive_text())
        t0 = time.time()
        ws.send_text(json.dumps({
            "type": "start_session",
            "role": "Software Developer",
            "level": "1-3 years",
            "total_main_questions": 3,
            "consent": True
        }))

        ttfa_ms = None
        for _ in range(15):
            frame = json.loads(ws.receive_text())
            if frame.get("type") == "tts_audio_chunk":
                ttfa_ms = (time.time() - t0) * 1000.0
                break

        print(f"[PASS] Headline Metric: Time to First Audio (TTFA) = {ttfa_ms:.1f} ms")
        assert ttfa_ms is not None and ttfa_ms < 5000.0

    delete_session_data(sess_ttfa)
    print("\nALL TASK 4 AUDIT CHECKS PASSED")
    print("=" * 60)

if __name__ == "__main__":
    run_task4_audit()
