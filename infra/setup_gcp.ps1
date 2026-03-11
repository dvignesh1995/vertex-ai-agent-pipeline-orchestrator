# ============================================================
# GCP Resource Provisioning — setup_gcp.ps1
# ============================================================
# Usage:  .\infra\setup_gcp.ps1
#
# Prerequisites:
#   - gcloud CLI installed and authenticated
#   - GCP project selected:  gcloud config set project <PROJECT_ID>
# ============================================================

$ErrorActionPreference = "Stop"

# --------------- Configuration ---------------
$PROJECT_ID = (gcloud config get-value project 2>$null).Trim()
$REGION = if ($env:GCP_REGION) { $env:GCP_REGION } else { "us-central1" }
$PIPELINE_BUCKET = "${PROJECT_ID}-pipeline-results"
$BQ_DATASET = "demo_product_agent"
$AR_REPO = "cloud-run-images"

Write-Host "============================================="
Write-Host " Vertex Agent Pipeline Orchestrator - Setup"
Write-Host " Project : $PROJECT_ID"
Write-Host " Region  : $REGION"
Write-Host "============================================="

# --------------- 1. Enable APIs ---------------
Write-Host ""
Write-Host ">>> Enabling required APIs..."
gcloud services enable `
    aiplatform.googleapis.com `
    bigquery.googleapis.com `
    run.googleapis.com `
    firestore.googleapis.com `
    pubsub.googleapis.com `
    cloudbuild.googleapis.com `
    storage.googleapis.com `
    artifactregistry.googleapis.com `
    --quiet

Write-Host "    [OK] APIs enabled"

# --------------- 2. Create Artifact Registry Docker Repo ---------------
Write-Host ""
Write-Host ">>> Creating Artifact Registry repository: $AR_REPO"
$arRepoExists = gcloud artifacts repositories describe $AR_REPO --location=$REGION --format="value(name)" 2>$null
if ($arRepoExists) {
    Write-Host "    Repository already exists - skipping"
}
else {
    gcloud artifacts repositories create $AR_REPO `
        --repository-format=docker `
        --location=$REGION `
        --description="Docker images for Cloud Run services" `
        --quiet
    Write-Host "    [OK] Artifact Registry repo created"
}

# --------------- 3. Create GCS Bucket ---------------
Write-Host ""
Write-Host ">>> Creating GCS bucket: gs://$PIPELINE_BUCKET"
$bucketExists = gsutil ls -b "gs://$PIPELINE_BUCKET" 2>$null
if ($bucketExists) {
    Write-Host "    Bucket already exists - skipping"
}
else {
    gsutil mb -l $REGION "gs://$PIPELINE_BUCKET"
    Write-Host "    [OK] Bucket created"
}

# --------------- 4. Create BigQuery Dataset ---------------
Write-Host ""
Write-Host ">>> Creating BigQuery dataset: $BQ_DATASET"
$dsExists = bq ls -d $BQ_DATASET 2>$null
if ($dsExists) {
    Write-Host "    Dataset already exists - skipping"
}
else {
    bq mk --dataset --location=US "${PROJECT_ID}:${BQ_DATASET}"
    Write-Host "    [OK] Dataset created"
}

Write-Host ""
Write-Host ">>> Loading BigQuery table & data..."
$sqlContent = Get-Content -Path "infra\bigquery_setup.sql" -Raw
bq query --use_legacy_sql=false $sqlContent
Write-Host "    [OK] Table and data loaded"

# --------------- 5. Firestore (Native Mode) ---------------
Write-Host ""
Write-Host ">>> Initializing Firestore in Native mode..."
try {
    gcloud firestore databases create `
        --location=$REGION `
        --type=firestore-native `
        2>$null
    Write-Host "    [OK] Firestore initialized"
}
catch {
    Write-Host "    Firestore already initialized - skipping"
}

# --------------- 6. PubSub Topic (optional async events) ---------------
$PUBSUB_TOPIC = "pipeline-completion-events"
Write-Host ""
Write-Host ">>> Creating PubSub topic: $PUBSUB_TOPIC"
try {
    gcloud pubsub topics create $PUBSUB_TOPIC 2>$null
    Write-Host "    [OK] PubSub topic created"
}
catch {
    Write-Host "    Topic already exists - skipping"
}

# --------------- 7. Service Accounts ---------------
Write-Host ""
Write-Host ">>> Creating service accounts..."

# --- Agent Service Account ---
$AGENT_SA = "agent-service-account"
$AGENT_SA_EMAIL = "${AGENT_SA}@${PROJECT_ID}.iam.gserviceaccount.com"

try {
    gcloud iam service-accounts create $AGENT_SA `
        --display-name="Agent Service Account" 2>$null
}
catch {
    Write-Host "    $AGENT_SA already exists"
}

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${AGENT_SA_EMAIL}" `
    --role="roles/run.invoker" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${AGENT_SA_EMAIL}" `
    --role="roles/datastore.user" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${AGENT_SA_EMAIL}" `
    --role="roles/aiplatform.user" --quiet

Write-Host "    [OK] $AGENT_SA configured (run.invoker, datastore.user, aiplatform.user)"

# --- Pipeline Service Account ---
$PIPELINE_SA = "pipeline-service-account"
$PIPELINE_SA_EMAIL = "${PIPELINE_SA}@${PROJECT_ID}.iam.gserviceaccount.com"

try {
    gcloud iam service-accounts create $PIPELINE_SA `
        --display-name="Pipeline Service Account" 2>$null
}
catch {
    Write-Host "    $PIPELINE_SA already exists"
}

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/aiplatform.user" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/bigquery.user" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/bigquery.dataViewer" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/bigquery.jobUser" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/storage.objectAdmin" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/datastore.user" --quiet

# Pipeline SA needs to act as itself when submitting pipeline jobs
gcloud iam service-accounts add-iam-policy-binding $PIPELINE_SA_EMAIL `
    --member="serviceAccount:${PIPELINE_SA_EMAIL}" `
    --role="roles/iam.serviceAccountUser" --quiet

Write-Host "    [OK] $PIPELINE_SA configured (aiplatform.user, bigquery.user, bigquery.jobUser, storage.objectAdmin, datastore.user, iam.serviceAccountUser)"

# --- Enable Compute Engine default SA (used by Cloud Build in newer projects) ---
$PROJECT_NUMBER = (gcloud projects describe $PROJECT_ID --format="value(projectNumber)").Trim()
$COMPUTE_SA = "${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

Write-Host ""
Write-Host ">>> Enabling Compute Engine default SA for Cloud Build..."
try {
    gcloud iam service-accounts enable $COMPUTE_SA --project=$PROJECT_ID 2>$null
    Write-Host "    [OK] Compute Engine SA enabled"
}
catch {
    Write-Host "    Compute Engine SA already active"
}

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${COMPUTE_SA}" `
    --role="roles/artifactregistry.writer" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${COMPUTE_SA}" `
    --role="roles/logging.logWriter" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${COMPUTE_SA}" `
    --role="roles/storage.objectAdmin" --quiet

# --- Grant Cloud Build SA permissions to deploy to Cloud Run ---
$CLOUDBUILD_SA = "${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com"

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${CLOUDBUILD_SA}" `
    --role="roles/run.admin" --quiet

gcloud projects add-iam-policy-binding $PROJECT_ID `
    --member="serviceAccount:${CLOUDBUILD_SA}" `
    --role="roles/artifactregistry.writer" --quiet

gcloud iam service-accounts add-iam-policy-binding $PIPELINE_SA_EMAIL `
    --member="serviceAccount:${CLOUDBUILD_SA}" `
    --role="roles/iam.serviceAccountUser" --quiet

gcloud iam service-accounts add-iam-policy-binding $AGENT_SA_EMAIL `
    --member="serviceAccount:${CLOUDBUILD_SA}" `
    --role="roles/iam.serviceAccountUser" --quiet

Write-Host "    [OK] Cloud Build & Compute Engine SAs configured for deployments"

# --------------- Done ---------------
Write-Host ""
Write-Host "============================================="
Write-Host " [DONE] GCP setup complete!"
Write-Host ""
Write-Host " Next steps:"
Write-Host "   1. Compile the pipeline:  python pipelines\compile_pipeline.py"
Write-Host "   2. Deploy services:       .\infra\deploy_services.ps1"
Write-Host "============================================="
