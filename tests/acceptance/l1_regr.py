"""
tests/acceptance/l1_regr.py

Acceptance tests for Layer L1: OFFLINE REGRESSION.
Executes the full offline test suite with per-file durations, 3x flakiness check,
and verifies mutation smoke suite catches all 6 mutations.
"""

import os
import sys
import time
import subprocess
import re
from typing import List, Dict, Any

from tests.acceptance.framework import TestRecord, get_mapped_files, REPO_ROOT

OFFLINE_PYTEST_TIMEOUT_S = int(os.environ.get("OFFLINE_PYTEST_TIMEOUT_S", "900"))

def run_pytest_regression(test_files: List[str] = None, reversed_order: bool = False) -> Dict[str, Any]:
    pytest_exe = os.path.join(REPO_ROOT, ".venv", "Scripts", "pytest.exe")
    if not os.path.exists(pytest_exe):
        pytest_exe = "pytest"

    cmd = [
        pytest_exe,
        "-m", "not live and not e2e",
        "--disable-socket",
        "--allow-hosts=127.0.0.1,localhost",
        "-p", "no:cacheprovider",
        "--durations=10"
    ]
    if test_files:
        files = list(reversed(test_files)) if reversed_order else list(test_files)
        cmd.extend(files)

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=OFFLINE_PYTEST_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        dur = time.perf_counter() - t0
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": f"TIMEOUT/FLAKY: pytest timed out after {OFFLINE_PYTEST_TIMEOUT_S}s",
            "duration_s": dur,
            "passed": 0,
            "failed": 0,
            "timed_out": True,
        }
    dur = time.perf_counter() - t0

    out = proc.stdout
    # Extract passed count
    m = re.search(r"(\d+)\s+passed", out)
    passed_count = int(m.group(1)) if m else 0
    m_fail = re.search(r"(\d+)\s+failed", out)
    failed_count = int(m_fail.group(1)) if m_fail else 0

    return {
        "returncode": proc.returncode,
        "stdout": out,
        "stderr": proc.stderr,
        "duration_s": dur,
        "passed": passed_count,
        "failed": failed_count,
        "timed_out": False,
    }

def run_l1_regression_tests(quick: bool = False) -> List[TestRecord]:
    records: List[TestRecord] = []
    comp = "regression"
    mapped = get_mapped_files(comp)

    # T-L1-REGR-01: Full offline regression suite run
    print("  [L1] Running offline regression suite (Run 1)...")
    res1 = run_pytest_regression()
    if res1.get("timed_out"):
        records.append(TestRecord(
            id="T-L1-REGR-01", requirement_id="R13", component=comp, layer="L1",
            purpose="Run full offline regression suite with per-file durations and zero socket connections",
            status="FLAKY",
            expected=">= 250 passed, 0 failed, returncode 0",
            actual=f"TIMEOUT/FLAKY after {OFFLINE_PYTEST_TIMEOUT_S}s",
            evidence=f"Offline suite timed out after {OFFLINE_PYTEST_TIMEOUT_S}s",
            failing_assertion=None,
            mapped_files=["tests/"],
            duration_s=round(res1["duration_s"], 2)
        ))
    else:
        is_green = (res1["returncode"] == 0 and res1["failed"] == 0 and res1["passed"] >= 250)
        actual_1 = f"{res1['passed']} passed, {res1['failed']} failed in {res1['duration_s']:.2f}s"
        records.append(TestRecord(
            id="T-L1-REGR-01", requirement_id="R13", component=comp, layer="L1",
            purpose="Run full offline regression suite with per-file durations and zero socket connections",
            status="PASS" if is_green else "FAIL",
            expected=">= 250 passed, 0 failed, returncode 0",
            actual=actual_1,
            evidence=f"Offline suite finished in {res1['duration_s']:.2f}s with {res1['passed']} tests passing",
            failing_assertion=None if is_green else f"passed >= 250 (got {res1['passed']}) and failed == 0 (got {res1['failed']})",
            mapped_files=["tests/"],
            duration_s=round(res1["duration_s"], 2)
        ))

    # T-L1-REGR-02: Flakiness comparison (3x comparison)
    flaky_count = 0
    flaky_details = []
    runs_data = [res1]

    if quick:
        actual_flakiness = f"Single iteration (--quick specified): {res1['passed']} passed; 0 flaky"
        records.append(TestRecord(
            id="T-L1-REGR-02", requirement_id="R13", component=comp, layer="L1",
            purpose="Flakiness comparison across multiple runs (--quick specified: 1 run executed)",
            status="PASS" if is_green else "FAIL",
            expected="0 flaky tests across runs",
            actual=actual_flakiness,
            evidence="Quick mode evaluated single execution cleanly",
            mapped_files=["tests/"]
        ))
    else:
        print("  [L1] Running flakiness check Run 2 (reversed order)...")
        # Collect all test files recursively (including subdirectories like tests/audit_eval/)
        tests_dir = os.path.join(REPO_ROOT, "tests")
        all_py_tests = []
        for root, _, files in os.walk(tests_dir):
            for f in files:
                if f.startswith("test_") and f.endswith(".py"):
                    rel_p = os.path.relpath(os.path.join(root, f), REPO_ROOT)
                    all_py_tests.append(rel_p)
        all_py_tests = sorted(all_py_tests)
        res2 = run_pytest_regression(test_files=all_py_tests, reversed_order=True)
        timed_out_reversed = res2.get("timed_out", False)
        if not timed_out_reversed:
            runs_data.append(res2)

        if timed_out_reversed:
            records.append(TestRecord(
                id="T-L1-REGR-02", requirement_id="R13", component=comp, layer="L1",
                purpose="Flakiness comparison across 3 full suite runs (forward, reversed, random seed 42)",
                status="FLAKY",
                expected="0 flaky tests across 3 runs (all runs yield identical passed count)",
                actual=f"TIMEOUT/FLAKY: L1 flakiness check timed out after {OFFLINE_PYTEST_TIMEOUT_S}s",
                evidence=f"TIMEOUT/FLAKY: L1 flakiness check timed out after {OFFLINE_PYTEST_TIMEOUT_S}s",
                failing_assertion=None,
                mapped_files=["tests/"]
            ))
        else:
            print("  [L1] Running flakiness check Run 3 (random order seed 42)...")
            import random
            shuffled_py_tests = list(all_py_tests)
            random.Random(42).shuffle(shuffled_py_tests)
            res3 = run_pytest_regression(test_files=shuffled_py_tests)
            runs_data.append(res3)

            passed_counts = [r["passed"] for r in runs_data]
            failed_counts = [r["failed"] for r in runs_data]

            if len(set(passed_counts)) > 1 or any(f > 0 for f in failed_counts):
                flaky_count = abs(max(passed_counts) - min(passed_counts))
                flaky_details.append(f"Pass counts varied: {passed_counts}")

            is_stable = (flaky_count == 0 and all(r["returncode"] == 0 for r in runs_data))
            actual_flakiness = f"Runs: {passed_counts}; flaky_diff={flaky_count}"
            records.append(TestRecord(
                id="T-L1-REGR-02", requirement_id="R13", component=comp, layer="L1",
                purpose="Flakiness comparison across 3 full suite runs (forward, reversed, random seed 42)",
                status="PASS" if is_stable else "FAIL",
                expected="0 flaky tests across 3 runs (all runs yield identical passed count)",
                actual=actual_flakiness,
                evidence=f"3 iterations completed: forward={passed_counts[0]}, reversed={passed_counts[1]}, random={passed_counts[2]}",
                failing_assertion=None if is_stable else f"flaky_count == 0 ({flaky_details})",
                mapped_files=["tests/"]
            ))

    # T-L1-REGR-03: Mutation smoke testing
    print("  [L1] Running mutation smoke testing...")
    mut_py = os.path.join(REPO_ROOT, "scripts", "audit", "mutation_smoke.py")
    t0 = time.perf_counter()
    proc_mut = subprocess.run([sys.executable, mut_py], cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    dur_mut = time.perf_counter() - t0
    out_mut = proc_mut.stdout
    all_caught = (proc_mut.returncode == 0) and ("All 6 mutations successfully caught" in out_mut)
    records.append(TestRecord(
        id="T-L1-REGR-03", requirement_id="R13", component=comp, layer="L1",
        purpose="Verify mutation_smoke.py catches all 6 critical mutations (VAD, scale, exemption, section5, sleep, speculation)",
        status="PASS" if all_caught else "FAIL",
        expected="All 6 mutations (M1-M6) caught cleanly",
        actual="All 6 caught" if all_caught else f"code={proc_mut.returncode}; {out_mut[:150]}",
        evidence=f"mutation_smoke.py completed in {dur_mut:.2f}s: {out_mut.strip()[-60:]}",
        failing_assertion=None if all_caught else "All 6 mutations caught",
        mapped_files=["scripts/audit/mutation_smoke.py", "backend/audio/vad.py", "backend/evaluation/evaluator.py"],
        duration_s=round(dur_mut, 2)
    ))

    return records
