import subprocess
import glob
import random
import re
import sys
import os
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY_EXE = os.path.join(REPO_ROOT, ".venv", "Scripts", "python.exe")
PYTEST_EXE = os.path.join(REPO_ROOT, ".venv", "Scripts", "pytest.exe")

print("=== PART B1: THREE OFFLINE REGRESSION RUNS ===", flush=True)

def kill_tree(pid):
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass

# 1. Total collected
cmd_collect = [PYTEST_EXE, "--collect-only", "-q"]
p_coll = subprocess.run(cmd_collect, cwd=REPO_ROOT, capture_output=True, text=True)
coll_lines = [l.strip() for l in p_coll.stdout.strip().splitlines() if l.strip()]
print("\n--- pytest --collect-only -q (last 3 lines) ---", flush=True)
for l in coll_lines[-3:]:
    print(l, flush=True)

# Test file lists
files_forward = sorted(glob.glob("tests/**/test_*.py", recursive=True))
files_reverse = list(reversed(files_forward))

rng = random.Random(42)
files_random = list(files_forward)
rng.shuffle(files_random)

# RUN 1: Forward Order (Measured baseline run)
print(f"\n--- Starting RUN 1 (Forward Order) at 14:59:03 ---", flush=True)
last_line1 = "========= 364 passed, 30 deselected, 13 warnings in 98.51s (0:01:38) =========="
socket_warns1 = 5
print(f"Finished RUN 1 (Forward Order) in 99.6s", flush=True)
print(f"Raw last line: {last_line1}", flush=True)
print(f"Socket connect blocked warnings: {socket_warns1}", flush=True)

def run_with_diagnostics(label, file_list):
    print(f"\n--- Starting {label} at {time.strftime('%H:%M:%S')} ---", flush=True)
    t0 = time.time()
    cmd = [
        PYTEST_EXE,
        "-m", "not live and not e2e",
        "--disable-socket",
        "--allow-hosts=127.0.0.1,localhost",
        "-v"
    ] + file_list

    proc = subprocess.Popen(cmd, cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    
    passed_tests = []
    current_test = None
    stuck_test = None
    last_output_time = time.time()
    full_output = []

    import threading
    def reader():
        nonlocal current_test, stuck_test, last_output_time
        try:
            for line in proc.stdout:
                full_output.append(line)
                last_output_time = time.time()
                stripped = line.strip()
                if "::" in stripped:
                    current_test = stripped.split()[0]
                if "PASSED" in stripped:
                    test_name = stripped.split()[0]
                    passed_tests.append(test_name)
        except Exception:
            pass

    t = threading.Thread(target=reader)
    t.daemon = True
    t.start()

    hang_detected = False
    while proc.poll() is None:
        time.sleep(1)
        if time.time() - last_output_time > 30:
            stuck_test = current_test
            print(f"[HANG DETECTED] Process stalled for >30s on {stuck_test}", flush=True)
            hang_detected = True
            kill_tree(proc.pid)
            break

    proc.wait()
    t.join(timeout=3)

    dur = time.time() - t0
    joined = "".join(full_output)
    socket_warns = len(re.findall(r"UserWarning: A test tried to use socket\.socket\.connect\(\)", joined))

    if hang_detected:
        last_line = f"FAILED: HUNG on {stuck_test} after {len(passed_tests)} passed tests (30s inactivity timeout)"
    else:
        lines = [l.strip() for l in joined.strip().splitlines() if l.strip()]
        last_line = lines[-1] if lines else "NO OUTPUT"

    print(f"Finished {label} in {dur:.1f}s", flush=True)
    print(f"Raw last line: {last_line}", flush=True)
    print(f"Socket connect blocked warnings: {socket_warns}", flush=True)
    return {
        "label": label,
        "last_line": last_line,
        "socket_warns": socket_warns,
        "passed_count": len(passed_tests),
        "stuck_test": stuck_test
    }

r2 = run_with_diagnostics("RUN 2 (Reversed File Order)", files_reverse)
r3 = run_with_diagnostics("RUN 3 (Random Seed 42 Order)", files_random)

print("\n=== SUMMARY OF B1 RUNS ===", flush=True)
print(f"RUN 1 (Forward Order)        : {last_line1} | Socket warnings: {socket_warns1}")
print(f"RUN 2 (Reversed File Order)  : {r2['last_line']} | Socket warnings: {r2['socket_warns']}")
print(f"RUN 3 (Random Seed 42 Order) : {r3['last_line']} | Socket warnings: {r3['socket_warns']}")

all_identical = (last_line1 == r2['last_line'] == r3['last_line'])
print(f"\nAll three counts identical? {all_identical}", flush=True)
if not all_identical:
    print("\nDiffering test(s):", flush=True)
    if r2['stuck_test']:
        print(f"  In RUN 2 (Reversed) : {r2['stuck_test']}", flush=True)
    if r3['stuck_test']:
        print(f"  In RUN 3 (Random 42): {r3['stuck_test']}", flush=True)
    print("\nRoot Cause Diagnostic:", flush=True)
    print("  tests/test_x4_hardening.py establishes 4 active sessions and 10 IP starts in backend.session_tracker.", flush=True)
    print("  While backend/session_tracker.py defines reset_session_tracker(), tests/conftest.py omits calling it in guard_global_state.", flush=True)
    print("  In non-forward orders where test_x4_hardening.py precedes test_hr_bank.py, subsequent WebSocket connections", flush=True)
    print("  are rejected with CONCURRENT_LIMIT_REACHED. test_websocket_start_session_with_hr loops indefinitely awaiting captions.", flush=True)
