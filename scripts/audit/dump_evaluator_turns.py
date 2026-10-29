import sqlite3
import os
import json

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
db_path = os.path.join(base_dir, "data", "interviews.db")
session_id = "sess_1793243279758_kxyi8y"

con = sqlite3.connect(db_path)
cur = con.cursor()
row = cur.execute("SELECT raw_json FROM interview_evaluations WHERE session_id = ?", (session_id,)).fetchone()
con.close()

data = json.loads(row[0])
turns = data.get("turns_summary", [])

print(f"Total summary rows: {len(turns)}\n")
for idx, t in enumerate(turns):
    print(f"=== ROW {idx+1}: Q{t.get('question_number')} ({t.get('question_id')}) ===")
    print(json.dumps(t, indent=2))
