# deploy_cloud_run.ps1 - Build and deploy both Cloud Run services
$ErrorActionPreference = "Stop"

$PROJECT_ID = "pidev-364807"
$REGION = "us-central1"
$SA_EMAIL = "adk-backend-sa@${PROJECT_ID}.iam.gserviceaccount.com"
$SQL_INSTANCE = "${PROJECT_ID}:${REGION}:adk-agent-db"
$BUCKET_NAME = "adk-pipeline-orchestrator-bucket"

$repoRoot = Split-Path -Parent $PSScriptRoot

# Read passwords
$DB_PASSWORD = Read-Host "Enter Cloud SQL postgres password"
$APP_PASSWORD = Read-Host "Enter Streamlit app password"

Write-Host "=== Deploying to Cloud Run ===" -ForegroundColor Cyan

# --- Deploy Backend ---
Write-Host ""
Write-Host "[1/3] Building and deploying Backend service ..." -ForegroundColor Cyan
Write-Host "  (Uses Cloud Build to build from source with Dockerfile)" -ForegroundColor Yellow

# Copy backend Dockerfile to repo root for Cloud Build source detection
Copy-Item "$repoRoot\backend\Dockerfile" "$repoRoot\Dockerfile" -Force

Set-Location $repoRoot
gcloud run deploy adk-backend `
    --source . `
    --region $REGION `
    --project $PROJECT_ID `
    --service-account $SA_EMAIL `
    --add-cloudsql-instances $SQL_INSTANCE `
    --set-env-vars "GOOGLE_CLOUD_PROJECT=$PROJECT_ID,GOOGLE_CLOUD_LOCATION=$REGION,GOOGLE_GENAI_USE_VERTEXAI=1,GCS_BUCKET_NAME=$BUCKET_NAME,BQ_DATASET=discount_pipeline,BQ_TABLE_INPUT=table1,BQ_TABLE_OUTPUT=table2,GCS_JSON_INPUT=inputs/jsonfile1.json,GCS_JSON_OUTPUT=outputs/json_file2.json,PIPELINE_ROOT=gs://${BUCKET_NAME}/pipeline-runs,SESSION_DB_URL=postgresql+asyncpg://postgres:${DB_PASSWORD}@/agent_db?host=/cloudsql/${SQL_INSTANCE},USE_LOCAL_MOCKS=false" `
    --port 8080 `
    --memory 1Gi `
    --timeout 300 `
    --allow-unauthenticated `
    --quiet

# Clean up temporary root Dockerfile
Remove-Item "$repoRoot\Dockerfile" -Force -ErrorAction SilentlyContinue

# --- Get Backend URL ---
Write-Host ""
Write-Host "[2/3] Retrieving backend URL ..." -ForegroundColor Cyan
$BACKEND_URL = gcloud run services describe adk-backend `
    --region $REGION `
    --project $PROJECT_ID `
    --format "value(status.url)"

Write-Host "  Backend URL: $BACKEND_URL" -ForegroundColor Green

# --- Deploy Frontend ---
Write-Host ""
Write-Host "[3/3] Building and deploying Frontend service ..." -ForegroundColor Cyan
Set-Location "$repoRoot\frontend"

gcloud run deploy adk-frontend `
    --source . `
    --region $REGION `
    --project $PROJECT_ID `
    --set-env-vars "BACKEND_URL=$BACKEND_URL,APP_PASSWORD=$APP_PASSWORD" `
    --port 8080 `
    --memory 512Mi `
    --allow-unauthenticated `
    --quiet

$FRONTEND_URL = gcloud run services describe adk-frontend `
    --region $REGION `
    --project $PROJECT_ID `
    --format "value(status.url)"

Write-Host ""
Write-Host "=== Deployment Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Backend URL:  $BACKEND_URL" -ForegroundColor Yellow
Write-Host "Frontend URL: $FRONTEND_URL" -ForegroundColor Yellow
Write-Host ""
Write-Host "Open $FRONTEND_URL in your browser to access the dashboard." -ForegroundColor Cyan
