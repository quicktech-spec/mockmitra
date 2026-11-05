#!/usr/bin/env python3
"""
scripts/audit/test_e6_e7_task3.py
Evaluates E6 (Filler Robustness) and E7 (STT-Noise Robustness) live under Prompt O1 Task 3.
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
from scripts.audit.eval_quality import load_12_base_answers, run_e6_filler_robustness, run_e7_stt_noise

def main():
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)
    base_answers = load_12_base_answers()

    print("=" * 100)
    print("TASK 3: LIVE RE-RUN OF E6 (FILLER ROBUSTNESS) & E7 (STT-NOISE ROBUSTNESS)")
    print("=" * 100)

    res_e6 = run_e6_filler_robustness(evaluator, base_answers, no_cache=True)
    res_e7 = run_e7_stt_noise(evaluator, base_answers, no_cache=True)

    print("\n" + "=" * 100)
    print("TASK 3 VERDICTS")
    print(f"E6 Filler Robustness:    {res_e6['status']} | Measured: {res_e6['measured']}")
    print(f"E7 STT-Noise Robustness: {res_e7['status']} | Measured: {res_e7['measured']}")
    print("=" * 100)

if __name__ == "__main__":
    main()
