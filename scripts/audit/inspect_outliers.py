#!/usr/bin/env python3
"""
scripts/audit/inspect_outliers.py
TASK 1: Investigate the outliers for Prompt O1
Rows to inspect:
- row_05 (Sales off-topic)
- row_13 (CS weak)
- row_09 (Sales weak)
- row_10 (SWE weak)
- row_21 (CS mediocre)
- row_04 (Sales mediocre)
- row_03 (SWE mediocre)
"""

import os
import sys
import csv
import json

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from backend.interview.evaluator import likert_1_5_to_0_10

CACHE_FILE = os.path.join(REPO_ROOT, "data", "eval_quality_cache.json")
CSV_PATH = os.path.join(REPO_ROOT, "data", "golden_set", "for_human_scoring_v2.csv")

TARGET_IDS = ["row_05", "row_13", "row_09", "row_10", "row_21", "row_04", "row_03"]

def main():
    with open(CSV_PATH, mode="r", encoding="utf-8") as f:
        csv_rows = {r["row_id"]: r for r in csv.DictReader(f)}
    
    with open(CACHE_FILE, mode="r", encoding="utf-8") as f:
        cache = json.load(f)

    print("=" * 100)
    print("TASK 1: OUTLIER INVESTIGATION (QUESTION, ANSWER, SCORES & REASON QUOTES ON BOTH MODELS)")
    print("=" * 100)

    for rid in TARGET_IDS:
        r = csv_rows.get(rid)
        if not r:
            print(f"Row {rid} not found in CSV!")
            continue
        
        role = r["role"]
        q_text = r["question_text"]
        a_text = r["answer_text"]
        
        role_label = role.replace("_", " ").title()

        # Find pinned and fallback entries in cache
        pinned_key = f"qwen/qwen3.8-27b::{role_label}::{q_text}::{a_text}::"
        fallback_key = f"gemini-3.5-flash-lite::{role_label}::{q_text}::{a_text}::"

        pinned_data = cache.get(pinned_key)
        fallback_data = cache.get(fallback_key)

        print(f"\n==========================================================================================")
        print(f"ROW ID: {rid} | ROLE: {role_label}")
        print(f"==========================================================================================")
        print(f"QUESTION:\n  {q_text}\n")
        print(f"ANSWER:\n  {a_text}\n")

        print("--- PINNED MODEL: qwen/qwen3.8-27b ---")
        if pinned_data:
            sc = pinned_data["scores"]
            ev = pinned_data.get("evidence", {})
            r_010 = likert_1_5_to_0_10(sc.get('relevance'))
            d_010 = likert_1_5_to_0_10(sc.get('depth_and_evidence'))
            s_010 = likert_1_5_to_0_10(sc.get('structure_and_clarity'))
            p_010 = likert_1_5_to_0_10(sc.get('professionalism'))
            q_sc = round((r_010 + d_010 + s_010 + p_010) / 4.0, 1)
            print(f"  Scores (0-10): Rel={r_010}, Dep={d_010}, Struct={s_010}, Prof={p_010} => Question Score={q_sc}")
            print(f"  Raw Likert (1-5): {sc}")
            print(f"  Evidence / Reason Quotes:")
            for k, v in ev.items():
                print(f"    - {k}: {v}")
        else:
            print("  [Not found in cache]")

        print("\n--- FALLBACK MODEL: gemini-3.5-flash-lite ---")
        if fallback_data:
            sc = fallback_data["scores"]
            ev = fallback_data.get("evidence", {})
            r_010 = likert_1_5_to_0_10(sc.get('relevance'))
            d_010 = likert_1_5_to_0_10(sc.get('depth_and_evidence'))
            s_010 = likert_1_5_to_0_10(sc.get('structure_and_clarity'))
            p_010 = likert_1_5_to_0_10(sc.get('professionalism'))
            q_sc = round((r_010 + d_010 + s_010 + p_010) / 4.0, 1)
            print(f"  Scores (0-10): Rel={r_010}, Dep={d_010}, Struct={s_010}, Prof={p_010} => Question Score={q_sc}")
            print(f"  Raw Likert (1-5): {sc}")
            print(f"  Evidence / Reason Quotes:")
            for k, v in ev.items():
                print(f"    - {k}: {v}")
        else:
            print("  [Not found in cache]")

if __name__ == "__main__":
    main()
