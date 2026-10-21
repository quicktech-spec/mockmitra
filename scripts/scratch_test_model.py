import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.config import load_settings
from groq import Groq

s = load_settings()
client = Groq(api_key=s.groq_api_key)

for m in ["openai/gpt-oss-20b", "openai/gpt-oss-120b", "qwen/qwen3.8-27b"]:
    print(f"\n--- Testing model: {m} ---")
    try:
        t0 = time.time()
        resp = client.chat.completions.create(
            model=m,
            messages=[
                {"role": "system", "content": "You output JSON strictly: {\"status\": \"ok\", \"score\": 4.0}"},
                {"role": "user", "content": "Return the JSON"}
            ],
            response_format={"type": "json_object"},
            max_tokens=200
        )
        content = resp.choices[0].message.content
        reasoning = getattr(resp.choices[0].message, "reasoning", None)
        print(f"Success in {time.time()-t0:.2f}s:")
        print(f"Content: {repr(content)}")
        print(f"Reasoning: {repr(reasoning)}")
    except Exception as e:
        print(f"Failed: {e}")
