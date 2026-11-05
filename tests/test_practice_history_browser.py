"""
tests/test_practice_history_browser.py

Runs Playwright browser E2E test for Prompt O2 Practice History & Progress Tracking:
- Empty state, populated attempts list, SVG trend chart, 390px mobile responsiveness,
- past report viewer, delete with confirmation, zero console errors, screenshots.
"""

import os
import sys
import subprocess
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def test_playwright_practice_history_browser():
    """Executes test_practice_history_playwright.cjs offline."""
    script_path = os.path.join(REPO_ROOT, "frontend", "scripts", "test_practice_history_playwright.cjs")
    res = subprocess.run(["node", script_path], capture_output=True, text=True)
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr)
    assert res.returncode == 0, f"Playwright practice history test failed with returncode {res.returncode}"
