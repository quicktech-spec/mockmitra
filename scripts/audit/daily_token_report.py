import os
import sys
import sqlite3
from datetime import datetime, timezone

def generate_daily_token_report():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_path = os.path.join(base_dir, "data", "interviews.db")
    if not os.path.exists(db_path):
        print(f"Database not found at {db_path}")
        return

    today_utc_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print("=" * 80)
    print(f"DAILY TOKEN & PROVIDER USAGE REPORT (UTC Date: {today_utc_str})")
    print("=" * 80)
    print("Notice: Groq API headers only provide per-minute rate-limit counters")
    print("(e.g., 'x-ratelimit-remaining-tokens'), not daily cumulative usage.")
    print("Cumulative token reconciliation against the Groq console usage dashboard")
    print("requires human verification on https://console.groq.com/settings/limits.")
    print("Status: NEEDS HUMAN (Console cross-check)\n")

    con = sqlite3.connect(db_path)
    cur = con.cursor()

    query = """
    SELECT 
        provider,
        model,
        call_type,
        COUNT(*) as total_calls,
        SUM(COALESCE(input_tokens, 0)) as total_input_tokens,
        SUM(COALESCE(output_tokens, 0)) as total_output_tokens,
        SUM(COALESCE(total_tokens, 0)) as grand_total_tokens,
        SUM(COALESCE(estimated_cost_usd, 0.0)) as total_cost_usd,
        SUM(CASE WHEN status != 'success' THEN 1 ELSE 0 END) as failure_calls
    FROM call_logs
    WHERE date(created_at) = ?
    GROUP BY provider, model, call_type
    ORDER BY grand_total_tokens DESC
    """

    rows = cur.execute(query, (today_utc_str,)).fetchall()

    print(f"{'Provider':<10} | {'Model':<24} | {'Call Type':<10} | {'Calls':<6} | {'Input':<8} | {'Output':<8} | {'Total':<8} | {'Cost ($)':<8} | {'Failures':<8}")
    print("-" * 105)

    all_calls = 0
    all_input = 0
    all_output = 0
    all_total = 0
    all_cost = 0.0
    all_fails = 0

    for r in rows:
        prov, mdl, ctype, calls, inp, outp, tot, cost, fails = r
        all_calls += calls
        all_input += inp
        all_output += outp
        all_total += tot
        all_cost += cost
        all_fails += fails
        print(f"{prov:<10} | {mdl:<24} | {ctype:<10} | {calls:<6} | {inp:<8} | {outp:<8} | {tot:<8} | ${cost:<7.4f} | {fails:<8}")

    print("-" * 105)
    print(f"{'TOTAL':<10} | {'ALL MODELS':<24} | {'ALL':<10} | {all_calls:<6} | {all_input:<8} | {all_output:<8} | {all_total:<8} | ${all_cost:<7.4f} | {all_fails:<8}")
    print("=" * 105)

    con.close()

if __name__ == "__main__":
    generate_daily_token_report()
