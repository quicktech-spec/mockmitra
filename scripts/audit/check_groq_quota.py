import os
import sys
from groq import Groq
from backend.config import load_settings

settings = load_settings()
key = settings.groq_api_key
if not key:
    print("GROQ_API_KEY is not set.")
    sys.exit(1)

client = Groq(api_key=key)
# Tiny call with raw response to inspect headers
raw_resp = client.chat.completions.with_raw_response.create(
    model="qwen/qwen3.8-27b",
    messages=[{"role": "user", "content": "hi"}],
    max_tokens=2
)

headers = raw_resp.headers
print("=== GROQ RATE LIMIT HEADERS ===")
for h in [
    "x-ratelimit-limit-tokens",
    "x-ratelimit-remaining-tokens",
    "x-ratelimit-reset-tokens",
    "x-ratelimit-limit-requests",
    "x-ratelimit-remaining-requests",
    "x-ratelimit-reset-requests"
]:
    print(f"{h}: {headers.get(h, 'N/A')}")

completion = raw_resp.parse()
usage = completion.usage
print("\n=== TINY CALL USAGE ===")
print(f"prompt_tokens: {usage.prompt_tokens}")
print(f"completion_tokens: {usage.completion_tokens}")
print(f"total_tokens: {usage.total_tokens}")
