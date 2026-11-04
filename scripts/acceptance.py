#!/usr/bin/env python3
"""
scripts/acceptance.py

Final Full-System Acceptance Test Runner (Prompt N10).
Diagnose only, fix nothing.
Evaluates the entire system from environment (L0) to quota accounting (L6).

Usage:
  python scripts/acceptance.py [--layers L0,L1,...] [--live] [--quick]
"""

import os
import sys
import json
import time
import argparse
import subprocess
import datetime
from typing import List, Dict, Any, Optional

# Ensure repository root is on sys.path
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from tests.acceptance.framework import (
    TestRecord,
    print_test_record,
    analyze_first_failing_layer,
    generate_traceability_table,
    generate_backlog,
    asdict
)
from tests.acceptance.l0_env import run_l0_environment_tests
from tests.acceptance.l1_regr import run_l1_regression_tests
from tests.acceptance.l2_contracts import run_l2_contracts_tests
from tests.acceptance.l3_pipeline import run_l3_pipeline_tests
from tests.acceptance.l4_browser import run_l4_browser_tests
from tests.acceptance.l5_nonfunc import run_l5_non_functional_tests
from tests.acceptance.l6_quota import run_l6_quota_tests

DOCS_DIR = os.path.join(REPO_ROOT, "docs", "final-acceptance")
os.makedirs(DOCS_DIR, exist_ok=True)

def parse_args():
    parser = argparse.ArgumentParser(description="Full-System Acceptance Test Runner")
    parser.add_argument(
        "--layers",
        type=str,
        default="L0,L1,L2,L3,L4,L5,L6",
        help="Comma-separated list of layers to execute (e.g. L0,L1,L2)"
    )
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Execute live network tests (Groq, Gemini, Playwright) within 60k token budget"
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        default=False,
        help="Run fast single-iteration regression without 3x flakiness rerun"
    )
    return parser.parse_args()

def get_git_info() -> Dict[str, str]:
    try:
        p_br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True)
        branch = p_br.stdout.strip()
        p_cm = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, capture_output=True, text=True)
        commit = p_cm.stdout.strip()
        return {"branch": branch, "commit": commit}
    except Exception:
        return {"branch": "unknown", "commit": "unknown"}

def main():
    args = parse_args()
    selected_layers = [l.strip().upper() for l in args.layers.split(",") if l.strip()]
    git_info = get_git_info()

    start_dt = datetime.datetime.now(datetime.timezone.utc)
    start_time_utc = start_dt.isoformat()
    t_start = time.perf_counter()

    print("=" * 80)
    print("FINAL FULL-SYSTEM ACCEPTANCE TEST EXECUTION (S2)")
    print(f"Date/Time (UTC) : {start_time_utc}")
    print(f"Git Revision    : {git_info['branch']}@{git_info['commit'][:10]}")
    print(f"Selected Layers : {', '.join(selected_layers)}")
    print(f"Live Execution  : {'ENABLED (Budget: <= 60,000 tokens)' if args.live else 'DISABLED (Offline Only)'}")
    print(f"Quick Mode      : {'ENABLED' if args.quick else 'DISABLED'}")
    print("=" * 80)
    print()

    all_records: List[TestRecord] = []
    layer_counts: Dict[str, Dict[str, int]] = {}

    for layer_name in ["L0", "L1", "L2", "L3", "L4", "L5", "L6"]:
        layer_counts[layer_name] = {"PASS": 0, "FAIL": 0, "SKIPPED": 0, "NOT BUILT": 0}
        if layer_name not in selected_layers:
            continue

        print(f"\n>>> EXECUTING LAYER {layer_name}...")
        records: List[TestRecord] = []

        if layer_name == "L0":
            records = run_l0_environment_tests()
        elif layer_name == "L1":
            records = run_l1_regression_tests(quick=args.quick)
        elif layer_name == "L2":
            records = run_l2_contracts_tests(live=args.live)
        elif layer_name == "L3":
            records = run_l3_pipeline_tests()
        elif layer_name == "L4":
            records = run_l4_browser_tests(live=args.live)
        elif layer_name == "L5":
            records = run_l5_non_functional_tests()
        elif layer_name == "L6":
            records = run_l6_quota_tests(start_time=start_dt)

        for r in records:
            all_records.append(r)
            if r.status == "PASS":
                layer_counts[layer_name]["PASS"] += 1
            elif r.status.startswith("FAIL"):
                layer_counts[layer_name]["FAIL"] += 1
            elif r.status.startswith("NOT BUILT"):
                layer_counts[layer_name]["NOT BUILT"] += 1
            else:
                layer_counts[layer_name]["SKIPPED"] += 1

            print_test_record(r)

    total_duration = time.perf_counter() - t_start

    # Localisation analysis
    localisation_insights = analyze_first_failing_layer(all_records)

    # Traceability matrix
    traceability_md = generate_traceability_table(all_records)
    trace_path = os.path.join(DOCS_DIR, "traceability.md")
    with open(trace_path, "w", encoding="utf-8") as f:
        f.write("# Acceptance Test Traceability Matrix (Requirements R01 - R19)\n\n")
        f.write(traceability_md + "\n")

    # Ranked Backlog
    backlog_items = generate_backlog(all_records)

    # Quota token sum
    total_tokens_used = sum(r.tokens_used for r in all_records)

    # Flakiness info
    flakiness_record = next((r for r in all_records if r.id == "T-L1-REGR-02"), None)
    flakiness_str = flakiness_record.actual if flakiness_record else "Not executed"

    # Generate REPORT.md
    report_md_lines = []
    report_md_lines.append("# Final Full-System Acceptance Test Report (N10)")
    report_md_lines.append(f"- **Execution Timestamp (UTC)**: `{start_time_utc}`")
    report_md_lines.append(f"- **Git Branch**: `{git_info['branch']}`")
    report_md_lines.append(f"- **Git Commit Hash**: `{git_info['commit']}`")
    report_md_lines.append(f"- **Models & Providers Evaluated**: Groq Whisper Turbo (STT), Qwen 2.5 32B / 70B (LLM & Evaluator), Kokoro ONNX (TTS), Edge-TTS (Fallback)")
    report_md_lines.append(f"- **Total Live Tokens Recorded**: `{total_tokens_used}` (Budget limit: 60,000)")
    report_md_lines.append(f"- **Total Duration**: `{total_duration:.2f}s`\n")

    report_md_lines.append("## 1. Layer-by-Layer Summary")
    report_md_lines.append("| Layer | Description | PASS | FAIL | SKIPPED | NOT BUILT | Total |")
    report_md_lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for l_name in ["L0", "L1", "L2", "L3", "L4", "L5", "L6"]:
        c = layer_counts.get(l_name, {"PASS": 0, "FAIL": 0, "SKIPPED": 0, "NOT BUILT": 0})
        tot = c["PASS"] + c["FAIL"] + c["SKIPPED"] + c.get("NOT BUILT", 0)
        report_md_lines.append(f"| **{l_name}** | Layer {l_name} | {c['PASS']} | {c['FAIL']} | {c['SKIPPED']} | {c.get('NOT BUILT', 0)} | {tot} |")

    report_md_lines.append("\n## 2. Test Execution Matrix")
    report_md_lines.append("| Test ID | Req | Status | Expected | Actual | Evidence |")
    report_md_lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    for r in all_records:
        clean_ev = r.evidence.replace("\n", " ")[:80]
        report_md_lines.append(f"| `{r.id}` | `{r.requirement_id}` | **{r.status}** | {r.expected} | {r.actual} | {clean_ev} |")

    report_md_lines.append("\n## 3. First-Failing-Layer Localisation Analysis")
    if localisation_insights:
        for ins in localisation_insights:
            report_md_lines.append(f"- {ins}")
    else:
        report_md_lines.append("- All executed tests passed cleanly; zero layer regressions detected.")

    report_md_lines.append(f"\n## 4. Flakiness Verification Result")
    report_md_lines.append(f"- **Status**: `{flakiness_str}`\n")

    report_md_lines.append("## 5. Traceability Matrix")
    report_md_lines.append(traceability_md)

    report_md_lines.append("\n## 6. Ranked Backlog for Next Work")
    if backlog_items:
        report_md_lines.append("| Test ID | Severity | Component | Files to Inspect | Suggested Prompt Title |")
        report_md_lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for b in backlog_items:
            report_md_lines.append(f"| `{b['test_id']}` | **{b['severity'].upper()}** | `{b['component']}` | `{b['files']}` | {b['suggested_prompt']} |")
    else:
        report_md_lines.append("- Zero backlog items! System meets 100% of acceptance criteria.")

    report_path = os.path.join(DOCS_DIR, "REPORT.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(report_md_lines) + "\n")

    # Generate REPORT.json
    report_json_data = {
        "metadata": {
            "timestamp_utc": start_time_utc,
            "branch": git_info["branch"],
            "commit": git_info["commit"],
            "duration_s": round(total_duration, 2),
            "total_tokens_used": total_tokens_used,
            "live_mode": args.live,
            "quick_mode": args.quick
        },
        "layer_counts": layer_counts,
        "tests": [asdict(r) for r in all_records],
        "localisation": localisation_insights,
        "backlog": backlog_items
    }
    json_path = os.path.join(DOCS_DIR, "REPORT.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report_json_data, f, indent=2)

    # =========================================================================
    # Terminal One-Screen Summary
    # =========================================================================
    print()
    print("=" * 80)
    print("ACCEPTANCE TEST EXECUTION SUMMARY")
    print("=" * 80)
    print(f"{'Layer':<8} {'PASS':<8} {'FAIL':<8} {'SKIPPED':<12} {'NOT BUILT':<12} {'Total':<8}")
    print("-" * 60)
    total_pass = sum(c["PASS"] for c in layer_counts.values())
    total_fail = sum(c["FAIL"] for c in layer_counts.values())
    total_skip = sum(c["SKIPPED"] for c in layer_counts.values())
    total_not_built = sum(c.get("NOT BUILT", 0) for c in layer_counts.values())
    grand_total = total_pass + total_fail + total_skip + total_not_built
    for l_name in ["L0", "L1", "L2", "L3", "L4", "L5", "L6"]:
        c = layer_counts.get(l_name, {"PASS": 0, "FAIL": 0, "SKIPPED": 0, "NOT BUILT": 0})
        subtot = c["PASS"] + c["FAIL"] + c["SKIPPED"] + c.get("NOT BUILT", 0)
        print(f"{l_name:<8} {c['PASS']:<8} {c['FAIL']:<8} {c['SKIPPED']:<12} {c.get('NOT BUILT', 0):<12} {subtot:<8}")
    print("-" * 60)
    print(f"{'TOTAL':<8} {total_pass:<8} {total_fail:<8} {total_skip:<12} {total_not_built:<12} {grand_total:<8}")
    print()

    print("TOP BACKLOG ITEMS FOR NEXT WORK:")
    if backlog_items:
        for idx, b in enumerate(backlog_items[:10], 1):
            print(f"  {idx}. [{b['severity'].upper()}] {b['test_id']} ({b['component']}): {b['suggested_prompt']} | {b['files']}")
    else:
        print("  None. All tested invariants passed cleanly!")
    print()

    print("AUTHORITATIVE NEEDS HUMAN REVIEW LIST:")
    print("  1. Real Physical Microphone Test: Run live interview through real hardware mic (Q1: Answer + Done button; Q2: Answer + wait 4.0s for VAD silence end; Q3: Short unhelpful answer; Q4: End Interview early; verify report loads).")
    print("  2. Golden Set Human Agreement Calibration: Manually score >= 10 answers in data/golden_set/for_human_scoring_v2.csv to establish Pearson r ground truth via scripts/audit/golden_agreement.py.")
    print("  3. Voice Bake-Off Blind Evaluation: Listen to synthetic audio samples in data/tts_samples/listen.html to rate naturalness, Indian English accent fit, and emotion in docs/voice_bakeoff/.")
    print("  4. Upstream Console Token Reconciliation: Cross-check call_logs sum with live Groq developer console analytics to ensure zero discrepancy.")
    print("  5. Draft Question Bank Review: Subject-matter expert review of question criteria and rubric clarity in docs/question-bank-review-sheet.csv.")
    print()
    print("Reports generated at:")
    print(f"  - Markdown: {report_path}")
    print(f"  - JSON:     {json_path}")
    print(f"  - Matrix:   {trace_path}")
    print("=" * 80)

if __name__ == "__main__":
    main()
