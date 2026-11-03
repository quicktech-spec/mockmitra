# start.ps1 - One-Click Launcher for AI Interviewer (Windows PowerShell)
param (
    [switch]$NoBrowser,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  AI INTERVIEWER - ONE-CLICK LAUNCHER (WINDOWS)           " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Check Virtual Environment
$VenvPython = Join-Path $ScriptDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Python virtual environment not found at .venv\Scripts\python.exe" -ForegroundColor Red
    Write-Host "Please create the virtual environment first:" -ForegroundColor Yellow
    Write-Host "  python -m venv .venv" -ForegroundColor Yellow
    Write-Host "  .\.venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

# 2. Check .env configuration
$EnvFile = Join-Path $ScriptDir ".env"
if (-not (Test-Path $EnvFile)) {
    Write-Host "[WARNING] .env file not found. Copying from .env.example..." -ForegroundColor Yellow
    $EnvExample = Join-Path $ScriptDir ".env.example"
    if (Test-Path $EnvExample) {
        Copy-Item $EnvExample $EnvFile
        Write-Host "[NOTICE] Created .env from .env.example. Please configure GROQ_API_KEY before running live interviews." -ForegroundColor Yellow
    }
}

# 3. Check frontend node_modules
$FrontendDir = Join-Path $ScriptDir "frontend"
$NodeModules = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path $NodeModules)) {
    Write-Host "[INFO] Installing frontend dependencies (npm install)..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    & npm.cmd install
    Pop-Location
}

# 4. Terminate any stale processes on target ports
Write-Host "[1/4] Checking ports $BackendPort and $FrontendPort..." -ForegroundColor Gray
Get-NetTCPConnection -LocalPort $BackendPort -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
}
Get-NetTCPConnection -LocalPort $FrontendPort -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
}

# 5. Start Backend Service
Write-Host "[2/4] Starting FastAPI Backend on http://127.0.0.1:$BackendPort..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath $VenvPython -ArgumentList "-m", "uvicorn", "backend.server:app", "--host", "127.0.0.1", "--port", "$BackendPort" -WorkingDirectory $ScriptDir -PassThru -WindowStyle Hidden

# 6. Start Frontend Service
Write-Host "[3/4] Starting Vite Frontend on http://127.0.0.1:$FrontendPort..." -ForegroundColor Green
$ViteBin = Join-Path $FrontendDir "node_modules\vite\bin\vite.js"
$FrontendProc = Start-Process -FilePath "node" -ArgumentList "`"$ViteBin`"", "--host", "127.0.0.1", "--port", "$FrontendPort", "--no-open" -WorkingDirectory $FrontendDir -PassThru -WindowStyle Hidden

# Save PIDs for stop.bat
$PidFile = Join-Path $ScriptDir ".launcher_pids.json"
@{
    BackendPid = $BackendProc.Id
    FrontendPid = $FrontendProc.Id
    StartedAt = (Get-Date).ToString("o")
} | ConvertTo-Json | Set-Content $PidFile -Encoding UTF8

# 7. Wait for Backend Health Check
Write-Host "[4/4] Awaiting backend health status..." -ForegroundColor Gray
$HealthUrl = "http://127.0.0.1:$BackendPort/health"
$Healthy = $false
$Retries = 30

for ($i = 0; $i -lt $Retries; $i++) {
    Start-Sleep -Milliseconds 500
    try {
        $Response = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec 2 -ErrorAction Stop
        if ($Response.status -eq "healthy") {
            $Healthy = $true
            break
        }
    } catch {
        # Keep waiting
    }
}

if (-not $Healthy) {
    Write-Host "[WARNING] Backend health check did not respond within 15s. Checking process state..." -ForegroundColor Yellow
} else {
    Write-Host "Backend is HEALTHY!" -ForegroundColor Green
}

$AppUrl = "http://localhost:$FrontendPort"
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " AI Interviewer is up and running!" -ForegroundColor Green
Write-Host " URL: $AppUrl" -ForegroundColor Cyan
Write-Host " Health Endpoint: $HealthUrl" -ForegroundColor Cyan
Write-Host " Run .\stop.bat to shut down." -ForegroundColor Gray
Write-Host "==========================================================" -ForegroundColor Cyan

if (-not $NoBrowser) {
    Start-Process $AppUrl
}
