import sqlite3

con = sqlite3.connect('data/interviews.db')
cur = con.cursor()

print("--- RECENT LLM CALL RUNS ---")
query = """
SELECT 
    substr(created_at, 1, 16) as time_bucket,
    count(*) as num_calls,
    sum(input_tokens) as in_toks,
    sum(output_tokens) as out_toks,
    sum(total_tokens) as tot_toks
FROM call_logs 
WHERE call_type = 'llm'
GROUP BY time_bucket 
ORDER BY time_bucket DESC 
LIMIT 20
"""
for r in cur.execute(query).fetchall():
    print(r)

print("\n--- TOKEN TOTALS BY PROVIDER & MODEL ---")
query2 = """
SELECT 
    provider,
    model,
    count(*) as num_calls,
    sum(input_tokens) as in_toks,
    sum(output_tokens) as out_toks,
    sum(total_tokens) as tot_toks
FROM call_logs 
WHERE call_type = 'llm'
GROUP BY provider, model
"""
for r in cur.execute(query2).fetchall():
    print(r)
