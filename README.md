# AI Mock-Interviewer

Real-time, voice-first AI interview simulation and objective candidate evaluation platform designed for Indian English and Hinglish speakers across arbitrary job roles.

---

> [!CAUTION]
> ### PRIVACY NOTICE & DATA HANDLING
> **Candidate voice streams, audio recordings, speech-to-text transcripts, and evaluation results constitute personal data.**
> - When using public or free tiers of external LLM / STT APIs (such as Groq or Gemini free tiers), submitted prompts and transcripts may be logged or retained by the provider subject to their terms of service.
> - **Use test, synthetic, or non-sensitive candidate data only** until an enterprise-grade paid provider (with data zero-retention / BAA agreements) or an on-premise self-hosted model deployment is configured.
> - Candidate consent is mandatory prior to commencing any interview session.
> - Full cascading deletion (`delete_data` WebSocket command or DELETE endpoint) immediately purges candidate session transcripts, turns, evaluations, and generated markdown reports from the database.

---

## 1. Quick Start & One-Click Launchers (Windows)

The simplest way to run the platform on Windows:

### Option A: One-Click Launchers (Recommended)
From the project root:
- **Command Prompt or File Explorer**: Double-click `start.bat`
- **PowerShell**:
  ```powershell
  .\start.ps1
  ```
The launcher automatically verifies `.venv`, provisions `.env` if missing, starts the FastAPI backend (`http://127.0.0.1:8000`), starts the Vite frontend (`http://127.0.0.1:5173`), waits for the backend `/health` endpoint, and opens your browser.

To stop all services:
```cmd
stop.bat
```

---

### Option B: Step-by-Step Manual Setup

#### Prerequisites
* Windows 10/11 with PowerShell 5.1 or PowerShell 7+
* Python 3.11 or 3.12 installed and on `PATH`
* Node.js v18+ and npm installed and on `PATH`
* A valid Groq API key and optional Gemini API key

#### Step 1: Navigate to Repository & Create Virtual Environment
```powershell
Set-Location "C:\Users\shubh\Documents\ai-interviewer"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

#### Step 2: Install Python Dependencies
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install kokoro-onnx soundfile
```

> [!NOTE]
> **Kokoro ONNX & espeak-ng on Windows:**
> `kokoro-onnx` automatically bundles pre-compiled Windows espeak-ng binaries through `espeakng-loader`. If running in custom containerized or stripped Windows environments, download the official installer `espeak-ng-X64.msi` from [espeak-ng releases](https://github.com/espeak-ng/espeak-ng/releases), install to `C:\Program Files\eSpeak NG`, and add `C:\Program Files\eSpeak NG` to your system `PATH`.
>
> Download Kokoro ONNX model files:
> ```powershell
> python scripts/download_kokoro_models.py
> ```

#### Step 3: Configure Environment Variables
Copy `.env.example` to `.env` and configure your API keys:
```powershell
Copy-Item .env.example .env
```
Open `.env` in your text editor and ensure:
```env
GROQ_API_KEY=your_primary_groq_key
GROQ_API_KEY_2=your_secondary_groq_key   # Optional extra key for 429 rotation
GROQ_API_KEY_3=your_tertiary_groq_key    # Optional extra key for 429 rotation
GEMINI_API_KEY=your_primary_gemini_key
GEMINI_API_KEY_2=your_secondary_gemini_key # Optional extra key for 429 rotation
GEMINI_API_KEY_3=your_tertiary_gemini_key  # Optional extra key for 429 rotation
```

> [!WARNING]
> **API Key Pool Rotation & Same-Organization Limits:**
> When a 429 rate limit is encountered, the backend automatically rotates to the next available key for the **same model and provider** before falling back to secondary providers.
> - **Same-Organization Detection:** Groq daily token limits (e.g. 200,000 Tokens Per Day) are scoped to the **organization**, not individual keys. If multiple Groq keys belong to the same organization, they share a single daily limit.
> - **Capacity Clarification:** Key rotation across keys of the **same organization** provides resilience against per-minute RPM / concurrency bursts, but **does not raise daily capacity (TPD)**. When the daily limit is exhausted across all keys, the system falls back to secondary providers (e.g. Google Gemini).
> - **Threshold Calibration Status:** Note that the pinned model (`qwen/qwen3.8-27b`) thresholds (`t_low: 22.0`, `t_high: 67.5`) are marked **provisional** in `config.yaml` pending unconstrained re-run, while Gemini thresholds (`29.4 / 65.2`) are calibrated.

#### Step 4: Run Database Migrations
Initialize the multi-tenant SQLite database and apply schema migrations:
```powershell
python -m backend.db.migrate
```

#### Step 5: Start the Backend Server
Launch the FastAPI WebSocket and HTTP server on port 8000:
```powershell
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000 --reload
```
*Backend runs at `http://127.0.0.1:8000`. WebSocket endpoint is at `ws://127.0.0.1:8000/ws/interview/{session_id}`.*

#### Step 6: Start the Frontend Client
In a second PowerShell window, install dependencies and start the Vite dev server:
```powershell
Set-Location "C:\Users\shubh\Documents\ai-interviewer\frontend"
npm.cmd install
npm.cmd run dev
```
*Frontend opens at `http://localhost:5173/`.*

---

## 2. Running Verification & Quality Tests

Per the project standing rules in [AGENTS.md](AGENTS.md), all capabilities must be verified with automated test suites.

> [!IMPORTANT]
> **Test Suite Partition & Quota Management:**
> - **Default Fast Regression (Offline)**: Run `pytest -m "not live and not e2e"` for fast, deterministic test execution (0 network calls, 0 token consumption).
> - **Live Tests (`@pytest.mark.live`)**: A full live-suite run consumes approximately 25,000 to 35,000 LLM tokens across Groq and Gemini.
> - **Mandatory Rule**: **Run live tests only on demand, never in the default regression**, to prevent exhausting provider daily quotas (e.g. Groq 200,000 TPD free-tier cap).

### Run Default Regression Suite (Recommended)
```powershell
Set-Location "C:\Users\shubh\Documents\ai-interviewer"
.\.venv\Scripts\Activate.ps1
pytest -m "not live and not e2e" --disable-socket --allow-hosts=127.0.0.1,localhost
```

### Run Live Provider Tests (On Demand Only)
```powershell
pytest -m "live"
```

### Run Key Quota & Health Check
```powershell
python scripts/check_keys.py
```

### Run Telemetry & Cost Usage Report
View token consumption, call counts, latencies, and estimated USD cost across providers:
```powershell
python scripts/usage_report.py
```

### Run Audio Retention Purge
```powershell
# Dry run:
python scripts/purge_audit_audio.py
# Execute cleanup:
python scripts/purge_audit_audio.py --apply
```

---

## 3. Troubleshooting & Common Operational Fixes

Commands verified on Windows 10/11:

### 1. Port 8000 or 5173 Already in Use
If starting fails because a previous instance is still running:
```powershell
# Automated stop:
.\stop.bat

# Or manual process termination:
Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force
}
```

### 2. PowerShell Script Execution Disabled (`cannot be loaded because running scripts is disabled`)
If executing `npm` or `start.ps1` gives an ExecutionPolicy restriction:
- Run via batch wrapper: `.\start.bat`
- Or use `npm.cmd` directly: `npm.cmd run dev`
- Or bypass execution policy for the session:
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\start.ps1
  ```

### 3. Provider 429 Rate Limits / Daily Quota Exhaustion
Check current key pool status:
```powershell
python scripts/check_keys.py
```
If your Groq organization has reached its daily 200k limit, switch the evaluator provider in `config.yaml` to Gemini:
```yaml
models:
  evaluator_provider: gemini
```

### 4. Audio Retention Disk Usage
If `data/audit_runs/` accumulates old turn recordings:
```powershell
python scripts/purge_audit_audio.py --apply --days 7
```

---

## 4. Project Documentation Links

* [AGENTS.md](AGENTS.md) — Standing Project Rules & Quality Standards
* [docs/runbook.md](docs/runbook.md) — Operational runbook: start/stop, log inspection, quota checking, and retention
* [docs/architecture.md](docs/architecture.md) — High-level architecture, VAD, STT, LLM, and TTS design
* [docs/interview-logic.md](docs/interview-logic.md) — Interview planning, adaptive branching, and fairness guards
* [docs/protocol.md](docs/protocol.md) — Real-time WebSocket protocol and message specifications
* [docs/rubric.md](docs/rubric.md) — 4-dimension objective scoring rubric and language coaching guidelines
* [docs/test-report.md](docs/test-report.md) — Cumulative test execution log and verification reports
