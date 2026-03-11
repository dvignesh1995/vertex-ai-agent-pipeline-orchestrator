# ============================================================
# Deploy Cloud Run Services — deploy_services.ps1
# ============================================================
# Usage:  .\infra\deploy_services.ps1
# ============================================================

$ErrorActionPreference = "Stop"

$PROJECT_ID = (gcloud config get-value project 2>$null).Trim()
$REGION = if ($env:GCP_REGION) { $env:GCP_REGION } else { "us-central1" }
$PIPELINE_BUCKET = "${PROJECT_ID}-pipeline-results"

$PIPELINE_SA_EMAIL = "pipeline-service-account@${PROJECT_ID}.iam.gserviceaccount.com"
$AGENT_SA_EMAIL = "agent-service-account@${PROJECT_ID}.iam.gserviceaccount.com"

Write-Host "============================================="
Write-Host " Deploying Cloud Run Services"
Write-Host " Project : $PROJECT_ID"
Write-Host " Region  : $REGION"
Write-Host "============================================="

# --------------- 1. Compile Pipeline ---------------
Write-Host ""
Write-Host ">>> Compiling Vertex AI pipeline..."
python pipelines\compile_pipeline.py
Write-Host "    [OK] Pipeline compiled to product_pipeline.json"

# --------------- 2. Upload Compiled Pipeline to GCS ---------------
Write-Host ""
Write-Host ">>> Uploading compiled pipeline to GCS..."
gsutil cp product_pipeline.json "gs://${PIPELINE_BUCKET}/pipelines/product_pipeline.json"
Write-Host "    [OK] Pipeline template uploaded"

# --------------- 3. Deploy Pipeline Executor Service ---------------
Write-Host ""
Write-Host ">>> Building & deploying pipeline-executor..."

$pipelineEnvVars = @(
    "PROJECT_ID=${PROJECT_ID}",
    "REGION=${REGION}",
    "PIPELINE_BUCKET=${PIPELINE_BUCKET}",
    "PIPELINE_TEMPLATE_URI=gs://${PIPELINE_BUCKET}/pipelines/product_pipeline.json"
) -join ","

gcloud run deploy pipeline-executor `
    --source services\pipeline_executor\ `
    --region $REGION `
    --service-account $PIPELINE_SA_EMAIL `
    --set-env-vars $pipelineEnvVars `
    --allow-unauthenticated `
    --memory 512Mi `
    --timeout 300 `
    --quiet

$EXECUTOR_URL = (gcloud run services describe pipeline-executor `
        --region $REGION --format="value(status.url)").Trim()
Write-Host "    [OK] pipeline-executor deployed: $EXECUTOR_URL"

# --------------- 4. Deploy Agent Service ---------------
Write-Host ""
Write-Host ">>> Building & deploying agent-service..."

$agentEnvVars = @(
    "PROJECT_ID=${PROJECT_ID}",
    "REGION=${REGION}",
    "PIPELINE_EXECUTOR_URL=${EXECUTOR_URL}",
    "GOOGLE_CLOUD_PROJECT=${PROJECT_ID}",
    "GOOGLE_CLOUD_LOCATION=${REGION}",
    "GOOGLE_GENAI_USE_VERTEXAI=TRUE"
) -join ","

gcloud run deploy agent-service `
    --source agent\ `
    --region $REGION `
    --service-account $AGENT_SA_EMAIL `
    --set-env-vars $agentEnvVars `
    --allow-unauthenticated `
    --memory 512Mi `
    --timeout 300 `
    --quiet

$AGENT_URL = (gcloud run services describe agent-service `
        --region $REGION --format="value(status.url)").Trim()
Write-Host "    [OK] agent-service deployed: $AGENT_URL"

# --------------- Done ---------------
Write-Host ""
Write-Host "============================================="
Write-Host " [DONE] All services deployed!"
Write-Host ""
Write-Host " Pipeline Executor : $EXECUTOR_URL"
Write-Host " Agent Service     : $AGENT_URL"
Write-Host ""
Write-Host " Open the Agent UI:"
Write-Host "   $AGENT_URL"
Write-Host ""
Write-Host " Test the Pipeline Executor directly:"
Write-Host "   curl -X POST ${EXECUTOR_URL}/run_pipeline ``"
Write-Host "     -H 'Content-Type: application/json' ``"
Write-Host "     -d '{`"products`":[`"alpha-toothpaste`",`"beta-soap`"],`"request_id`":`"test-001`"}'"
Write-Host "============================================="
