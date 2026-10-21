#!/usr/bin/env python3
"""
Golden Set Evaluation and Accuracy Harness
Evaluates sample answers against questions and ideal points,
comparing model scores to human scores (or provisional scores if human scores are pending).
"""

import os
import sys
import json
import argparse
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

GOLDEN_SET_PATH = os.path.join(BASE_DIR, "data", "golden_set", "answers.json")

def run_harness(limit: int = None, role_filter: str = None) -> dict:
    if not os.path.exists(GOLDEN_SET_PATH):
        raise FileNotFoundError(f"Golden set not found at {GOLDEN_SET_PATH}")

    with open(GOLDEN_SET_PATH, "r", encoding="utf-8") as f:
        samples = json.load(f)

    if role_filter:
        samples = [s for s in samples if s["role"].lower() == role_filter.lower()]

    if limit:
        samples = samples[:limit]

    total_samples = len(samples)
    has_any_human = any(s.get("human_score") is not None for s in samples)

    print("=" * 105)
    print(f"AI INTERVIEWER - GOLDEN SET ACCURACY HARNESS")
    print(f"Total Evaluated Samples: {total_samples}")
    if has_any_human:
        print("Status: Evaluating against Human Scores.")
    else:
        print("Status: [NEEDS HUMAN] Evaluating against 'provisional (not human)' baseline scores.")
    print("=" * 105)
    print(f"{'ID':<4} | {'Role':<18} | {'Eval':<6} | {'Provisional (Not Human)':<24} | {'Human':<6} | {'Delta':<6} | {'Question Summary'}")
    print("-" * 105)

    evaluator = PerAnswerEvaluator()
    deltas = []
    results = []

    for idx, s in enumerate(samples, 1):
        q = s["question"]
        ans = s["answer"]
        pts = s["ideal_points"]
        role = s.get("role", "Software Developer")
        level = s.get("level", "1-3 years")
        prov_score = s.get("provisional_score", 5.0)
        human_score = s.get("human_score")

        t0 = time.perf_counter()
        try:
            eval_result = evaluator.evaluate_answer(
                role=role,
                level=level,
                question=q,
                answer=ans,
                ideal_points=pts
            )
            raw_overall = float(eval_result.scores.overall) if eval_result and eval_result.scores.overall is not None else 50.0
            eval_score = round(raw_overall / 10.0 if raw_overall > 10.0 else raw_overall, 1)
        except Exception as e:
            print(f"[Error evaluating ID {s['id']}]: {e}")
            eval_score = 5.0

        latency = (time.perf_counter() - t0) * 1000

        target_score = human_score if human_score is not None else prov_score
        delta = abs(eval_score - target_score)
        deltas.append(delta)

        h_str = f"{human_score:.1f}" if human_score is not None else "PENDING"
        p_str = f"{prov_score:.1f} (provisional)"
        q_summary = (q[:34] + "...") if len(q) > 37 else q

        print(f"{s['id']:<4} | {role:<18} | {eval_score:<6.1f} | {p_str:<24} | {h_str:<6} | {delta:<6.2f} | {q_summary}")

        results.append({
            "id": s["id"],
            "role": role,
            "evaluator_score": eval_score,
            "provisional_score": prov_score,
            "score_label": s.get("score_label", "provisional (not human)"),
            "human_score": human_score,
            "delta": round(delta, 2),
            "latency_ms": round(latency, 1)
        })

    mae = sum(deltas) / len(deltas) if deltas else 0.0

    print("-" * 105)
    print(f"Mean Absolute Error (MAE): {mae:.2f} points (Target: <= 1.0 point on 0-10 scale)")
    if not has_any_human:
        print("[!] Human scores column currently PENDING. Marked: NEEDS HUMAN per AGENTS.md Rule 9.")
    print("=" * 105)

    return {
        "total": len(samples),
        "mae": round(mae, 2),
        "has_human_scores": has_any_human,
        "results": results
    }

def main():
    parser = argparse.ArgumentParser(description="Run Golden Set Accuracy Harness.")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of samples to evaluate")
    parser.add_argument("--role", type=str, default=None, help="Filter by role")
    args = parser.parse_args()

    run_harness(limit=args.limit, role_filter=args.role)

if __name__ == "__main__":
    main()
