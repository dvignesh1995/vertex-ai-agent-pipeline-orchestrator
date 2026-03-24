# seed_gcs.ps1 - Upload jsonfile1.json to GCS bucket
$ErrorActionPreference = "Stop"

$BUCKET = "adk-pipeline-orchestrator-bucket"
$GCS_PATH = "inputs/jsonfile1.json"

$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Uploading jsonfile1.json to gs://${BUCKET}/${GCS_PATH} ..." -ForegroundColor Cyan
gsutil cp "$repoRoot\data\jsonfile1.json" "gs://${BUCKET}/${GCS_PATH}"

if ($LASTEXITCODE -eq 0) {
    Write-Host "Successfully uploaded jsonfile1.json" -ForegroundColor Green
    gsutil ls -l "gs://${BUCKET}/${GCS_PATH}"
} else {
    Write-Host "Failed to upload jsonfile1.json" -ForegroundColor Red
    exit 1
}
