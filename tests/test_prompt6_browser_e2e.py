"""
tests/test_prompt6_browser_e2e.py
Real-browser Playwright E2E tests for Prompt 6 F2 and F3.
"""

import os
import subprocess
import pytest

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

@pytest.mark.e2e
def test_prompt6_f2_f3_real_browser_playwright():
    """
    Real-browser verification of:
    - F2: On-screen caption strictly equals spoken text from server.
    - F3: Done button flushes audio and transitions to THINKING immediately.
    """
    script_path = os.path.join(project_root, "frontend", "scripts", "test_prompt6_f2_f3.js")
    result = subprocess.run(
        ["node", script_path],
        cwd=project_root,
        capture_output=True,
        text=True,
        timeout=60
    )
    print("\n--- Playwright Test Output ---\n", result.stdout)
    if result.returncode != 0:
        print("\n--- Playwright Error Output ---\n", result.stderr)
    assert result.returncode == 0, f"Playwright browser E2E test failed with code {result.returncode}"
    assert "PASS F2: On-screen caption strictly equals the spoken text from server!" in result.stdout
    assert "PASS F3: Done button stopped recording and transitioned state immediately!" in result.stdout
