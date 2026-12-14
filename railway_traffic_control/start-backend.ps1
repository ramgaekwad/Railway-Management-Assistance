# Railway Traffic Control System - Backend Startup Script
Write-Host "Starting Railway Traffic Control System - Backend..." -ForegroundColor Green

# Change to backend directory
Set-Location $PSScriptRoot\backend

$pythonExe = @(
    "$PSScriptRoot\.venv\Scripts\python.exe",
    "$PSScriptRoot\backend\.venv\Scripts\python.exe",
    "$env:USERPROFILE\anaconda3\envs\sih2k26-backend\python.exe",
    "python"
) | Where-Object { $_ -eq "python" -or (Test-Path $_) } | Select-Object -First 1

Write-Host "Starting single-worker FastAPI server on http://localhost:8000 using $pythonExe" -ForegroundColor Cyan
& $pythonExe -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1

Write-Host "Backend server stopped." -ForegroundColor Yellow
