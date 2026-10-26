import sqlite3

con = sqlite3.connect('data/interviews.db')
cur = con.cursor()

# Get call logs during the session run
# Session ID: sess_1792901777587_r7zr9o
rows = cur.execute("""
    SELECT id, call_type, provider, model, status, latency_ms, error_message, created_at
    FROM call_logs
    ORDER BY id DESC
    LIMIT 40
""").fetchall()

print("=== CALL LOGS FOR RECENT SESSION TURNS (ITEM A2) ===")
print(f"{'ID':<6} | {'Type':<5} | {'Provider':<10} | {'Model':<25} | {'Status':<12} | {'Latency':<10} | {'Error/Note'}")
print("-" * 95)
for r in reversed(rows[:25]):
    err = (r[6] or "")[:35]
    print(f"{r[0]:<6} | {r[1]:<5} | {r[2]:<10} | {r[3]:<25} | {r[4]:<12} | {r[5]:>7.1f} ms | {err}")
print("-" * 95)
