# Railway Traffic Control System - Frontend Startup Script
Write-Host "Starting Railway Traffic Control System - Frontend..." -ForegroundColor Green

# Change to frontend directory
Set-Location $PSScriptRoot\frontend

# Start Vite development server
Write-Host "Starting Vite dev server on http://localhost:5173" -ForegroundColor Cyan
npm run dev

Write-Host "Frontend server stopped." -ForegroundColor Yellow
