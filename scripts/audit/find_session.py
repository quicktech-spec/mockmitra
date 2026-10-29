import sqlite3
import os
import glob
import json

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db_path = os.path.join(base_dir, "data", "interviews.db")

print(f"Connecting to DB: {db_path}")
con = sqlite3.connect(db_path)
cur = con.cursor()

# Search turns
q1 = "SELECT session_id, turn_order, speaker, text FROM interview_turns WHERE text LIKE '%So the very first thing%' OR text LIKE '%Urgent support is urgent support%'"
turns = cur.execute(q1).fetchall()
print(f"Found {len(turns)} matching turn rows:")
for t in turns:
    print(f"  Session: {t[0]} | Turn: {t[1]} | Speaker: {t[2]} | Text: {t[3][:60]}...")

# Search evaluations
q2 = "SELECT session_id, created_at FROM interview_evaluations WHERE raw_json LIKE '%So the very first thing%' OR raw_json LIKE '%Urgent support is urgent support%'"
evals = cur.execute(q2).fetchall()
print(f"\nFound {len(evals)} matching evaluation rows:")
for e in evals:
    print(f"  Session: {e[0]} | Created: {e[1]}")

con.close()

# Also search reports/ and logs/
print("\n--- Searching reports/ ---")
for rpath in glob.glob(os.path.join(base_dir, "reports", "*.md")):
    with open(rpath, "r", encoding="utf-8") as f:
        content = f.read()
    if "So the very first thing" in content or "Urgent support is urgent support" in content:
        print(f"  Report match: {os.path.basename(rpath)}")

print("\n--- Searching logs/ ---")
for lpath in glob.glob(os.path.join(base_dir, "logs", "*.log")):
    with open(lpath, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    if "So the very first thing" in content or "Urgent support is urgent support" in content:
        print(f"  Log match: {os.path.basename(lpath)}")
