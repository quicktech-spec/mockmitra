"""
tests/test_prompt12b_task1_browser.py
Playwright browser test for Prompt 12B Task 1: 3s Pause In Middle & 4s End-of-Speech.
"""

import os
import socket
import subprocess
import pytest

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def is_port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(('127.0.0.1', port)) == 0

@pytest.mark.e2e
def test_prompt12b_task1_real_browser_3s_pause():
    if not (is_port_open(8000) and is_port_open(5173)):
        pytest.skip("E2E test skipped: Backend (127.0.0.1:8000) or Frontend (127.0.0.1:5173) is not running.")

    script_path = os.path.join(project_root, "frontend", "scripts", "test_prompt12b_task1_browser.cjs")
    result = subprocess.run(
        ["node", script_path],
        cwd=project_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120
    )
    safe_stdout = result.stdout.encode('ascii', errors='replace').decode('ascii')
    print("\n--- Browser Test Output ---\n", safe_stdout)
    if result.returncode != 0:
        safe_stderr = result.stderr.encode('ascii', errors='replace').decode('ascii')
        print("\n--- Browser Error Output ---\n", safe_stderr)
    assert result.returncode == 0, f"Browser test failed with code {result.returncode}"
    assert "Check 1 PASSED: Answer was NOT cut during the 3.0s pause!" in safe_stdout
    assert "Check 3 PASSED: Transcript contains BOTH halves across the 3s pause!" in safe_stdout
    assert "ALL PROMPT 12B TASK 1 BROWSER TESTS PASSED" in safe_stdout
