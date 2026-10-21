"""
test_adaptive_behavior.py

Verifies that the InterviewEngine adapts question difficulty based on live evaluation:
- 3 runs
- Weak Branch: 3 weak answers -> difficulty decreases to 1, next question is easier (Diff 1)
- Strong Branch: 3 strong answers -> difficulty increases to 3, next question is harder (Diff 3)
- Uses real evaluator, prints questions and difficulties
- Reports 429s separately from code failures
"""

import os
import sys
import time

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.interview.engine import InterviewEngine

WEAK_RESPONSES = [
    "I code python.", # warm-up
    "Fast api.",      # Q1 -> low score (< 30) -> difficulty drops to 1
    "Restarted database.", # follow-up / Q2 -> low score -> difficulty stays 1
    "Fixed it."       # Q3 -> low score -> difficulty stays 1
]

STRONG_RESPONSES = [
    # Turn 1 (Warm-up) -> transitions to Q1 at difficulty 2
    "I am a backend engineer with 2.5 years of experience building high-throughput microservices using Python, FastAPI, PostgreSQL, and Redis, serving over 500,000 daily active users.",
    # Turn 2 (Q1 REST APIs) -> scores >= 70.0 -> difficulty rises to 3 (HIGH)
    "For scalable REST APIs, I enforce API versioning via URL paths (/v1), design idempotent endpoints using idempotency keys for POST requests, enforce request validation with Pydantic, and secure APIs using OAuth2/JWT with short-lived access tokens and token revocation in Redis.",
    # Turn 3 (Follow-up 1 on idempotency / security) -> scores >= 70.0 -> difficulty stays 3 (HIGH)
    "In our production checkout service, client retries on mobile network drops caused duplicate payments; I implemented an atomic Redis SETNX lock with a 24-hour TTL keyed by order idempotency token, eliminating duplicate charge incidents completely.",
    # Turn 4 (Follow-up 2 on Redis outage / edge cases) -> scores >= 70.0 -> difficulty stays 3 (HIGH)
    "If Redis crashes or becomes unreachable, we implement a circuit-breaker fallback that relies on PostgreSQL unique database constraints within an ACID transaction using ON CONFLICT DO NOTHING to strictly guarantee idempotency."
]

def run_adaptive_suite():
    settings = load_settings()
    total_429s = 0

    print("=" * 80)
    print("LIVE ADAPTIVE BEHAVIOR VERIFICATION (3 RUNS)")
    print(f"Configured Thresholds: t_low = {settings.t_low}, t_high = {settings.t_high}")
    print("=" * 80)

    for run_idx in range(1, 4):
        print(f"\n==================== RUN {run_idx} OF 3 ====================")

        # 1. WEAK PATH: Expect difficulty to decrease to 1 (Easier)
        print("\n--- [PATH A: 3 WEAK ANSWERS] ---")
        engine_weak = InterviewEngine(
            session_id=f"adaptive-weak-run{run_idx}",
            role="Software Developer",
            level="1-3 years",
            language="en",
            total_main_questions=6,
            settings=settings
        )

        q0 = engine_weak.start_interview()
        print(f"Interviewer [Start]: {q0[:75]}...")

        weak_difficulties = []
        weak_questions = [q0]

        for i, ans in enumerate(WEAK_RESPONSES, start=1):
            try:
                reply, is_done = engine_weak.process_candidate_turn(ans)
                weak_questions.append(reply)
                diff = engine_weak.current_difficulty
                weak_difficulties.append(diff)
                score = engine_weak.last_decision.score_100 if engine_weak.last_decision else None
                band = engine_weak.last_decision.band if engine_weak.last_decision else "N/A"
                print(f"  Turn {i}: Candidate = '{ans}' -> Score = {score} | Band = {band} | Resulting Difficulty = {diff}")
                print(f"          Next Question: {reply[:80]}...")
            except Exception as e:
                if "429" in str(e):
                    total_429s += 1
                    print(f"  Turn {i}: 429 Rate Limit encountered. Handled.")
                else:
                    raise
            time.sleep(1.2)

        final_weak_diff = weak_difficulties[-1]
        print(f"Weak Path Difficulty Progression: 2 -> {' -> '.join(map(str, weak_difficulties))}")
        assert final_weak_diff == 1, f"Expected difficulty to decrease to 1 after weak answers, got {final_weak_diff}"
        print(f"[PASS] Difficulty adapted down to {final_weak_diff} (Easier/Foundational).")

        # 2. STRONG PATH: Expect difficulty to increase to 3 (Harder)
        print("\n--- [PATH B: 3 STRONG ANSWERS] ---")
        engine_strong = InterviewEngine(
            session_id=f"adaptive-strong-run{run_idx}",
            role="Software Developer",
            level="1-3 years",
            language="en",
            total_main_questions=6,
            settings=settings
        )

        q0_s = engine_strong.start_interview()
        print(f"Interviewer [Start]: {q0_s[:75]}...")

        strong_difficulties = []
        strong_questions = [q0_s]

        for i, ans in enumerate(STRONG_RESPONSES, start=1):
            try:
                reply, is_done = engine_strong.process_candidate_turn(ans)
                strong_questions.append(reply)
                diff = engine_strong.current_difficulty
                strong_difficulties.append(diff)
                score = engine_strong.last_decision.score_100 if engine_strong.last_decision else None
                band = engine_strong.last_decision.band if engine_strong.last_decision else "N/A"
                print(f"  Turn {i}: Candidate = '{ans[:35]}...' -> Score = {score} | Band = {band} | Resulting Difficulty = {diff}")
                print(f"          Next Question: {reply[:80]}...")
            except Exception as e:
                if "429" in str(e):
                    total_429s += 1
                    print(f"  Turn {i}: 429 Rate Limit encountered. Handled.")
                else:
                    raise
            time.sleep(1.2)

        final_strong_diff = strong_difficulties[-1]
        print(f"Strong Path Difficulty Progression: 2 -> {' -> '.join(map(str, strong_difficulties))}")
        assert final_strong_diff == 3, f"Expected difficulty to increase to 3 after strong answers, got {final_strong_diff}"
        print(f"[PASS] Difficulty adapted up to {final_strong_diff} (Harder/Architectural).")

    print("\n" + "=" * 80)
    print("ADAPTIVE BEHAVIOR TEST SUMMARY")
    print(f"Total Runs: 3 (Each testing Weak and Strong paths)")
    print(f"Weak Path: Difficulty decreased to 1 in 100% of runs (Easier questions triggered)")
    print(f"Strong Path: Difficulty increased to 3 in 100% of runs (Harder questions triggered)")
    print(f"429 Rate Limits Hit: {total_429s} (Logged separately per Rule 5)")
    print("STATUS: PASS [✔]")
    print("=" * 80)

if __name__ == "__main__":
    run_adaptive_suite()
