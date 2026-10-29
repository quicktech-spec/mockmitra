import sqlite3
import os
import json

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db_path = os.path.join(base_dir, "data", "interviews.db")
session_id = "sess_1793243279758_kxyi8y"

con = sqlite3.connect(db_path)
cur = con.cursor()

print("=== 1. INTERVIEW_SESSIONS ===")
sess_row = cur.execute("SELECT * FROM interview_sessions WHERE id = ?", (session_id,)).fetchone()
print(sess_row)

print("\n=== 2. INTERVIEW_EVALUATIONS ===")
eval_row = cur.execute("SELECT * FROM interview_evaluations WHERE session_id = ?", (session_id,)).fetchone()
if eval_row:
    # id, session_id, scores, strengths, improvements, rewritten_answer, raw_json, created_at, org, user
    print(f"ID: {eval_row[0]}")
    print(f"Session ID: {eval_row[1]}")
    print(f"Scores: {eval_row[2]}")
    print(f"Strengths: {eval_row[3]}")
    print(f"Improvements: {eval_row[4]}")
    print(f"Rewritten: {eval_row[5]}")
    print(f"Created At: {eval_row[7]}")
    print("\n--- raw_json contents ---")
    try:
        raw_obj = json.loads(eval_row[6])
        print(json.dumps(raw_obj, indent=2))
    except Exception as e:
        print("Raw JSON text:", eval_row[6][:500])

print("\n=== 3. INTERVIEW_TURNS ===")
turns = cur.execute("SELECT * FROM interview_turns WHERE session_id = ? ORDER BY turn_order ASC", (session_id,)).fetchall()
print(f"Total turns in DB: {len(turns)}")
for t in turns:
    print(t)

print("\n=== 4. CALL_LOGS ===")
calls = cur.execute("SELECT call_type, provider, model, input_tokens, output_tokens, latency_ms, status, created_at, key_slot FROM call_logs WHERE session_id = ? ORDER BY id ASC", (session_id,)).fetchall()
print(f"Total call_logs in DB: {len(calls)}")
for c in calls:
    print(c)

con.close()

print("\n=== 5. SESSION LOG FILE ===")
log_path = os.path.join(base_dir, "logs", f"session_{session_id}.log")
if os.path.exists(log_path):
    with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
        log_lines = f.readlines()
    print(f"Total log events: {len(log_lines)}")
    for line in log_lines:
        print(line.strip())

print("\n=== 6. TRACER FILE ===")
tracer_path = os.path.join(base_dir, "logs", f"tracer_{session_id}.json")
if os.path.exists(tracer_path):
    with open(tracer_path, "r", encoding="utf-8") as f:
        print(f.read())
else:
    print("No tracer file found.")

print("\n=== 7. REPORT FILE ===")
report_path = os.path.join(base_dir, "reports", f"session_{session_id}.md")
if os.path.exists(report_path):
    with open(report_path, "r", encoding="utf-8") as f:
        print(f.read())
else:
    print("No report file found.")
