# Railway Traffic Control System - Backend Startup Script
Write-Host "Starting Railway Traffic Control System - Backend..." -ForegroundColor Green

# Change to backend directory
Set-Location $PSScriptRoot\backend

# Activate virtual environment and start server
Write-Host "Starting FastAPI server on http://localhost:8000" -ForegroundColor Cyan
& "C:/H/Downloads/PS22/.venv/Scripts/python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

Write-Host "Backend server stopped." -ForegroundColor Yellow
