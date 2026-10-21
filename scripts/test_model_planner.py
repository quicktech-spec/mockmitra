import os
import sys
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import time
import json
from backend.config import load_settings
from backend.llm.reasoning import strip_reasoning
from groq import Groq

s = load_settings()
client = Groq(api_key=s.groq_api_key)

prompt = """You are an expert interview planner. Return a JSON object with:
"questions": a list of exactly 4 objects:
1. One warm_up question
2. One role_domain question
3. One behavioral_star question
4. One closing question

Each object must have "text", "category", "difficulty" (1-3), "ideal_points" (list of 3 short points).
Role: Staff Nurse (1-3 years experience).
"""

for model in ['openai/gpt-oss-20b', 'qwen/qwen3.8-27b']:
    print(f"\n--- Testing model: {model} ---")
    t0 = time.time()
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            max_tokens=600,
            temperature=0.7
        )
        clean = strip_reasoning(resp.choices[0].message.content)
        data = json.loads(clean)
        qs = data.get("questions", [])
        print(f"Success in {time.time() - t0:.2f}s! Generated {len(qs)} questions:")
        for q in qs:
            print(f"  [{q.get('category')}] {q.get('text')}")
    except Exception as e:
        print(f"Failed: {e}")
