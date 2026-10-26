"""
tests/test_prompt6_browser_e2e.py
Real-browser Playwright E2E tests for Prompt 6 F2 and F3.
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
def test_prompt6_f2_f3_real_browser_playwright():
    """
    Real-browser verification of:
    - F2: On-screen caption strictly equals spoken text from server.
    - F3: Done button flushes audio and transitions to THINKING immediately.
    - Item 6: STT transcript contains final word "Python" of fixture.
    - Item 6: Q2 on-screen caption transition updates cleanly and matches server text.
    """
    if not (is_port_open(8000) and is_port_open(5173)):
        pytest.skip("E2E test skipped: Backend (127.0.0.1:8000) or Frontend (127.0.0.1:5173) is not running.")

    script_path = os.path.join(project_root, "frontend", "scripts", "test_prompt6_f2_f3.js")
    result = subprocess.run(
        ["node", script_path],
        cwd=project_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120
    )
    safe_stdout = result.stdout.encode('ascii', errors='replace').decode('ascii')
    print("\n--- Playwright Test Output ---\n", safe_stdout)
    if result.returncode != 0:
        safe_stderr = result.stderr.encode('ascii', errors='replace').decode('ascii')
        print("\n--- Playwright Error Output ---\n", safe_stderr)
    assert result.returncode == 0, f"Playwright browser E2E test failed with code {result.returncode}"
    assert "PASS F2: On-screen caption strictly equals the spoken text from server!" in safe_stdout
    assert "PASS F3: Done button stopped recording and transitioned state immediately!" in safe_stdout
    assert "PASS: Final word \"Python\" verified in backend STT transcript!" in safe_stdout
    assert "PASS: Q2 on-screen caption transition verified and strictly equals server text!" in safe_stdout
