import subprocess
import sys
import os

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY_EXE = os.path.join(REPO_ROOT, ".venv", "Scripts", "python.exe")

print("=== PART B3: OFFLINE SCRIPTS AND TOOLS ===", flush=True)

def run_step(title, cmd):
    print(f"\n" + "=" * 70, flush=True)
    print(f"STEP: {title}", flush=True)
    print(f"COMMAND: {' '.join(cmd)}", flush=True)
    print("=" * 70, flush=True)
    p = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True)
    out = p.stdout.strip()
    err = p.stderr.strip()
    if out:
        print(out, flush=True)
    if err:
        print("[STDERR]", err, flush=True)
    print(f"EXIT CODE: {p.returncode}", flush=True)
    return p.returncode

# 1. mutation_smoke.py
run_step("1. Mutation Smoke Audit", [PY_EXE, "scripts/audit/mutation_smoke.py"])

# 2. soak.py --sessions 30 (twice)
run_step("2a. Soak Test (Run 1: 30 sessions)", [PY_EXE, "scripts/soak.py", "--sessions", "30"])
run_step("2b. Soak Test (Run 2: 30 sessions)", [PY_EXE, "scripts/soak.py", "--sessions", "30"])

# 3. validate_banks.py
run_step("3. Validate Question Banks", [PY_EXE, "scripts/validate_banks.py"])

# 4. verify_all.py --offline
run_step("4. Verify All Gate (Offline)", [PY_EXE, "scripts/verify_all.py", "--offline"])

# 5. acceptance.py offline layers
run_step("5. Acceptance Layers (Offline)", [PY_EXE, "scripts/acceptance.py", "--quick"])
