"""
tests/test_delivery_browser.py

Runs Playwright browser E2E test for Prompt X1 Delivery Analytics:
- Section 7. Delivery & Pace (not scored) rendering
- Per-question table, labels (Good, Fast, Short, long pause), n/a handling
- Deterministic delivery coaching lines (at most 3)
- Mandatory caveat notice
- Zero browser console errors
- Screenshot saved to docs/overnight/screens/delivery_report_screen.png
"""

import os
import subprocess
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_playwright_delivery_browser():
    """Executes frontend/scripts/test_delivery_playwright.cjs."""
    script_path = os.path.join(REPO_ROOT, "frontend", "scripts", "test_delivery_playwright.cjs")
    res = subprocess.run(["node", script_path], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        print(res.stdout)
        print(res.stderr)
    assert res.returncode == 0, f"Playwright delivery test failed with returncode {res.returncode}:\n{res.stdout}\n{res.stderr}"
