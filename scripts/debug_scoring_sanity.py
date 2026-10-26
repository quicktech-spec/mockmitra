import sqlite3
import json

if __name__ == "__main__":
    con = sqlite3.connect('data/interviews.db')
    cur = con.cursor()
    sess = 'sess_1792892855568_hv242p'

    print("=== RECENT CALL LOGS ===")
    calls = cur.execute("SELECT id, call_type, provider, model, latency_ms, total_tokens, error_message, created_at FROM call_logs WHERE created_at >= '2026-10-25 01:47:00' ORDER BY id").fetchall()
    for c in calls:
        print(f"ID {c[0]}: {c[1]:5} | {c[2]:8} | {c[3]:22} | {c[4]:7.1f}ms | tokens: {c[5]} | time: {c[7]}")


