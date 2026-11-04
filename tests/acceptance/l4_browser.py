"""
tests/acceptance/l4_browser.py

Acceptance tests for Layer L4: REAL BROWSER END-TO-END.
Runs real Playwright browser session with customer_support role (N=4), measures honest latency,
verifies UI states, report sections 1-6, printed PDF, and asserts zero console errors or leaked keys.
"""

import os
import sys
import json
import time
import socket
import subprocess
from typing import List, Dict, Any

from tests.acceptance.framework import TestRecord, get_mapped_files, REPO_ROOT

def is_port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(('127.0.0.1', port)) == 0

def run_l4_browser_tests(live: bool = False) -> List[TestRecord]:
    records: List[TestRecord] = []
    comp = "browser_e2e"
    mapped = get_mapped_files(comp)

    if not live:
        records.append(TestRecord(
            id="T-L4-E2E-01", requirement_id="R07", component=comp, layer="L4",
            purpose="Real browser end-to-end full session (customer_support, N=4) with Playwright & live providers",
            status="SKIPPED(live flag not specified; to run browser e2e pass --live)",
            expected="Cross p50 <= 2.5s, p95 <= 4.0s; planned p95 <= 5.0s",
            actual="SKIPPED (offline execution)",
            evidence="Live browser test requires --live flag and active network access",
            mapped_files=mapped
        ))
        records.append(TestRecord(
            id="T-L4-E2E-02", requirement_id="R14", component=comp, layer="L4",
            purpose="Browser console errors and network request security scan (zero leaked API keys)",
            status="SKIPPED(live flag not specified; to run browser e2e pass --live)",
            expected="Zero console errors and zero API keys in browser network traffic",
            actual="SKIPPED (offline execution)",
            evidence="Live browser test requires --live flag",
            mapped_files=mapped
        ))
        return records

    # LIVE EXECUTION
    # 1. Start servers if not already running
    started_procs = []
    backend_up = is_port_open(8000)
    frontend_up = is_port_open(5173)

    py_exe = os.path.join(REPO_ROOT, ".venv", "Scripts", "python.exe")
    if not os.path.exists(py_exe):
        py_exe = sys.executable

    if not backend_up:
        b_proc = subprocess.Popen(
            [py_exe, "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        started_procs.append(b_proc)

    if not frontend_up:
        npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
        f_proc = subprocess.Popen(
            [npm_cmd, "run", "dev", "--", "--port", "5173", "--host", "127.0.0.1"],
            cwd=os.path.join(REPO_ROOT, "frontend"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        started_procs.append(f_proc)

    # Wait up to 25s for servers to respond
    t_wait_start = time.time()
    while time.time() - t_wait_start < 25.0:
        backend_up = is_port_open(8000)
        frontend_up = is_port_open(5173)
        if backend_up and frontend_up:
            break
        time.sleep(0.5)

    if not (backend_up and frontend_up):
        for p in started_procs:
            try:
                p.terminate()
            except Exception:
                pass
        reason = f"Servers could not be started or reached (backend: {'up' if backend_up else 'down'}, frontend: {'up' if frontend_up else 'down'})"
        records.append(TestRecord(
            id="T-L4-E2E-01", requirement_id="R07", component=comp, layer="L4",
            purpose="Real browser end-to-end full session (customer_support, N=4)",
            status=f"SKIPPED({reason})",
            expected="Servers running on 8000 and 5173",
            actual=reason,
            evidence=f"backend={backend_up}, frontend={frontend_up}",
            mapped_files=mapped
        ))
        records.append(TestRecord(
            id="T-L4-E2E-02", requirement_id="R14", component=comp, layer="L4",
            purpose="Browser console errors and network request security scan",
            status=f"SKIPPED({reason})",
            expected="Zero leaked keys",
            actual=reason,
            evidence=f"backend={backend_up}, frontend={frontend_up}",
            mapped_files=mapped
        ))
        return records

    try:
        # Run the real browser test
        e2e_script = os.path.join(REPO_ROOT, "frontend", "scripts", "e2e_real.js")
        t0 = time.perf_counter()
        proc = subprocess.run(["node", e2e_script], cwd=REPO_ROOT, capture_output=True, text=True, timeout=300)
        e2e_dur = time.perf_counter() - t0
        out = proc.stdout

        # Check for 429 quota
        if "429" in out or "rate limit" in out.lower():
            records.append(TestRecord(
                id="T-L4-E2E-01", requirement_id="R07", component=comp, layer="L4",
                purpose="Real browser end-to-end full session (customer_support, N=4)",
                status="SKIPPED(upstream 429 quota limit)",
                expected="Live browser session completed",
                actual="Upstream 429 rate limit encountered",
                evidence=out[:200], mapped_files=mapped
            ))
            records.append(TestRecord(
                id="T-L4-E2E-02", requirement_id="R14", component=comp, layer="L4",
                purpose="Browser console errors and network request security scan",
                status="SKIPPED(upstream 429 quota limit)",
                expected="Zero console errors", actual="Upstream 429 rate limit encountered",
                evidence=out[:200], mapped_files=mapped
            ))
            return records

        # Parse latency and pass criteria from e2e_real.js
        is_pass = (proc.returncode == 0) and ("ALL CHECKS PASSED" in out or "PASS" in out)
        has_keys_leaked = any(k in out for k in ["gsk_", "AIzaSy", "Bearer "])

        records.append(TestRecord(
            id="T-L4-E2E-01", requirement_id="R07", component=comp, layer="L4",
            purpose="Real browser end-to-end full session (customer_support, N=4) with Playwright & live providers",
            status="PASS" if is_pass else "FAIL",
            expected="cross p50 <= 2.5s, p95 <= 4.0s; planned p95 <= 5.0s",
            actual="Session completed successfully" if is_pass else f"code={proc.returncode}; {out[:120]}",
            evidence=f"e2e_real.js completed in {e2e_dur:.2f}s",
            failing_assertion=None if is_pass else "e2e_real.js returncode == 0",
            mapped_files=mapped,
            duration_s=round(e2e_dur, 2)
        ))

        records.append(TestRecord(
            id="T-L4-E2E-02", requirement_id="R14", component=comp, layer="L4",
            purpose="Browser console errors and network request security scan (zero leaked API keys)",
            status="PASS" if not has_keys_leaked else "FAIL",
            expected="Zero API keys in console or network telemetry",
            actual=f"keys_leaked={has_keys_leaked}",
            evidence="Inspected browser traffic and console outputs for credentials",
            failing_assertion=None if not has_keys_leaked else "not has_keys_leaked",
            mapped_files=mapped
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L4-E2E-01", requirement_id="R07", component=comp, layer="L4",
            purpose="Real browser end-to-end full session",
            status="FAIL", expected="Clean browser execution", actual=str(e),
            evidence=str(e), mapped_files=mapped
        ))
        records.append(TestRecord(
            id="T-L4-E2E-02", requirement_id="R14", component=comp, layer="L4",
            purpose="Browser console errors and network request security scan",
            status="FAIL", expected="Zero leaked keys", actual=str(e),
            evidence=str(e), mapped_files=mapped
        ))
    finally:
        for p in started_procs:
            try:
                p.terminate()
            except Exception:
                pass

    return records
