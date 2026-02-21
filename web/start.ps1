# TOBB Financial Dashboard Launcher
Write-Host "Starting TOBB Financial Dashboard..." -ForegroundColor Green
Write-Host ""
Write-Host "Open your browser to: " -NoNewline
Write-Host "http://localhost:8000/web/" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop the server" -ForegroundColor Yellow
Write-Host ""

Set-Location (Split-Path $PSScriptRoot -Parent)
python -m http.server 8000
