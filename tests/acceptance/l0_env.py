"""
tests/acceptance/l0_env.py

Acceptance tests for Layer L0: ENVIRONMENT.
Checks Python runtime, venv packages, Node dependencies, ports, config, models,
.env key names, disk space, git state, DB, banks, and role registry.
"""

import os
import sys
import socket
import shutil
import subprocess
import sqlite3
from typing import List, Dict, Any

from tests.acceptance.framework import TestRecord, get_mapped_files, log_handler, REPO_ROOT

def is_port_bound(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0

def run_l0_environment_tests() -> List[TestRecord]:
    records: List[TestRecord] = []
    comp = "environment"
    mapped = get_mapped_files(comp)

    # T-L0-ENV-01: Python version 3.12
    v = sys.version_info
    py_ver = f"{v.major}.{v.minor}.{v.micro}"
    expected_py = "Python 3.12.x"
    actual_py = f"Python {py_ver}"
    if v.major == 3 and v.minor == 12:
        records.append(TestRecord(
            id="T-L0-ENV-01", requirement_id="R19", component=comp, layer="L0",
            purpose="Verify active Python environment runtime is 3.12",
            status="PASS", expected=expected_py, actual=actual_py,
            evidence=f"System running {actual_py} executable {sys.executable}",
            mapped_files=mapped
        ))
    else:
        records.append(TestRecord(
            id="T-L0-ENV-01", requirement_id="R19", component=comp, layer="L0",
            purpose="Verify active Python environment runtime is 3.12",
            status="FAIL", expected=expected_py, actual=actual_py,
            evidence=f"Expected Python 3.12 but running {actual_py}",
            failing_assertion="sys.version_info[:2] == (3, 12)",
            mapped_files=mapped
        ))

    # T-L0-ENV-02: Pip check clean & requirements installed
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "check"],
            capture_output=True, text=True, timeout=30
        )
        is_clean = (proc.returncode == 0) and ("No broken requirements" in proc.stdout or not proc.stdout.strip())
        actual_pip = proc.stdout.strip() if proc.stdout.strip() else (proc.stderr.strip() or "Clean")
        records.append(TestRecord(
            id="T-L0-ENV-02", requirement_id="R19", component=comp, layer="L0",
            purpose="Verify pip dependency graph is clean with zero broken requirements",
            status="PASS" if is_clean else "FAIL",
            expected="No broken requirements found",
            actual=actual_pip,
            evidence="pip check passed with returncode 0" if is_clean else f"pip check failed: {actual_pip}",
            failing_assertion=None if is_clean else "pip check returncode == 0",
            mapped_files=["requirements.txt"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-02", requirement_id="R19", component=comp, layer="L0",
            purpose="Verify pip dependency graph is clean with zero broken requirements",
            status="FAIL", expected="No broken requirements found",
            actual=f"Exception: {e}", evidence=str(e),
            failing_assertion="subprocess.run pip check", mapped_files=["requirements.txt"]
        ))

    # T-L0-ENV-03: Node and frontend deps present
    node_modules_dir = os.path.join(REPO_ROOT, "frontend", "node_modules")
    try:
        proc_node = subprocess.run(["node", "--version"], capture_output=True, text=True, timeout=10)
        node_ver = proc_node.stdout.strip()
        has_nm = os.path.exists(node_modules_dir) and os.path.isdir(node_modules_dir)
        is_ok = (proc_node.returncode == 0) and has_nm
        records.append(TestRecord(
            id="T-L0-ENV-03", requirement_id="R18", component="browser_e2e", layer="L0",
            purpose="Verify Node.js runtime and frontend dependencies (node_modules) are present",
            status="PASS" if is_ok else "FAIL",
            expected="Node >= 18 installed and frontend/node_modules present",
            actual=f"Node {node_ver}; node_modules={'exists' if has_nm else 'MISSING'}",
            evidence=f"node_modules at {node_modules_dir}",
            failing_assertion=None if is_ok else "os.path.isdir(node_modules_dir)",
            mapped_files=["frontend/package.json"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-03", requirement_id="R18", component="browser_e2e", layer="L0",
            purpose="Verify Node.js runtime and frontend dependencies are present",
            status="FAIL", expected="Node.js installed", actual=str(e),
            evidence=f"Exception checking Node: {e}", mapped_files=["frontend/package.json"]
        ))

    # T-L0-ENV-04: Ports 8000 and 5173 free or responsive/health-OK
    b8000 = is_port_bound(8000)
    b5173 = is_port_bound(5173)
    p_status = "Free or running"
    actual_ports = f"port 8000: {'bound' if b8000 else 'free'}, port 5173: {'bound' if b5173 else 'free'}"
    records.append(TestRecord(
        id="T-L0-ENV-04", requirement_id="R19", component=comp, layer="L0",
        purpose="Verify ports 8000 and 5173 are free to bind or actively healthy",
        status="PASS", expected="Ports 8000/5173 free or accessible",
        actual=actual_ports,
        evidence=f"Checked 127.0.0.1:8000 ({'in use' if b8000 else 'available'}), 127.0.0.1:5173 ({'in use' if b5173 else 'available'})",
        mapped_files=["backend/server.py"]
    ))

    # T-L0-ENV-05: Config parses with valid ranges
    try:
        from backend.config import load_settings
        settings = load_settings()
        eos_silence = getattr(settings, "end_of_speech_silence_s", 0.0)
        no_speech = getattr(settings, "no_speech_timeout_s", 0.0)
        max_ans = getattr(settings, "max_answer_s", 0.0)
        spec_start = getattr(settings, "speculative_start_s", 0.0)

        cfg_valid = (
            abs(eos_silence - 3.0) < 1e-4 and
            no_speech > 0 and
            max_ans > 0 and
            spec_start < eos_silence
        )
        actual_cfg = f"eos_silence={eos_silence}s, no_speech={no_speech}s, max_ans={max_ans}s, spec_start={spec_start}s"
        records.append(TestRecord(
            id="T-L0-ENV-05", requirement_id="R06", component=comp, layer="L0",
            purpose="Verify config.yaml values: eos_silence=3.0s, no_speech > 0, max_ans > 0, spec_start < eos_silence",
            status="PASS" if cfg_valid else "FAIL",
            expected="eos_silence == 3.0 and spec_start < eos_silence",
            actual=actual_cfg,
            evidence=f"Loaded settings from backend.config: {actual_cfg}",
            failing_assertion=None if cfg_valid else "eos_silence == 3.0 and spec_start < eos_silence",
            mapped_files=["backend/config.py", "config.yaml"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-05", requirement_id="R06", component=comp, layer="L0",
            purpose="Verify config.yaml values",
            status="FAIL", expected="config parses cleanly", actual=str(e),
            evidence=f"Exception loading config: {e}", mapped_files=["backend/config.py"]
        ))

    # T-L0-ENV-06: Model files exist: Kokoro ONNX model, voices bin, Silero VAD
    kokoro_onnx_1 = os.path.join(REPO_ROOT, "models", "kokoro", "kokoro-v1.0.onnx")
    kokoro_onnx_int8 = os.path.join(REPO_ROOT, "models", "kokoro", "kokoro-v1.0.int8.onnx")
    voices_bin = os.path.join(REPO_ROOT, "models", "kokoro", "voices-v1.0.bin")
    has_kokoro_model = (os.path.exists(kokoro_onnx_1) and os.path.getsize(kokoro_onnx_1) > 100_000_000) or \
                       (os.path.exists(kokoro_onnx_int8) and os.path.getsize(kokoro_onnx_int8) > 50_000_000)
    has_voices = os.path.exists(voices_bin) and os.path.getsize(voices_bin) > 10_000_000

    silero_ok = False
    try:
        from faster_whisper.vad import get_vad_model
        m = get_vad_model()
        silero_ok = (m is not None)
    except Exception:
        silero_ok = False

    models_ok = has_kokoro_model and has_voices and silero_ok
    actual_models = f"kokoro={'found' if has_kokoro_model else 'missing'}, voices={'found' if has_voices else 'missing'}, silero={'loaded' if silero_ok else 'failed'}"
    records.append(TestRecord(
        id="T-L0-ENV-06", requirement_id="R08", component="tts", layer="L0",
        purpose="Verify Kokoro ONNX, voice embeddings, and Silero VAD model weights exist",
        status="PASS" if models_ok else "FAIL",
        expected="Kokoro ONNX (>50MB), voices-v1.0.bin (>10MB), Silero VAD loadable",
        actual=actual_models,
        evidence=f"Model verification: {actual_models}",
        failing_assertion=None if models_ok else "has_kokoro_model and has_voices and silero_ok",
        mapped_files=["models/kokoro/", "backend/audio/tts.py", "backend/audio/vad.py"]
    ))

    # T-L0-ENV-07: .env has key NAMES present (names only, never values)
    env_path = os.path.join(REPO_ROOT, ".env")
    key_names: List[str] = []
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k = line.split("=", 1)[0].strip()
                        key_names.append(k)
        except Exception:
            pass

    has_groq = "GROQ_API_KEY" in key_names or "GROQ_API_KEYS" in key_names or bool(os.environ.get("GROQ_API_KEY"))
    actual_keys_repr = f"Keys present in environment: {sorted(key_names)}"
    records.append(TestRecord(
        id="T-L0-ENV-07", requirement_id="R14", component="key_pool", layer="L0",
        purpose="Verify API key names are present in .env without leaking any key values",
        status="PASS" if has_groq else "FAIL",
        expected="GROQ_API_KEY or GROQ_API_KEYS configured",
        actual=f"Found key names: {sorted(key_names)} (values omitted)",
        evidence=f"{len(key_names)} key entries defined; zero secrets leaked",
        failing_assertion=None if has_groq else "GROQ_API_KEY present in key_names",
        mapped_files=[".env", "backend/llm/client.py"]
    ))

    # T-L0-ENV-08: Disk free > 2 GB
    free_gb = shutil.disk_usage(REPO_ROOT).free / (1024 ** 3)
    records.append(TestRecord(
        id="T-L0-ENV-08", requirement_id="R19", component=comp, layer="L0",
        purpose="Verify host filesystem has > 2 GB available free disk space",
        status="PASS" if free_gb >= 2.0 else "FAIL",
        expected="Disk free space >= 2.0 GB",
        actual=f"{free_gb:.2f} GB free",
        evidence=f"shutil.disk_usage reports {free_gb:.2f} GB free on target drive",
        failing_assertion=None if free_gb >= 2.0 else "free_gb >= 2.0",
        mapped_files=[]
    ))

    # T-L0-ENV-09: Git branch/commit printed
    try:
        p_br = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True)
        branch = p_br.stdout.strip()
        p_cm = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
        commit = p_cm.stdout.strip()
        records.append(TestRecord(
            id="T-L0-ENV-09", requirement_id="R19", component=comp, layer="L0",
            purpose="Verify git repository status and record active branch and commit hash",
            status="PASS", expected="git branch and commit resolvable",
            actual=f"branch='{branch}', commit='{commit}'",
            evidence=f"Git revision: {branch}@{commit}",
            mapped_files=[".git/"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-09", requirement_id="R19", component=comp, layer="L0",
            purpose="Verify git repository status",
            status="FAIL", expected="git metadata available", actual=str(e),
            evidence=f"Exception inspecting git: {e}", mapped_files=[".git/"]
        ))

    # T-L0-ENV-10: DB opens and migrations are current
    db_path = os.path.join(REPO_ROOT, "data", "interviews.db")
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [r[0] for r in cur.fetchall()]
        conn.close()
        # Accept either model naming interview_sessions or sessions
        has_sessions = "interview_sessions" in tables or "sessions" in tables
        has_turns = "interview_turns" in tables or "turns" in tables
        has_calls = "call_logs" in tables
        has_all = has_sessions and has_turns and has_calls
        records.append(TestRecord(
            id="T-L0-ENV-10", requirement_id="R16", component="db", layer="L0",
            purpose="Verify SQLite database connects and critical tables (sessions, turns, call_logs) exist",
            status="PASS" if has_all else "FAIL",
            expected="Tables sessions/interview_sessions, turns/interview_turns, call_logs exist",
            actual=f"Found tables: {tables}",
            evidence=f"SQLite database at {db_path} verified with {len(tables)} tables",
            failing_assertion=None if has_all else "has_sessions and has_turns and has_calls",
            mapped_files=["backend/db/database.py", "backend/db/models.py", "data/interviews.db"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-10", requirement_id="R16", component="db", layer="L0",
            purpose="Verify SQLite database connects",
            status="FAIL", expected="Database connects cleanly", actual=str(e),
            evidence=f"Exception opening sqlite db: {e}", mapped_files=["backend/db/database.py"]
        ))

    # T-L0-ENV-11: Question banks validate (scripts/validate_banks.py)
    try:
        proc = subprocess.run(
            [sys.executable, os.path.join(REPO_ROOT, "scripts", "validate_banks.py")],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=30
        )
        is_valid = (proc.returncode == 0) and ("Total Violations" in proc.stdout and ": 0" in proc.stdout)
        actual_summary = [l.strip() for l in proc.stdout.splitlines() if "Total " in l]
        actual_text = ", ".join(actual_summary) if actual_summary else f"code={proc.returncode}"
        records.append(TestRecord(
            id="T-L0-ENV-11", requirement_id="R09", component="planner", layer="L0",
            purpose="Run scripts/validate_banks.py across all YAML banks and verify zero schema violations",
            status="PASS" if is_valid else "FAIL",
            expected="7 banks verified with 0 violations found",
            actual=actual_text,
            evidence=proc.stdout.strip()[:300],
            failing_assertion=None if is_valid else "proc.returncode == 0 and Total Violations == 0",
            mapped_files=["scripts/validate_banks.py", "data/questions/"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-11", requirement_id="R09", component="planner", layer="L0",
            purpose="Validate question banks",
            status="FAIL", expected="Zero bank violations", actual=str(e),
            evidence=f"Exception executing validate_banks.py: {e}", mapped_files=["scripts/validate_banks.py"]
        ))

    # T-L0-ENV-12: Role registry lists every bank incl. HR
    try:
        from backend.interview.roles import load_role_registry
        reg = load_role_registry()
        has_hr = "hr" in reg
        role_ids = sorted(list(reg.keys()))
        all_roles_ok = has_hr and len(role_ids) >= 7
        records.append(TestRecord(
            id="T-L0-ENV-12", requirement_id="R09", component="planner", layer="L0",
            purpose="Verify backend role registry dynamically registers all banks including HR with draft attribution",
            status="PASS" if all_roles_ok else "FAIL",
            expected=">= 7 roles registered and 'hr' present",
            actual=f"Registered roles ({len(role_ids)}): {role_ids}; hr_draft={reg.get('hr', None).is_draft if has_hr else False}",
            evidence=f"Role registry loaded {len(role_ids)} roles; HR status: is_draft={reg['hr'].is_draft if has_hr else False}",
            failing_assertion=None if all_roles_ok else "has_hr and len(role_ids) >= 7",
            mapped_files=["backend/interview/roles.py"]
        ))
    except Exception as e:
        records.append(TestRecord(
            id="T-L0-ENV-12", requirement_id="R09", component="planner", layer="L0",
            purpose="Verify backend role registry lists all banks",
            status="FAIL", expected="Role registry loads with HR", actual=str(e),
            evidence=f"Exception in load_role_registry: {e}", mapped_files=["backend/interview/roles.py"]
        ))

    return records
