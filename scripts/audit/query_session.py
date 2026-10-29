import sqlite3

conn = sqlite3.connect("data/interviews.db")
c = conn.cursor()
cols = [col[1] for col in c.execute("PRAGMA table_info(interview_turns)").fetchall()]
print("Columns in interview_turns:", cols)

rows = c.execute(
    "SELECT id, turn_order, speaker, state, text FROM interview_turns WHERE session_id=? ORDER BY turn_order",
    ("sess_1793243279758_kxyi8y",)
).fetchall()
print(f"Total rows for sess_1793243279758_kxyi8y: {len(rows)}")
for r in rows:
    print(f"Turn {r[1]} | Speaker: {r[2]} | State: {r[3]} | Text: {r[4]}")
