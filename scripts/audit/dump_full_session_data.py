import json
import os

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
session_id = "sess_1793243279758_kxyi8y"
log_path = os.path.join(base_dir, "logs", f"session_{session_id}.log")

with open(log_path, "r", encoding="utf-8") as f:
    events = [json.loads(line.strip()) for line in f if line.strip()]

print(f"Total events: {len(events)}")

# Group events by turn or print sequence
for idx, ev in enumerate(events):
    ev_type = ev.get("event")
    ts = ev.get("timestamp")
    turn_id = ev.get("turn_id")
    q_id = ev.get("question_id")
    
    extra = {}
    if ev_type in ("INTERVIEWER_QUESTION", "INTERVIEWER_REPLY"):
        extra["text"] = ev.get("text")
        extra["is_done"] = ev.get("is_done")
    elif ev_type == "EARLY_ACK_SENT":
        extra["phrase"] = ev.get("phrase")
    elif ev_type == "CANDIDATE_ANSWER":
        extra["text"] = ev.get("text")
        extra["audio_bytes_len"] = ev.get("audio_bytes_len")
    elif ev_type == "STATE_CHANGE":
        extra["state"] = ev.get("state")
    elif ev_type == "PER_TURN_LATENCY_TRACER":
        extra["mode"] = ev.get("mode")
        extra["vad_wait_s"] = ev.get("vad_wait_s")
        extra["stt_ms"] = ev.get("stt_ms")
        extra["total_server_turn_s"] = ev.get("total_server_turn_s")
    elif ev_type in ("INTERVIEW_COMPLETED", "START_SESSION_PAYLOAD", "SESSION_INIT"):
        extra = {k: v for k, v in ev.items() if k not in ("timestamp", "event", "session_id")}
        
    print(f"[{idx:02d}] {ts} | {ev_type:<25} | Turn: {str(turn_id):<2} | Q: {str(q_id):<6} | {extra}")
