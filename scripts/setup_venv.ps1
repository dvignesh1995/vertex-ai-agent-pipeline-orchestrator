# setup_venv.ps1 - Create and configure Python virtual environment
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Creating Python virtual environment in $repoRoot\venv ..." -ForegroundColor Cyan
python -m venv "$repoRoot\venv"

Write-Host "Activating virtual environment ..." -ForegroundColor Cyan
& "$repoRoot\venv\Scripts\Activate.ps1"

Write-Host "Upgrading pip ..." -ForegroundColor Cyan
python -m pip install --upgrade pip

Write-Host "Installing dependencies ..." -ForegroundColor Cyan
pip install -r "$repoRoot\requirements.txt"

Write-Host "Installing dev dependencies ..." -ForegroundColor Cyan
pip install -r "$repoRoot\requirements-dev.txt"

Write-Host ""
Write-Host "Setup complete! Activate the venv with:" -ForegroundColor Green
Write-Host "  .\venv\Scripts\Activate.ps1" -ForegroundColor Yellow
