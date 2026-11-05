#!/usr/bin/env python3
"""
scripts/audit/rescore_12_base_answers.py
Task 4: Re-scores the 12 base answers on both models (qwen/qwen3.8-27b and gemini-3.5-flash-lite)
after rubric anchor tightening, and computes before/after comparison, max absolute difference,
and checks against provisional targets.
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
from scripts.audit.eval_quality import load_12_base_answers, safe_evaluate, calc_0_10_scores, PINNED_MODEL, FALLBACK_MODEL

BEFORE_SCORES = {
    "row_01": {"pinned": 9.1, "fallback": 10.0},
    "row_21": {"pinned": 8.4, "fallback": 8.1},
    "row_13": {"pinned": 1.6, "fallback": 2.8},
    "row_12": {"pinned": 0.0, "fallback": 0.6},
    "row_11": {"pinned": 9.7, "fallback": 10.0},
    "row_04": {"pinned": 8.4, "fallback": 8.4},
    "row_09": {"pinned": 2.5, "fallback": 3.8},
    "row_05": {"pinned": 7.5, "fallback": 9.1},
    "row_08": {"pinned": 9.4, "fallback": 9.4},
    "row_03": {"pinned": 8.8, "fallback": 8.8},
    "row_10": {"pinned": 2.5, "fallback": 4.4},
    "row_02": {"pinned": 0.0, "fallback": 0.6},
}

def main():
    settings = load_settings()
    evaluator = PerAnswerEvaluator(settings=settings)
    base_answers = load_12_base_answers()

    print("=" * 110)
    print("TASK 4: RE-SCORING 12 BASE ANSWERS AFTER RUBRIC ANCHOR TIGHTENING")
    print("=" * 110)

    after_results = []
    diffs = []

    for idx, item in enumerate(base_answers, start=1):
        rid = item["id"]
        role = item["role"]
        tier = item["tier"]
        q = item["question"]
        ans = item["answer"]

        # Call pinned model
        res_p, err_p = safe_evaluate(evaluator, role, "1-3 years", q, ans, override_model=PINNED_MODEL, allow_fallback=False, no_cache=True, run_tag="tight_pinned")
        # Call fallback model
        res_f, err_f = safe_evaluate(evaluator, role, "1-3 years", q, ans, override_model=FALLBACK_MODEL, allow_fallback=False, no_cache=True, run_tag="tight_fallback")

        sc_p = calc_0_10_scores(res_p.scores)[4] if res_p else None
        sc_f = calc_0_10_scores(res_f.scores)[4] if res_f else None

        bef = BEFORE_SCORES[rid]
        diff = round(abs(sc_p - sc_f), 1) if (sc_p is not None and sc_f is not None) else None
        if diff is not None:
            diffs.append(diff)

        after_results.append({
            "id": rid,
            "role": role,
            "tier": tier,
            "before_p": bef["pinned"],
            "before_f": bef["fallback"],
            "after_p": sc_p,
            "after_f": sc_f,
            "diff": diff
        })

        p_str = f"{sc_p:.1f}" if sc_p is not None else "ERR"
        f_str = f"{sc_f:.1f}" if sc_f is not None else "ERR"
        diff_str = f"{diff:.1f}" if diff is not None else "N/A"
        print(f"[{idx:2d}/12] {rid:<7} | {tier:<9} | Before: P={bef['pinned']:.1f}, F={bef['fallback']:.1f} => After: P={p_str}, F={f_str} (Diff={diff_str})")

    # Table
    print("\n" + "=" * 110)
    print(f"{'ID':<7} | {'Role':<18} | {'Tier':<9} | {'Bef(Pin)':<8} | {'Bef(Fall)':<9} | {'Aft(Pin)':<8} | {'Aft(Fall)':<9} | {'Diff'}")
    print("-" * 110)
    for r in after_results:
        p_str = f"{r['after_p']:.1f}" if r['after_p'] is not None else "ERR"
        f_str = f"{r['after_f']:.1f}" if r['after_f'] is not None else "ERR"
        diff_str = f"{r['diff']:.1f}" if r['diff'] is not None else "N/A"
        print(f"{r['id']:<7} | {r['role']:<18} | {r['tier']:<9} | {r['before_p']:<8.1f} | {r['before_f']:<9.1f} | {p_str:<8} | {f_str:<9} | {diff_str}")
    print("=" * 110)

    if diffs:
        mean_diff = round(sum(diffs) / len(diffs), 2)
        max_diff = round(max(diffs), 2)
        print(f"\nModel Agreement Metrics:")
        print(f"  Mean Absolute Difference (MAD): {mean_diff:.2f}")
        print(f"  Max Absolute Difference:        {max_diff:.2f}")

    # Check targets (excluding mislabelled row_05):
    # strong >= 8.0, mediocre 4.0-7.0, weak <= 3.0, off-topic <= 2.0
    print("\nPROVISIONAL TARGETS EVALUATION:")
    strong_rows = [r for r in after_results if r["tier"] == "strong"]
    med_rows = [r for r in after_results if r["tier"] == "mediocre"]
    weak_rows = [r for r in after_results if r["tier"] == "weak"]
    off_rows = [r for r in after_results if r["tier"] == "off-topic" and r["id"] != "row_05"]

    s_p_min = min(r["after_p"] for r in strong_rows if r["after_p"] is not None)
    s_f_min = min(r["after_f"] for r in strong_rows if r["after_f"] is not None)
    m_p_max = max(r["after_p"] for r in med_rows if r["after_p"] is not None)
    m_f_max = max(r["after_f"] for r in med_rows if r["after_f"] is not None)
    m_p_min = min(r["after_p"] for r in med_rows if r["after_p"] is not None)
    m_f_min = min(r["after_f"] for r in med_rows if r["after_f"] is not None)
    w_p_max = max(r["after_p"] for r in weak_rows if r["after_p"] is not None)
    w_f_max = max(r["after_f"] for r in weak_rows if r["after_f"] is not None)
    o_p_max = max(r["after_p"] for r in off_rows if r["after_p"] is not None)
    o_f_max = max(r["after_f"] for r in off_rows if r["after_f"] is not None)

    print(f"  Strong (target >= 8.0):     Pinned min={s_p_min:.1f}, Fallback min={s_f_min:.1f} -> {'PASS' if s_p_min>=8.0 and s_f_min>=8.0 else 'NEEDS HUMAN'}")
    print(f"  Mediocre (target 4.0-7.0):  Pinned range=[{m_p_min:.1f}, {m_p_max:.1f}], Fallback range=[{m_f_min:.1f}, {m_f_max:.1f}]")
    print(f"  Weak (target <= 3.0):       Pinned max={w_p_max:.1f}, Fallback max={w_f_max:.1f} -> {'PASS' if w_p_max<=3.0 and w_f_max<=3.0 else 'NEEDS HUMAN'}")
    print(f"  Off-topic (target <= 2.0):  Pinned max={o_p_max:.1f}, Fallback max={o_f_max:.1f} -> {'PASS' if o_p_max<=2.0 and o_f_max<=2.0 else 'NEEDS HUMAN'}")
    gap_p = round(s_p_min - m_p_max, 1)
    gap_f = round(s_f_min - m_f_max, 1)
    print(f"  Strong - Mediocre Gap (>= 1.5): Pinned gap={gap_p:.1f}, Fallback gap={gap_f:.1f}")

if __name__ == "__main__":
    main()
