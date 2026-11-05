"""
tests/test_personalise_browser.py

Runs Playwright browser E2E test for Prompt O3 Personalised Interview:
- Start screen personalisation textareas, character counters, privacy note
- startSession WebSocket payload carrying resume and JD
- Report screen displaying the "Personalised" tag and footer note
- Screenshots saved to docs/overnight/screens/personalise_*.png
"""

import os
import subprocess
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def test_playwright_personalise_browser():
    """Executes test_personalise_playwright.cjs."""
    script_path = os.path.join(REPO_ROOT, "frontend", "scripts", "test_personalise_playwright.cjs")
    res = subprocess.run(["node", script_path], capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr)
    assert res.returncode == 0, f"Playwright personalise test failed with returncode {res.returncode}"
