# Quick Start Guide: Run AI Mock-Interviewer

This document contains the minimal, exact commands to clone, install, configure, and start both servers on Windows.

---

## 1. Clone & Setup Backend

Open Windows PowerShell:

```powershell
# 1. Navigate to your project directory
Set-Location "C:\Users\shubh\Documents\ai-interviewer"

# 2. Create and activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install backend dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Configure environment secrets
Copy-Item .env.example .env
# Edit .env and enter your GROQ_API_KEY and GEMINI_API_KEY

# 5. Initialize database & apply migrations
python -m backend.db.migrate

# 6. Start the FastAPI backend server
python -m uvicorn backend.server:app --host 127.0.0.1 --port 8000
```
Backend API will be running at `http://127.0.0.1:8000`.

---

## 2. Setup Frontend & Start

Open a **second** PowerShell window:

```powershell
# 1. Navigate to frontend directory
Set-Location "C:\Users\shubh\Documents\ai-interviewer\frontend"

# 2. Install Node.js packages
npm install

# 3. Start the Vite development server
npm run dev
```
Frontend UI will be live at `http://localhost:5173/`.

---

## 3. Verify System Health

Run the complete test suite:
```powershell
Set-Location "C:\Users\shubh\Documents\ai-interviewer"
.\.venv\Scripts\Activate.ps1
pytest tests/ -v
```
