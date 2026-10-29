import os
import sys
import sqlite3
from groq import Groq
from backend.config import load_settings
from backend.db.call_logger import log_call

def probe_token_accounting():
    settings = load_settings()
    client = Groq(api_key=settings.groq_api_key)
    
    # Check headers before call
    raw1 = client.chat.completions.with_raw_response.create(
        model="qwen/qwen3.8-27b",
        messages=[{"role": "user", "content": "Hello"}],
        max_tokens=5
    )
    h1 = raw1.headers
    rem1 = int(h1.get("x-ratelimit-remaining-tokens", 0))

    # Make second call
    raw2 = client.chat.completions.with_raw_response.create(
        model="qwen/qwen3.8-27b",
        messages=[{"role": "user", "content": "Explain binary search in ten words"}],
        max_tokens=15
    )
    h2 = raw2.headers
    rem2 = int(h2.get("x-ratelimit-remaining-tokens", 0))
    usage2 = raw2.parse().usage
    
    # Log to DB
    log_call(
        call_type="llm",
        provider="groq",
        model="qwen/qwen3.8-27b",
        session_id="token_probe_test",
        organization_id="default_org",
        user_id="default_user",
        input_tokens=usage2.prompt_tokens,
        output_tokens=usage2.completion_tokens,
        latency_ms=100.0,
        key_slot="groq#1"
    )

    con = sqlite3.connect("data/interviews.db")
    cur = con.cursor()
    row = cur.execute("SELECT input_tokens, output_tokens, total_tokens, key_slot FROM call_logs WHERE session_id='token_probe_test' ORDER BY id DESC LIMIT 1").fetchone()
    con.close()

    print(f"Call 2 Usage from Groq response: prompt={usage2.prompt_tokens}, completion={usage2.completion_tokens}, total={usage2.total_tokens}")
    print(f"Logged in DB call_logs: input_tokens={row[0]}, output_tokens={row[1]}, total_tokens={row[2]}, key_slot={row[3]}")
    print(f"Groq Header Tokens Remaining: Before={rem1}, After={rem2} (Difference: {rem1 - rem2})")
    
    matches_db = (row[0] == usage2.prompt_tokens and row[1] == usage2.completion_tokens and row[2] == usage2.total_tokens)
    print(f"Token Accounting Match in call_logs: {'PASS' if matches_db else 'FAIL'}")
    return matches_db

if __name__ == "__main__":
    probe_token_accounting()
