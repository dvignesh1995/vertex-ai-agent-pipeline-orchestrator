# setup_gcp_infra.ps1 - Create all GCP infrastructure for the project
$ErrorActionPreference = "Stop"

$PROJECT_ID = "pidev-364807"
$REGION = "us-central1"
$BUCKET_NAME = "adk-pipeline-orchestrator-bucket"
$BQ_DATASET = "discount_pipeline"
$SQL_INSTANCE = "adk-agent-db"
$SQL_DB = "agent_db"
$SA_NAME = "adk-backend-sa"
$SA_EMAIL = "${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

Write-Host "=== GCP Infrastructure Setup ===" -ForegroundColor Cyan
Write-Host "Project: $PROJECT_ID" -ForegroundColor Yellow
Write-Host "Region:  $REGION" -ForegroundColor Yellow
Write-Host ""

# --- Step 1: Enable APIs ---
Write-Host "[1/7] Enabling required APIs ..." -ForegroundColor Cyan
$apis = @(
    "aiplatform.googleapis.com",
    "run.googleapis.com",
    "sqladmin.googleapis.com",
    "bigquery.googleapis.com",
    "storage.googleapis.com",
    "cloudbuild.googleapis.com",
    "artifactregistry.googleapis.com"
)
foreach ($api in $apis) {
    Write-Host "  Enabling $api ..."
    gcloud services enable $api --project=$PROJECT_ID 2>$null
}
Write-Host "  APIs enabled." -ForegroundColor Green

# --- Step 2: Create GCS Bucket ---
Write-Host "[2/7] Creating GCS bucket ..." -ForegroundColor Cyan
gsutil mb -p $PROJECT_ID -l $REGION "gs://${BUCKET_NAME}" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Bucket may already exist, continuing." -ForegroundColor Yellow
} else {
    Write-Host "  Bucket created: gs://${BUCKET_NAME}" -ForegroundColor Green
}

# --- Step 3: Create BigQuery Dataset ---
Write-Host "[3/7] Creating BigQuery dataset ..." -ForegroundColor Cyan
bq --project_id=$PROJECT_ID mk --dataset --location=$REGION "${PROJECT_ID}:${BQ_DATASET}" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Dataset may already exist, continuing." -ForegroundColor Yellow
} else {
    Write-Host "  Dataset created: ${BQ_DATASET}" -ForegroundColor Green
}

# --- Step 4: Create Cloud SQL Instance ---
Write-Host "[4/7] Creating Cloud SQL PostgreSQL instance ..." -ForegroundColor Cyan
Write-Host "  (This may take several minutes)" -ForegroundColor Yellow
gcloud sql instances describe $SQL_INSTANCE --project=$PROJECT_ID 2>$null
if ($LASTEXITCODE -ne 0) {
    gcloud sql instances create $SQL_INSTANCE `
        --database-version=POSTGRES_15 `
        --tier=db-f1-micro `
        --region=$REGION `
        --project=$PROJECT_ID `
        --storage-size=10GB `
        --storage-auto-increase
    Write-Host "  Cloud SQL instance created." -ForegroundColor Green
} else {
    Write-Host "  Cloud SQL instance already exists." -ForegroundColor Yellow
}

# --- Step 5: Create Database and Set Password ---
Write-Host "[5/7] Creating database and setting password ..." -ForegroundColor Cyan
gcloud sql databases create $SQL_DB --instance=$SQL_INSTANCE --project=$PROJECT_ID 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "  Database may already exist, continuing." -ForegroundColor Yellow
}

$DB_PASSWORD = Read-Host "Enter password for Cloud SQL postgres user"
gcloud sql users set-password postgres `
    --instance=$SQL_INSTANCE `
    --project=$PROJECT_ID `
    --password=$DB_PASSWORD

Write-Host "  Database configured." -ForegroundColor Green

# --- Step 6: Create Service Account ---
Write-Host "[6/7] Creating service account ..." -ForegroundColor Cyan
gcloud iam service-accounts describe $SA_EMAIL --project=$PROJECT_ID 2>$null
if ($LASTEXITCODE -ne 0) {
    gcloud iam service-accounts create $SA_NAME `
        --display-name="ADK Backend Service Account" `
        --project=$PROJECT_ID
    Write-Host "  Service account created: $SA_EMAIL" -ForegroundColor Green
} else {
    Write-Host "  Service account already exists." -ForegroundColor Yellow
}

# --- Step 7: Assign IAM Roles ---
Write-Host "[7/8] Assigning IAM roles ..." -ForegroundColor Cyan
$roles = @(
    "roles/aiplatform.user",
    "roles/bigquery.dataEditor",
    "roles/bigquery.jobUser",
    "roles/storage.objectAdmin",
    "roles/cloudsql.client",
    "roles/run.invoker"
)
foreach ($role in $roles) {
    Write-Host "  Granting $role ..."
    gcloud projects add-iam-policy-binding $PROJECT_ID `
        --member="serviceAccount:${SA_EMAIL}" `
        --role=$role `
        --quiet 2>$null
}
Write-Host "  IAM roles assigned." -ForegroundColor Green

# --- Step 8: Create Artifact Registry Docker Repo ---
Write-Host "[8/8] Creating Artifact Registry Docker repo ..." -ForegroundColor Cyan
$AR_REPO = "adk-docker"
gcloud artifacts repositories describe $AR_REPO --location=$REGION --project=$PROJECT_ID 2>$null
if ($LASTEXITCODE -ne 0) {
    gcloud artifacts repositories create $AR_REPO `
        --repository-format=docker `
        --location=$REGION `
        --project=$PROJECT_ID `
        --description="ADK Pipeline Orchestrator Docker images"
    Write-Host "  Artifact Registry repo created: $AR_REPO" -ForegroundColor Green
} else {
    Write-Host "  Artifact Registry repo already exists." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== Infrastructure Setup Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Run scripts/seed_bigquery.ps1 to load sample data"
Write-Host "  2. Run scripts/seed_gcs.ps1 to upload config to GCS"
Write-Host "  3. Copy .env.example to .env and update with your passwords"
Write-Host "  4. Run scripts/deploy_cloud_run.ps1 to deploy services"
