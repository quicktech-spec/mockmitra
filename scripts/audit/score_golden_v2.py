#!/usr/bin/env python3
"""
scripts/audit/score_golden_v2.py

Scores Golden Set v2 answers using the pinned evaluator and writes model-scores CSV.
MANDATORY SAFETY:
- Defaults to --dry-run (zero network calls, prints estimated calls and tokens).
- Live execution requires explicit '--live' flag.
"""

import os
import sys
import csv
import time
import argparse
from typing import Dict, List, Any, Tuple, Optional

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

DEFAULT_INPUT_CSV = os.path.join(REPO_ROOT, "data", "golden_set", "for_human_scoring_v2.csv")
DEFAULT_OUTPUT_CSV = os.path.join(REPO_ROOT, "data", "golden_set", "model_scores_v2.csv")


def estimate_tokens(question: str, answer: str) -> Tuple[int, int]:
    # System prompt ~ 500 tokens
    # Role + guidelines + schema ~ 150 tokens
    # Question ~ len(question.split()) * 1.3
    # Answer ~ len(answer.split()) * 1.3
    prompt_tokens = 650 + int(len(question.split()) * 1.3) + int(len(answer.split()) * 1.3)
    # Output JSON ~ 150 tokens
    completion_tokens = 150
    return prompt_tokens, completion_tokens


def dry_run(input_path: str, model_name: str = "qwen/qwen3.8-27b"):
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input file not found at: {input_path}")

    with open(input_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    n_calls = len(rows)
    total_prompt_tok = 0
    total_comp_tok = 0

    for r in rows:
        q = r.get("question_text", "")
        a = r.get("answer_text", "")
        pt, ct = estimate_tokens(q, a)
        total_prompt_tok += pt
        total_comp_tok += ct

    total_tok = total_prompt_tok + total_comp_tok
    est_runtime = round(n_calls * 1.5, 1)

    print("=" * 75)
    print("AI INTERVIEWER - GOLDEN SET v2 MODEL SCORER (DRY RUN)")
    print("=" * 75)
    print(f"Mode:                    DRY RUN (No live calls made, zero tokens consumed)")
    print(f"Input CSV:               {input_path}")
    print(f"Candidate Answers:       {n_calls}")
    print(f"Evaluator Model:         {model_name} (pinned)")
    print(f"Estimated Calls:         {n_calls}")
    print(f"Estimated Input Tokens:  ~{total_prompt_tok:,}")
    print(f"Estimated Output Tokens: ~{total_comp_tok:,}")
    print(f"Estimated Total Tokens:  ~{total_tok:,}")
    print(f"Estimated Runtime:       ~{est_runtime}s (paced @ 1.5s per answer)")
    print("-" * 75)
    print("To execute live evaluation, re-run with explicit '--live' flag.")
    print("=" * 75)
    return {
        "calls": n_calls,
        "prompt_tokens": total_prompt_tok,
        "completion_tokens": total_comp_tok,
        "total_tokens": total_tok
    }


def live_run(input_path: str, output_path: str, limit: Optional[int] = None, pace_s: float = 1.0):
    from backend.config import load_settings
    from backend.interview.evaluator import PerAnswerEvaluator

    settings = load_settings()
    evaluator = PerAnswerEvaluator()
    model_name = getattr(settings, "evaluator_model", getattr(settings, "per_answer_model", "qwen/qwen3.8-27b"))

    with open(input_path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if limit:
        rows = rows[:limit]

    print("=" * 75)
    print("AI INTERVIEWER - GOLDEN SET v2 MODEL SCORER (LIVE RUN)")
    print(f"Scoring {len(rows)} candidate answers using {model_name}...")
    print("=" * 75)

    scored_records = []
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    for idx, r in enumerate(rows, 1):
        rid = r.get("row_id", f"row_{idx:02d}")
        role = r.get("role", "software_developer")
        q = r.get("question_text", "")
        a = r.get("answer_text", "")

        t0 = time.perf_counter()
        eval_res = evaluator.evaluate_answer(
            role=role,
            level="1-3 years",
            question=q,
            answer=a
        )
        latency = round(time.perf_counter() - t0, 3)

        sb = eval_res.scores
        # Overall score on 1-10 scale
        overall_val = sb.overall if sb.overall is not None else 0.0

        rec = {
            "row_id": rid,
            "role": role,
            "relevance": sb.relevance or 0.0,
            "depth_and_evidence": sb.depth_and_evidence or 0.0,
            "structure_and_clarity": sb.structure_and_clarity or 0.0,
            "professionalism": sb.professionalism or 0.0,
            "overall": round(overall_val, 2),
            "latency_s": latency,
            "model_used": eval_res.model_used
        }
        scored_records.append(rec)
        print(f"[{idx:02d}/{len(rows):02d}] {rid} ({role}): overall={rec['overall']:.2f} (latency: {latency:.2f}s)")

        if idx < len(rows) and pace_s > 0:
            time.sleep(pace_s)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "row_id",
            "role",
            "relevance",
            "depth_and_evidence",
            "structure_and_clarity",
            "professionalism",
            "overall",
            "latency_s",
            "model_used"
        ])
        writer.writeheader()
        writer.writerows(scored_records)

    print(f"\n[DONE] Successfully saved model scores to {output_path}")


def main():
    parser = argparse.ArgumentParser(description="Scores Golden Set v2 answers using pinned evaluator.")
    parser.add_argument("--input", default=DEFAULT_INPUT_CSV, help="Path to input human scoring CSV")
    parser.add_argument("--output", default=DEFAULT_OUTPUT_CSV, help="Path to output model scores CSV")
    parser.add_argument("--live", action="store_true", help="Execute live model calls (default is dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="Execute dry-run estimation only")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of answers to score")
    parser.add_argument("--pace", type=float, default=1.0, help="Seconds to sleep between calls in live mode")

    args = parser.parse_args()

    # Dry-run by default unless explicitly --live
    if not args.live or args.dry_run:
        dry_run(args.input)
        sys.exit(0)
    else:
        live_run(args.input, args.output, limit=args.limit, pace_s=args.pace)


if __name__ == "__main__":
    main()
