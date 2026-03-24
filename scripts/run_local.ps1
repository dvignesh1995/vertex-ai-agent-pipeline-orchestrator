# run_local.ps1 - Start backend and frontend locally for development
$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot

# Load .env file if it exists
$envFile = Join-Path $repoRoot ".env"
if (Test-Path $envFile) {
    Write-Host "Loading environment variables from .env ..." -ForegroundColor Cyan
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim()
            [System.Environment]::SetEnvironmentVariable($key, $value, "Process")
        }
    }
} else {
    Write-Host "No .env file found. Using defaults (USE_LOCAL_MOCKS=true)." -ForegroundColor Yellow
    $env:USE_LOCAL_MOCKS = "true"
    $env:GOOGLE_CLOUD_PROJECT = "pidev-364807"
    $env:GOOGLE_CLOUD_LOCATION = "us-central1"
    $env:GOOGLE_GENAI_USE_VERTEXAI = "1"
    $env:APP_PASSWORD = "demo123"
    $env:BACKEND_URL = "http://localhost:8000"
}

# Activate venv if it exists
$venvActivate = Join-Path $repoRoot "venv\Scripts\Activate.ps1"
if (Test-Path $venvActivate) {
    Write-Host "Activating virtual environment ..." -ForegroundColor Cyan
    & $venvActivate
}

Write-Host ""
Write-Host "Starting Backend (port 8000) and Frontend (port 8501) ..." -ForegroundColor Green
Write-Host "Backend URL:  http://localhost:8000" -ForegroundColor Yellow
Write-Host "Frontend URL: http://localhost:8501" -ForegroundColor Yellow
Write-Host "API Docs:     http://localhost:8000/docs" -ForegroundColor Yellow
Write-Host "Password:     demo123 (default)" -ForegroundColor Yellow
Write-Host ""
Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Gray
Write-Host ""

# Start backend as a background job
$backendJob = Start-Job -ScriptBlock {
    param($root)
    Set-Location $root
    # Re-set environment variables in the job
    $envFile = Join-Path $root ".env"
    if (Test-Path $envFile) {
        Get-Content $envFile | ForEach-Object {
            if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
                $key = $matches[1].Trim()
                $value = $matches[2].Trim()
                [System.Environment]::SetEnvironmentVariable($key, $value, "Process")
            }
        }
    } else {
        $env:USE_LOCAL_MOCKS = "true"
        $env:GOOGLE_CLOUD_PROJECT = "pidev-364807"
        $env:GOOGLE_CLOUD_LOCATION = "us-central1"
        $env:GOOGLE_GENAI_USE_VERTEXAI = "1"
    }
    & "$root\venv\Scripts\python.exe" -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
} -ArgumentList $repoRoot

# Start frontend in foreground
try {
    Set-Location $repoRoot
    & "$repoRoot\venv\Scripts\streamlit.exe" run frontend/app.py --server.port 8501 --server.address localhost --server.headless true
} finally {
    Write-Host "Stopping backend ..." -ForegroundColor Cyan
    Stop-Job $backendJob -ErrorAction SilentlyContinue
    Remove-Job $backendJob -ErrorAction SilentlyContinue
    Write-Host "All services stopped." -ForegroundColor Green
}
