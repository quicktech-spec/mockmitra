import sqlite3

conn = sqlite3.connect(r"C:\Users\shubh\Documents\ai-interviewer\data\interviews.db")
c = conn.cursor()

sessions = [
    ("fe8b1b10-766c-41e5-ad44-b5778c5a8762", "Last Text Interview (Sales Executive, Fresher)"),
    ("7b8b9671-e4bd-4a68-91a4-4f8c427e8982", "Last Voice Interview (Software Developer, 1-3 years)")
]

for sid, label in sessions:
    print("=" * 60)
    print(f"{label} [ID: {sid}]")
    print("=" * 60)
    rows = c.execute(
        "SELECT turn_order, speaker, text FROM interview_turns WHERE session_id = ? ORDER BY turn_order LIMIT 4",
        (sid,)
    ).fetchall()
    for order, speaker, text in rows:
        print(f"Turn {order} [{speaker}]: {text}")
    print()
