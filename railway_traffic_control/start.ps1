param(
    [ValidateSet("all", "backend", "frontend")]
    [string]$Mode = "all"
)

$ErrorActionPreference = "Stop"

$pythonExe = @(
    "$PSScriptRoot\.venv\Scripts\python.exe",
    "$PSScriptRoot\backend\.venv\Scripts\python.exe",
    "$env:USERPROFILE\anaconda3\envs\sih2k26-backend\python.exe",
    "python"
) | Where-Object { $_ -eq "python" -or (Test-Path $_) } | Select-Object -First 1

if ($Mode -eq "backend") {
    Write-Host "Starting single-worker FastAPI server on http://localhost:8000 using $pythonExe" -ForegroundColor Cyan
    Set-Location "$PSScriptRoot\backend"
    & $pythonExe -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
    exit $LASTEXITCODE
}

if ($Mode -eq "frontend") {
    Write-Host "Starting Vite dev server on http://localhost:5173" -ForegroundColor Cyan
    Set-Location "$PSScriptRoot\frontend"
    npm run dev
    exit $LASTEXITCODE
}

Write-Host "Starting Railway Traffic Control System (Backend :8000, Frontend :5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-File", $PSCommandPath, "-Mode", "backend"
Start-Sleep -Seconds 3
Start-Process powershell -ArgumentList "-NoExit", "-File", $PSCommandPath, "-Mode", "frontend"
Write-Host "Servers launched in separate windows." -ForegroundColor Yellow
