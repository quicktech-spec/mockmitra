import sqlite3
from datetime import datetime, timezone

con = sqlite3.connect('data/interviews.db')
cur = con.cursor()

# 1. Total for today (UTC)
today_utc_prefix = datetime.now(timezone.utc).strftime('%Y-%m-%d')
rows_today = cur.execute('''
    SELECT model, count(*), sum(input_tokens), sum(output_tokens), sum(total_tokens)
    FROM call_logs
    WHERE created_at >= ?
    GROUP BY model
''', (today_utc_prefix + ' 00:00:00',)).fetchall()

# 2. Total for this O4 run (since 05:40:00 UTC today)
o4_start = '2026-11-05 05:40:00'
rows_run = cur.execute('''
    SELECT model, count(*), sum(input_tokens), sum(output_tokens), sum(total_tokens)
    FROM call_logs
    WHERE created_at >= ?
    GROUP BY model
''', (o4_start,)).fetchall()

print(f"=== CALL_LOGS TOKEN SUMS FOR THIS RUN (Since {o4_start} UTC) ===")
total_run_tokens = 0
for r in rows_run:
    m, cnt, p_tok, c_tok, tot_tok = r
    tot_tok = tot_tok or 0
    total_run_tokens += tot_tok
    m_name = m or "unknown"
    p_cnt = p_tok or 0
    c_cnt = c_tok or 0
    print(f"  - {m_name:<25}: {cnt:>3} calls | {p_cnt:>6} prompt | {c_cnt:>6} compl | {tot_tok:>6} total tokens")
print(f"TOTAL FOR THIS RUN: {total_run_tokens} tokens (Budget limit: 60,000)\n")

print(f"=== CALL_LOGS TOKEN SUMS FOR TODAY ({today_utc_prefix} UTC) ===")
total_today_tokens = 0
budgets = {
    'qwen/qwen3.8-27b': 170000,
    'openai/gpt-oss-120b': 170000,
    'openai/gpt-oss-20b': 170000,
    'whisper-large-v3-turbo': 24000,
    'af_heart': 1000000,
    'en-IN-NeerjaNeural': 1000000,
    'gemini-3.5-flash-lite': 1000000
}
for r in rows_today:
    m, cnt, p_tok, c_tok, tot_tok = r
    tot_tok = tot_tok or 0
    total_today_tokens += tot_tok
    m_name = m or "unknown"
    b = budgets.get(m, 170000)
    pct = (tot_tok / b) * 100.0 if b else 0.0
    warn = " [WARNING >= 80%]" if pct >= 80.0 else " [OK]"
    print(f"  - {m_name:<25}: {cnt:>3} calls | {tot_tok:>6} / {b} tokens ({pct:>5.1f}%){warn}")
print(f"TOTAL FOR TODAY: {total_today_tokens} tokens")
print("\nAuthority Statement: The Groq Developer Console is the final authority on token usage and quota headroom (NEEDS HUMAN cross-check).")
