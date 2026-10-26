import sqlite3

con = sqlite3.connect('data/interviews.db')
cur = con.cursor()

print("=== ALL GEMINI LOGS ===")
for r in cur.execute("SELECT id, created_at, model, status, latency_ms, error_message FROM call_logs WHERE provider = 'gemini'").fetchall():
    print(r)
