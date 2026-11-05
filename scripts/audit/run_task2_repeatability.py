#!/usr/bin/env python3
"""
scripts/audit/run_task2_repeatability.py
Executes Prompt O1 TASK 2:
- Re-runs E1 repeatability with cache DISABLED (4 answers x 3 repeats = 12 calls) with pinned model (qwen/qwen3.8-27b).
- Prints per-call call_id, latency, tokens, cache_hit=False; asserts zero cache hits.
- Reports real std dev.
- Prints raw per-dimension scores of the 3 E8 variants (English, Hinglish, mixed) with call ids and cache flags.
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from dotenv import load_dotenv
load_dotenv(os.path.join(REPO_ROOT, ".env"))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from backend.config import load_settings
from backend.interview.evaluator import PerAnswerEvaluator
from scripts.audit.eval_quality import load_12_base_answers, run_e1_repeatability, run_e8_hinglish

def main():
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)
    base_answers = load_12_base_answers()

    print("=" * 100)
    print("TASK 2: RE-RUN E1 REPEATABILITY & E8 HINGLISH WITH CACHE DISABLED")
    print("=" * 100)

    # 1. E1 Repeatability with cache disabled
    res_e1 = run_e1_repeatability(evaluator, base_answers, no_cache=True)

    # 2. E8 Hinglish with cache disabled
    res_e8 = run_e8_hinglish(evaluator, base_answers, no_cache=True)

    print("\n" + "=" * 100)
    print("TASK 2 SUMMARY")
    print(f"E1 Repeatability Status: {res_e1['status']} | Measured: {res_e1['measured']}")
    print(f"E8 Hinglish Status:      {res_e8['status']} | Measured: {res_e8['measured']}")
    print("=" * 100)

if __name__ == "__main__":
    main()
