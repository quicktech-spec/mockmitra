@echo off
setlocal
echo ==========================================================
echo   STOPPING AI INTERVIEWER
echo ==========================================================

set SCRIPT_DIR=%~dp0
set PID_FILE=%SCRIPT_DIR%.launcher_pids.json

if exist "%PID_FILE%" (
    echo Stopping recorded launcher processes...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$p = Get-Content '%PID_FILE%' | ConvertFrom-Json; Stop-Process -Id $p.BackendPid -Force -ErrorAction SilentlyContinue; Stop-Process -Id $p.FrontendPid -Force -ErrorAction SilentlyContinue; Remove-Item '%PID_FILE%' -Force -ErrorAction SilentlyContinue;"
)

echo Cleaning up ports 8000 and 5173...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"

echo AI Interviewer stopped successfully.
endlocal
