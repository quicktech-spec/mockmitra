import sys
import os
import time
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.config import load_settings
from backend.interview.prompts import LIGHT_PER_ANSWER_SYSTEM_PROMPT
from groq import Groq

s = load_settings()
client = Groq(api_key=s.groq_api_key)

case = {
    "role": "Software Developer",
    "level": "1-3 years",
    "question": "How would you handle a sudden 429 rate limit error when integrating with an external payment gateway during peak traffic?",
    "ideal_points": [
        "Exponential backoff with jitter on client side",
        "Queue non-blocking requests in Redis or message broker",
        "Alert operations channel when retries exceed threshold"
    ],
    "clean": (
        "I would implement an exponential backoff with jitter on the client side, "
        "queue non-blocking requests in Redis, and alert the operations channel if retries exceed 3 attempts."
    ),
    "grammar": (
        "I will implement exponential backoff with jitter on client side, "
        "and I queuing non blocking request inside Redis. Also I alerting operations channel if retry is exceeding 3 attempt."
    ),
    "hinglish": (
        "Main client side pe exponential backoff with jitter implement karunga, "
        "aur non-blocking requests ko Redis me queue kar dunga. Agar 3 attempts se zyada retry exceed hota hai toh operations channel ko alert bhej dunga."
    )
}

sys_prompt = LIGHT_PER_ANSWER_SYSTEM_PROMPT.format(role=case["role"], level=case["level"])

for form, text in [("clean", case["clean"]), ("grammar", case["grammar"]), ("hinglish", case["hinglish"])]:
    user_msg = f"Question: {case['question']}\nExpected Ideal Points:\n" + "\n".join(f"- {p}" for p in case["ideal_points"]) + f"\n\n<candidate_answer>\n{text}\n</candidate_answer>\n\nReturn strictly valid JSON conforming to schema."
    t0 = time.time()
    resp = client.chat.completions.create(
        model="openai/gpt-oss-120b",
        messages=[
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_msg}
        ],
        response_format={"type": "json_object"},
        temperature=0.0,
        max_tokens=1000
    )
    data = json.loads(resp.choices[0].message.content)
    print(f"[{form}] {time.time()-t0:.2f}s:")
    print("Scores:", data.get("scores"))
    print("Evidence:", data.get("evidence"))
    time.sleep(1.0)
