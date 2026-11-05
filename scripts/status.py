#!/usr/bin/env python3
"""
scripts/status.py
Status & Performance Scorecard Generator for Prompt S1.
Reads and prints docs/status/SCORECARD.md or runs status validation.
Exposes daily budget tracker (no keys).
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

SCORECARD_PATH = os.path.join(REPO_ROOT, "docs", "status", "SCORECARD.md")

def print_daily_budgets():
    try:
        from backend.config import load_settings
        from backend.llm.rate_limiter import get_rate_limiter
        settings = load_settings()
        limiter = get_rate_limiter(settings)
        budgets = limiter.get_all_daily_budgets()

        print("\n" + "=" * 90)
        print("DAILY MODEL BUDGET TRACKER (UTC DAY)")
        print("=" * 90)
        print(f"{'Model':<25} | {'Tokens/Units':<14} | {'Budget (85%)':<14} | {'Limit':<10} | {'Usage %':<9} | {'Status':<10}")
        print("-" * 90)
        for model, info in budgets.items():
            print(f"{model:<25} | {info['tokens_used']:<14} | {info['tokens_budget']:<14} | {info['tokens_limit']:<10} | {info['tokens_pct']:>7.1f}% | {info['status']:<10}")
        print("=" * 90 + "\n")
    except Exception as e:
        print(f"Warning: could not load daily budgets: {e}", file=sys.stderr)

def main():
    if os.path.exists(SCORECARD_PATH):
        with open(SCORECARD_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        print(content)
    else:
        print(f"Notice: Scorecard not found at {SCORECARD_PATH}")

    # Expose daily budget tracker (no keys) per Task 3
    print_daily_budgets()

if __name__ == "__main__":
    main()
