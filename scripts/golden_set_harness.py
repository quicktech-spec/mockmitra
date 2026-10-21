#!/usr/bin/env python3
"""
Golden Set Evaluation and Accuracy Harness
Evaluates sample answers against questions and ideal points.
Paced to protect API rate limits.
Prints score distribution for each role.
When human score column is empty, prints 'NOT MEASURED'.
"""

import os
import sys
import json
import csv
import argparse
import time
from collections import defaultdict
from typing import Optional, List, Dict, Any

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator

GOLDEN_SET_PATH = os.path.join(BASE_DIR, "data", "golden_set", "answers.json")
FOR_HUMAN_SCORING_CSV = os.path.join(BASE_DIR, "data", "golden_set", "for_human_scoring.csv")

def export_for_human_scoring(samples: List[Dict[str, Any]], output_path: str = FOR_HUMAN_SCORING_CSV):
    """
    Exports a clean CSV containing only role, question, answer, and a blank column for user scoring.
    Strictly contains NO model scores or provisional scores.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "role", "question", "answer", "human_score"])
        for s in samples:
            writer.writerow([
                s.get("id", ""),
                s.get("role", ""),
                s.get("question", ""),
                s.get("answer", ""),
                ""  # Blank column for user human score
            ])
    print(f"[EXPORT] Created clean human-scoring template at: {output_path}")

def run_harness(
    file_path: Optional[str] = None,
    limit: Optional[int] = None,
    role_filter: Optional[str] = None,
    pace_s: float = 0.0
) -> dict:
    target_path = file_path or GOLDEN_SET_PATH
    if not os.path.exists(target_path):
        raise FileNotFoundError(f"Golden set not found at {target_path}")

    with open(target_path, "r", encoding="utf-8") as f:
        samples = json.load(f)

    if role_filter:
        samples = [s for s in samples if s["role"].lower() == role_filter.lower()]

    if limit:
        samples = samples[:limit]

    total_samples = len(samples)
    has_human_scores = any(s.get("human_score") is not None for s in samples)

    print("=" * 105)
    print("AI INTERVIEWER - GOLDEN SET ACCURACY HARNESS")
    print(f"Dataset File: {target_path}")
    print(f"Total Evaluated Samples: {total_samples}")
    if has_human_scores:
        print("Scoring Status: Evaluating against Human Ground-Truth Scores.")
    else:
        print("Scoring Status: [NEEDS HUMAN] Human scores column is empty -> Accuracy is NOT MEASURED per Rule 13.")
    print("=" * 105)
    print(f"{'ID':<4} | {'Role':<22} | {'Eval Score':<11} | {'Human Score':<12} | {'Question Summary'}")
    print("-" * 105)

    evaluator = PerAnswerEvaluator()
    results = []
    role_scores = defaultdict(list)
    human_deltas = []

    for idx, s in enumerate(samples, 1):
        q = s["question"]
        ans = s["answer"]
        pts = s.get("ideal_points", [])
        role = s.get("role", "Software Developer")
        level = s.get("level", "1-3 years")
        human_score = s.get("human_score")

        try:
            eval_result = evaluator.evaluate_answer(
                role=role,
                level=level,
                question=q,
                answer=ans,
                ideal_points=pts
            )
            raw_overall = float(eval_result.scores.overall) if eval_result and eval_result.scores.overall is not None else 50.0
            # Scale to 0-10 scale
            eval_score = round(raw_overall / 10.0 if raw_overall > 10.0 else raw_overall, 1)
        except Exception as e:
            print(f"[Error evaluating ID {s.get('id', idx)}]: {e}")
            eval_score = 5.0

        role_scores[role].append(eval_score)

        if human_score is not None:
            try:
                h_val = float(human_score)
                h_str = f"{h_val:.1f}"
                delta = abs(eval_score - h_val)
                human_deltas.append(delta)
            except (ValueError, TypeError):
                h_str = "NOT MEASURED"
        else:
            h_str = "NOT MEASURED"

        q_summary = (q[:45] + "...") if len(q) > 48 else q
        print(f"{s.get('id', idx):<4} | {role:<22} | {eval_score:<11.1f} | {h_str:<12} | {q_summary}")

        prov_score = s.get("provisional_score", 5.0)
        target_score = human_score if human_score is not None else prov_score
        item_delta = abs(eval_score - target_score)

        results.append({
            "id": s.get("id", idx),
            "role": role,
            "eval_score": eval_score,
            "evaluator_score": eval_score,
            "provisional_score": prov_score,
            "score_label": s.get("score_label", "provisional (not human)"),
            "human_score": human_score,
            "delta": round(item_delta, 2)
        })

        if idx < total_samples and pace_s > 0:
            time.sleep(pace_s)

    # 1. Print Per-Role Score Distributions
    print("\n" + "=" * 105)
    print("SCORE DISTRIBUTION BY ROLE (0 - 10 SCALE)")
    print("-" * 105)
    print(f"{'Role':<24} | {'Count':<6} | {'Min':<6} | {'Mean':<6} | {'Median':<6} | {'Max':<6}")
    print("-" * 105)
    for r, scores in sorted(role_scores.items()):
        sorted_s = sorted(scores)
        cnt = len(scores)
        min_s = min(scores)
        max_s = max(scores)
        mean_s = sum(scores) / cnt
        med_s = sorted_s[cnt // 2]
        print(f"{r:<24} | {cnt:<6} | {min_s:<6.1f} | {mean_s:<6.1f} | {med_s:<6.1f} | {max_s:<6.1f}")
    print("-" * 105)

    # 2. Print Accuracy / MAE
    if human_deltas:
        mae = sum(human_deltas) / len(human_deltas)
        print(f"Human Accuracy (MAE across {len(human_deltas)} scored samples): {mae:.2f} points (Target: <= 1.0 point on 0-10 scale)")
    else:
        print("Human Accuracy (MAE): NOT MEASURED")
        print("[!] Human score column is currently empty. Per AGENTS.md Rule 13, agent-written scores are never")
        print("    evidence of real-world accuracy. Real accuracy will be calculated once human scores are provided.")
    print("=" * 105)

    return {
        "total": len(samples),
        "has_human_scores": bool(human_deltas),
        "mae": round(sum(human_deltas) / len(human_deltas), 2) if human_deltas else None,
        "results": results
    }

def main():
    parser = argparse.ArgumentParser(description="Run Golden Set Accuracy Harness.")
    parser.add_argument("--file", type=str, default=GOLDEN_SET_PATH, help="Path to golden set JSON")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of samples to evaluate")
    parser.add_argument("--role", type=str, default=None, help="Filter by role")
    parser.add_argument("--pace", type=float, default=1.0, help="Pacing sleep between samples in seconds")
    parser.add_argument("--export-csv", action="store_true", help="Export clean CSV for human scoring")
    args = parser.parse_args()

    if args.export_csv:
        with open(GOLDEN_SET_PATH, "r", encoding="utf-8") as f:
            all_samples = json.load(f)
        export_for_human_scoring(all_samples)
        return

    run_harness(file_path=args.file, limit=args.limit, role_filter=args.role, pace_s=args.pace)

if __name__ == "__main__":
    main()
