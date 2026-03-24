# seed_bigquery.ps1 - Create BigQuery dataset/table and load seed data
$ErrorActionPreference = "Stop"

$PROJECT_ID = "pidev-364807"
$DATASET = "discount_pipeline"
$TABLE = "table1"

$repoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Creating BigQuery dataset '$DATASET' ..." -ForegroundColor Cyan
bq --project_id=$PROJECT_ID mk --dataset --location=us-central1 "${PROJECT_ID}:${DATASET}" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Dataset may already exist, continuing..." -ForegroundColor Yellow
}

Write-Host "Creating/replacing table '$TABLE' with schema ..." -ForegroundColor Cyan
$schema = "product_id:STRING,product_name:STRING,category:STRING,discount_pct:INTEGER,expected_sales:INTEGER"

bq --project_id=$PROJECT_ID rm -f "${DATASET}.${TABLE}" 2>$null

# Convert JSON array to NDJSON if needed
$seedFile = "$repoRoot\data\table1_seed.json"
$ndjsonFile = "$repoRoot\data\table1_seed_ndjson.jsonl"
python -c "
import json
with open(r'$seedFile') as f:
    data = json.load(f)
with open(r'$ndjsonFile', 'w') as f:
    for row in data:
        f.write(json.dumps(row) + '\n')
print(f'Converted {len(data)} rows to NDJSON')
"

bq --project_id=$PROJECT_ID load `
    --source_format=NEWLINE_DELIMITED_JSON `
    "${DATASET}.${TABLE}" `
    "$ndjsonFile" `
    $schema

if ($LASTEXITCODE -eq 0) {
    Write-Host "Successfully loaded seed data into ${DATASET}.${TABLE}" -ForegroundColor Green
    bq --project_id=$PROJECT_ID query --nouse_legacy_sql "SELECT COUNT(*) as row_count FROM ``${PROJECT_ID}.${DATASET}.${TABLE}``"
} else {
    Write-Host "Failed to load seed data" -ForegroundColor Red
    exit 1
}
