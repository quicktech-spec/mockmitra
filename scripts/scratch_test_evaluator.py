import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

s = load_settings()
print("per_answer_model:", getattr(s, "per_answer_model", s.live_chat_model))
evaluator = PerAnswerEvaluator(settings=s)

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

for form, text in [("clean", case["clean"]), ("grammar", case["grammar"]), ("hinglish", case["hinglish"])]:
    t0 = time.time()
    res = evaluator.evaluate_answer(
        role=case["role"],
        level=case["level"],
        question=case["question"],
        answer=text,
        ideal_points=case["ideal_points"]
    )
    print(f"\n[{form}] ({time.time()-t0:.2f}s):")
    print("Scores:", res.scores.model_dump())
    print("Evidence:", res.evidence)
    print("Covered:", res.ideal_points_covered)
    print("Missed:", res.ideal_points_missed)
    time.sleep(2.0)
