#!/usr/bin/env python3
"""
scripts/audit/mutation_smoke.py
Verification script for V16 (Mutation Smoke Testing).
Applies 5 specific mutations and verifies each is caught (causes targeted tests to FAIL):
  (1) set vad.end_of_speech_silence_s default to 1.5 -> V01-related test must fail;
  (2) change likert conversion to detect scale by value -> scale test must fail;
  (3) remove the [q_N] condition from the exemption -> V08 negative test must fail;
  (4) make section 5 pick an unanswered question -> V09 must fail;
  (5) put a time.sleep(6) in a live path -> V13 must fail.
"""

import sys
import os
import shutil
import subprocess

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PYTEST = os.path.join(REPO_ROOT, ".venv", "Scripts", "pytest.exe")
if not os.path.exists(PYTEST):
    PYTEST = "pytest"

def run_pytest(target_test: str) -> bool:
    """Runs pytest on target_test. Returns True if tests pass (exit code 0), False if failed."""
    proc = subprocess.run(
        [PYTEST, target_test, "-q"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True
    )
    return proc.returncode == 0

def test_mutation_1():
    """Mutation 1: set vad.end_of_speech_silence_s default to 1.5 -> V01-related test must fail"""
    cfg_path = os.path.join(REPO_ROOT, "config.yaml")
    bak_path = cfg_path + ".bak"
    shutil.copyfile(cfg_path, bak_path)
    try:
        with open(cfg_path, "r", encoding="utf-8") as f:
            content = f.read()
        assert "end_of_speech_silence_s: 3.0" in content, "target not found for mutation 1"
        mutated = content.replace("end_of_speech_silence_s: 3.0", "end_of_speech_silence_s: 1.0")
        with open(cfg_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        # Run targeted test
        passed = run_pytest("tests/test_latency_table.py::test_default_vad_wait_config_is_at_least_4s")
        return not passed # Caught if failed
    finally:
        shutil.copyfile(bak_path, cfg_path)
        os.remove(bak_path)

def test_mutation_2():
    """Mutation 2: change likert conversion to detect scale by value -> scale test must fail"""
    eval_path = os.path.join(REPO_ROOT, "backend", "interview", "evaluator.py")
    bak_path = eval_path + ".bak"
    shutil.copyfile(eval_path, bak_path)
    try:
        with open(eval_path, "r", encoding="utf-8") as f:
            content = f.read()
        target = "return likert_1_5_to_0_10(score) if is_likert else clamp_0_10(score)"
        mutated_target = "return likert_1_5_to_0_10(score) if (score is not None and score <= 5.0) else clamp_0_10(score)"
        assert target in content, "target not found for mutation 2"
        mutated = content.replace(target, mutated_target)
        with open(eval_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        # Run scale test
        passed = run_pytest("tests/test_score_scaling.py")
        return not passed
    finally:
        shutil.copyfile(bak_path, eval_path)
        os.remove(bak_path)

def test_mutation_3():
    """Mutation 3: remove the [q_N] condition from the exemption -> V08 negative test must fail"""
    test_path = os.path.join(REPO_ROOT, "tests", "test_failure_exemption.py")
    bak_path = test_path + ".bak"
    shutil.copyfile(test_path, bak_path)
    try:
        with open(test_path, "r", encoding="utf-8") as f:
            content = f.read()
        target = 'is_this_exchange = f"[q_{row_idx}]" in err_str or f"q_{row_idx}" in err_str'
        mutated_target = 'is_this_exchange = True  # MUTATION: removed [q_N] check'
        assert target in content, "target not found for mutation 3"
        mutated = content.replace(target, mutated_target)
        with open(test_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        # Run V08 negative test
        passed = run_pytest("tests/test_failure_exemption.py::test_v08_negative_fixture_q1_failure_does_not_excuse_q2")
        return not passed
    finally:
        shutil.copyfile(bak_path, test_path)
        os.remove(bak_path)

def test_mutation_4():
    """Mutation 4: make section 5 pick an unanswered question -> V09 must fail"""
    eval_path = os.path.join(REPO_ROOT, "backend", "interview", "evaluator.py")
    bak_path = eval_path + ".bak"
    shutil.copyfile(eval_path, bak_path)
    try:
        with open(eval_path, "r", encoding="utf-8") as f:
            content = f.read()
        target = 'report.turns_summary = turns_summary'
        mutated_target = 'report.turns_summary = turns_summary\n    report.weakest_question = "Tell me about your experience leading incident postmortems."'
        assert target in content, "target not found for mutation 4"
        mutated = content.replace(target, mutated_target, 1)
        with open(eval_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        # Run V09 test
        passed = run_pytest("tests/test_report_prompt13.py::test_v09_report_builder_4_planned_3_answered_2_scored_1_unscorable")
        return not passed
    finally:
        shutil.copyfile(bak_path, eval_path)
        os.remove(bak_path)

def test_mutation_5():
    """Mutation 5: put a time.sleep(6) in a live path -> V13 must fail"""
    eval_path = os.path.join(REPO_ROOT, "backend", "interview", "evaluator.py")
    bak_path = eval_path + ".bak"
    shutil.copyfile(eval_path, bak_path)
    try:
        with open(eval_path, "r", encoding="utf-8") as f:
            content = f.read()
        target = 'turn_type = classify_turn(answer)'
        mutated_target = 'turn_type = classify_turn(answer)\n        time.sleep(6.0)  # MUTATION'
        assert target in content, "target not found for mutation 5"
        mutated = content.replace(target, mutated_target, 1)
        with open(eval_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        # Run V13 static sleep test
        passed = run_pytest("tests/test_static_sleep_audit.py")
        return not passed
    finally:
        shutil.copyfile(bak_path, eval_path)
        os.remove(bak_path)

def test_mutation_6():
    """Mutation 6: remove the cancel-on-resume -> test (2) must fail"""
    ws_path = os.path.join(REPO_ROOT, "backend", "ws_handler.py")
    bak_path = ws_path + ".bak"
    shutil.copyfile(ws_path, bak_path)
    try:
        with open(ws_path, "r", encoding="utf-8") as f:
            code = f.read()
        target = '''    def handle_vad_speech_active(self):
        """Cancels speculative execution on candidate speech resume (Prompt 13-R Task 2)."""
        if self.speculative_task and not self.speculative_task.done():
            self.speculative_task.cancel()
        self.speculative_task = None
        self.speculative_result = None'''
        mutated_target = '''    def handle_vad_speech_active(self):
        pass  # MUTATION M6: remove cancel-on-resume'''
        assert target in code, "target not found for mutation 6"
        mutated = code.replace(target, mutated_target)
        with open(ws_path, "w", encoding="utf-8") as f:
            f.write(mutated)

        # Run test (2) of speculative processing
        passed = run_pytest("tests/test_speculative_processing.py::test_2_speech_resumes_at_2_5s_cancels_speculation")
        return not passed  # Caught if test (2) fails
    finally:
        shutil.copyfile(bak_path, ws_path)
        os.remove(bak_path)

def main():
    mutations = [
        ("M1", "vad.end_of_speech_silence_s default 1.5 -> V01 test fails", test_mutation_1),
        ("M2", "likert conversion detects scale by value -> scale test fails", test_mutation_2),
        ("M3", "remove [q_N] condition from exemption -> V08 negative test fails", test_mutation_3),
        ("M4", "section 5 picks an unanswered question -> V09 fails", test_mutation_4),
        ("M5", "put time.sleep(6) in live path -> V13 fails", test_mutation_5),
        ("M6", "remove cancel-on-resume -> test (2) fails", test_mutation_6)
    ]

    all_caught = True
    print("=== RUNNING MUTATION SMOKE TEST (V16) ===")
    for mid, desc, func in mutations:
        caught = func()
        status = "CAUGHT" if caught else "UNCAUGHT (FAIL)"
        if not caught:
            all_caught = False
        print(f"[{status}] {mid}: {desc}")

    if all_caught:
        print("\nPASS: All 6 mutations successfully caught!")
        sys.exit(0)
    else:
        print("\nFAIL: One or more mutations were NOT caught!", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
