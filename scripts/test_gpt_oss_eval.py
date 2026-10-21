import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

s = load_settings()
s.per_answer_model = "openai/gpt-oss-120b"
evaluator = PerAnswerEvaluator(settings=s)

t0 = time.time()
res = evaluator.evaluate_answer(
    role="Software Developer",
    level="1-3 years",
    question="How do you handle API rate limits?",
    answer="I implement exponential backoff with jitter on the client side and queue requests in Redis.",
    ideal_points=["Exponential backoff", "Queue requests in Redis"]
)
print(f"Evaluated in {time.time()-t0:.2f}s:")
print("Scores:", res.scores.model_dump())
print("Evidence:", res.evidence)
print("Covered:", res.ideal_points_covered)
print("Missed:", res.ideal_points_missed)
