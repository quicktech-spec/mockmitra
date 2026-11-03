# Operational Runbook — AI Interviewer

This runbook provides actionable procedures for operating, troubleshooting, and maintaining the AI Interviewer platform on Windows.

---

## 1. Starting & Stopping Services

### One-Click Launch (Recommended)
From the project root (`C:\Users\shubh\Documents\ai-interviewer`):
- **Windows Command Prompt / Double-Click**:
  ```cmd
  start.bat
  ```
- **PowerShell**:
  ```powershell
  .\start.ps1
  ```
The launcher verifies the Python virtual environment (`.venv`), validates `.env`, starts FastAPI (`http://127.0.0.1:8000`) and Vite (`http://127.0.0.1:5173`), waits for the backend health check (`http://127.0.0.1:8000/health`), and launches the browser.

### One-Click Shutdown
To terminate backend and frontend processes:
```cmd
stop.bat
```
This reads `.launcher_pids.json` and kills processes listening on ports `8000` and `5173`.

### Manual Port Cleanup (If Ports Are Stuck)
If a process hangs or a port is blocked:
```powershell
Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force
}
```

---

## 2. Log Files & Diagnostic Locations

All runtime telemetry and session traces are stored locally:

| Artifact | Location | Description |
| :--- | :--- | :--- |
| **Session Traces** | `logs/session_<session_id>.log` | Real-time JSON-lines trace of session lifecycle, state changes, VAD transitions, and captions. All secrets redacted. |
| **Turn Latency Tracers** | `logs/tracer_<session_id>.json` | Fine-grained timestamp markers for speech end, speculative start, STT, LLM tokens, and audio chunks. |
| **Call Telemetry Database** | `data/*.db` (SQLite) | Persistent `call_logs` table tracking token usage, latency ms, cost USD, key slot, and provider errors. Full candidate text and secrets are strictly excluded. |
| **Audit Run Recordings** | `data/audit_runs/` | Captured candidate turn audio (`.wav`) used for audit and QA replay. |

---

## 3. Checking API Quotas & Provider Health

Before running live sessions or after receiving 429 rate limit notifications:

### Check Configured Keys via `check_keys.py`
Run the slot validation script:
```powershell
python scripts/check_keys.py
```
This performs a 2-token lightweight probe for each slot (`GROQ_API_KEY`, `GROQ_API_KEY_2`, `GROQ_API_KEY_3`, `GEMINI_API_KEY`):
- **OK**: Key is valid and has active quota.
- **429 (Per-minute)**: Temporary burst rate limit; wait 60 seconds.
- **429 (Daily TPD exhausted)**: Daily organization token limit reached. Rotate to a key belonging to a different organization or switch `evaluator_provider: gemini` in `config.yaml`.
- **FAIL**: Invalid credentials or network error.

*Note: `check_keys.py` groups keys by organization hash and never prints or logs raw credentials.*

### Usage & Cost Report
To inspect cumulative spend and token volume:
```powershell
python scripts/usage_report.py
```
Or for a specific organization / tenant:
```powershell
python scripts/usage_report.py --org default_org --json
```

---

## 4. Privacy & Data Retention Maintenance

Candidate voice recordings in `data/audit_runs/` should be purged according to organizational retention policies (default: 7 days configured in `config.yaml` under `retention.audio_days`).

### Dry-Run Audio Purge (Check Expirations)
```powershell
python scripts/purge_audit_audio.py
```
Inspects all audio files and reports the count and MB eligible for deletion without deleting anything.

### Apply Audio Purge
```powershell
python scripts/purge_audit_audio.py --apply
```
Deletes turn audio files older than the configured threshold (e.g., 7 days) and removes empty session folders. This script **never** touches or alters the database.

---

## 5. Security & Secret Scanning

To verify that credentials are not leaked in working files or git history:
```powershell
python scripts/audit/scan_secrets.py
```
Scans commit diffs and tree files for `gsk_`, `AIza`, `sk-`, `Bearer`, and secret assignments without printing matched values.

---

## 6. Offline Regression Test Gate

Before pushing changes or deploying updates, verify that all offline test suites pass:
```powershell
pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost
```
Target baseline: >= 245 passing tests with zero network dependencies.
