import os
import sys
import subprocess
import time
from typing import List, Dict, Any

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from backend.config import load_settings
from backend.interview.engine import InterviewEngine
from backend.interview.evaluator import InterviewEvaluator, EvaluationReport, ScoreBreakdown
from backend.interview.reporter import save_session_report, print_console_report

settings = load_settings()

def main():
    print("=" * 80)
    print("AUDIT: TASK 5 - RESULTS I CAN SEE (SESSION REPORTS & CLI DISPLAY)")
    print("=" * 80)

    session_id = f"test_full_session_{int(time.time())}"
    role = "Software Developer"
    level = "1-3 years"
    language = "English"

    print(f"\n1. Starting Full 5-Minute Session with --debug: {session_id}...")
    engine = InterviewEngine(
        session_id=session_id,
        role=role,
        level=level,
        language="en",
        length="5 minutes",
        debug=True,
        settings=settings
    )

    q0 = engine.start_interview()
    print(f"Interviewer [Q1]: {q0}")

    # Simulated candidate conversation turns covering warm-up to closing
    candidate_responses = [
        "Hello! I am a full-stack software engineer with 2 years of experience building Python microservices with FastAPI and React frontends.",
        "To manage microservice latency, I implement client-side caching in Redis with TTLs, and use asynchronous HTTP pools to avoid thread blocking.",
        "During a critical outage, our payment service was failing with 504s. I took immediate ownership, rolled back the latest migration within 4 minutes, and updated our CI smoke tests.",
        "I maintain 85% branch coverage using pytest and run automated static analysis with ruff and mypy on every pull request.",
        "Thank you! Could you share what the typical sprint cadence and on-call rotation look like for this team?"
    ]

    for idx, ans in enumerate(candidate_responses, 1):
        print(f"\nCandidate [A{idx}]: {ans}")
        reply, is_done = engine.process_candidate_turn(ans)
        print(f"Interviewer [Reply]: {reply}")
        if is_done:
            print("Session completed successfully!")
            break
        time.sleep(1.0)

    # 2. Build Evaluation Report
    # Use InterviewEvaluator or compile from turns
    print("\n2. Compiling Comprehensive Session Evaluation...")
    full_evaluator = InterviewEvaluator(settings=settings)
    report = full_evaluator.evaluate(
        session_id=session_id,
        role=role,
        level=level,
        language="en",
        history=engine.history
    )

    # 3. Print Console Report
    print("\n3. Printing Readable Console Report:")
    print_console_report(session_id, role, level, report)

    # 4. Save Session Markdown File (reports/session_<id>.md)
    print("4. Saving Markdown Report to reports/session_<id>.md...")
    report_path = save_session_report(
        session_id=session_id,
        role=role,
        level=level,
        language=language,
        report=report,
        turns_summary=engine.decisions_history
    )
    print(f"Report saved successfully at: {report_path}")

    # Verify Markdown Report Contents
    assert os.path.exists(report_path), f"Report file was not created: {report_path}"
    with open(report_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    assert "## 1. Executive Summary & Scores" in md_text
    assert "## 2. Key Content Strengths" in md_text
    assert "## 3. Targeted Areas for Improvement" in md_text
    assert "## 4. Exemplary Rewritten STAR Answer" in md_text
    assert "Relevance" in md_text
    assert "Depth & Evidence" in md_text
    assert "Structure & Clarity" in md_text
    assert "Professionalism" in md_text
    print("[✔] TEST (Task 5.1) PASSED: reports/session_<id>.md is generated and contains all required sections!")

    # 5. Verify scripts/show_results.py works on the created session
    print("\n5. Verifying scripts/show_results.py CLI output...")
    cmd = [sys.executable, os.path.join(BASE_DIR, "scripts", "show_results.py"), session_id]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    cli_output = proc.stdout
    print(f"CLI Return Code: {proc.returncode}")
    print("CLI Output Snippet:")
    print("\n".join(cli_output.splitlines()[:25]))

    assert proc.returncode == 0, f"show_results.py failed with error: {proc.stderr}"
    assert f"session_{session_id}.md" in cli_output or session_id in cli_output
    assert "Executive Summary & Scores" in cli_output or "Scores:" in cli_output
    print("[✔] TEST (Task 5.2) PASSED: scripts/show_results.py correctly displays past session results!")

    print("\n" + "=" * 80)
    print("ALL TASK 5 TESTS PASSED WITH REAL EVIDENCE!")
    print("=" * 80)

if __name__ == "__main__":
    main()
